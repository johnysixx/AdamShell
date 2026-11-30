import importlib
import subprocess
import unittest

from pathlib import Path
from unittest.mock import patch


E2E_MODULE = Path(__file__).stem.replace(
    "_client_lifecycle_control_contract",
    "_end_to_end_transport_contract",
)

e2e = importlib.import_module(E2E_MODULE)

REENTRANCY_ERROR = (
    "Protected root transport reentrancy rejected."
)

POISON_ERROR = (
    "Authenticated held session is poisoned."
)

EXIT_ERROR = (
    "Cannot exit authenticated client during transport."
)

ENTER_ERROR = (
    "Authenticated client context cannot be entered again."
)


class A44AuthenticatedClientLifecycleControlContractTests(
    unittest.TestCase
):

    def setUp(self):
        self.fixtures = []
        self.addCleanup(self.cleanup_fixtures)

        self.f = self.make_fixture()

        (
            self.factory,
            self.proxy,
            self.client,
        ) = self.f.new_transport()

        self.f.assert_clean_client(
            self.client,
            self.proxy,
        )

    def make_fixture(self):
        f = e2e.A44LiveEndToEndTransportContractTests(
            "test_01_live_authenticated_read"
        )

        self.fixtures.append(f)

        f.setUp()

        repository = Path(__file__).resolve().parent.parent

        self.assertFalse(
            f.directory.resolve().is_relative_to(repository)
        )

        self.assertTrue(
            f.database.resolve().is_relative_to(
                f.directory.resolve()
            )
        )

        f.assert_database(1)
        f.assert_fence("FREE")

        return f

    def cleanup_fixtures(self):
        outcomes = []

        while self.fixtures:
            f = self.fixtures.pop()
            outcomes.append(f.doCleanups())

        self.assertTrue(all(outcomes))

    def rejected(self, operation, message):
        with self.assertRaises(ValueError) as caught:
            operation()

        self.assertEqual(
            str(caught.exception),
            message,
        )

    def held_snapshot(self, client, proxy):
        held = client._held
        transport = proxy._held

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

    def assert_held(
        self, f, client, proxy, child, session, state
    ):
        self.assertIsNone(child.poll())

        held = client._held

        self.assertEqual(held.phase, "held")
        self.assertEqual(held.session, session)

        self.assertEqual(
            held.reference,
            state.reference(),
        )

        self.assertFalse(held.poisoned)

        self.assertEqual(proxy._held.phase, "held")
        self.assertEqual(proxy._held.session, session)

        f.assert_database(
            state.revision,
            extra_sessions={session},
        )

        f.assert_fence("BLOCKED")

    def assert_terminated(self, child):
        self.assertIsNotNone(child.poll())

        for stream in (
            child.stdin,
            child.stdout,
            child.stderr,
        ):
            if stream is not None:
                self.assertTrue(stream.closed)

    def complete(
        self,
        f,
        client,
        proxy,
        child,
        session,
        operations,
        state,
    ):
        f.assert_clean_client(client, proxy)

        self.assert_terminated(child)

        f.assert_completed(
            child,
            operations,
            1,
            state.revision,
            expected_session=session,
        )

        f.assert_database(state.revision)
        f.assert_fence("FREE")

    def verify_abort(
        self,
        f,
        client,
        proxy,
        state,
        transcript,
        operations,
    ):
        self.assertEqual(len(f.children), 1)

        child = f.children[0]

        self.assert_terminated(child)
        self.assertNotEqual(child.returncode, 0)

        self.assertEqual(
            [
                entry["operation"]
                for entry in transcript
            ],
            operations,
        )

        session = transcript[0]["session"]

        challenges = [
            entry["challenge"]
            for entry in transcript
        ]

        self.assertIs(type(session), bytes)
        self.assertEqual(len(session), 32)
        self.assertEqual(challenges[0], session)

        self.assertTrue(
            all(
                entry["session"] == session
                for entry in transcript
            )
        )

        self.assertTrue(
            all(
                type(challenge) is bytes
                and len(challenge) == 32
                for challenge in challenges
            )
        )

        self.assertEqual(
            len(set(challenges)),
            len(challenges),
        )

        self.assertNotIn(session, f.sessions)

        self.assertFalse(
            f.challenges.intersection(challenges)
        )

        f.assert_clean_client(client, proxy)

        f.assert_database(
            state.revision,
            extra_sessions={session},
        )

        f.assert_fence("FREE")

        f.sessions.add(session)
        f.challenges.update(challenges)

        f.assert_database(state.revision)

    def recover(self, f, state):
        count = len(f.children)

        factory, proxy, client = f.new_transport()

        self.assertIsNot(factory, self.factory)
        self.assertIsNot(proxy, self.proxy)
        self.assertIsNot(client, self.client)

        f.exercise_read(client, proxy, state)

        self.assertEqual(
            len(f.children),
            count + 1,
        )

        f.assert_clean_client(client, proxy)
        f.assert_database(state.revision)
        f.assert_fence("FREE")

    def verify_fixture(
        self,
        f,
        state,
        provider_count,
        challenge_count,
    ):
        f.assert_database(state.revision)
        f.assert_fence("FREE")

        self.assertEqual(
            len(f.children),
            provider_count,
        )

        self.assertEqual(
            len(f.sessions),
            provider_count,
        )

        self.assertEqual(
            len(f.enrollment_children),
            1,
        )

        self.assertEqual(
            len(f.challenges),
            challenge_count,
        )

        for child in (
            f.children + f.enrollment_children
        ):
            self.assert_terminated(child)

    def finish_and_recover(
        self,
        state,
        providers,
        challenges,
    ):
        self.f.assert_clean_client(
            self.client,
            self.proxy,
        )

        self.recover(self.f, state)

        self.verify_fixture(
            self.f,
            state,
            providers,
            challenges,
        )

        self.cleanup_fixtures()

    def test_01_context_single_use_and_lazy_nesting(self):
        f = self.f
        client = self.client
        proxy = self.proxy

        outer = client.exclusive()
        inner = client.exclusive()

        self.assertIsNot(outer, inner)

        self.assertEqual(outer._phase, "new")
        self.assertEqual(inner._phase, "new")
        self.assertFalse(f.children)

        with patch.object(
            subprocess,
            "Popen",
            new=f.observed_popen,
        ):

            with outer:

                child = f.children[-1]
                session = client._held.session

                before = self.held_snapshot(
                    client, proxy
                )

                self.rejected(
                    outer.__enter__,
                    ENTER_ERROR,
                )

                self.assertEqual(
                    self.held_snapshot(client, proxy),
                    before,
                )

                with inner:

                    self.assertEqual(
                        client._held.session,
                        session,
                    )

                    self.assertEqual(
                        len(f.children), 1
                    )

                    self.rejected(
                        inner.__enter__,
                        ENTER_ERROR,
                    )

                    self.assertEqual(
                        client.read(),
                        f.initial,
                    )

                    self.assert_held(
                        f, client, proxy,
                        child, session, f.initial,
                    )

                self.assertEqual(
                    inner._phase, "closed"
                )

                self.assertEqual(
                    outer._phase, "entered"
                )

                self.assert_held(
                    f, client, proxy,
                    child, session, f.initial,
                )

        self.assertEqual(outer._phase, "closed")

        for context in (outer, inner):

            self.rejected(
                context.__enter__,
                ENTER_ERROR,
            )

        self.complete(
            f, client, proxy, child, session,
            ["hold", "read", "finish"],
            f.initial,
        )

        self.finish_and_recover(
            f.initial, 2, 6
        )

    def test_02_reentrant_context_exit_preserves_session(self):
        f = self.f
        client = self.client
        proxy = self.proxy

        Client = type(client)

        original_verify = Client._verify_response

        outer = client.exclusive()
        callbacks = []

        def observed_verify(instance, response, **kwargs):
            result = original_verify(
                instance, response, **kwargs
            )

            operation = kwargs["operation"]

            if (
                instance is client
                and operation in {"read", "finish"}
            ):

                self.assertEqual(
                    client._held.phase,
                    "in_flight",
                )

                before = self.held_snapshot(
                    client, proxy
                )

                phase = outer._phase
                manager = outer._manager

                self.assertIn(
                    phase,
                    {"entered", "closing"},
                )

                expected = (
                    EXIT_ERROR
                    if phase == "entered"
                    else "Authenticated client context is not entered."
                )

                self.rejected(
                    lambda: outer.__exit__(
                        None, None, None
                    ),
                    expected,
                )

                self.assertEqual(
                    outer._phase, phase
                )

                self.assertIs(
                    outer._manager, manager
                )

                self.assertEqual(
                    self.held_snapshot(client, proxy),
                    before,
                )

                self.assertFalse(
                    client._held.poisoned
                )

                f.assert_database(
                    1,
                    extra_sessions={
                        kwargs["session"]
                    },
                )

                f.assert_fence("BLOCKED")

                callbacks.append(operation)

            return result

        with patch.object(
            Client,
            "_verify_response",
            new=observed_verify,
        ):

            with patch.object(
                subprocess,
                "Popen",
                new=f.observed_popen,
            ):

                with outer:

                    child = f.children[-1]
                    session = client._held.session

                    self.assertEqual(
                        client.read(),
                        f.initial,
                    )

                    self.assert_held(
                        f, client, proxy,
                        child, session, f.initial,
                    )

        self.assertEqual(
            callbacks,
            ["read", "finish"],
        )

        self.assertEqual(
            outer._phase,
            "closed",
        )

        self.complete(
            f, client, proxy, child, session,
            ["hold", "read", "finish"],
            f.initial,
        )

        self.finish_and_recover(
            f.initial, 2, 6
        )

    def poisoned_verification(self, target):
        f = self.f
        client = self.client
        proxy = self.proxy

        Client = type(client)

        original_verify = Client._verify_response

        transcript = []
        callbacks = []

        final_state = (
            f.pending
            if target == "cas"
            else f.initial
        )

        def observed_verify(instance, response, **kwargs):
            result = original_verify(
                instance, response, **kwargs
            )

            if instance is not client:
                return result

            operation = kwargs["operation"]

            transcript.append({
                "operation": operation,
                "session": kwargs["session"],
                "challenge": kwargs["challenge"],
                "reference": result[1],
            })

            if operation != target:
                return result

            phase = (
                "opening"
                if target == "hold"
                else "in_flight"
            )

            self.assertEqual(
                client._held.phase,
                phase,
            )

            self.assertFalse(
                client._held.poisoned
            )

            self.assertEqual(
                result[0],
                final_state,
            )

            self.assertEqual(
                result[1],
                final_state.reference(),
            )

            self.assertEqual(
                len(f.children), 1
            )

            self.assertIsNone(
                f.children[0].poll()
            )

            f.assert_database(
                final_state.revision,
                extra_sessions={
                    kwargs["session"]
                },
            )

            f.assert_fence("BLOCKED")

            self.rejected(
                client.read,
                REENTRANCY_ERROR,
            )

            self.assertTrue(
                client._held.poisoned
            )

            self.assertEqual(
                client._held.phase,
                phase,
            )

            self.assertEqual(
                len(f.children), 1
            )

            f.assert_fence("BLOCKED")

            callbacks.append(operation)

            return result

        def execute():
            if target == "hold":
                return client.read()

            with client.exclusive():

                return client.compare_and_set(
                    expected=f.initial.reference(),
                    replacement=f.pending,
                )

        expected = (
            "Authenticated HOLD was compromised."
            if target == "hold"
            else POISON_ERROR
        )

        with patch.object(
            Client,
            "_verify_response",
            new=observed_verify,
        ):

            with patch.object(
                subprocess,
                "Popen",
                new=f.observed_popen,
            ):

                self.rejected(
                    execute,
                    expected,
                )

        self.assertEqual(
            callbacks,
            [target],
        )

        operations = (
            ["hold"]
            if target == "hold"
            else ["hold", "cas"]
        )

        self.verify_abort(
            f, client, proxy,
            final_state,
            transcript,
            operations,
        )

        return final_state

    def test_03_reentrant_hold_fails_closed(self):
        state = self.poisoned_verification("hold")

        self.assertEqual(
            state,
            self.f.initial,
        )

        self.finish_and_recover(
            state, 2, 4
        )

    def test_04_reentrant_cas_preserves_committed_state(self):
        state = self.poisoned_verification("cas")

        self.assertEqual(
            state,
            self.f.pending,
        )

        self.assertEqual(
            state.revision, 2
        )

        self.finish_and_recover(
            state, 2, 5
        )

    def test_05_reentrant_release_fails_closed(self):
        f = self.f
        client = self.client
        proxy = self.proxy

        Proxy = type(proxy)

        original_release = Proxy._release

        callbacks = []

        def observed_release(instance, session):

            if instance is proxy:

                self.assertEqual(
                    client._held.phase,
                    "closing",
                )

                self.assertFalse(
                    client._held.poisoned
                )

                self.assertEqual(
                    proxy._held.phase,
                    "finished",
                )

                self.assertEqual(
                    client._held.session,
                    session,
                )

                f.assert_database(
                    1,
                    extra_sessions={session},
                )

                f.assert_fence("BLOCKED")

                self.rejected(
                    client.read,
                    REENTRANCY_ERROR,
                )

                self.assertTrue(
                    client._held.poisoned
                )

                self.assertEqual(
                    client._held.phase,
                    "closing",
                )

                self.assertEqual(
                    len(f.children), 1
                )

                f.assert_fence("BLOCKED")

                callbacks.append(session)

            return original_release(
                instance, session
            )

        with patch.object(
            Proxy,
            "_release",
            new=observed_release,
        ):

            with patch.object(
                subprocess,
                "Popen",
                new=f.observed_popen,
            ):

                self.rejected(
                    client.read,
                    POISON_ERROR,
                )

        self.assertEqual(
            len(callbacks), 1
        )

        self.assertEqual(
            len(f.children), 1
        )

        self.complete(
            f, client, proxy,
            f.children[0],
            callbacks[0],
            ["hold", "read", "finish"],
            f.initial,
        )

        self.finish_and_recover(
            f.initial, 2, 6
        )

    def test_06_shared_proxy_remains_exclusive(self):
        f = self.f
        client = self.client
        proxy = self.proxy

        second = type(client).from_provider(
            provider=proxy,
            enrollment=f.enrollment,
        )

        self.assertIsNot(second, client)
        self.assertIsNot(second._held, client._held)
        self.assertIsNot(second._lock, client._lock)

        self.assertIs(second._provider, proxy)
        self.assertIs(client._provider, proxy)

        with patch.object(
            subprocess,
            "Popen",
            new=f.observed_popen,
        ):

            with client.exclusive():

                child = f.children[-1]
                session = client._held.session

                before = self.held_snapshot(
                    client, proxy
                )

                self.rejected(
                    second.read,
                    "Anchor transport session is already active.",
                )

                self.assertEqual(
                    self.held_snapshot(client, proxy),
                    before,
                )

                self.assertEqual(
                    second._held.phase, "idle"
                )

                self.assertIsNone(
                    second._held.session
                )

                self.assertIsNone(
                    second._held.reference
                )

                self.assertFalse(
                    second._held.poisoned
                )

                self.assertEqual(
                    len(f.children), 1
                )

                self.assert_held(
                    f, client, proxy,
                    child, session, f.initial,
                )

                self.assertEqual(
                    client.read(),
                    f.initial,
                )

        self.complete(
            f, client, proxy, child, session,
            ["hold", "read", "finish"],
            f.initial,
        )

        f.assert_clean_client(second, proxy)

        f.exercise_read(
            second, proxy, f.initial
        )

        f.assert_clean_client(client, proxy)

        self.assertEqual(
            len(f.children), 2
        )

        self.assertEqual(
            len(f.sessions), 2
        )

        self.finish_and_recover(
            f.initial, 3, 9
        )

    def test_07_independent_client_lifecycles(self):
        f = self.f
        client = self.client
        proxy = self.proxy

        g = self.make_fixture()

        _, proxy_b, client_b = g.new_transport()

        self.assertIsNot(client_b, client)
        self.assertIsNot(client_b._lock, client._lock)
        self.assertIsNot(client_b._held, client._held)
        self.assertIsNot(proxy_b, proxy)

        self.assertNotEqual(
            f.database.resolve(),
            g.database.resolve(),
        )

        self.assertNotEqual(
            f.directory.resolve(),
            g.directory.resolve(),
        )

        with patch.object(
            subprocess,
            "Popen",
            new=f.observed_popen,
        ):

            with client.exclusive():

                child_a = f.children[-1]
                session_a = client._held.session

                self.assert_held(
                    f, client, proxy,
                    child_a, session_a, f.initial,
                )

                g.assert_fence("FREE")

                with patch.object(
                    subprocess,
                    "Popen",
                    new=g.observed_popen,
                ):

                    with client_b.exclusive():

                        child_b = g.children[-1]
                        session_b = client_b._held.session

                        self.assertNotEqual(
                            child_a.pid,
                            child_b.pid,
                        )

                        self.assertNotEqual(
                            session_a,
                            session_b,
                        )

                        self.assert_held(
                            f, client, proxy,
                            child_a, session_a,
                            f.initial,
                        )

                        self.assert_held(
                            g, client_b, proxy_b,
                            child_b, session_b,
                            g.initial,
                        )

                        self.assertEqual(
                            client_b.compare_and_set(
                                expected=g.initial.reference(),
                                replacement=g.pending,
                            ),
                            g.pending.reference(),
                        )

                        self.assert_held(
                            g, client_b, proxy_b,
                            child_b, session_b,
                            g.pending,
                        )

                        self.assert_held(
                            f, client, proxy,
                            child_a, session_a,
                            f.initial,
                        )

                        self.assertEqual(
                            client.read(),
                            f.initial,
                        )

                    self.complete(
                        g, client_b, proxy_b,
                        child_b, session_b,
                        ["hold", "cas", "finish"],
                        g.pending,
                    )

                self.assert_held(
                    f, client, proxy,
                    child_a, session_a,
                    f.initial,
                )

                g.assert_database(2)
                g.assert_fence("FREE")

                self.assertEqual(
                    client.read(),
                    f.initial,
                )

        self.complete(
            f, client, proxy,
            child_a, session_a,
            ["hold", "read", "read", "finish"],
            f.initial,
        )

        self.recover(
            g, g.pending
        )

        self.verify_fixture(
            g, g.pending, 2, 6
        )

        self.finish_and_recover(
            f.initial, 2, 7
        )
