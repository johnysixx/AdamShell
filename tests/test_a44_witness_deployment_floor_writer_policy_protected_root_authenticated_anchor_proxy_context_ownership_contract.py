"""Ownership contracts for public protected anchor HOLD contexts.

An unauthorized exit must not enter the internal generator,
consume the session, close its connection, change its owner,
or modify the supplied foreign exception.

The original owner retains responsibility for FINISH,
RELEASE and connection cleanup.

Real process scenarios use a deterministic transcript peer.
The transcript contains genuine signed fixture responses,
but the child does not implement a live provider database.

Emergency cleanup is separate from the production outcome.
"""

import importlib
import json
import os
import subprocess
import sys
import threading
import unittest

from pathlib import Path
from unittest.mock import patch

import test_a44_witness_deployment_floor_writer_policy_protected_root_authenticated_anchor_transport_proxy_contract as base


PREFIX = (
    "core.existence."
    "history_receipt_trust_checkpoint_"
    "protected_provisioning_witness_deployment_floor_"
    "writer_policy_protected_root"
)

PROXY_MODULE = (
    PREFIX + "_authenticated_anchor_transport_proxy"
)

PROCESS_MODULE = (
    PREFIX + "_authenticated_anchor_process_connection"
)

WIRE_MODULE = (
    PREFIX + "_authenticated_anchor_wire"
)

CHILD = """
import json
import sys

records = json.loads(sys.argv[1])

reader = sys.stdin.buffer
writer = sys.stdout.buffer

for request_hex, response_hex in records:
    expected = bytes.fromhex(request_hex)
    actual = reader.read(len(expected))

    if actual != expected:
        raise RuntimeError(
            "Unexpected transcript request."
        )

    writer.write(bytes.fromhex(response_hex))
    writer.flush()

if reader.read() != b"":
    raise RuntimeError(
        "Unexpected trailing request bytes."
    )
"""


class ForeignFailure(RuntimeError):
    pass


class EmergencyFailure(RuntimeError):
    pass


class A44ProxyContextOwnershipContractTests(
    unittest.TestCase
):

    def setUp(self):
        self.proxy_module = importlib.import_module(
            PROXY_MODULE
        )

        self.process_module = importlib.import_module(
            PROCESS_MODULE
        )

        self.wire = importlib.import_module(
            WIRE_MODULE
        )

        self.f = (
            base.A44AnchorTransportProxyContractTests(
                "test_01_complete_proxy_lifecycle"
            )
        )

        self.addCleanup(
            self.f.doCleanups
        )

        self.f.setUp()

        self.Proxy = (
            self.proxy_module
            .ProtectedRootAnchorTransportProxy
        )

        self.Factory = (
            self.process_module
            .ProtectedRootAnchorProcessConnectionFactory
        )

        self.assertIs(
            self.proxy_module.wire,
            self.wire,
        )

        self.assertIs(
            self.process_module.wire,
            self.wire,
        )

        self.assertEqual(
            len(self.f.responses),
            5,
        )

    def capture(self, operation):
        try:
            return "returned", operation()

        except BaseException as exc:
            return "error", exc

    def foreign_thread(self, operation):
        outcomes = []

        def worker():
            outcomes.append(
                self.capture(operation)
            )

        thread = threading.Thread(
            target=worker,
            daemon=True,
            name="a44-proxy-context-foreign-owner",
        )

        thread.start()
        thread.join(timeout=10)

        self.assertFalse(
            thread.is_alive(),
            "Foreign context exit blocked.",
        )

        self.assertEqual(
            len(outcomes),
            1,
        )

        return outcomes[0]

    def snapshot(self, proxy):
        held = proxy._held

        return (
            held.phase,
            held.session,
            held.owner,
            held.reader,
            held.writer,
        )

    def idle(self, proxy):
        return self.snapshot(proxy) == (
            "idle",
            None,
            None,
            None,
            None,
        )

    def process_snapshot(
        self,
        manager,
        adapter,
        child,
    ):
        return (
            manager._phase,
            manager._owner,
            manager._manager,
            adapter._phase,
            adapter._owner,
            adapter._deadline,
            adapter._worker,
            child.poll(),
            child.stdin.closed,
            child.stdout.closed,
        )

    def process_closed(
        self,
        manager,
        adapter,
        child,
    ):
        return (
            manager._phase == "closed"
            and adapter._phase == "closed"
            and adapter._worker is None
            and child.poll() is not None
            and all(
                stream is None or stream.closed
                for stream in (
                    child.stdin,
                    child.stdout,
                    child.stderr,
                )
            )
        )

    def recorded_closed(self, connection):
        return (
            connection.exits == 1
            and connection.reader.closed
            and connection.writer.closed
        )

    def recorded_snapshot(self, connection):
        sent = (
            connection.sent
            if connection.writer.closed
            else connection.writer.getvalue()
        )

        return (
            connection.enters,
            connection.exits,
            connection.reader.closed,
            connection.writer.closed,
            sent,
        )

    def make_process_proxy(self):
        frames = (
            self.f.f.hold(),
            self.f.f.read(),
            self.f.f.cas(),
            self.f.f.finish(),
            self.f.f.release(),
        )

        records = [
            [
                request.hex(),
                self.wire.encode_frame(response).hex(),
            ]
            for request, response in zip(
                frames,
                self.f.responses,
                strict=True,
            )
        ]

        command = (
            sys._base_executable,
            "-B",
            "-u",
            "-c",
            CHILD,
            json.dumps(
                records,
                separators=(",", ":"),
            ),
        )

        self.assertLess(
            len(subprocess.list2cmdline(command)),
            30000,
        )

        production_factory = (
            self.Factory.from_command(
                command=command,
                cwd=Path.cwd(),
                io_timeout=5.0,
                session_timeout=40.0,
                exit_timeout=3.0,
            )
        )

        contexts = []

        def tracked_factory():
            self.assertFalse(
                contexts,
                "Unexpected connection retry.",
            )

            context = production_factory()

            contexts.append(context)

            return context

        proxy = self.Proxy.from_connection_factory(
            identity=self.f.identity,
            connection_factory=tracked_factory,
        )

        return proxy, contexts

    def emergency_process_cleanup(
        self,
        manager,
        adapter,
        child,
    ):
        if self.process_closed(
            manager, adapter, child
        ):
            return

        print(
            "EMERGENCY PROCESS CLEANUP:",
            child.pid,
        )

        failure = EmergencyFailure(
            "Diagnostic resource recovery."
        )

        try:
            if manager._phase == "entered":
                manager.__exit__(
                    type(failure),
                    failure,
                    None,
                )

        finally:
            if child.poll() is None:
                child.kill()

            child.wait(timeout=10)

            worker = adapter._worker

            if worker is not None:
                worker.join(timeout=10)

                self.assertFalse(
                    worker.is_alive(),
                    "Emergency worker cleanup failed.",
                )

            for stream in (
                child.stdin,
                child.stdout,
                child.stderr,
            ):
                if (
                    stream is not None
                    and not stream.closed
                ):
                    stream.close()

        self.assertIsNotNone(child.poll())

        self.assertTrue(
            all(
                stream is None or stream.closed
                for stream in (
                    child.stdin,
                    child.stdout,
                    child.stderr,
                )
            )
        )

    def exercise(
        self,
        *,
        real_process=False,
        foreign_process=False,
        foreign_exceptional=False,
        after_finish=False,
        control=False,
    ):
        proxy = None
        context = None

        manager = None
        adapter = None
        child = None
        recorded = None

        entered = False
        owner_exit_attempted = False

        foreign_failure = ForeignFailure(
            "Unauthorized exceptional proxy exit."
        )

        emergency_failure = EmergencyFailure(
            "Diagnostic recovery."
        )

        if real_process:
            proxy, contexts = (
                self.make_process_proxy()
            )

        else:
            proxy, factory, recorded = (
                self.f.setup_proxy()
            )

        self.assertTrue(self.idle(proxy))

        try:
            context = proxy.hold(
                session=self.f.session
            )

            reply = context.__enter__()
            entered = True

            if real_process:
                self.assertEqual(len(contexts), 1)

                manager = contexts[0]
                adapter = proxy._held.reader
                child = adapter._process

                self.assertIsNone(child.poll())

                self.assertNotEqual(
                    child.pid,
                    os.getpid(),
                )

                self.assertEqual(
                    manager._phase,
                    "entered",
                )

                self.assertEqual(
                    adapter._phase,
                    "open",
                )

                print("PARENT PID:", os.getpid())
                print("CHILD PID:", child.pid)

            self.f.assert_reply(reply, 0)

            self.assertEqual(
                proxy._held.phase,
                "held",
            )

            if control:
                self.f.run_operations(proxy)

                owner_exit_attempted = True

                outcome = self.capture(
                    lambda: context.__exit__(
                        None, None, None
                    )
                )

                self.assertEqual(
                    outcome[0],
                    "returned",
                )

                self.assertFalse(outcome[1])
                self.assertTrue(self.idle(proxy))

                if real_process:
                    self.assertTrue(
                        self.process_closed(
                            manager, adapter, child
                        )
                    )

                    self.assertEqual(
                        child.returncode,
                        0,
                    )

                else:
                    self.assertTrue(
                        self.recorded_closed(recorded)
                    )

                self.f.f.assert_persistent(
                    self.f.pending
                )

                print(
                    "CONTROL LIFECYCLE: GREEN"
                )

                return

            if after_finish:
                self.f.run_operations(proxy)

                self.assertEqual(
                    proxy._held.phase,
                    "finished",
                )

            before = self.snapshot(proxy)

            if real_process:
                connection_before = (
                    self.process_snapshot(
                        manager, adapter, child
                    )
                )

            else:
                connection_before = (
                    self.recorded_snapshot(
                        recorded
                    )
                )

            foreign_args = (
                (
                    type(foreign_failure),
                    foreign_failure,
                    None,
                )
                if foreign_exceptional
                else (None, None, None)
            )

            def foreign_exit():
                return context.__exit__(
                    *foreign_args
                )

            if foreign_process:
                pid = os.getpid()

                with patch.object(
                    self.proxy_module.os,
                    "getpid",
                    return_value=pid + 1,
                ):
                    foreign_outcome = (
                        self.capture(foreign_exit)
                    )

            else:
                foreign_outcome = (
                    self.foreign_thread(
                        foreign_exit
                    )
                )

            after = self.snapshot(proxy)

            proxy_preserved = (
                after == before
            )

            if real_process:
                connection_after = (
                    self.process_snapshot(
                        manager, adapter, child
                    )
                )

            else:
                connection_after = (
                    self.recorded_snapshot(
                        recorded
                    )
                )

            connection_preserved = (
                connection_after
                == connection_before
            )

            notes = tuple(
                getattr(
                    foreign_failure,
                    "__notes__",
                    (),
                )
            )

            exact_rejection = (
                foreign_outcome[0] == "error"
                and isinstance(
                    foreign_outcome[1],
                    ValueError,
                )
            )

            print(
                "FOREIGN OUTCOME:",
                repr(foreign_outcome),
            )

            print(
                "PROXY PHASE BEFORE:",
                before[0],
            )

            print(
                "PROXY PHASE AFTER:",
                after[0],
            )

            print(
                "PROXY STATE PRESERVED:",
                proxy_preserved,
            )

            print(
                "CONNECTION STATE PRESERVED:",
                connection_preserved,
            )

            print(
                "FOREIGN EXCEPTION NOTES:",
                notes,
            )

            continued = False

            if proxy_preserved and connection_preserved:
                if not after_finish:
                    self.f.run_operations(proxy)

                continued = True

            owner_exit_attempted = True

            owner_outcome = self.capture(
                lambda: context.__exit__(
                    None, None, None
                )
            )

            if real_process:
                public_cleanup = (
                    self.process_closed(
                        manager, adapter, child
                    )
                )

            else:
                public_cleanup = (
                    self.recorded_closed(
                        recorded
                    )
                )

            print(
                "OWNER EXIT OUTCOME:",
                repr(owner_outcome),
            )

            print(
                "OWNER CONTINUED:",
                continued,
            )

            print(
                "PUBLIC OWNER CLEANUP:",
                public_cleanup,
            )

            print(
                "RESOURCE LEAK:",
                not public_cleanup,
            )

            self.f.f.assert_persistent(
                self.f.pending
            )

            # Exact reproduction of the audited defect.
            # Do not classify unrelated test failures as RED.

            if (
                not proxy_preserved
                and self.idle(proxy)
                and not continued
                and owner_outcome[0] == "returned"
                and not owner_outcome[1]
            ):
                if foreign_exceptional:
                    self.assertEqual(
                        foreign_outcome[0],
                        "returned",
                    )

                    self.assertFalse(
                        foreign_outcome[1]
                    )

                else:
                    self.assertTrue(
                        exact_rejection
                    )

                if real_process:
                    self.assertTrue(
                        connection_preserved
                    )

                    self.assertFalse(
                        public_cleanup
                    )

                    self.assertIsNone(
                        child.poll()
                    )

                    self.assertEqual(
                        manager._phase,
                        "entered",
                    )

                    if foreign_exceptional:
                        self.assertEqual(
                            notes,
                            (
                                "Anchor connection cleanup "
                                "also failed: ValueError",
                            ),
                        )

                    else:
                        self.assertFalse(notes)

                else:
                    self.assertFalse(
                        connection_preserved
                    )

                    self.assertTrue(
                        public_cleanup
                    )

                    self.assertFalse(notes)

                self.fail(
                    "FOREIGN_PROXY_CONTEXT_EXIT_CONSUMED"
                )

            # Required behavior after the production repair.

            self.assertTrue(exact_rejection)
            self.assertTrue(proxy_preserved)
            self.assertTrue(connection_preserved)
            self.assertFalse(notes)
            self.assertTrue(continued)

            self.assertEqual(
                owner_outcome[0],
                "returned",
            )

            self.assertFalse(
                owner_outcome[1]
            )

            self.assertTrue(public_cleanup)
            self.assertTrue(self.idle(proxy))

            if real_process:
                self.assertEqual(
                    child.returncode,
                    0,
                )

            else:
                self.f.assert_sent(
                    recorded,
                    self.f.f.hold(),
                    self.f.f.read(),
                    self.f.f.cas(),
                    self.f.f.finish(),
                    self.f.f.release(),
                )

        finally:
            # Capture production results before emergency cleanup.
            # Recovery below cannot turn a failed contract GREEN.

            try:
                if (
                    entered
                    and not owner_exit_attempted
                    and not self.idle(proxy)
                ):
                    self.capture(
                        lambda: context.__exit__(
                            type(emergency_failure),
                            emergency_failure,
                            None,
                        )
                    )

            finally:
                if real_process:
                    if (
                        manager is None
                        and contexts
                        and proxy._held.reader is not None
                    ):
                        manager = contexts[0]
                        adapter = proxy._held.reader
                        child = adapter._process

                    if manager is not None:
                        self.emergency_process_cleanup(
                            manager,
                            adapter,
                            child,
                        )

                elif recorded is not None:
                    if (
                        not recorded.reader.closed
                        or not recorded.writer.closed
                    ):
                        if (
                            recorded.enters == 1
                            and recorded.exits == 0
                        ):
                            recorded.__exit__(
                                type(emergency_failure),
                                emergency_failure,
                                None,
                            )

                        else:
                            recorded.reader.close()
                            recorded.writer.close()

    def test_01_foreign_normal_exit_preserves_proxy(self):
        self.exercise()

    def test_02_foreign_exceptional_exit_preserves_proxy(self):
        self.exercise(
            foreign_exceptional=True,
        )

    def test_03_foreign_pid_exit_preserves_proxy(self):
        self.exercise(
            foreign_process=True,
        )

    def test_04_foreign_exit_after_finish_preserves_release(self):
        self.exercise(
            after_finish=True,
        )

    def test_05_real_process_foreign_normal_exit(self):
        self.exercise(
            real_process=True,
        )

    def test_06_real_process_foreign_exceptional_exit(self):
        self.exercise(
            real_process=True,
            foreign_exceptional=True,
        )

    def test_07_real_process_foreign_exit_after_finish(self):
        self.exercise(
            real_process=True,
            after_finish=True,
        )


if __name__ == "__main__":
    unittest.main()
