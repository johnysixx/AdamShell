import importlib
import subprocess
import unittest

from pathlib import Path
from unittest.mock import patch


LIFO_ERROR = (
    "Authenticated client contexts must exit in LIFO order."
)

RED_MARKER = "CLIENT_CONTEXT_LIFO_BROKEN"

E2E_MODULE = Path(__file__).stem.replace(
    "_client_lifo_contract",
    "_end_to_end_transport_contract",
)

e2e = importlib.import_module(E2E_MODULE)


class LifecycleBodyError(RuntimeError):
    pass


class A44AuthenticatedClientLifoContractTests(unittest.TestCase):

    def setUp(self):
        self.fixture = (
            e2e.A44LiveEndToEndTransportContractTests(
                "test_01_live_authenticated_read"
            )
        )

        self.contexts = []
        self.fixture_cleaned = False

        self.addCleanup(self.cleanup_fixture)

        self.fixture.setUp()

        self.f = self.fixture

        repository = Path(__file__).resolve().parent.parent

        self.assertFalse(
            self.f.directory.resolve().is_relative_to(
                repository
            )
        )

        self.assertTrue(
            self.f.database.resolve().is_relative_to(
                self.f.directory.resolve()
            )
        )

        (
            self.factory,
            self.proxy,
            self.client,
        ) = self.f.new_transport()

        self.f.assert_database(1)
        self.f.assert_fence("FREE")

        self.f.assert_clean_client(
            self.client,
            self.proxy,
        )

    def cleanup_fixture(self):
        if self.fixture_cleaned:
            return

        emergency = []

        try:
            for context in reversed(self.contexts):

                if getattr(context, "_phase", None) != "entered":
                    continue

                emergency.append(context)

                error = LifecycleBodyError(
                    "Emergency LIFO contract cleanup"
                )

                try:
                    context.__exit__(
                        type(error),
                        error,
                        error.__traceback__,
                    )

                except BaseException:
                    pass

        finally:
            clean = self.fixture.doCleanups()
            self.fixture_cleaned = True

        self.assertTrue(clean)

        self.assertFalse(
            emergency,
            "Unexpected emergency context cleanup required.",
        )

    def enter_context(self):
        context = self.client.exclusive()

        self.contexts.append(context)

        self.assertIsNone(
            context.__enter__()
        )

        self.assertEqual(
            context._phase,
            "entered",
        )

        return context

    def close_context(self, context):
        self.assertIs(
            context.__exit__(None, None, None),
            False,
        )

        self.assertEqual(
            context._phase,
            "closed",
        )

    def attempt_exit(self, context, error=None):
        try:
            if error is None:
                result = context.__exit__(
                    None, None, None
                )

            else:
                result = context.__exit__(
                    type(error),
                    error,
                    error.__traceback__,
                )

        except ValueError as exc:
            return ("rejected", exc)

        return ("accepted", result)

    def assert_held(self, child, session, state):
        self.assertIsNone(child.poll())

        held = self.client._held

        self.assertEqual(held.phase, "held")
        self.assertEqual(held.session, session)
        self.assertEqual(
            held.reference,
            state.reference(),
        )
        self.assertFalse(held.poisoned)

        self.assertEqual(
            self.proxy._held.phase,
            "held",
        )

        self.assertEqual(
            self.proxy._held.session,
            session,
        )

        self.f.assert_database(
            state.revision,
            extra_sessions={session},
        )

        self.f.assert_fence("BLOCKED")

    def assert_exit_rejected(
        self,
        result,
        context,
        child,
        session,
        state,
        manager,
    ):
        self.assertEqual(
            result[0],
            "rejected",
        )

        self.assertIsInstance(
            result[1],
            ValueError,
        )

        self.assertEqual(
            str(result[1]),
            LIFO_ERROR,
        )

        self.assertEqual(
            context._phase,
            "entered",
        )

        self.assertIs(
            context._manager,
            manager,
        )

        self.assert_held(
            child,
            session,
            state,
        )

    def assert_process_closed(self, child):
        self.assertIsNotNone(
            child.poll()
        )

        for stream in (
            child.stdin,
            child.stdout,
            child.stderr,
        ):
            if stream is not None:
                self.assertTrue(stream.closed)

    def assert_released(self, child):
        self.f.assert_clean_client(
            self.client,
            self.proxy,
        )

        self.assert_process_closed(child)

        self.f.assert_fence("FREE")

    def complete_session(
        self,
        child,
        session,
        operations,
        revision,
    ):
        self.assert_released(child)

        self.f.assert_completed(
            child,
            operations,
            revision[0],
            revision[1],
            expected_session=session,
        )

        self.f.assert_database(revision[1])
        self.f.assert_fence("FREE")

    def close_baseline_orphan(self, context):
        self.assertEqual(
            context._phase,
            "entered",
        )

        result = self.attempt_exit(context)

        self.assertEqual(
            result[0],
            "rejected",
        )

        self.assertEqual(
            str(result[1]),
            "No authenticated held session.",
        )

        self.assertEqual(
            context._phase,
            "closed",
        )

    def finish_and_recover(
        self,
        state,
        expected_children,
        violation,
        scenario,
    ):
        self.f.assert_clean_client(
            self.client,
            self.proxy,
        )

        self.f.assert_database(state.revision)
        self.f.assert_fence("FREE")

        previous_children = len(self.f.children)

        factory, proxy, client = (
            self.f.new_transport()
        )

        self.assertIsNot(
            client,
            self.client,
        )

        self.assertIsNot(
            proxy,
            self.proxy,
        )

        self.assertIsNot(
            factory,
            self.factory,
        )

        self.f.exercise_read(
            client,
            proxy,
            state,
        )

        self.assertEqual(
            len(self.f.children),
            previous_children + 1,
        )

        self.assertEqual(
            len(self.f.children),
            expected_children,
        )

        self.assertEqual(
            len(self.f.sessions),
            expected_children,
        )

        self.assertEqual(
            len(self.f.enrollment_children),
            1,
        )

        self.f.assert_database(state.revision)
        self.f.assert_fence("FREE")

        for child in (
            self.f.children
            + self.f.enrollment_children
        ):
            self.assert_process_closed(child)

        self.assertTrue(
            all(
                context._phase == "closed"
                for context in self.contexts
            )
        )

        # Explicitly complete fixture cleanup before
        # emitting the expected RED assertion.
        self.cleanup_fixture()

        if violation:
            self.fail(
                RED_MARKER + ": " + scenario
            )

    def exercise(self, scenario):
        f = self.f
        client = self.client

        state = f.initial
        violation = False

        expected_children = (
            3 if scenario == "L05" else 2
        )

        operations = ["hold"]

        with patch.object(
            subprocess,
            "Popen",
            new=f.observed_popen,
        ):

            outer = self.enter_context()

            self.assertEqual(
                len(f.children),
                1,
            )

            child = f.children[-1]
            session = client._held.session

            self.assertIs(type(session), bytes)
            self.assertEqual(len(session), 32)

            inner = self.enter_context()

            self.assertEqual(
                client._held.session,
                session,
            )

            self.assertEqual(
                len(f.children),
                1,
            )

            self.assert_held(
                child,
                session,
                f.initial,
            )

            self.assertEqual(
                client.read(),
                f.initial,
            )

            operations.append("read")

            if scenario == "L01":

                top = self.enter_context()

                self.assertEqual(
                    client._held.session,
                    session,
                )

                self.close_context(top)

                self.assert_held(
                    child,
                    session,
                    f.initial,
                )

                self.close_context(inner)

                self.assert_held(
                    child,
                    session,
                    f.initial,
                )

                self.close_context(outer)

                operations.append("finish")

                self.complete_session(
                    child,
                    session,
                    operations,
                    (1, 1),
                )

            elif scenario == "L04":

                top = self.enter_context()

                manager = inner._manager

                result = self.attempt_exit(inner)

                if result[0] == "rejected":

                    self.assert_exit_rejected(
                        result,
                        inner,
                        child,
                        session,
                        f.initial,
                        manager,
                    )

                    self.close_context(top)
                    self.close_context(inner)

                else:

                    self.assertIs(result[1], False)

                    self.assertEqual(
                        inner._phase,
                        "closed",
                    )

                    self.assertEqual(
                        top._phase,
                        "entered",
                    )

                    self.assert_held(
                        child,
                        session,
                        f.initial,
                    )

                    self.close_context(top)

                    violation = True

                self.assertEqual(
                    client.read(),
                    f.initial,
                )

                operations.append("read")

                self.close_context(outer)

                operations.append("finish")

                self.complete_session(
                    child,
                    session,
                    operations,
                    (1, 1),
                )

            elif scenario == "L05":

                manager = outer._manager

                result = self.attempt_exit(outer)

                orphan_created = (
                    result[0] == "accepted"
                )

                if orphan_created:

                    self.assertIs(result[1], False)

                    self.assertEqual(
                        outer._phase,
                        "closed",
                    )

                    self.assertEqual(
                        inner._phase,
                        "entered",
                    )

                    violation = True

                else:

                    self.assert_exit_rejected(
                        result,
                        outer,
                        child,
                        session,
                        f.initial,
                        manager,
                    )

                    self.close_context(inner)
                    self.close_context(outer)

                operations.append("finish")

                self.complete_session(
                    child,
                    session,
                    operations,
                    (1, 1),
                )

                new_outer = self.enter_context()

                self.assertEqual(
                    len(f.children),
                    2,
                )

                new_child = f.children[-1]

                new_session = (
                    client._held.session
                )

                self.assertNotEqual(
                    new_session,
                    session,
                )

                self.assert_held(
                    new_child,
                    new_session,
                    f.initial,
                )

                stale = self.attempt_exit(inner)

                if orphan_created:

                    if stale[0] == "accepted":

                        self.assertIs(
                            stale[1],
                            False,
                        )

                        self.assertEqual(
                            inner._phase,
                            "closed",
                        )

                    else:

                        self.assertIsInstance(
                            stale[1],
                            ValueError,
                        )

                        self.assertEqual(
                            inner._phase,
                            "closed",
                        )

                else:

                    self.assertEqual(
                        stale[0],
                        "rejected",
                    )

                    self.assertEqual(
                        str(stale[1]),
                        "Authenticated client context is not entered.",
                    )

                    self.assertEqual(
                        inner._phase,
                        "closed",
                    )

                self.assert_held(
                    new_child,
                    new_session,
                    f.initial,
                )

                self.assertEqual(
                    client.read(),
                    f.initial,
                )

                self.close_context(new_outer)

                self.complete_session(
                    new_child,
                    new_session,
                    ["hold", "read", "finish"],
                    (1, 1),
                )

            elif scenario in {"L02", "L03", "L06"}:

                if scenario == "L06":

                    self.assertEqual(
                        client.compare_and_set(
                            expected=f.initial.reference(),
                            replacement=f.pending,
                        ),
                        f.pending.reference(),
                    )

                    operations.append("cas")

                    state = f.pending

                    self.assert_held(
                        child,
                        session,
                        state,
                    )

                error = (
                    LifecycleBodyError(
                        "Exceptional outer exit contract"
                    )
                    if scenario == "L03"
                    else None
                )

                manager = outer._manager

                result = self.attempt_exit(
                    outer,
                    error,
                )

                if result[0] == "rejected":

                    self.assert_exit_rejected(
                        result,
                        outer,
                        child,
                        session,
                        state,
                        manager,
                    )

                    self.assertEqual(
                        inner._phase,
                        "entered",
                    )

                    self.close_context(inner)

                    self.assert_held(
                        child,
                        session,
                        state,
                    )

                    self.close_context(outer)

                    operations.append("finish")

                    self.complete_session(
                        child,
                        session,
                        operations,
                        (1, state.revision),
                    )

                else:

                    self.assertIs(
                        result[1],
                        False,
                    )

                    self.assertEqual(
                        outer._phase,
                        "closed",
                    )

                    self.assertEqual(
                        inner._phase,
                        "entered",
                    )

                    self.assert_released(child)

                    f.assert_database(
                        state.revision,
                        extra_sessions={session},
                    )

                    self.close_baseline_orphan(inner)

                    if scenario == "L03":

                        self.assertNotEqual(
                            child.returncode,
                            0,
                        )

                        f.sessions.add(session)

                        f.assert_database(
                            state.revision
                        )

                    else:

                        operations.append("finish")

                        self.complete_session(
                            child,
                            session,
                            operations,
                            (1, state.revision),
                        )

                    violation = True

            else:

                self.fail(
                    "Unexpected diagnostic scenario: "
                    + scenario
                )

        self.finish_and_recover(
            state,
            expected_children,
            violation,
            scenario,
        )

    def test_01_normal_three_level_lifo(self):
        self.exercise("L01")

    def test_02_normal_outer_exit_requires_lifo(self):
        self.exercise("L02")

    def test_03_exceptional_outer_exit_requires_lifo(self):
        self.exercise("L03")

    def test_04_middle_exit_requires_lifo(self):
        self.exercise("L04")

    def test_05_old_context_cannot_cross_session_boundary(self):
        self.exercise("L05")

    def test_06_committed_cas_requires_lifo_fence_retention(self):
        self.exercise("L06")
