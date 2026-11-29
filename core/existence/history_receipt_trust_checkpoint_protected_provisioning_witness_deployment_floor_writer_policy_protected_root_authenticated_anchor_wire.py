"""Bounded canonical wire codec for authenticated protected root anchors.

This module owns serialization and framing only. It performs no
provider operations, signing, peer authentication, transport I/O
beyond bounded stream reads, or persistent state modifications.

Cryptographic authentication remains the responsibility of the
authenticated anchor client. Provider authorization, session ownership,
CAS semantics and durable fencing remain provider responsibilities.
"""

from __future__ import annotations

import json

from dataclasses import dataclass
from typing import BinaryIO

from core.existence import (
    history_receipt_trust_checkpoint_protected_provisioning_witness_deployment_floor_writer_policy_protected_root
    as root,
)

from core.existence import (
    history_receipt_trust_checkpoint_protected_provisioning_witness_deployment_floor_writer_policy_protected_root_sqlite_storage
    as storage,
)


__all__ = (
    "AnchorWireRequest",
    "AnchorWireResponse",
    "MAX_FRAME_BYTES",
    "encode_request",
    "decode_request",
    "encode_response",
    "decode_response",
    "encode_frame",
    "read_frame",
)


_DOMAIN = "AdamShell/A44/protected-root-anchor-wire/v1"

MAX_FRAME_BYTES = 512 * 1024

_MAX_WIRE_DEPTH = 2
_MAX_STATE_DEPTH = 2
_MAX_INTEGER_DIGITS = 19

_OPERATIONS = frozenset((
    "hold",
    "read",
    "cas",
    "finish",
))


def _require_bytes(value, size, label):

    if type(value) is not bytes or len(value) != size:

        raise ValueError(
            f"Expected canonical {size}-byte {label}."
        )


def _require_identity(identity):

    if type(identity) is not root.ProtectedDeploymentIdentity:

        raise ValueError(
            "Expected canonical deployment identity."
        )


def _require_operation(operation):

    if type(operation) is not str or operation not in _OPERATIONS:

        raise ValueError(
            "Unknown protected anchor wire operation."
        )


def _require_reference(reference):

    if type(reference) is not root.ProtectedRootReference:

        raise ValueError(
            "Expected canonical protected root reference."
        )


def _require_state(state):

    if type(state) is not root.ProtectedDurableRootState:

        raise ValueError(
            "Expected canonical protected root state."
        )


def _validate_operation_fields(operation, session, challenge):

    _require_operation(operation)

    _require_bytes(session, 32, "session")

    _require_bytes(challenge, 32, "challenge")

    if operation == "hold" and session != challenge:

        raise ValueError(
            "HOLD challenge must equal its session."
        )


@dataclass(frozen=True, slots=True, kw_only=True)
class AnchorWireRequest:

    """Immutable canonical request at the serialization boundary."""

    operation: str
    session: bytes
    challenge: bytes
    expected: root.ProtectedRootReference | None = None
    replacement: root.ProtectedDurableRootState | None = None

    def __post_init__(self):

        _validate_operation_fields(
            self.operation,
            self.session,
            self.challenge,
        )

        if self.operation in ("cas", "finish"):

            _require_reference(self.expected)

        elif self.expected is not None:

            raise ValueError(
                "Unexpected wire request reference."
            )

        if self.operation == "cas":

            _require_state(self.replacement)

        elif self.replacement is not None:

            raise ValueError(
                "Unexpected wire replacement state."
            )


@dataclass(frozen=True, slots=True, kw_only=True)
class AnchorWireResponse:

    """Immutable signed response envelope, not yet authenticated."""

    operation: str
    session: bytes
    challenge: bytes
    state: root.ProtectedDurableRootState
    signature: bytes

    def __post_init__(self):

        _validate_operation_fields(
            self.operation,
            self.session,
            self.challenge,
        )

        _require_state(self.state)

        _require_bytes(
            self.signature,
            64,
            "signature",
        )


def _require_payload(payload, maximum):

    if (
        type(payload) is not bytes
        or not payload
        or len(payload) > maximum
    ):

        raise ValueError(
            "Invalid or oversized protected anchor wire payload."
        )


def _canonical_json(fields):

    try:

        return json.dumps(
            fields,
            ensure_ascii=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("ascii")

    except (
        TypeError,
        ValueError,
        UnicodeError,
        RecursionError,
        OverflowError,
    ) as exc:

        raise ValueError(
            "Invalid canonical wire serialization."
        ) from exc


def _check_json_structure(payload, *, maximum, depth_limit):

    """Bound structural nesting before invoking the JSON parser.

    The wire and root-state records use arrays, scalar strings,
    integers and null. JSON object mappings are not required.

    Brackets inside quoted strings do not contribute to nesting.
    """

    _require_payload(payload, maximum)

    depth = 0
    quoted = False
    escaped = False

    for byte in payload:

        if byte > 127:

            raise ValueError(
                "Expected canonical ASCII JSON."
            )

        if quoted:

            if escaped:

                escaped = False

            elif byte == 92:

                escaped = True

            elif byte == 34:

                quoted = False

            continue

        if byte == 34:

            quoted = True

        elif byte == 91:

            depth += 1

            if depth > depth_limit:

                raise ValueError(
                    "Protected anchor JSON nesting limit exceeded."
                )

        elif byte == 93:

            depth -= 1

            if depth < 0:

                raise ValueError(
                    "Unbalanced protected anchor JSON."
                )

        elif byte in (123, 125):

            raise ValueError(
                "JSON object mappings are not permitted."
            )

    if quoted or escaped or depth != 0:

        raise ValueError(
            "Incomplete protected anchor JSON structure."
        )


def _parse_integer(token):

    if len(token.lstrip("-")) > _MAX_INTEGER_DIGITS:

        raise ValueError(
            "Protected anchor integer token exceeds limit."
        )

    return int(token)


def _reject_number(token):

    raise ValueError(
        "Unsupported protected anchor numeric token."
    )


def _parse_json(payload, *, maximum, depth_limit):

    _check_json_structure(
        payload,
        maximum=maximum,
        depth_limit=depth_limit,
    )

    try:

        fields = json.loads(
            payload.decode("ascii"),
            parse_int=_parse_integer,
            parse_float=_reject_number,
            parse_constant=_reject_number,
        )

    except (
        TypeError,
        ValueError,
        UnicodeError,
        RecursionError,
        OverflowError,
    ) as exc:

        raise ValueError(
            "Invalid protected anchor JSON."
        ) from exc

    if _canonical_json(fields) != payload:

        raise ValueError(
            "Noncanonical protected anchor JSON."
        )

    return fields


def _decode_fields(payload):

    fields = _parse_json(
        payload,
        maximum=MAX_FRAME_BYTES,
        depth_limit=_MAX_WIRE_DEPTH,
    )

    if type(fields) is not list or len(fields) != 6:

        raise ValueError(
            "Invalid protected anchor wire record."
        )

    if type(fields[0]) is not str or fields[0] != _DOMAIN:

        raise ValueError(
            "Unsupported protected anchor wire domain."
        )

    _require_operation(fields[1])

    return fields


def _decode_hex(value, *, size=None, maximum=None):

    if type(value) is not str or not value:

        raise ValueError(
            "Expected canonical hexadecimal string."
        )

    if size is not None and len(value) != size * 2:

        raise ValueError(
            "Incorrect wire hexadecimal length."
        )

    if maximum is not None and len(value) > maximum * 2:

        raise ValueError(
            "Wire hexadecimal value exceeds limit."
        )

    if len(value) % 2:

        raise ValueError(
            "Incomplete wire hexadecimal byte."
        )

    try:

        decoded = bytes.fromhex(value)

    except ValueError as exc:

        raise ValueError(
            "Invalid wire hexadecimal encoding."
        ) from exc

    if decoded.hex() != value:

        raise ValueError(
            "Noncanonical wire hexadecimal encoding."
        )

    return decoded


def _encode_reference(reference):

    _require_reference(reference)

    return [
        reference.revision,
        reference.sha256,
    ]


def _decode_reference(fields):

    if type(fields) is not list or len(fields) != 2:

        raise ValueError(
            "Invalid wire root reference record."
        )

    revision, digest = fields

    if (
        type(revision) is not int
        or not 1 <= revision <= 9223372036854775807
    ):

        raise ValueError(
            "Invalid wire root revision."
        )

    _decode_hex(
        digest,
        size=32,
    )

    return root.ProtectedRootReference(
        revision=revision,
        sha256=digest,
    )


def _encode_state(state):

    _require_state(state)

    payload, digest = storage._encode_state(state)

    return [
        payload.hex(),
        digest,
    ]


def _decode_state(fields, identity):

    _require_identity(identity)

    if type(fields) is not list or len(fields) != 2:

        raise ValueError(
            "Invalid wire root state envelope."
        )

    encoded, digest = fields

    _decode_hex(digest, size=32)

    payload = _decode_hex(
        encoded,
        maximum=storage._MAX_STATE_BYTES,
    )

    # Inspect bounded canonical structure before invoking the
    # established state decoder. This also prevents uncontrolled
    # integer and recursion behavior in its JSON parser.

    state_fields = _parse_json(
        payload,
        maximum=storage._MAX_STATE_BYTES,
        depth_limit=_MAX_STATE_DEPTH,
    )

    if type(state_fields) is not list or len(state_fields) != 8:

        raise ValueError(
            "Invalid wire protected state record."
        )

    try:

        state = storage._decode_state(
            payload,
            digest,
            identity,
        )

    except (
        TypeError,
        ValueError,
        UnicodeError,
        RecursionError,
        OverflowError,
        IndexError,
        KeyError,
        AttributeError,
    ) as exc:

        raise ValueError(
            "Invalid wire protected state."
        ) from exc

    _require_state(state)

    if state.identity != identity:

        raise ValueError(
            "Wire protected state identity mismatch."
        )

    if storage._encode_state(state) != (payload, digest):

        raise ValueError(
            "Wire protected state roundtrip mismatch."
        )

    return state


def encode_request(request: AnchorWireRequest) -> bytes:

    if type(request) is not AnchorWireRequest:

        raise ValueError(
            "Expected canonical anchor wire request."
        )

    request.__post_init__()

    fields = [
        _DOMAIN,
        request.operation,
        request.session.hex(),
        request.challenge.hex(),
        (
            _encode_reference(request.expected)
            if request.expected is not None
            else None
        ),
        (
            _encode_state(request.replacement)
            if request.replacement is not None
            else None
        ),
    ]

    payload = _canonical_json(fields)

    _require_payload(
        payload,
        MAX_FRAME_BYTES,
    )

    return payload


def decode_request(
    payload: bytes,
    *,
    identity: root.ProtectedDeploymentIdentity,
) -> AnchorWireRequest:

    _require_identity(identity)

    fields = _decode_fields(payload)

    _, operation, session_hex, challenge_hex, expected, replacement = fields

    session = _decode_hex(
        session_hex,
        size=32,
    )

    challenge = _decode_hex(
        challenge_hex,
        size=32,
    )

    _validate_operation_fields(
        operation,
        session,
        challenge,
    )

    # Reject invalid operation fields before decoding an inner state.

    if operation in ("cas", "finish"):

        expected = _decode_reference(expected)

    elif expected is not None:

        raise ValueError(
            "Unexpected wire request reference."
        )

    if operation == "cas":

        replacement = _decode_state(
            replacement,
            identity,
        )

    elif replacement is not None:

        raise ValueError(
            "Unexpected wire replacement state."
        )

    request = AnchorWireRequest(
        operation=operation,
        session=session,
        challenge=challenge,
        expected=expected,
        replacement=replacement,
    )

    if encode_request(request) != payload:

        raise ValueError(
            "Noncanonical wire request roundtrip."
        )

    return request


def encode_response(response: AnchorWireResponse) -> bytes:

    if type(response) is not AnchorWireResponse:

        raise ValueError(
            "Expected canonical anchor wire response."
        )

    response.__post_init__()

    fields = [
        _DOMAIN,
        response.operation,
        response.session.hex(),
        response.challenge.hex(),
        _encode_state(response.state),
        response.signature.hex(),
    ]

    payload = _canonical_json(fields)

    _require_payload(
        payload,
        MAX_FRAME_BYTES,
    )

    return payload


def decode_response(
    payload: bytes,
    *,
    identity: root.ProtectedDeploymentIdentity,
) -> AnchorWireResponse:

    _require_identity(identity)

    fields = _decode_fields(payload)

    _, operation, session_hex, challenge_hex, state, signature_hex = fields

    session = _decode_hex(
        session_hex,
        size=32,
    )

    challenge = _decode_hex(
        challenge_hex,
        size=32,
    )

    _validate_operation_fields(
        operation,
        session,
        challenge,
    )

    signature = _decode_hex(
        signature_hex,
        size=64,
    )

    state = _decode_state(
        state,
        identity,
    )

    response = AnchorWireResponse(
        operation=operation,
        session=session,
        challenge=challenge,
        state=state,
        signature=signature,
    )

    if encode_response(response) != payload:

        raise ValueError(
            "Noncanonical wire response roundtrip."
        )

    return response


def encode_frame(payload: bytes) -> bytes:

    _require_payload(
        payload,
        MAX_FRAME_BYTES,
    )

    return (
        len(payload).to_bytes(4, "big")
        + payload
    )


def _read_exact(stream, size, *, allow_initial_eof=False):

    result = bytearray()

    while len(result) < size:

        remaining = size - len(result)

        chunk = stream.read(remaining)

        if type(chunk) is not bytes or len(chunk) > remaining:

            raise ValueError(
                "Invalid binary stream read result."
            )

        if not chunk:

            if allow_initial_eof and not result:

                return None

            raise ValueError(
                "Truncated protected anchor wire frame."
            )

        result.extend(chunk)

    return bytes(result)


def read_frame(stream: BinaryIO) -> bytes | None:

    """Read one bounded frame, or None at a clean initial EOF.

    This function does not own the stream and does not implement
    transport timeouts. A caller must discard a failed connection
    rather than attempt resynchronization after a malformed frame.
    """

    if not callable(getattr(stream, "read", None)):

        raise ValueError(
            "Expected readable binary stream."
        )

    header = _read_exact(
        stream,
        4,
        allow_initial_eof=True,
    )

    if header is None:

        return None

    size = int.from_bytes(
        header,
        "big",
    )

    if not 0 < size <= MAX_FRAME_BYTES:

        raise ValueError(
            "Invalid protected anchor wire frame size."
        )

    return _read_exact(
        stream,
        size,
    )
