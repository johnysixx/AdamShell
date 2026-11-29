"""Real subprocess connection lifecycle and deadline contracts.

The process connection owns one direct child and its binary pipes.
It does not implement anchor signing or provider authorization.

Each factory invocation creates an independent connection context.
No command is retried automatically.

The configured command is trusted local deployment configuration.
These tests do not establish OS-level isolation or process-tree
containment for arbitrary descendant processes.
"""

import importlib
import math
import os
import subprocess
import sys
import tempfile
import time
import unittest

from pathlib import Path
from unittest.mock import patch


MODULE = (
    "core.existence."
    "history_receipt_trust_checkpoint_"
    "protected_provisioning_witness_deployment_floor_"
    "writer_policy_protected_root_authenticated_anchor_process_connection"
)

MAX_FRAME_BYTES = 512 * 1024

MAX_WRITE_BYTES = MAX_FRAME_BYTES + 4

IO_TIMEOUT = 2.0
SESSION_TIMEOUT = 20.0
EXIT_TIMEOUT = 3.0

SLEEP_CHILD = "import time; time.sleep(60)"

PID_CHILD = (
    "import os,sys;"
    "sys.stdout.buffer.write(os.getpid().to_bytes(8,'big')"
    "+os.getppid().to_bytes(8,'big'));"
    "sys.stdout.buffer.flush();"
    "sys.stdin.buffer.read()"
)

ECHO_CHILD = (
    "import sys;"
    "data=sys.stdin.buffer.read(8);"
    "sys.stdout.buffer.write(data);"
    "sys.stdout.buffer.flush();"
    "sys.stdin.buffer.read()"
)

READY_SLEEP_CHILD = (
    "import sys,time;"
    "sys.stdout.buffer.write(b'R');"
    "sys.stdout.buffer.flush();"
    "time.sleep(60)"
)


class InjectedBodyFailure(RuntimeError):

    pass


class A44AnchorProcessConnectionContractTests(
    unittest.TestCase
):

    def setUp(self):

        try:

            self.m = importlib.import_module(MODULE)

        except ModuleNotFoundError as exc:

            if exc.name != MODULE:
                raise

            self.fail(
                "PROCESS_CONNECTION_NOT_IMPLEMENTED"
            )

        self.directory = tempfile.TemporaryDirectory(
            prefix="a44-process-connection-"
        )

        self.addCleanup(self.directory.cleanup)

        self.cwd = Path(self.directory.name).resolve()

        self.children = []

        self.real_popen = subprocess.Popen

        self.addCleanup(self.reap_children)

        def tracked_popen(*args, **kwargs):

            child = self.real_popen(*args, **kwargs)

            self.children.append(child)

            return child

        self.patcher = patch.object(
            subprocess,
            "Popen",
            side_effect=tracked_popen,
        )

        self.patcher.start()

        self.addCleanup(self.patcher.stop)

    def reap_children(self):

        # Emergency test cleanup runs even when the production
        # implementation leaks a child after a failed assertion.

        for child in self.children:

            if child.poll() is None:

                child.kill()

            child.wait(timeout=10)

            for stream in (
                child.stdin,
                child.stdout,
                child.stderr,
            ):

                if stream is not None and not stream.closed:

                    stream.close()

    def command(self, source):

        return (
            sys._base_executable,
            "-B",
            "-u",
            "-c",
            source,
        )

    def factory(self, source=PID_CHILD, **overrides):

        configuration = {
            "command": self.command(source),
            "cwd": self.cwd,
            "io_timeout": IO_TIMEOUT,
            "session_timeout": SESSION_TIMEOUT,
            "exit_timeout": EXIT_TIMEOUT,
        }

        configuration.update(overrides)

        return (
            self.m.ProtectedRootAnchorProcessConnectionFactory
            .from_command(**configuration)
        )

    def read_exact(self, reader, size):

        result = bytearray()

        while len(result) < size:

            chunk = reader.read(
                size - len(result)
            )

            self.assertIs(type(chunk), bytes)

            self.assertTrue(
                chunk,
                "Unexpected child EOF.",
            )

            self.assertLessEqual(
                len(chunk),
                size - len(result),
            )

            result.extend(chunk)

        return bytes(result)

    def write_exact(self, writer, payload):

        offset = 0

        while offset < len(payload):

            written = writer.write(
                payload[offset:]
            )

            self.assertIs(type(written), int)

            self.assertGreater(written, 0)

            self.assertLessEqual(
                written,
                len(payload) - offset,
            )

            offset += written

        writer.flush()

    def read_pid(self, reader):

        payload = self.read_exact(reader, 16)

        child_pid = int.from_bytes(
            payload[:8],
            "big",
        )

        parent_pid = int.from_bytes(
            payload[8:],
            "big",
        )

        self.assertEqual(parent_pid, os.getpid())

        self.assertNotEqual(child_pid, os.getpid())

        return child_pid

    def assert_reaped(self, expected_count=1):

        self.assertEqual(
            len(self.children),
            expected_count,
        )

        for child in self.children:

            self.assertIsNotNone(
                child.poll(),
                "Child process survived context exit.",
            )

            for stream in (
                child.stdin,
                child.stdout,
                child.stderr,
            ):

                if stream is not None:

                    self.assertTrue(
                        stream.closed,
                        "Child pipe leaked.",
                    )

    def assert_closed_adapters(self, reader, writer):

        with self.assertRaises(ValueError):

            reader.read(1)

        with self.assertRaises(ValueError):

            writer.write(b"x")

        with self.assertRaises(ValueError):

            writer.flush()

    def test_01_construction_does_not_spawn_process(self):

        factory = self.factory()

        self.assertTrue(callable(factory))

        self.assertFalse(self.children)

        context = factory()

        self.assertTrue(
            callable(getattr(context, "__enter__", None))
        )

        self.assertTrue(
            callable(getattr(context, "__exit__", None))
        )

        self.assertFalse(self.children)

    def test_02_invalid_configuration_rejected(self):

        invalid_commands = (
            None,
            "",
            "python",
            [],
            (),
            [sys._base_executable],
            ("",),
            (None,),
            (True,),
            (sys._base_executable, 1),
            ("invalid\x00command",),
        )

        for command in invalid_commands:

            with self.subTest(command=command):

                with self.assertRaises(ValueError):

                    self.factory(command=command)

        for name in (
            "io_timeout",
            "session_timeout",
            "exit_timeout",
        ):

            for value in (
                None,
                True,
                False,
                0,
                -1,
                "2",
                math.nan,
                math.inf,
                -math.inf,
            ):

                with self.subTest(name=name, value=value):

                    with self.assertRaises(ValueError):

                        self.factory(
                            **{name: value}
                        )

        with self.assertRaises(ValueError):

            self.factory(
                cwd=self.cwd / "missing-directory"
            )

        self.assertFalse(self.children)

    def test_03_real_direct_child_identity(self):

        factory = self.factory()

        with factory() as connection:

            self.assertIs(type(connection), tuple)

            self.assertEqual(len(connection), 2)

            reader, writer = connection

            child_pid = self.read_pid(reader)

            self.assertEqual(len(self.children), 1)

            self.assertEqual(
                child_pid,
                self.children[0].pid,
            )

            self.assertIsNone(
                self.children[0].poll()
            )

        self.assert_reaped()

        self.assertEqual(
            self.children[0].returncode,
            0,
        )

        self.assert_closed_adapters(reader, writer)

    def test_04_exact_binary_roundtrip(self):

        payload = b"\x00\xff\x80\r\n\x1aAB"

        factory = self.factory(ECHO_CHILD)

        with factory() as (reader, writer):

            self.write_exact(writer, payload)

            self.assertEqual(
                self.read_exact(reader, len(payload)),
                payload,
            )

        self.assert_reaped()

        self.assertEqual(
            self.children[0].returncode,
            0,
        )

    def test_05_clean_eof(self):

        factory = self.factory(
            "import sys;sys.exit(0)"
        )

        with factory() as (reader, writer):

            self.assertEqual(
                reader.read(1),
                b"",
            )

        self.assert_reaped()

        self.assertEqual(
            self.children[0].returncode,
            0,
        )

    def test_06_blocked_read_timeout(self):

        factory = self.factory(
            READY_SLEEP_CHILD
        )

        started = time.monotonic()

        with self.assertRaises(TimeoutError):

            with factory() as (reader, writer):

                self.assertEqual(
                    self.read_exact(reader, 1),
                    b"R",
                )

                reader.read(1)

        self.assertLess(
            time.monotonic() - started,
            15.0,
        )

        self.assert_reaped()

        self.assert_closed_adapters(reader, writer)

    def test_07_blocked_write_timeout(self):

        factory = self.factory(
            READY_SLEEP_CHILD
        )

        started = time.monotonic()

        with self.assertRaises(TimeoutError):

            with factory() as (reader, writer):

                self.assertEqual(
                    self.read_exact(reader, 1),
                    b"R",
                )

                # The child never reads stdin. Repeated bounded
                # writes must eventually exhaust the finite pipe
                # capacity without an unlimited blocking write.

                payload = b"x" * MAX_WRITE_BYTES

                for _ in range(32):

                    self.write_exact(
                        writer,
                        payload,
                    )

                self.fail(
                    "Non-reading child did not cause timeout."
                )

        self.assertLess(
            time.monotonic() - started,
            15.0,
        )

        self.assert_reaped()

        self.assert_closed_adapters(reader, writer)

    def test_08_total_session_deadline(self):

        factory = self.factory(
            READY_SLEEP_CHILD,
            io_timeout=10.0,
            session_timeout=3.0,
        )

        started = time.monotonic()

        with self.assertRaises(TimeoutError):

            with factory() as (reader, writer):

                self.assertEqual(
                    self.read_exact(reader, 1),
                    b"R",
                )

                reader.read(1)

        # The session deadline is shorter than the individual
        # I/O deadline. It must win.

        self.assertLess(
            time.monotonic() - started,
            9.0,
        )

        self.assert_reaped()

    def test_09_nonzero_exit_rejected(self):

        factory = self.factory(
            "import sys;sys.exit(17)"
        )

        with self.assertRaises(ValueError):

            with factory() as (reader, writer):

                self.assertEqual(
                    reader.read(1),
                    b"",
                )

        self.assert_reaped()

        self.assertEqual(
            self.children[0].returncode,
            17,
        )

    def test_10_exit_timeout_terminates_child(self):

        factory = self.factory(
            READY_SLEEP_CHILD,
            exit_timeout=1.0,
        )

        started = time.monotonic()

        with self.assertRaises(TimeoutError):

            with factory() as (reader, writer):

                self.assertEqual(
                    self.read_exact(reader, 1),
                    b"R",
                )

        self.assertLess(
            time.monotonic() - started,
            12.0,
        )

        self.assert_reaped()

    def test_11_body_exception_preserved(self):

        factory = self.factory(
            READY_SLEEP_CHILD
        )

        failure = InjectedBodyFailure(
            "Original process connection body failure."
        )

        with self.assertRaises(
            InjectedBodyFailure
        ) as caught:

            with factory() as (reader, writer):

                self.assertEqual(
                    self.read_exact(reader, 1),
                    b"R",
                )

                raise failure

        self.assertIs(
            caught.exception,
            failure,
        )

        self.assert_reaped()

        self.assert_closed_adapters(reader, writer)

    def test_12_invalid_io_arguments_rejected(self):

        factory = self.factory(PID_CHILD)

        with factory() as (reader, writer):

            self.assertEqual(
                self.read_pid(reader),
                self.children[0].pid,
            )

            for size in (
                None,
                True,
                False,
                0,
                -1,
                1.0,
                "1",
                MAX_FRAME_BYTES + 1,
            ):

                with self.subTest(size=size):

                    with self.assertRaises(ValueError):

                        reader.read(size)

            for data in (
                None,
                True,
                "x",
                b"",
                bytearray(b"x"),
                memoryview(b"x"),
                b"x" * (MAX_WRITE_BYTES + 1),
            ):

                with self.subTest(data_type=type(data)):

                    with self.assertRaises(ValueError):

                        writer.write(data)

            # Rejected local arguments must not corrupt
            # the otherwise healthy child connection.

            self.assertIsNone(
                self.children[0].poll()
            )

        self.assert_reaped()

        self.assertEqual(
            self.children[0].returncode,
            0,
        )

    def test_13_fresh_process_per_connection(self):

        factory = self.factory()

        observed = []

        for _ in range(2):

            with factory() as (reader, writer):

                observed.append(
                    self.read_pid(reader)
                )

                self.assertEqual(
                    observed[-1],
                    self.children[-1].pid,
                )

            self.assert_closed_adapters(
                reader,
                writer,
            )

        self.assert_reaped(expected_count=2)

        self.assertIsNot(
            self.children[0],
            self.children[1],
        )

        self.assertEqual(
            [child.returncode for child in self.children],
            [0, 0],
        )

    def test_14_spawn_failure_preserved(self):

        failure = FileNotFoundError(
            "Injected direct child startup failure."
        )

        factory = self.factory()

        with patch.object(
            subprocess,
            "Popen",
            side_effect=failure,
        ) as spawn:

            with self.assertRaises(
                FileNotFoundError
            ) as caught:

                with factory():

                    self.fail(
                        "Connection entered after spawn failure."
                    )

        self.assertIs(
            caught.exception,
            failure,
        )

        self.assertEqual(
            spawn.call_count,
            1,
        )

        self.assertFalse(self.children)


if __name__ == "__main__":

    unittest.main()
