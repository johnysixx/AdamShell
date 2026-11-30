import copy
import importlib
import os
import pickle
import subprocess
import unittest

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch


COPY_ERROR = "Authenticated client cannot be copied."

PID_ERROR = "Authenticated client belongs to another process."

COPY_RED = "CLIENT_INSTANCE_COPY_BROKEN"

PID_RED = "CLIENT_INSTANCE_PID_GUARD_MISSING"

E2E_MODULE = Path(__file__).stem.replace(
    "_client_instance_ownership_contract",
    "_end_to_end_transport_contract",
)

e2e = importlib.import_module(E2E_MODULE)


class A44AuthenticatedClientInstanceOwnershipContractTests(
    unittest.TestCase
):

    def setUp(self):
        self.f = e2e.A44LiveEndToEndTransportContractTests(
            "test_01_live_authenticated_read"
        )

        self.cleaned = False

        self.addCleanup(self.cleanup_fixture)

        self.f.setUp()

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
        if not self.cleaned:
            clean = self.f.doCleanups()
            self.cleaned = True
            self.assertTrue(clean)

    def runtime_snapshot(self):
        held = self.client._held
        transport = self.proxy._held

        return (
            held.phase,
            held.session,
            held.reference,
            held.poisoned,
            transport.phase,
            transport.session,
            transport.owner,
            transport.reader,
            transport.writer,
        )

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

    def assert_process_closed(self, child):
        self.assertEqual(child.poll(), 0)

        for stream in (
            child.stdin,
            child.stdout,
            child.stderr,
        ):
            if stream is not None:
                self.assertTrue(stream.closed)

    def complete_session(
        self,
        child,
        operations,
        state,
        session=None,
    ):
        self.f.assert_clean_client(
            self.client,
            self.proxy,
        )

        self.assert_process_closed(child)

        self.f.assert_completed(
            child,
            operations,
            1,
            state.revision,
            expected_session=session,
        )

        self.f.assert_database(state.revision)
        self.f.assert_fence("FREE")

    def finish_and_recover(
        self,
        state,
        expected_providers,
        violation=None,
    ):
        self.f.assert_clean_client(
            self.client,
            self.proxy,
        )

        self.f.assert_database(state.revision)
        self.f.assert_fence("FREE")

        previous_count = len(self.f.children)

        factory, proxy, client = self.f.new_transport()

        self.assertIsNot(factory, self.factory)
        self.assertIsNot(proxy, self.proxy)
        self.assertIsNot(client, self.client)

        self.f.exercise_read(
            client,
            proxy,
            state,
        )

        self.assertEqual(
            len(self.f.children),
            previous_count + 1,
        )

        self.assertEqual(
            len(self.f.children),
            expected_providers,
        )

        self.assertEqual(
            len(self.f.sessions),
            expected_providers,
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

        self.cleanup_fixture()

        if violation is not None:
            self.fail(violation)

    def assert_shared_runtime(self, clone):
        self.assertIs(
            type(clone),
            type(self.client),
        )

        self.assertIsNot(
            clone,
            self.client,
        )

        self.assertIs(
            clone._lock,
            self.client._lock,
        )

        self.assertIs(
            clone._held,
            self.client._held,
        )

        self.assertIs(
            clone._provider,
            self.client._provider,
        )

        self.assertIs(
            clone.enrollment,
            self.client.enrollment,
        )

    def shallow_copy_probe(self):
        before = self.runtime_snapshot()
        count = len(self.f.children)

        try:
            clone = copy.copy(self.client)

        except TypeError as exc:
            self.assertEqual(
                str(exc),
                COPY_ERROR,
            )
            clone = None

        self.assertEqual(
            self.runtime_snapshot(),
            before,
        )

        self.assertEqual(
            len(self.f.children),
            count,
        )

        if clone is not None:
            self.assert_shared_runtime(clone)

        return clone

    def serialization_probes(self):
        before = self.runtime_snapshot()
        count = len(self.f.children)

        # Both operations are already rejected by
        # the published transport implementation.
        # Preserve rejection regardless of its layer.

        with self.assertRaises(TypeError):
            copy.deepcopy(self.client)

        self.assertEqual(
            self.runtime_snapshot(),
            before,
        )

        with self.assertRaises(TypeError):
            pickle.dumps(
                self.client,
                protocol=pickle.HIGHEST_PROTOCOL,
            )

        self.assertEqual(
            self.runtime_snapshot(),
            before,
        )

        self.assertEqual(
            len(self.f.children),
            count,
        )

    def foreign_pid_scope(self):
        module = self.f.modules["client"]

        actual_pid = os.getpid()
        foreign_pid = actual_pid + 1000000

        self.assertEqual(
            module.os.getpid(),
            actual_pid,
        )

        return patch.object(
            module,
            "os",
            SimpleNamespace(
                getpid=lambda: foreign_pid,
            ),
        )

    def test_01_idle_client_rejects_shallow_copy(self):
        clone = self.shallow_copy_probe()

        self.assertEqual(
            len(self.f.children),
            0,
        )

        self.f.assert_database(1)
        self.f.assert_fence("FREE")

        if clone is None:
            reader = self.client
            violation = None

        else:
            reader = clone
            violation = COPY_RED + ": I01"

        self.f.exercise_read(
            reader,
            self.proxy,
            self.f.initial,
        )

        self.finish_and_recover(
            self.f.initial,
            2,
            violation,
        )

    def test_02_active_client_rejects_shallow_copy(self):
        state = self.f.initial
        violation = None
        operations = ["hold"]

        with patch.object(
            subprocess,
            "Popen",
            new=self.f.observed_popen,
        ):

            with self.client.exclusive():

                child = self.f.children[-1]
                session = self.client._held.session

                self.assert_held(
                    child,
                    session,
                    state,
                )

                clone = self.shallow_copy_probe()

                self.assertEqual(
                    len(self.f.children),
                    1,
                )

                if clone is not None:

                    self.assertEqual(
                        clone._held.session,
                        session,
                    )

                    self.assertEqual(
                        clone.read(),
                        self.f.initial,
                    )

                    operations.append("read")

                    self.assertEqual(
                        clone.compare_and_set(
                            expected=self.f.initial.reference(),
                            replacement=self.f.pending,
                        ),
                        self.f.pending.reference(),
                    )

                    operations.append("cas")

                    state = self.f.pending

                    self.assertEqual(
                        self.client._held.reference,
                        state.reference(),
                    )

                    self.assertEqual(
                        len(self.f.children),
                        1,
                    )

                    violation = COPY_RED + ": I02"

                self.assert_held(
                    child,
                    session,
                    state,
                )

                self.assertEqual(
                    self.client.read(),
                    state,
                )

                operations.append("read")

                self.assert_held(
                    child,
                    session,
                    state,
                )

        operations.append("finish")

        self.complete_session(
            child,
            operations,
            state,
            session,
        )

        self.finish_and_recover(
            state,
            2,
            violation,
        )

    def test_03_idle_client_rejects_deepcopy_and_pickle(self):
        self.serialization_probes()

        self.assertEqual(
            len(self.f.children),
            0,
        )

        self.f.assert_database(1)
        self.f.assert_fence("FREE")

        self.f.exercise_read(
            self.client,
            self.proxy,
            self.f.initial,
        )

        self.finish_and_recover(
            self.f.initial,
            2,
        )

    def test_04_active_client_rejects_deepcopy_and_pickle(self):
        with patch.object(
            subprocess,
            "Popen",
            new=self.f.observed_popen,
        ):

            with self.client.exclusive():

                child = self.f.children[-1]
                session = self.client._held.session

                self.assert_held(
                    child,
                    session,
                    self.f.initial,
                )

                self.serialization_probes()

                self.assert_held(
                    child,
                    session,
                    self.f.initial,
                )

                self.assertEqual(
                    self.client.read(),
                    self.f.initial,
                )

        self.complete_session(
            child,
            ["hold", "read", "finish"],
            self.f.initial,
            session,
        )

        self.finish_and_recover(
            self.f.initial,
            2,
        )

    def test_05_idle_client_rejects_foreign_pid(self):
        actual_pid = os.getpid()
        module = self.f.modules["client"]

        before = self.runtime_snapshot()

        violation = None
        accepted = False

        with patch.object(
            subprocess,
            "Popen",
            new=self.f.observed_popen,
        ):

            with self.foreign_pid_scope():

                self.assertNotEqual(
                    module.os.getpid(),
                    actual_pid,
                )

                self.assertEqual(
                    os.getpid(),
                    actual_pid,
                )

                try:
                    result = self.client.read()

                except ValueError as exc:
                    self.assertEqual(
                        str(exc),
                        PID_ERROR,
                    )

                else:
                    self.assertEqual(
                        result,
                        self.f.initial,
                    )
                    accepted = True

        self.assertEqual(
            module.os.getpid(),
            actual_pid,
        )

        self.assertEqual(
            self.runtime_snapshot(),
            before,
        )

        if accepted:

            self.assertEqual(
                len(self.f.children),
                1,
            )

            self.complete_session(
                self.f.children[0],
                ["hold", "read", "finish"],
                self.f.initial,
            )

            violation = PID_RED + ": I05"

        else:

            self.assertEqual(
                len(self.f.children),
                0,
            )

            self.f.assert_database(1)
            self.f.assert_fence("FREE")

        self.finish_and_recover(
            self.f.initial,
            2 if accepted else 1,
            violation,
        )

    def test_06_active_client_rejects_foreign_pid(self):
        actual_pid = os.getpid()
        module = self.f.modules["client"]

        operations = ["hold"]
        violation = None

        with patch.object(
            subprocess,
            "Popen",
            new=self.f.observed_popen,
        ):

            outer = self.client.exclusive()

            with outer:

                child = self.f.children[-1]
                session = self.client._held.session

                self.assert_held(
                    child,
                    session,
                    self.f.initial,
                )

                before = self.runtime_snapshot()
                manager = outer._manager

                with self.foreign_pid_scope():

                    self.assertNotEqual(
                        module.os.getpid(),
                        actual_pid,
                    )

                    self.assertEqual(
                        os.getpid(),
                        actual_pid,
                    )

                    with self.assertRaises(ValueError) as caught:
                        outer.__exit__(
                            None, None, None
                        )

                    self.assertEqual(
                        str(caught.exception),
                        "Authenticated client context belongs to another process.",
                    )

                    self.assertEqual(
                        outer._phase,
                        "entered",
                    )

                    self.assertIs(
                        outer._manager,
                        manager,
                    )

                    self.assertEqual(
                        self.runtime_snapshot(),
                        before,
                    )

                    try:
                        result = self.client.read()

                    except ValueError as exc:
                        self.assertEqual(
                            str(exc),
                            PID_ERROR,
                        )

                        self.assertEqual(
                            self.runtime_snapshot(),
                            before,
                        )

                    else:
                        self.assertEqual(
                            result,
                            self.f.initial,
                        )

                        operations.append("read")
                        violation = PID_RED + ": I06"

                self.assertEqual(
                    module.os.getpid(),
                    actual_pid,
                )

                self.assertEqual(
                    len(self.f.children),
                    1,
                )

                self.assert_held(
                    child,
                    session,
                    self.f.initial,
                )

                self.assertEqual(
                    self.client.read(),
                    self.f.initial,
                )

                operations.append("read")

        operations.append("finish")

        self.complete_session(
            child,
            operations,
            self.f.initial,
            session,
        )

        self.finish_and_recover(
            self.f.initial,
            2,
            violation,
        )
