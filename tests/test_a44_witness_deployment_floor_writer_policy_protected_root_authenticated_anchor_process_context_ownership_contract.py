"""Direct-child context ownership regression contracts.

An unauthorized context exit must be rejected before consuming
or changing the legitimate owner's context lifecycle.

The original owner must retain the ability to use and close
the connection after the rejected foreign exit.

Actual child processes and actual foreign threads are used.
The foreign-process test simulates a changed PID.

Emergency cleanup occurs only after the production outcome
has been captured. It must never turn a resource leak into
a successful production contract.
"""

import importlib
import os
import sys
import tempfile
import threading
import unittest

from pathlib import Path
from unittest.mock import patch


MODULE = (
    "core.existence."
    "history_receipt_trust_checkpoint_"
    "protected_provisioning_witness_deployment_floor_"
    "writer_policy_protected_root_authenticated_anchor_process_connection"
)


CHILD = (
    "import sys;"
    "sys.stdout.buffer.write(b'R');"
    "sys.stdout.buffer.flush();"
    "sys.stdin.buffer.read()"
)


class ForeignBodyFailure(RuntimeError):
    pass


class OwnerBodyFailure(RuntimeError):
    pass


class A44ProcessContextOwnershipContractTests(
    unittest.TestCase
):

    def setUp(self):
        self.m = importlib.import_module(MODULE)

        self.directory = tempfile.TemporaryDirectory(
            prefix="a44-context-ownership-"
        )

        self.addCleanup(self.directory.cleanup)

        self.cwd = Path(
            self.directory.name
        ).resolve()

    def factory(self):
        return (
            self.m.ProtectedRootAnchorProcessConnectionFactory
            .from_command(
                command=(
                    sys._base_executable,
                    "-B",
                    "-u",
                    "-c",
                    CHILD,
                ),
                cwd=self.cwd,
                io_timeout=5.0,
                session_timeout=30.0,
                exit_timeout=3.0,
            )
        )

    def capture(self, action):
        try:
            value = action()

        except BaseException as exc:
            return "error", exc

        else:
            return "returned", value

    def foreign_thread(self, action):
        outcomes = []

        def worker():
            outcomes.append(
                self.capture(action)
            )

        thread = threading.Thread(
            target=worker,
            daemon=True,
            name="a44-context-ownership-foreign-thread",
        )

        thread.start()
        thread.join(timeout=10)

        self.assertFalse(
            thread.is_alive(),
            "Foreign context exit blocked.",
        )

        self.assertEqual(len(outcomes), 1)

        return outcomes[0]

    def resources_closed(self, connection, child):
        return (
            connection._phase == "closed"
            and connection._worker is None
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

    def emergency_cleanup(self, connection, child):
        if not self.resources_closed(
            connection,
            child,
        ):

            # Original-owner emergency cleanup is deliberately
            # separate from the public context-exit contract.

            if connection._phase != "closed":
                connection.close(exceptional=True)

            if child.poll() is None:
                child.kill()

            child.wait(timeout=10)

            worker = connection._worker

            if worker is not None:
                worker.join(timeout=10)

                self.assertFalse(
                    worker.is_alive()
                )

            for stream in (
                child.stdin,
                child.stdout,
                child.stderr,
            ):
                if stream is not None and not stream.closed:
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
        foreign_process=False,
        foreign_exceptional=False,
        owner_exceptional=False,
    ):
        context = self.factory()()

        reader, writer = context.__enter__()

        self.assertIs(reader, writer)

        child = reader._process

        foreign_failure = ForeignBodyFailure(
            "Foreign context body exception."
        )

        owner_failure = OwnerBodyFailure(
            "Original owner body exception."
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

        owner_args = (
            (
                type(owner_failure),
                owner_failure,
                None,
            )
            if owner_exceptional
            else (None, None, None)
        )

        try:
            self.assertEqual(reader.read(1), b"R")

            self.assertIsNone(child.poll())

            original_pid = os.getpid()
            original_owner = reader._owner

            before = (
                reader._phase,
                reader._deadline,
                reader._worker,
            )

            def foreign_exit():
                return context.__exit__(
                    *foreign_args
                )

            if foreign_process:
                with patch.object(
                    self.m.os,
                    "getpid",
                    return_value=original_pid + 1,
                ):
                    foreign_outcome = self.capture(
                        foreign_exit
                    )

            else:
                foreign_outcome = self.foreign_thread(
                    foreign_exit
                )

            after = (
                reader._phase,
                reader._deadline,
                reader._worker,
            )

            still_alive = child.poll() is None

            print(
                "FOREIGN EXIT OUTCOME:",
                repr(foreign_outcome),
            )

            print(
                "CHILD ALIVE AFTER FOREIGN EXIT:",
                still_alive,
            )

            print(
                "ADAPTER STATE AFTER FOREIGN EXIT:",
                reader._phase,
            )

            # No unauthorized exit may invalidate the original
            # owner's ability to continue a healthy connection.

            self.assertTrue(still_alive)

            self.assertEqual(after, before)

            self.assertIs(
                reader._owner,
                original_owner,
            )

            self.assertEqual(
                reader._process_id,
                original_pid,
            )

            self.assertEqual(
                writer.write(b"x"),
                1,
            )

            writer.flush()

            owner_outcome = self.capture(
                lambda: context.__exit__(
                    *owner_args
                )
            )

            closed = self.resources_closed(
                reader,
                child,
            )

            print(
                "OWNER EXIT OUTCOME:",
                repr(owner_outcome),
            )

            print(
                "PUBLIC OWNER CLEANUP COMPLETE:",
                closed,
            )

            print(
                "CHILD RETURN CODE:",
                child.poll(),
            )

            print(
                "FOREIGN EXCEPTION NOTES:",
                getattr(foreign_failure, "__notes__", ()),
            )

            # Exact reproduction of the previously observed
            # generator-consumption defect.

            if (
                not closed
                and reader._phase == "open"
                and child.poll() is None
            ):
                self.fail(
                    "FOREIGN_CONTEXT_EXIT_CONSUMED"
                )

            # The repaired behavior must satisfy all remaining
            # lifecycle and exception-preservation assertions.

            self.assertTrue(
                closed,
                "Owner context cleanup incomplete.",
            )

            self.assertEqual(
                foreign_outcome[0],
                "error",
            )

            self.assertIsInstance(
                foreign_outcome[1],
                ValueError,
            )

            self.assertFalse(
                getattr(
                    foreign_failure,
                    "__notes__",
                    (),
                ),
                "Foreign exit entered exceptional cleanup.",
            )

            self.assertEqual(
                owner_outcome[0],
                "returned",
            )

            self.assertFalse(
                owner_outcome[1],
                "Owner exception must not be suppressed.",
            )

            self.assertFalse(
                getattr(
                    owner_failure,
                    "__notes__",
                    (),
                ),
            )

            if not owner_exceptional:
                self.assertEqual(
                    child.returncode,
                    0,
                )

            with self.assertRaises(ValueError):
                reader.read(1)

            with self.assertRaises(ValueError):
                writer.write(b"x")

            with self.assertRaises(ValueError):
                writer.flush()

        finally:
            self.emergency_cleanup(
                reader,
                child,
            )

    def test_01_foreign_thread_normal_exit_preserves_owner(self):
        self.exercise()

    def test_02_foreign_thread_exceptional_exit_preserves_owner(self):
        self.exercise(
            foreign_exceptional=True
        )

    def test_03_foreign_process_exit_preserves_owner(self):
        self.exercise(
            foreign_process=True
        )

    def test_04_owner_exceptional_cleanup_after_foreign_exit(self):
        self.exercise(
            owner_exceptional=True
        )


if __name__ == "__main__":
    unittest.main()
