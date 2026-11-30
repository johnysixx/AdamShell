import copy
import importlib
import os
import pickle
import subprocess
import threading
import time
import unittest

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch


E2E_MODULE = Path(__file__).stem.replace(
    "_client_lifecycle_adversarial_contract",
    "_end_to_end_transport_contract",
)

e2e = importlib.import_module(E2E_MODULE)

PID_ERROR = (
    "Authenticated client belongs to another process."
)

CONTEXT_PID_ERROR = (
    "Authenticated client context belongs to another process."
)

THREAD_ERROR = (
    "Authenticated client context belongs to another thread."
)

LIFO_ERROR = (
    "Authenticated client contexts must exit in LIFO order."
)

REENTRANCY_ERROR = (
    "Protected root transport reentrancy rejected."
)

POISON_ERROR = (
    "Authenticated held session is poisoned."
)


class BodyError(RuntimeError):
    pass


class A44AuthenticatedClientLifecycleAdversarialContractTests(
    unittest.TestCase
):

    def setUp(self):
        self.f = e2e.A44LiveEndToEndTransportContractTests(
            "test_01_live_authenticated_read"
        )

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

        self.assert_idle(
            self.client,
            self.proxy,
        )

    def cleanup_fixture(self):
        self.assertTrue(
            self.f.doCleanups()
        )

    def rejected(self, operation, message, kind=ValueError):
        with self.assertRaises(kind) as caught:
            operation()

        self.assertEqual(
            str(caught.exception),
            message,
        )

        return caught.exception

    def assert_stack(self, client, *expected):
        actual = tuple(client._context_stack)

        self.assertEqual(
            len(actual),
            len(expected),
        )

        for left, right in zip(actual, expected):
            self.assertIs(left, right)

    def assert_closed(self, context):
        self.assertEqual(
            context._phase,
            "closed",
        )

        self.assertIsNone(context._manager)

    def runtime_snapshot(self):
        held = self.client._held
        transport = self.proxy._held

        return (
            tuple(self.client._context_stack),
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

    def assert_held(self, state, session):
        client = self.client
        proxy = self.proxy

        self.assertEqual(
            client._held.phase,
            "held",
        )

        self.assertEqual(
            client._held.session,
            session,
        )

        self.assertEqual(
            client._held.reference,
            state.reference(),
        )

        self.assertFalse(
            client._held.poisoned
        )

        self.assertEqual(
            proxy._held.phase,
            "held",
        )

        self.assertEqual(
            proxy._held.session,
            session,
        )

        self.f.assert_database(
            state.revision,
            extra_sessions={session},
        )

        self.f.assert_fence("BLOCKED")

    def assert_terminated(self, child):
        self.assertIsNotNone(child.poll())

        for stream in (
            child.stdin,
            child.stdout,
            child.stderr,
        ):
            if stream is not None:
                self.assertTrue(stream.closed)

    def assert_idle(self, client, proxy):
        self.assert_stack(client)

        self.f.assert_clean_client(
            client,
            proxy,
        )

        self.f.assert_fence("FREE")

        self.assertEqual(
            client._process_id,
            os.getpid(),
        )

    def complete(
        self,
        child,
        session,
        operations,
        state,
    ):
        self.assert_idle(
            self.client,
            self.proxy,
        )

        self.assert_terminated(child)

        self.f.assert_completed(
            child,
            operations,
            1,
            state.revision,
            expected_session=session,
        )

        self.f.assert_database(state.revision)

    def aborted(
        self,
        child,
        session,
        state,
    ):
        self.assert_idle(
            self.client,
            self.proxy,
        )

        self.assert_terminated(child)

        self.assertNotEqual(
            child.returncode,
            0,
        )

        self.assertIs(type(session), bytes)
        self.assertEqual(len(session), 32)
        self.assertNotIn(session, self.f.sessions)

        self.f.assert_database(
            state.revision,
            extra_sessions={session},
        )

        self.f.sessions.add(session)

        self.f.assert_database(state.revision)

    def launch_thread(self, operation):
        failures = []
        done = threading.Event()

        def runner():
            try:
                operation()

            except BaseException as exc:
                failures.append(exc)

            finally:
                done.set()

        worker = threading.Thread(
            target=runner,
            daemon=True,
        )

        worker.start()

        return worker, done, failures

    def finish_thread(self, worker, timeout=30):
        thread, done, failures = worker

        thread.join(timeout)

        self.assertTrue(
            done.is_set(),
            "Diagnostic worker failed to terminate.",
        )

        self.assertFalse(
            thread.is_alive(),
            "Diagnostic worker remained alive.",
        )

        if failures:
            raise AssertionError(
                "Diagnostic worker failed."
            ) from failures[0]

    def transport_patch(self):
        return patch.object(
            subprocess,
            "Popen",
            new=self.f.observed_popen,
        )

    def recover_twice(self, state, initial_providers):
        f = self.f

        self.assertEqual(
            len(f.children),
            initial_providers,
        )

        self.assert_idle(
            self.client,
            self.proxy,
        )

        f.assert_database(state.revision)

        f.exercise_read(
            self.client,
            self.proxy,
            state,
        )

        self.assertEqual(
            len(f.children),
            initial_providers + 1,
        )

        self.assert_idle(
            self.client,
            self.proxy,
        )

        factory, fresh_proxy, fresh_client = (
            f.new_transport()
        )

        self.assertIsNot(
            factory,
            self.factory,
        )

        self.assertIsNot(
            fresh_proxy,
            self.proxy,
        )

        self.assertIsNot(
            fresh_client,
            self.client,
        )

        self.assertIsNot(
            fresh_client._context_stack,
            self.client._context_stack,
        )

        self.assertIsNot(
            fresh_client._held,
            self.client._held,
        )

        self.assertIsNot(
            fresh_client._lock,
            self.client._lock,
        )

        f.exercise_read(
            fresh_client,
            fresh_proxy,
            state,
        )

        self.assertEqual(
            len(f.children),
            initial_providers + 2,
        )

        self.assertEqual(
            len(f.sessions),
            initial_providers + 2,
        )

        self.assertEqual(
            len(f.enrollment_children),
            1,
        )

        self.assert_idle(
            fresh_client,
            fresh_proxy,
        )

        self.assert_idle(
            self.client,
            self.proxy,
        )

        for child in (
            f.children + f.enrollment_children
        ):
            self.assert_terminated(child)

        f.assert_database(state.revision)
        f.assert_fence("FREE")

    def test_01_foreign_thread_exit_preserves_nested_contexts(self):
        f = self.f
        client = self.client

        outer = client.exclusive()
        inner = client.exclusive()

        with self.transport_patch():

            with outer:

                child = f.children[-1]
                session = client._held.session

                with inner:

                    self.assert_stack(
                        client,
                        outer,
                        inner,
                    )

                    before = self.runtime_snapshot()

                    outer_manager = outer._manager
                    inner_manager = inner._manager

                    def foreign_exit():
                        error = BodyError(
                            "Foreign exceptional exit"
                        )

                        self.rejected(
                            lambda: inner.__exit__(
                                None, None, None
                            ),
                            THREAD_ERROR,
                        )

                        self.rejected(
                            lambda: inner.__exit__(
                                type(error),
                                error,
                                error.__traceback__,
                            ),
                            THREAD_ERROR,
                        )

                        self.rejected(
                            lambda: outer.__exit__(
                                None, None, None
                            ),
                            THREAD_ERROR,
                        )

                    worker = self.launch_thread(
                        foreign_exit
                    )

                    self.finish_thread(
                        worker,
                        timeout=10,
                    )

                    self.assertEqual(
                        self.runtime_snapshot(),
                        before,
                    )

                    self.assertIs(
                        outer._manager,
                        outer_manager,
                    )

                    self.assertIs(
                        inner._manager,
                        inner_manager,
                    )

                    self.assertEqual(
                        outer._phase,
                        "entered",
                    )

                    self.assertEqual(
                        inner._phase,
                        "entered",
                    )

                    self.rejected(
                        lambda: outer.__exit__(
                            None, None, None
                        ),
                        LIFO_ERROR,
                    )

                    self.assert_stack(
                        client,
                        outer,
                        inner,
                    )

                    self.assert_held(
                        f.initial,
                        session,
                    )

                    self.assertIsNone(
                        child.poll()
                    )

                    self.assertEqual(
                        client.read(),
                        f.initial,
                    )

                    self.assert_stack(
                        client,
                        outer,
                        inner,
                    )

                self.assert_closed(inner)

                self.assert_stack(
                    client,
                    outer,
                )

                self.assert_held(
                    f.initial,
                    session,
                )

        self.assert_closed(outer)

        self.complete(
            child,
            session,
            ["hold", "read", "finish"],
            f.initial,
        )

        self.recover_twice(
            f.initial,
            1,
        )

    def test_02_waiting_thread_receives_fresh_session(self):
        f = self.f
        client = self.client

        outer = client.exclusive()
        waiter = client.exclusive()

        entered = threading.Event()
        release = threading.Event()

        second = {}

        worker = None

        def waiting_owner():

            with waiter:

                second["session"] = (
                    client._held.session
                )

                second["child"] = f.children[-1]

                self.assert_stack(
                    client,
                    waiter,
                )

                self.assertEqual(
                    client.read(),
                    f.initial,
                )

                self.assert_stack(
                    client,
                    waiter,
                )

                entered.set()

                if not release.wait(30):
                    raise RuntimeError(
                        "Waiting owner release timeout."
                    )

        with self.transport_patch():

            try:

                with outer:

                    first_child = f.children[-1]
                    first_session = client._held.session

                    self.assertEqual(
                        client.read(),
                        f.initial,
                    )

                    self.assert_stack(
                        client,
                        outer,
                    )

                    worker = self.launch_thread(
                        waiting_owner
                    )

                    deadline = time.monotonic() + 10

                    while (
                        waiter._phase != "entering"
                        and not worker[1].is_set()
                        and time.monotonic() < deadline
                    ):
                        time.sleep(0.01)

                    self.assertEqual(
                        waiter._phase,
                        "entering",
                    )

                    self.assertFalse(
                        worker[1].is_set()
                    )

                    self.assertFalse(
                        entered.wait(0.2),
                        "Waiting thread entered active session.",
                    )

                    self.assertEqual(
                        len(f.children),
                        1,
                    )

                    self.assert_stack(
                        client,
                        outer,
                    )

                    self.assert_held(
                        f.initial,
                        first_session,
                    )

                self.assert_closed(outer)

                self.assertTrue(
                    entered.wait(30),
                    "Waiting thread did not acquire session.",
                )

                self.assertEqual(
                    len(f.children),
                    2,
                )

                self.assertNotEqual(
                    second["session"],
                    first_session,
                )

                self.assertIsNot(
                    second["child"],
                    first_child,
                )

                self.assert_stack(
                    client,
                    waiter,
                )

                self.assertEqual(
                    first_child.poll(),
                    0,
                )

                self.assertIsNone(
                    second["child"].poll()
                )

                f.assert_database(
                    1,
                    extra_sessions={
                        first_session,
                        second["session"],
                    },
                )

                f.assert_fence("BLOCKED")

            finally:

                release.set()

                if worker is not None:
                    self.finish_thread(
                        worker,
                        timeout=60,
                    )

        self.assert_closed(waiter)

        self.assert_idle(
            client,
            self.proxy,
        )

        last = second["session"]

        f.assert_database(
            1,
            extra_sessions={
                first_session,
                last,
            },
        )

        # Both sessions are already durable.
        # Account for the second while validating the first.

        f.sessions.add(last)

        try:

            f.assert_completed(
                first_child,
                ["hold", "read", "finish"],
                1,
                1,
                expected_session=first_session,
            )

        finally:

            f.sessions.discard(last)

        f.assert_completed(
            second["child"],
            ["hold", "read", "finish"],
            1,
            1,
            expected_session=last,
        )

        self.assertEqual(
            f.sessions,
            {first_session, last},
        )

        self.assertEqual(
            len(f.challenges),
            6,
        )

        self.recover_twice(
            f.initial,
            2,
        )

        self.assertEqual(
            len(f.challenges),
            12,
        )

    def serialization_guards(self):
        client = self.client

        before = self.runtime_snapshot()
        count = len(self.f.children)

        self.rejected(
            lambda: copy.copy(client),
            "Authenticated client cannot be copied.",
            TypeError,
        )

        self.rejected(
            lambda: copy.deepcopy(client),
            "Authenticated client cannot be deep-copied.",
            TypeError,
        )

        operations = [
            client.__reduce__,
            client.__getstate__,
            lambda: client.__setstate__({}),
        ]

        for protocol in range(
            pickle.HIGHEST_PROTOCOL + 1
        ):

            operations.append(
                lambda protocol=protocol:
                    pickle.dumps(
                        client,
                        protocol=protocol,
                    )
            )

            operations.append(
                lambda protocol=protocol:
                    client.__reduce_ex__(protocol)
            )

        for operation in operations:

            self.rejected(
                operation,
                "Authenticated client cannot be serialized.",
                TypeError,
            )

            self.assertEqual(
                self.runtime_snapshot(),
                before,
            )

        self.assertEqual(
            len(self.f.children),
            count,
        )

        self.assertEqual(
            self.runtime_snapshot(),
            before,
        )

    def test_03_explicit_serialization_guards(self):
        f = self.f
        client = self.client

        self.assert_stack(client)

        self.serialization_guards()

        self.assertFalse(f.children)

        outer = client.exclusive()

        with self.transport_patch():

            with outer:

                child = f.children[-1]
                session = client._held.session

                self.assert_stack(
                    client,
                    outer,
                )

                self.serialization_guards()

                self.assert_held(
                    f.initial,
                    session,
                )

                self.assertEqual(
                    client.read(),
                    f.initial,
                )

                self.assert_stack(
                    client,
                    outer,
                )

        self.assert_closed(outer)

        self.complete(
            child,
            session,
            ["hold", "read", "finish"],
            f.initial,
        )

        self.recover_twice(
            f.initial,
            1,
        )

    def test_04_foreign_pid_rejected_before_lock_wait(self):
        f = self.f
        client = self.client

        module = f.modules["client"]

        actual_pid = os.getpid()
        foreign_pid = actual_pid + 1000000

        outer = client.exclusive()

        worker = None

        def foreign_pid_operations():

            self.assertEqual(
                module.os.getpid(),
                foreign_pid,
            )

            self.assertEqual(
                os.getpid(),
                actual_pid,
            )

            self.rejected(
                client.exclusive,
                PID_ERROR,
            )

            self.rejected(
                client.read,
                PID_ERROR,
            )

            self.rejected(
                lambda: client.compare_and_set(
                    expected=f.initial.reference(),
                    replacement=f.pending,
                ),
                PID_ERROR,
            )

            self.rejected(
                lambda: client.provision(
                    state=f.pending,
                ),
                PID_ERROR,
            )

            self.rejected(
                lambda: client._exclusive_context().__enter__(),
                PID_ERROR,
            )

            self.rejected(
                lambda: outer.__exit__(
                    None, None, None
                ),
                CONTEXT_PID_ERROR,
            )

        with self.transport_patch():

            try:

                with outer:

                    child = f.children[-1]
                    session = client._held.session

                    self.assert_stack(
                        client,
                        outer,
                    )

                    before = self.runtime_snapshot()

                    with patch.object(
                        module,
                        "os",
                        SimpleNamespace(
                            getpid=lambda: foreign_pid,
                        ),
                    ):

                        worker = self.launch_thread(
                            foreign_pid_operations
                        )

                        # The owner still holds the RLock.
                        # Rejection must precede lock acquisition.

                        self.finish_thread(
                            worker,
                            timeout=10,
                        )

                        self.assertEqual(
                            self.runtime_snapshot(),
                            before,
                        )

                        self.assertEqual(
                            len(f.children),
                            1,
                        )

                    self.assertEqual(
                        module.os.getpid(),
                        actual_pid,
                    )

                    self.assert_stack(
                        client,
                        outer,
                    )

                    self.assert_held(
                        f.initial,
                        session,
                    )

                    self.assertEqual(
                        client.read(),
                        f.initial,
                    )

            finally:

                if (
                    worker is not None
                    and worker[0].is_alive()
                ):
                    worker[0].join(60)

                    self.assertFalse(
                        worker[0].is_alive(),
                    )

        self.assert_closed(outer)

        self.complete(
            child,
            session,
            ["hold", "read", "finish"],
            f.initial,
        )

        self.recover_twice(
            f.initial,
            1,
        )

    def test_05_failed_reentrant_entry_retires_stack(self):
        f = self.f
        client = self.client

        Client = type(client)

        original_verify = Client._verify_response

        outer = client.exclusive()

        observations = []

        def observed_verify(instance, response, **kwargs):

            result = original_verify(
                instance,
                response,
                **kwargs,
            )

            if (
                instance is client
                and kwargs["operation"] == "hold"
            ):

                session = kwargs["session"]

                self.assertEqual(
                    outer._phase,
                    "entering",
                )

                self.assertEqual(
                    client._held.phase,
                    "opening",
                )

                self.assert_stack(
                    client,
                    outer,
                )

                rejected_context = (
                    client.exclusive()
                )

                self.rejected(
                    rejected_context.__enter__,
                    REENTRANCY_ERROR,
                )

                self.assert_closed(
                    rejected_context
                )

                self.assert_stack(
                    client,
                    outer,
                )

                self.assertTrue(
                    client._held.poisoned
                )

                self.assertEqual(
                    len(f.children),
                    1,
                )

                self.assertIsNone(
                    f.children[0].poll()
                )

                f.assert_database(
                    1,
                    extra_sessions={session},
                )

                f.assert_fence("BLOCKED")

                observations.append(
                    (session, rejected_context)
                )

            return result

        def enter_outer():

            with outer:

                self.fail(
                    "Compromised HOLD unexpectedly yielded."
                )

        with patch.object(
            Client,
            "_verify_response",
            new=observed_verify,
        ):

            with self.transport_patch():

                self.rejected(
                    enter_outer,
                    "Authenticated HOLD was compromised.",
                )

        self.assertEqual(
            len(observations),
            1,
        )

        self.assertEqual(
            len(f.children),
            1,
        )

        session, rejected_context = observations[0]

        self.assert_closed(rejected_context)
        self.assert_closed(outer)

        self.assert_stack(client)

        self.aborted(
            f.children[0],
            session,
            f.initial,
        )

        self.recover_twice(
            f.initial,
            1,
        )

    def test_06_exceptional_cas_cleanup_preserves_commit(self):
        f = self.f
        client = self.client

        outer = client.exclusive()
        inner = client.exclusive()

        error = BodyError(
            "Original exceptional CAS body"
        )

        caught = None

        with self.transport_patch():

            try:

                with outer:

                    child = f.children[-1]
                    session = client._held.session

                    with inner:

                        self.assert_stack(
                            client,
                            outer,
                            inner,
                        )

                        self.assertEqual(
                            client.compare_and_set(
                                expected=f.initial.reference(),
                                replacement=f.pending,
                            ),
                            f.pending.reference(),
                        )

                        self.assert_stack(
                            client,
                            outer,
                            inner,
                        )

                        self.assert_held(
                            f.pending,
                            session,
                        )

                        raise error

            except BodyError as exc:

                caught = exc

        self.assertIs(
            caught,
            error,
        )

        self.assertFalse(
            getattr(
                caught,
                "__notes__",
                (),
            )
        )

        self.assert_closed(inner)
        self.assert_closed(outer)

        self.assert_stack(client)

        self.aborted(
            child,
            session,
            f.pending,
        )

        self.assertEqual(
            f.pending.revision,
            2,
        )

        self.recover_twice(
            f.pending,
            1,
        )

    def test_07_poisoned_nested_context_recovery(self):
        f = self.f
        client = self.client

        outer = client.exclusive()
        inner = client.exclusive()

        error = BodyError(
            "Caught inner body exception"
        )

        session_holder = []

        def execute():

            with outer:

                child = f.children[-1]
                session = client._held.session

                session_holder.append(session)

                try:

                    with inner:

                        self.assert_stack(
                            client,
                            outer,
                            inner,
                        )

                        self.assertEqual(
                            client.read(),
                            f.initial,
                        )

                        raise error

                except BodyError as exc:

                    self.assertIs(
                        exc,
                        error,
                    )

                self.assert_closed(inner)

                self.assert_stack(
                    client,
                    outer,
                )

                self.assertTrue(
                    client._held.poisoned
                )

                rejected_context = (
                    client.exclusive()
                )

                self.rejected(
                    rejected_context.__enter__,
                    POISON_ERROR,
                )

                self.assert_closed(
                    rejected_context
                )

                self.assert_stack(
                    client,
                    outer,
                )

                self.rejected(
                    client.read,
                    POISON_ERROR,
                )

                self.assert_stack(
                    client,
                    outer,
                )

                self.assertEqual(
                    client._held.session,
                    session,
                )

                self.assertIsNone(
                    child.poll()
                )

                self.assertEqual(
                    len(f.children),
                    1,
                )

                f.assert_database(
                    1,
                    extra_sessions={session},
                )

                f.assert_fence("BLOCKED")

        with self.transport_patch():

            self.rejected(
                execute,
                POISON_ERROR,
            )

        self.assertEqual(
            len(session_holder),
            1,
        )

        self.assertEqual(
            len(f.children),
            1,
        )

        self.assert_closed(inner)
        self.assert_closed(outer)

        self.assert_stack(client)

        self.aborted(
            f.children[0],
            session_holder[0],
            f.initial,
        )

        self.recover_twice(
            f.initial,
            1,
        )
