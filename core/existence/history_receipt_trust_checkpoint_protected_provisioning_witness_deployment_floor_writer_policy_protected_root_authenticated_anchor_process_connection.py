"""Bounded direct-child connections for protected anchor transport.

The command and working directory are trusted deployment
configuration. No shell interpretation is used.

Each invocation owns one direct child and its binary pipes.
No command or I/O operation is automatically retried.

Session deadlines are checked at I/O and context exit.
They do not constitute an asynchronous watchdog while
the caller is executing arbitrary code inside the context.

The direct child must not leave descendant processes holding
copies of the communication pipe handles. Process-tree
containment and OS-level isolation are separate concerns.

The connection does not authenticate the child or establish
independent enrollment provenance.
"""

from __future__ import annotations

import math
import os
import queue
import subprocess
import threading
import time

from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from core.existence import (
    history_receipt_trust_checkpoint_protected_provisioning_witness_deployment_floor_writer_policy_protected_root_authenticated_anchor_wire
    as wire,
)


__all__ = (
    "ProtectedRootAnchorProcessConnectionFactory",
)


_MAX_READ_BYTES = wire.MAX_FRAME_BYTES

_MAX_WRITE_BYTES = wire.MAX_FRAME_BYTES + 4


def _require_command(command):

    if type(command) is not tuple or not command:

        raise ValueError(
            "Expected nonempty canonical process command tuple."
        )

    for argument in command:

        if (
            type(argument) is not str
            or "\x00" in argument
        ):

            raise ValueError(
                "Invalid process command argument."
            )

    if not command[0]:

        raise ValueError(
            "Missing process executable."
        )

    if not Path(command[0]).is_absolute():

        raise ValueError(
            "Process executable must use an absolute path."
        )

    return command


def _require_directory(cwd):

    if not (
        type(cwd) is str
        or isinstance(cwd, Path)
    ):

        raise ValueError(
            "Expected process working directory."
        )

    try:

        resolved = Path(cwd).resolve(strict=True)

    except (OSError, RuntimeError, ValueError) as exc:

        raise ValueError(
            "Invalid process working directory."
        ) from exc

    if not resolved.is_dir():

        raise ValueError(
            "Process working directory is not a directory."
        )

    return resolved


def _require_timeout(value):

    if type(value) not in (int, float):

        raise ValueError(
            "Expected positive finite process timeout."
        )

    try:

        normalized = float(value)

    except (OverflowError, ValueError) as exc:

        raise ValueError(
            "Invalid process timeout."
        ) from exc

    if (
        not math.isfinite(normalized)
        or normalized <= 0.0
        or normalized > threading.TIMEOUT_MAX
    ):

        raise ValueError(
            "Invalid process timeout range."
        )

    return normalized


def _note_secondary(primary, secondary):

    try:

        primary.add_note(
            "Process connection cleanup also failed: "
            + type(secondary).__name__
            + ": "
            + str(secondary)
        )

    except BaseException:

        pass


class _ProcessPipeConnection:

    """Single-owner binary pipe adapter.

    Exactly one worker may perform blocking I/O at a time.
    Local argument rejection does not poison the channel.

    After a failed exchange, no further I/O is permitted.
    Cleanup first terminates the child when necessary, then
    joins the worker before attempting to close its pipes.
    """

    __slots__ = (
        "_process",
        "_process_id",
        "_owner",
        "_deadline",
        "_io_timeout",
        "_exit_timeout",
        "_worker",
        "_phase",
        "_failure",
    )

    def __init__(
        self,
        *,
        process,
        io_timeout,
        session_timeout,
        exit_timeout,
    ):

        self._process = process

        self._process_id = os.getpid()

        self._owner = threading.current_thread()

        self._deadline = (
            time.monotonic() + session_timeout
        )

        self._io_timeout = io_timeout

        self._exit_timeout = exit_timeout

        self._worker = None

        self._phase = "open"

        self._failure = None

    def _require_owner(self):

        if os.getpid() != self._process_id:

            raise ValueError(
                "Process connection belongs to another process."
            )

        if threading.current_thread() is not self._owner:

            raise ValueError(
                "Process connection belongs to another thread."
            )

    def _require_open(self):

        self._require_owner()

        if self._phase != "open":

            raise ValueError(
                "Process connection is not open and healthy."
            )

        if self._worker is not None:

            raise ValueError(
                "Concurrent process pipe operation."
            )

    def _remaining(self):

        return self._deadline - time.monotonic()

    def _join_worker(self):

        worker = self._worker

        if worker is None:

            return

        worker.join(
            timeout=self._exit_timeout
        )

        if worker.is_alive():

            raise TimeoutError(
                "Process pipe worker did not terminate."
            )

        self._worker = None

    def _kill_child(self):

        process = self._process

        if process.poll() is None:

            try:

                process.kill()

            except ProcessLookupError:

                # The direct child may have exited between
                # poll() and kill(). Still require wait().

                pass

        try:

            process.wait(
                timeout=self._exit_timeout
            )

        except subprocess.TimeoutExpired as exc:

            raise TimeoutError(
                "Direct child did not terminate."
            ) from exc

    def _poison(self, failure):

        self._phase = "poisoned"

        if self._failure is None:

            self._failure = failure

        try:

            self._kill_child()

            self._join_worker()

        except BaseException as cleanup_failure:

            _note_secondary(
                failure,
                cleanup_failure,
            )

    def _invoke(self, operation, *args):

        self._require_open()

        timeout = min(
            self._io_timeout,
            self._remaining(),
        )

        if timeout <= 0.0:

            failure = TimeoutError(
                "Process connection session deadline expired."
            )

            self._poison(failure)

            raise failure

        result = queue.Queue(maxsize=1)

        def worker():

            try:

                value = operation(*args)

            except BaseException as exc:

                result.put(("error", exc))

            else:

                result.put(("ok", value))

        thread = threading.Thread(
            target=worker,
            daemon=True,
            name="a44-anchor-process-pipe-io",
        )

        self._worker = thread

        try:

            thread.start()

        except BaseException as failure:

            self._worker = None

            self._poison(failure)

            raise

        try:

            try:

                status, value = result.get(
                    timeout=timeout
                )

            except queue.Empty as exc:

                raise TimeoutError(
                    "Protected anchor process pipe I/O timed out."
                ) from exc

            self._join_worker()

            if status == "error":

                raise value

            if self._remaining() <= 0.0:

                raise TimeoutError(
                    "Process connection session deadline expired."
                )

            return value

        except BaseException as failure:

            self._poison(failure)

            raise

    def read(self, size):

        self._require_open()

        if (
            type(size) is not int
            or not 0 < size <= _MAX_READ_BYTES
        ):

            raise ValueError(
                "Invalid bounded process read size."
            )

        value = self._invoke(
            self._process.stdout.read,
            size,
        )

        if (
            type(value) is not bytes
            or len(value) > size
        ):

            failure = ValueError(
                "Invalid binary process read result."
            )

            self._poison(failure)

            raise failure

        return value

    def write(self, data):

        self._require_open()

        if (
            type(data) is not bytes
            or not data
            or len(data) > _MAX_WRITE_BYTES
        ):

            raise ValueError(
                "Invalid bounded process write payload."
            )

        value = self._invoke(
            self._process.stdin.write,
            data,
        )

        if (
            type(value) is not int
            or not 0 < value <= len(data)
        ):

            failure = ValueError(
                "Invalid binary process write result."
            )

            self._poison(failure)

            raise failure

        return value

    def flush(self):

        self._require_open()

        self._invoke(
            self._process.stdin.flush
        )

    def _close_streams(self):

        # Never close a stream while its blocking I/O worker
        # is still alive. That could itself block indefinitely.

        if (
            self._worker is not None
            and self._worker.is_alive()
        ):

            raise RuntimeError(
                "Cannot close pipes with an active I/O worker."
            )

        first = None

        for stream in (
            self._process.stdin,
            self._process.stdout,
            self._process.stderr,
        ):

            if stream is None or stream.closed:

                continue

            try:

                stream.close()

            except BaseException as failure:

                if first is None:

                    first = failure

                else:

                    _note_secondary(first, failure)

        if first is not None:

            raise first

    def _abort_resources(self):

        first = None

        for action in (
            self._kill_child,
            self._join_worker,
            self._close_streams,
        ):

            try:

                action()

            except BaseException as failure:

                if first is None:

                    first = failure

                else:

                    _note_secondary(first, failure)

        if first is not None:

            raise first

    def _complete_resources(self):

        if self._remaining() <= 0.0:

            raise TimeoutError(
                "Session deadline expired before normal exit."
            )

        if self._worker is not None:

            raise RuntimeError(
                "Active process worker during normal exit."
            )

        # stdin is an unbuffered pipe and no worker is using it.
        # Closing it sends EOF to a cooperative direct child.

        if not self._process.stdin.closed:

            self._process.stdin.close()

        timeout = min(
            self._exit_timeout,
            self._remaining(),
        )

        if timeout <= 0.0:

            raise TimeoutError(
                "Session deadline expired during normal exit."
            )

        try:

            returncode = self._process.wait(
                timeout=timeout
            )

        except subprocess.TimeoutExpired as exc:

            raise TimeoutError(
                "Protected anchor child exit timed out."
            ) from exc

        if returncode != 0:

            raise ValueError(
                "Protected anchor child exited with code "
                + str(returncode)
                + "."
            )

        if self._remaining() <= 0.0:

            raise TimeoutError(
                "Session deadline expired during child exit."
            )

        self._close_streams()

    def close(self, *, exceptional):

        self._require_owner()

        if self._phase == "closed":

            return

        previous_phase = self._phase

        self._phase = "closing"

        try:

            if exceptional:

                self._abort_resources()

                return

            if previous_phase != "open":

                failure = self._failure

                if failure is None:

                    failure = ValueError(
                        "Cannot complete poisoned process connection."
                    )

                try:

                    self._abort_resources()

                except BaseException as cleanup_failure:

                    _note_secondary(
                        failure,
                        cleanup_failure,
                    )

                raise failure

            try:

                self._complete_resources()

            except BaseException as failure:

                try:

                    self._abort_resources()

                except BaseException as cleanup_failure:

                    _note_secondary(
                        failure,
                        cleanup_failure,
                    )

                raise

        finally:

            self._phase = "closed"

    def __copy__(self):

        raise TypeError(
            "Process pipe connection cannot be copied."
        )

    def __deepcopy__(self, memo):

        raise TypeError(
            "Process pipe connection cannot be deep-copied."
        )

    def __reduce_ex__(self, protocol):

        raise TypeError(
            "Process pipe connection cannot be serialized."
        )

    def __reduce__(self):
        raise TypeError('Process pipe connection cannot be serialized.')

    def __getstate__(self):
        raise TypeError('Process pipe connection cannot be serialized.')

    def __setstate__(self, state):
        raise TypeError('Process pipe connection cannot be serialized.')


class _OwnedProcessContext:

    """Single-use public context with an ownership gate.

    Ownership is checked before invoking the internal context.
    Rejected entry or exit attempts cannot consume its generator.

    The context belongs to its creating process. Thread ownership
    is assigned when the context is successfully claimed for entry.
    """

    __slots__ = (
        "_manager",
        "_process_id",
        "_owner",
        "_guard",
        "_phase",
    )

    def __init__(self, manager):

        self._manager = manager
        self._process_id = os.getpid()
        self._owner = None
        self._guard = threading.RLock()
        self._phase = "new"

    def _require_process(self):

        if os.getpid() != self._process_id:

            raise ValueError(
                "Process context belongs to another process."
            )

    def _require_owner(self):

        self._require_process()

        if threading.current_thread() is not self._owner:

            raise ValueError(
                "Process context belongs to another thread."
            )

    def _mark_closed(self):

        with self._guard:

            self._phase = "closed"
            self._owner = None
            self._manager = None

    def __enter__(self):

        self._require_process()

        with self._guard:

            if self._phase != "new":

                raise ValueError(
                    "Process context cannot be entered again."
                )

            self._owner = threading.current_thread()
            self._phase = "entering"

            manager = self._manager

        try:

            connection = manager.__enter__()

        except BaseException:

            self._mark_closed()

            raise

        else:

            with self._guard:

                self._phase = "entered"

            return connection

    def __exit__(self, exc_type, exc, tb):

        # Reject unauthorized exit before touching the internal
        # generator or changing any lifecycle state.

        self._require_process()

        with self._guard:

            self._require_owner()

            if self._phase != "entered":

                raise ValueError(
                    "Process context is not entered."
                )

            self._phase = "closing"

            manager = self._manager

        try:

            # Preserve the existing context manager's original
            # exception handling and resource cleanup behavior.

            return manager.__exit__(
                exc_type,
                exc,
                tb,
            )

        finally:

            self._mark_closed()

    def __copy__(self):

        raise TypeError(
            "Process context cannot be copied."
        )

    def __deepcopy__(self, memo):

        raise TypeError(
            "Process context cannot be deep-copied."
        )

    def __reduce_ex__(self, protocol):

        raise TypeError(
            "Process context cannot be serialized."
        )

    def __reduce__(self):
        raise TypeError('Process context cannot be serialized.')

    def __getstate__(self):
        raise TypeError('Process context cannot be serialized.')

    def __setstate__(self, state):
        raise TypeError('Process context cannot be serialized.')


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class ProtectedRootAnchorProcessConnectionFactory:

    """Immutable trusted direct-child launch configuration."""

    command: tuple[str, ...]

    cwd: Path

    io_timeout: float

    session_timeout: float

    exit_timeout: float

    def __post_init__(self):

        object.__setattr__(
            self,
            "command",
            _require_command(self.command),
        )

        object.__setattr__(
            self,
            "cwd",
            _require_directory(self.cwd),
        )

        for name in (
            "io_timeout",
            "session_timeout",
            "exit_timeout",
        ):

            object.__setattr__(
                self,
                name,
                _require_timeout(
                    getattr(self, name)
                ),
            )

    @classmethod
    def from_command(
        cls,
        *,
        command,
        cwd,
        io_timeout,
        session_timeout,
        exit_timeout,
    ):

        return cls(
            command=command,
            cwd=cwd,
            io_timeout=io_timeout,
            session_timeout=session_timeout,
            exit_timeout=exit_timeout,
        )

    def __call__(self):

        return _OwnedProcessContext(
            self._connection_context()
        )

    @contextmanager
    def _connection_context(self):

        # Construction and obtaining a context manager do not
        # start a child. Startup occurs only upon context entry.

        process = subprocess.Popen(
            self.command,
            cwd=str(self.cwd),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            bufsize=0,
            shell=False,
            close_fds=True,
        )

        connection = None

        try:

            connection = _ProcessPipeConnection(
                process=process,
                io_timeout=self.io_timeout,
                session_timeout=self.session_timeout,
                exit_timeout=self.exit_timeout,
            )

            if (
                process.stdin is None
                or process.stdout is None
            ):

                raise RuntimeError(
                    "Direct child binary pipes unavailable."
                )

            yield (
                connection,
                connection,
            )

        except BaseException as primary:

            try:

                if connection is not None:

                    connection.close(
                        exceptional=True
                    )

                else:

                    # Defensive cleanup if adapter construction
                    # failed after the child was already started.

                    if process.poll() is None:

                        process.kill()

                    process.wait(
                        timeout=self.exit_timeout
                    )

                    for stream in (
                        process.stdin,
                        process.stdout,
                        process.stderr,
                    ):

                        if stream is not None:

                            stream.close()

            except BaseException as secondary:

                _note_secondary(
                    primary,
                    secondary,
                )

            raise

        else:

            connection.close(
                exceptional=False
            )
