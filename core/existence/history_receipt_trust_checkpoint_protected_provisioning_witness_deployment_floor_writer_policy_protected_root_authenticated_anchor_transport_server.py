"""Single-session authenticated protected anchor stream dispatcher.

The caller owns the binary streams and their transport lifetime.
A failed invocation must cause the caller to discard the connection.

The dispatcher does not establish peer authentication or transport
timeouts. It must only be used on an appropriately authorized channel.

Provider signatures, persistent session replay protection, CAS semantics
and exclusive fencing remain the responsibility of the existing provider.

FINISH does not close the provider context. RELEASED is an unsigned
transport acknowledgement emitted only after successful context exit.
"""

from __future__ import annotations

import json

from typing import BinaryIO

from core.existence import (
    history_receipt_trust_checkpoint_protected_provisioning_witness_deployment_floor_writer_policy_protected_root
    as root,
)

from core.existence import (
    history_receipt_trust_checkpoint_protected_provisioning_witness_deployment_floor_writer_policy_protected_root_authenticated_anchor_provider
    as provider_module,
)

from core.existence import (
    history_receipt_trust_checkpoint_protected_provisioning_witness_deployment_floor_writer_policy_protected_root_authenticated_anchor_wire
    as wire,
)


__all__ = (
    "serve_anchor_session",
)


_CONTROL_DOMAIN = (
    "AdamShell/A44/protected-root-anchor-control/v1"
)


def _control_payload(operation: str, session: bytes) -> bytes:

    if type(operation) is not str or operation not in (
        "release",
        "released",
    ):

        raise ValueError(
            "Unknown protected anchor control operation."
        )

    if type(session) is not bytes or len(session) != 32:

        raise ValueError(
            "Invalid protected anchor control session."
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


def _require_provider(provider, identity):

    if (
        type(provider)
        is not provider_module.AuthenticatedProtectedRootAnchorProvider
    ):

        raise ValueError(
            "Expected canonical authenticated anchor provider."
        )

    if type(identity) is not root.ProtectedDeploymentIdentity:

        raise ValueError(
            "Expected canonical deployment identity."
        )

    if provider.enrollment.identity != identity:

        raise ValueError(
            "Protected anchor provider identity mismatch."
        )


def _require_streams(reader, writer):

    if not callable(getattr(reader, "read", None)):

        raise ValueError(
            "Expected readable binary request stream."
        )

    if (
        not callable(getattr(writer, "write", None))
        or not callable(getattr(writer, "flush", None))
    ):

        raise ValueError(
            "Expected writable binary response stream."
        )


def _write_frame(writer, payload):

    """Write an entire bounded frame and flush it exactly once.

    Positive short writes are supported. Invalid write counts
    are rejected without retrying the affected write operation.

    Transport exceptions are propagated rather than translated
    into successful protocol outcomes.
    """

    frame = wire.encode_frame(payload)

    position = 0

    while position < len(frame):

        remaining = len(frame) - position

        written = writer.write(
            frame[position:]
        )

        if (
            type(written) is not int
            or not 0 < written <= remaining
        ):

            raise ValueError(
                "Invalid protected anchor stream write result."
            )

        position += written

    writer.flush()


def _read_required_frame(reader):

    payload = wire.read_frame(reader)

    if payload is None:

        raise ValueError(
            "Protected anchor connection ended before release."
        )

    return payload


def _write_signed_response(writer, request, response):

    if type(response) is not tuple or len(response) != 2:

        raise ValueError(
            "Invalid authenticated provider response."
        )

    state, signature = response

    envelope = wire.AnchorWireResponse(
        operation=request.operation,
        session=request.session,
        challenge=request.challenge,
        state=state,
        signature=signature,
    )

    _write_frame(
        writer,
        wire.encode_response(envelope),
    )


def _require_session(request, session):

    if request.session != session:

        raise ValueError(
            "Protected anchor transport session mismatch."
        )


def _dispatch_held(provider, request):

    operation = request.operation

    if operation == "read":

        return provider.read(
            session=request.session,
            challenge=request.challenge,
        )

    if operation == "cas":

        return provider.compare_and_set(
            session=request.session,
            challenge=request.challenge,
            expected=request.expected,
            replacement=request.replacement,
        )

    if operation == "finish":

        return provider.finish(
            session=request.session,
            challenge=request.challenge,
            expected=request.expected,
        )

    raise ValueError(
        "Unexpected operation in held anchor session."
    )


def serve_anchor_session(
    *,
    provider: provider_module.AuthenticatedProtectedRootAnchorProvider,
    identity: root.ProtectedDeploymentIdentity,
    reader: BinaryIO,
    writer: BinaryIO,
) -> None:

    """Serve exactly one authenticated provider session.

    No stream is closed by this function. On protocol or I/O failure
    the caller must close or otherwise discard the connection.

    Before HOLD, malformed requests cannot reserve a provider session.
    After HOLD, any failure exits the provider context. Persistent
    changes already committed by the provider are never retried or
    rolled back by this transport dispatcher.
    """

    _require_provider(provider, identity)

    _require_streams(reader, writer)

    first_payload = _read_required_frame(reader)

    first = wire.decode_request(
        first_payload,
        identity=identity,
    )

    if first.operation != "hold":

        raise ValueError(
            "Protected anchor transport requires initial HOLD."
        )

    session = first.session

    release_payload = _control_payload(
        "release",
        session,
    )

    released_payload = _control_payload(
        "released",
        session,
    )

    finished = False
    released = False

    # Keep the existing provider context on this thread until
    # RELEASE or exceptional termination of the connection.

    with provider.hold(session=session) as held:

        _write_signed_response(
            writer,
            first,
            held,
        )

        while True:

            payload = _read_required_frame(reader)

            if finished:

                # Exact canonical byte comparison avoids adding
                # another permissive control-message JSON parser.
                # No further provider operation may be dispatched.

                if payload != release_payload:

                    raise ValueError(
                        "Expected RELEASE after protected anchor FINISH."
                    )

                released = True

                break

            if payload == release_payload:

                raise ValueError(
                    "Protected anchor RELEASE requires FINISH."
                )

            request = wire.decode_request(
                payload,
                identity=identity,
            )

            _require_session(
                request,
                session,
            )

            if request.operation == "hold":

                raise ValueError(
                    "Duplicate protected anchor transport HOLD."
                )

            response = _dispatch_held(
                provider,
                request,
            )

            if request.operation == "finish":

                finished = True

            # In particular, the FINISH response is flushed
            # while provider ownership and SQLite fencing
            # are both still active.

            _write_signed_response(
                writer,
                request,
                response,
            )

    # Context cleanup has completed successfully at this point.
    # Never acknowledge RELEASE from inside the provider context.

    if not finished or not released:

        raise ValueError(
            "Protected anchor session did not complete release."
        )

    _write_frame(
        writer,
        released_payload,
    )
