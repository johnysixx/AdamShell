"""Connection-owning proxy for authenticated protected root anchors.

Each HOLD creates a fresh connection context. The proxy transports
canonical operation envelopes and correlates their session, challenge
and operation fields.

Returned signatures are not authenticated by this module. Signature
verification remains the responsibility of the existing authenticated
anchor client.

The connection factory must provide a trusted, authorized transport.
Its context manager must discard the channel on exceptional exit.
Transport deadlines and remote process management belong to the
connection implementation.

A failed exchange poisons the held session. No operation, particularly
CAS, is implicitly retried. Missing replies never imply rollback.
"""

from __future__ import annotations

import json
import os
import threading

from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import BinaryIO, Callable, ContextManager

from core.existence import (
    history_receipt_trust_checkpoint_protected_provisioning_witness_deployment_floor_writer_policy_protected_root
    as root,
)

from core.existence import (
    history_receipt_trust_checkpoint_protected_provisioning_witness_deployment_floor_writer_policy_protected_root_authenticated_anchor_wire
    as wire,
)


__all__ = (
    "ProtectedRootAnchorTransportProxy",
)


_CONTROL_DOMAIN = (
    "AdamShell/A44/protected-root-anchor-control/v1"
)


def _require_session(session):

    if type(session) is not bytes or len(session) != 32:

        raise ValueError(
            "Expected canonical protected anchor session."
        )


def _control_payload(operation, session):

    _require_session(session)

    if type(operation) is not str or operation not in (
        "release",
        "released",
    ):

        raise ValueError(
            "Invalid protected anchor control operation."
        )

    return json.dumps(
        [
            _CONTROL_DOMAIN,
            operation,
            session.hex(),
        ],
        ensure_ascii=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("ascii")


def _require_connection(connection):

    if type(connection) is not tuple or len(connection) != 2:

        raise ValueError(
            "Expected canonical binary connection pair."
        )

    reader, writer = connection

    if not callable(getattr(reader, "read", None)):

        raise ValueError(
            "Expected readable anchor response stream."
        )

    if (
        not callable(getattr(writer, "write", None))
        or not callable(getattr(writer, "flush", None))
    ):

        raise ValueError(
            "Expected writable anchor request stream."
        )

    return reader, writer


def _write_frame(writer, payload):

    frame = wire.encode_frame(payload)

    offset = 0

    while offset < len(frame):

        remaining = len(frame) - offset

        written = writer.write(
            frame[offset:]
        )

        if (
            type(written) is not int
            or not 0 < written <= remaining
        ):

            raise ValueError(
                "Invalid protected anchor stream write result."
            )

        offset += written

    writer.flush()


def _read_required_frame(reader):

    payload = wire.read_frame(reader)

    if payload is None:

        raise ValueError(
            "Missing protected anchor transport response."
        )

    return payload


def _note_cleanup_failure(primary, secondary):

    try:

        primary.add_note(
            "Anchor connection cleanup also failed: "
            + type(secondary).__name__
        )

    except BaseException:

        # Reporting secondary cleanup failure must not
        # replace the original operation or body exception.

        pass


@dataclass(slots=True)
class _HeldConnection:

    phase: str = "idle"
    session: bytes | None = None
    owner: threading.Thread | None = None

    reader: BinaryIO | None = None
    writer: BinaryIO | None = None

    def reset(self):

        self.phase = "idle"
        self.session = None
        self.owner = None
        self.reader = None
        self.writer = None


class _OwnedProxyHoldContext:

    """Single-use public HOLD context with ownership protection.

    The proxy's original process identity is preserved.
    Thread ownership is assigned when the context is entered.

    Unauthorized entry or exit never consumes the internal
    generator, changes the held session, or touches its connection.

    The private generator retains responsibility for all
    protocol operations and connection cleanup.
    """

    __slots__ = (
        "_proxy",
        "_manager",
        "_process_id",
        "_owner",
        "_guard",
        "_phase",
    )

    def __init__(self, *, proxy, manager):

        self._proxy = proxy

        self._manager = manager

        self._process_id = proxy._process_id

        self._owner = None

        self._guard = threading.RLock()

        self._phase = "new"

    def _require_process(self):

        if os.getpid() != self._process_id:

            raise ValueError(
                "Anchor transport context belongs to another process."
            )

    def _require_owner(self):

        self._require_process()

        if threading.current_thread() is not self._owner:

            raise ValueError(
                "Anchor transport context belongs to another thread."
            )

    def _mark_closed(self):

        with self._guard:

            self._phase = "closed"

            self._owner = None

            self._manager = None

            self._proxy = None

    def __enter__(self):

        # Check PID before acquiring a potentially inherited lock.

        self._require_process()

        with self._guard:

            if self._phase != "new":

                raise ValueError(
                    "Anchor transport context cannot be entered again."
                )

            self._owner = threading.current_thread()

            self._phase = "entering"

            manager = self._manager

        try:

            response = manager.__enter__()

        except BaseException:

            self._mark_closed()

            raise

        else:

            with self._guard:

                self._phase = "entered"

            return response

    def __exit__(self, exc_type, exc, tb):

        # The guard must run before resuming or throwing an
        # exception into the underlying generator.

        self._require_process()

        with self._guard:

            self._require_owner()

            if self._phase != "entered":

                raise ValueError(
                    "Anchor transport context is not entered."
                )

            # An owner-side callback must not close the HOLD
            # context while a protocol exchange is in progress.

            if self._proxy._held.phase == "in_flight":

                raise ValueError(
                    "Cannot exit anchor transport during an operation."
                )

            self._phase = "closing"

            manager = self._manager

        try:

            return manager.__exit__(
                exc_type,
                exc,
                tb,
            )

        finally:

            self._mark_closed()

    def __copy__(self):

        raise TypeError(
            "Anchor transport context cannot be copied."
        )

    def __deepcopy__(self, memo):

        raise TypeError(
            "Anchor transport context cannot be deep-copied."
        )

    def __reduce_ex__(self, protocol):

        raise TypeError(
            "Anchor transport context cannot be serialized."
        )

    def __reduce__(self):
        raise TypeError('Anchor transport context cannot be serialized.')

    def __getstate__(self):
        raise TypeError('Anchor transport context cannot be serialized.')

    def __setstate__(self, state):
        raise TypeError('Anchor transport context cannot be serialized.')


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
    kw_only=True,
)
class ProtectedRootAnchorTransportProxy:

    """Provider-compatible proxy with one active connection."""

    identity: root.ProtectedDeploymentIdentity

    _connection_factory: Callable[
        [],
        ContextManager[tuple[BinaryIO, BinaryIO]],
    ] = field(repr=False)

    _held: _HeldConnection = field(
        default_factory=_HeldConnection,
        init=False,
        repr=False,
    )

    _guard: object = field(
        default_factory=threading.RLock,
        init=False,
        repr=False,
    )

    _process_id: int = field(
        default_factory=os.getpid,
        init=False,
        repr=False,
    )

    def __post_init__(self):

        if type(self.identity) is not root.ProtectedDeploymentIdentity:

            raise ValueError(
                "Expected canonical deployment identity."
            )

        if not callable(self._connection_factory):

            raise ValueError(
                "Expected callable anchor connection factory."
            )

    @classmethod
    def from_connection_factory(
        cls,
        *,
        identity,
        connection_factory,
    ):

        return cls(
            identity=identity,
            _connection_factory=connection_factory,
        )

    def __copy__(self):

        raise TypeError(
            "Anchor transport proxy cannot be copied."
        )

    def __deepcopy__(self, memo):

        raise TypeError(
            "Anchor transport proxy cannot be deep-copied."
        )

    def __reduce_ex__(self, protocol):

        raise TypeError(
            "Anchor transport proxy cannot be serialized."
        )

    def __reduce__(self):
        raise TypeError('Anchor transport proxy cannot be serialized.')

    def __getstate__(self):
        raise TypeError('Anchor transport proxy cannot be serialized.')

    def __setstate__(self, state):
        raise TypeError('Anchor transport proxy cannot be serialized.')

    def _require_process(self):

        if os.getpid() != self._process_id:

            raise ValueError(
                "Anchor transport proxy belongs to another process."
            )

    def _require_owner(self):

        self._require_process()

        if self._held.owner is not threading.current_thread():

            raise ValueError(
                "Anchor transport session belongs to another thread."
            )

    def _claim(self, session):

        self._require_process()
        _require_session(session)

        with self._guard:

            if self._held.phase != "idle":

                raise ValueError(
                    "Anchor transport session is already active."
                )

            self._held.owner = threading.current_thread()
            self._held.session = session
            self._held.phase = "opening"

    def _reset(self):

        with self._guard:

            self._held.reset()

    def _exchange(self, request):

        self._require_owner()

        if self._held.reader is None or self._held.writer is None:

            raise ValueError(
                "Anchor transport connection is unavailable."
            )

        payload = wire.encode_request(request)

        _write_frame(
            self._held.writer,
            payload,
        )

        response = wire.decode_response(
            _read_required_frame(self._held.reader),
            identity=self.identity,
        )

        if response.operation != request.operation:

            raise ValueError(
                "Anchor response operation mismatch."
            )

        if response.session != request.session:

            raise ValueError(
                "Anchor response session mismatch."
            )

        if response.challenge != request.challenge:

            raise ValueError(
                "Anchor response challenge mismatch."
            )

        return (
            response.state,
            response.signature,
        )

    def _operation(
        self,
        *,
        operation,
        session,
        challenge,
        expected=None,
        replacement=None,
    ):

        self._require_process()

        with self._guard:

            self._require_owner()

            if self._held.phase != "held":

                raise ValueError(
                    "Anchor transport session is not healthy and held."
                )

            _require_session(session)

            if session != self._held.session:

                # This local rejection does not touch the
                # existing healthy communication channel.

                raise ValueError(
                    "Anchor transport request session mismatch."
                )

            request = wire.AnchorWireRequest(
                operation=operation,
                session=session,
                challenge=challenge,
                expected=expected,
                replacement=replacement,
            )

            if (
                replacement is not None
                and replacement.identity != self.identity
            ):

                raise ValueError(
                    "Anchor replacement deployment identity mismatch."
                )

            self._held.phase = "in_flight"

        try:

            response = self._exchange(request)

        except BaseException:

            with self._guard:

                self._held.phase = "poisoned"

            raise

        else:

            with self._guard:

                self._held.phase = (
                    "finished"
                    if operation == "finish"
                    else "held"
                )

            return response

    def read(
        self,
        *,
        session,
        challenge,
    ):

        return self._operation(
            operation="read",
            session=session,
            challenge=challenge,
        )

    def compare_and_set(
        self,
        *,
        session,
        challenge,
        expected,
        replacement,
    ):

        return self._operation(
            operation="cas",
            session=session,
            challenge=challenge,
            expected=expected,
            replacement=replacement,
        )

    def finish(
        self,
        *,
        session,
        challenge,
        expected,
    ):

        return self._operation(
            operation="finish",
            session=session,
            challenge=challenge,
            expected=expected,
        )

    def _release(self, session):

        self._require_owner()

        with self._guard:

            if self._held.phase != "finished":

                raise ValueError(
                    "Healthy FINISH is required before RELEASE."
                )

            self._held.phase = "closing"

        _write_frame(
            self._held.writer,
            _control_payload(
                "release",
                session,
            ),
        )

        response = _read_required_frame(
            self._held.reader
        )

        if response != _control_payload(
            "released",
            session,
        ):

            raise ValueError(
                "Invalid protected anchor RELEASED acknowledgement."
            )

    def hold(self, *, session):

        'Open one connection and hold it until RELEASE or failure.\n\n        The context must be entered, used and exited by its owner\n        thread in the original process.\n\n        A normal exit requires a successful FINISH followed by the\n        exact RELEASED control acknowledgement. Exceptional exit\n        discards the connection without attempting additional commands.\n\n        Connection cleanup cannot suppress the primary exception.\n        '

        return _OwnedProxyHoldContext(
            proxy=self,
            manager=self._hold_context(session=session),
        )

    @contextmanager
    def _hold_context(self, *, session):

        """Open one connection and hold it until RELEASE or failure.

        The context must be entered, used and exited by its owner
        thread in the original process.

        A normal exit requires a successful FINISH followed by the
        exact RELEASED control acknowledgement. Exceptional exit
        discards the connection without attempting additional commands.

        Connection cleanup cannot suppress the primary exception.
        """

        self._claim(session)

        manager = None
        exit_method = None
        entered = False

        try:

            manager = self._connection_factory()

            enter_method = getattr(
                type(manager),
                "__enter__",
                None,
            )

            exit_method = getattr(
                type(manager),
                "__exit__",
                None,
            )

            if (
                not callable(enter_method)
                or not callable(exit_method)
            ):

                raise ValueError(
                    "Expected anchor connection context manager."
                )

            connection = enter_method(manager)

            entered = True

            reader, writer = _require_connection(
                connection
            )

            self._held.reader = reader
            self._held.writer = writer

            request = wire.AnchorWireRequest(
                operation="hold",
                session=session,
                challenge=session,
            )

            response = self._exchange(request)

            with self._guard:

                self._held.phase = "held"

            yield response

            self._require_owner()

            self._release(session)

        except BaseException as primary:

            with self._guard:

                self._held.phase = "closing"

            if entered:

                entered = False

                try:

                    # Ignore suppression requests. The primary
                    # exception must always propagate.

                    exit_method(
                        manager,
                        type(primary),
                        primary,
                        primary.__traceback__,
                    )

                except BaseException as secondary:

                    _note_cleanup_failure(
                        primary,
                        secondary,
                    )

            raise

        else:

            if entered:

                entered = False

                # A normal connection cleanup failure is itself
                # a session failure and must propagate.

                exit_method(
                    manager,
                    None,
                    None,
                    None,
                )

        finally:

            self._reset()
