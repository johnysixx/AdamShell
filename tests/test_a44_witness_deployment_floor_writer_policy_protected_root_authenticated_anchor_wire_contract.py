"""Canonical authenticated anchor wire protocol contracts.

Runtime state remains represented by canonical immutable objects.
Serialization is restricted to the transport boundary.

This codec contract does not assert peer authentication,
remote fencing, independent enrollment or signing-key isolation.
"""

import hashlib
import importlib
import io
import json
import unittest

from dataclasses import FrozenInstanceError, replace

import test_a44_witness_deployment_floor_writer_policy_protected_root_authenticated_anchor_provider_contract as base

from core.existence import (
    history_receipt_trust_checkpoint_protected_provisioning_witness_deployment_floor_writer_policy_protected_root_sqlite_storage
    as storage,
)


MODULE = (
    "core.existence."
    "history_receipt_trust_checkpoint_"
    "protected_provisioning_witness_deployment_floor_"
    "writer_policy_protected_root_authenticated_anchor_wire"
)

DOMAIN = "AdamShell/A44/protected-root-anchor-wire/v1"

MAX_FRAME_BYTES = 512 * 1024

SESSION = b"s" * 32
CHALLENGE = b"c" * 32
SIGNATURE = b"g" * 64


def canonical(value):

    return json.dumps(
        value,
        ensure_ascii=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("ascii")


def reference_fields(reference):

    return [
        reference.revision,
        reference.sha256,
    ]


def state_fields(state):

    payload, digest = storage._encode_state(state)

    return [
        payload.hex(),
        digest,
    ]


class A44CanonicalAnchorWireContractTests(unittest.TestCase):

    def setUp(self):

        try:

            self.m = importlib.import_module(MODULE)

        except ModuleNotFoundError as exc:

            if exc.name != MODULE:
                raise

            self.fail("WIRE_CODEC_NOT_IMPLEMENTED")

        self.f = (
            base.A44AuthenticatedAnchorProviderContractTests(
                "test_01_canonical_immutable_provider_configuration"
            )
        )

        self.addCleanup(self.f.doCleanups)
        self.f.setUp()

        self.initial = self.f.initial
        self.pending = self.f.pending
        self.identity = self.initial.identity

        self.assertEqual(
            self.f.backend.read(),
            self.initial,
        )

        self.addCleanup(self.assert_root_unchanged)


    def assert_root_unchanged(self):

        self.assertEqual(
            self.f.backend.read(),
            self.initial,
        )


    def request(self, operation="read", **changes):

        fields = {
            "operation": operation,
            "session": SESSION,
            "challenge": (
                SESSION if operation == "hold"
                else CHALLENGE
            ),
            "expected": (
                self.initial.reference()
                if operation in ("cas", "finish")
                else None
            ),
            "replacement": (
                self.pending
                if operation == "cas"
                else None
            ),
        }

        fields.update(changes)

        return self.m.AnchorWireRequest(**fields)


    def request_fields(self, request):

        return [
            DOMAIN,
            request.operation,
            request.session.hex(),
            request.challenge.hex(),
            (
                reference_fields(request.expected)
                if request.expected is not None
                else None
            ),
            (
                state_fields(request.replacement)
                if request.replacement is not None
                else None
            ),
        ]


    def response(self, operation="read", state=None, **changes):

        if state is None:
            state = self.initial

        fields = {
            "operation": operation,
            "session": SESSION,
            "challenge": (
                SESSION if operation == "hold"
                else CHALLENGE
            ),
            "state": state,
            "signature": SIGNATURE,
        }

        fields.update(changes)

        return self.m.AnchorWireResponse(**fields)


    def response_fields(self, response):

        return [
            DOMAIN,
            response.operation,
            response.session.hex(),
            response.challenge.hex(),
            state_fields(response.state),
            response.signature.hex(),
        ]


    def decode_request(self, raw):

        return self.m.decode_request(
            raw,
            identity=self.identity,
        )


    def decode_response(self, raw):

        return self.m.decode_response(
            raw,
            identity=self.identity,
        )


    def request_roundtrip(self, request):

        encoded = self.m.encode_request(request)

        self.assertIs(type(encoded), bytes)

        self.assertEqual(
            encoded,
            canonical(self.request_fields(request)),
        )

        reconstructed = self.decode_request(encoded)

        self.assertIs(
            type(reconstructed),
            self.m.AnchorWireRequest,
        )

        self.assertIsNot(reconstructed, request)
        self.assertEqual(reconstructed, request)

        self.assertEqual(
            self.m.encode_request(reconstructed),
            encoded,
        )

        return reconstructed


    def response_roundtrip(self, response):

        encoded = self.m.encode_response(response)

        self.assertIs(type(encoded), bytes)

        self.assertEqual(
            encoded,
            canonical(self.response_fields(response)),
        )

        reconstructed = self.decode_response(encoded)

        self.assertIs(
            type(reconstructed),
            self.m.AnchorWireResponse,
        )

        self.assertIsNot(reconstructed, response)
        self.assertEqual(reconstructed, response)

        self.assertEqual(
            reconstructed.state.reference(),
            response.state.reference(),
        )

        self.assertEqual(
            self.m.encode_response(reconstructed),
            encoded,
        )

        return reconstructed


    def test_01_canonical_immutable_request(self):

        request = self.request()

        self.assertIs(
            type(request),
            self.m.AnchorWireRequest,
        )

        self.assertFalse(hasattr(request, "__dict__"))

        with self.assertRaises(FrozenInstanceError):

            request.operation = "cas"

        with self.assertRaises(ValueError):

            self.m.encode_request(
                self.request_fields(request)
            )


    def test_02_hold_request_roundtrip(self):

        request = self.request_roundtrip(
            self.request("hold")
        )

        self.assertEqual(
            request.session,
            request.challenge,
        )

        self.assertIsNone(request.expected)
        self.assertIsNone(request.replacement)


    def test_03_read_request_roundtrip(self):

        request = self.request_roundtrip(
            self.request("read")
        )

        self.assertEqual(
            request.challenge,
            CHALLENGE,
        )

        self.assertIsNone(request.expected)
        self.assertIsNone(request.replacement)


    def test_04_cas_request_roundtrip(self):

        request = self.request_roundtrip(
            self.request("cas")
        )

        self.assertEqual(
            request.expected,
            self.initial.reference(),
        )

        self.assertIsNot(
            request.replacement,
            self.pending,
        )

        self.assertEqual(
            request.replacement,
            self.pending,
        )

        self.assertIsNotNone(
            request.replacement.durable_state.prepared
        )


    def test_05_finish_request_roundtrip(self):

        request = self.request_roundtrip(
            self.request(
                "finish",
                expected=self.pending.reference(),
            )
        )

        self.assertEqual(
            request.expected,
            self.pending.reference(),
        )

        self.assertIsNone(request.replacement)


    def test_06_stable_response_roundtrip(self):

        for operation in ("hold", "read", "finish"):

            response = self.response_roundtrip(
                self.response(operation)
            )

            self.assertEqual(
                response.state,
                self.initial,
            )

            self.assertIsNone(
                response.state.durable_state.prepared
            )

            self.assertIs(type(response.signature), bytes)
            self.assertEqual(response.signature, SIGNATURE)


    def test_07_prepared_response_roundtrip(self):

        response = self.response_roundtrip(
            self.response(
                "cas",
                state=self.pending,
            )
        )

        self.assertEqual(
            response.state,
            self.pending,
        )

        self.assertIsNotNone(
            response.state.durable_state.prepared
        )

        self.assertFalse(hasattr(response, "__dict__"))

        with self.assertRaises(FrozenInstanceError):

            response.signature = b"x" * 64


    def test_08_unknown_protocol_version(self):

        for fields, decode in (
            (
                self.request_fields(self.request()),
                self.decode_request,
            ),
            (
                self.response_fields(self.response()),
                self.decode_response,
            ),
        ):

            fields[0] = DOMAIN.replace("/v1", "/v2")

            with self.assertRaises(ValueError):

                decode(canonical(fields))


    def test_09_unknown_operation(self):

        for operation in (
            "",
            "READ",
            "provision",
            "execute",
            "unknown",
            None,
            True,
            7,
        ):

            fields = self.request_fields(self.request())
            fields[1] = operation

            with self.assertRaises(ValueError):

                self.decode_request(canonical(fields))

            fields = self.response_fields(self.response())
            fields[1] = operation

            with self.assertRaises(ValueError):

                self.decode_response(canonical(fields))


    def test_10_invalid_message_shape(self):

        for fields, decode in (
            (
                self.request_fields(self.request()),
                self.decode_request,
            ),
            (
                self.response_fields(self.response()),
                self.decode_response,
            ),
        ):

            invalid = (
                None,
                True,
                1,
                "",
                {},
                {"operation": "read"},
                [],
                fields[:-1],
                fields + [None],
            )

            for value in invalid:

                with self.assertRaises(ValueError):

                    decode(canonical(value))


    def test_11_noncanonical_json_rejected(self):

        for fields, decode in (
            (
                self.request_fields(self.request()),
                self.decode_request,
            ),
            (
                self.response_fields(self.response()),
                self.decode_response,
            ),
        ):

            raw = canonical(fields)

            invalid = (
                b"",
                b" " + raw,
                raw + b"\n",
                raw + b" ",
                b"\xef\xbb\xbf" + raw,
                raw[:-1],
                raw + b"null",
                b"\xff",
                json.dumps(fields).encode("ascii"),
            )

            for payload in invalid:

                self.assertNotEqual(payload, raw)

                with self.assertRaises(ValueError):

                    decode(payload)


    def test_12_invalid_session_and_challenge(self):

        invalid = (
            None,
            True,
            32,
            [],
            "",
            "00" * 31,
            "00" * 33,
            "GG" * 32,
            "AB" * 32,
            "00 " * 32,
        )

        for position in (2, 3):

            for value in invalid:

                fields = self.request_fields(
                    self.request()
                )

                fields[position] = value

                with self.assertRaises(ValueError):

                    self.decode_request(canonical(fields))

                fields = self.response_fields(
                    self.response()
                )

                fields[position] = value

                with self.assertRaises(ValueError):

                    self.decode_response(canonical(fields))

        for field in ("session", "challenge"):

            for value in (
                bytearray(32),
                memoryview(bytes(32)),
                "s" * 32,
                b"x" * 31,
                b"x" * 33,
            ):

                with self.assertRaises(ValueError):

                    self.request(**{field: value})


    def test_13_operation_field_combinations(self):

        cases = (
            ("hold", {"challenge": CHALLENGE}),
            ("hold", {"expected": self.initial.reference()}),
            ("hold", {"replacement": self.pending}),
            ("read", {"expected": self.initial.reference()}),
            ("read", {"replacement": self.pending}),
            ("cas", {"expected": None}),
            ("cas", {"replacement": None}),
            ("finish", {"expected": None}),
            ("finish", {"replacement": self.pending}),
        )

        for operation, changes in cases:

            with self.assertRaises(ValueError):

                self.request(operation, **changes)

            fields = self.request_fields(
                self.request(operation)
            )

            if "challenge" in changes:

                fields[3] = changes["challenge"].hex()

            if "expected" in changes:

                value = changes["expected"]

                fields[4] = (
                    reference_fields(value)
                    if value is not None
                    else None
                )

            if "replacement" in changes:

                value = changes["replacement"]

                fields[5] = (
                    state_fields(value)
                    if value is not None
                    else None
                )

            with self.assertRaises(ValueError):

                self.decode_request(canonical(fields))

        with self.assertRaises(ValueError):

            self.response(
                "hold",
                challenge=CHALLENGE,
            )


    def test_14_invalid_and_foreign_state(self):

        request = self.request("cas")

        for transform in (
            lambda state: None,
            lambda state: [],
            lambda state: state + [None],
            lambda state: ["GG", state[1]],
            lambda state: [state[0].upper(), state[1]],
            lambda state: [state[0], "z" * 64],
        ):

            fields = self.request_fields(request)
            fields[5] = transform(fields[5])

            with self.assertRaises(ValueError):

                self.decode_request(canonical(fields))

        for invalid_reference in (
            [True, self.initial.reference().sha256],
            [0, self.initial.reference().sha256],
            ["1", self.initial.reference().sha256],
            [1, "z" * 64],
            [1],
            [1, self.initial.reference().sha256, None],
        ):

            fields = self.request_fields(request)
            fields[4] = invalid_reference

            with self.assertRaises(ValueError):

                self.decode_request(canonical(fields))

        foreign_nonce = bytes([
            self.identity.provisioning_nonce[0] ^ 1
        ]) + self.identity.provisioning_nonce[1:]

        foreign_identity = replace(
            self.identity,
            provisioning_nonce=foreign_nonce,
        )

        foreign_state = replace(
            self.pending,
            identity=foreign_identity,
        )

        fields = self.request_fields(request)
        fields[5] = state_fields(foreign_state)

        with self.assertRaises(ValueError):

            self.decode_request(canonical(fields))

        fields = self.response_fields(
            self.response("cas", self.pending)
        )

        fields[4] = state_fields(foreign_state)

        with self.assertRaises(ValueError):

            self.decode_response(canonical(fields))

        payload, _ = storage._encode_state(
            self.pending
        )

        noncanonical = payload + b" "

        fields = self.request_fields(request)

        fields[5] = [
            noncanonical.hex(),
            hashlib.sha256(noncanonical).hexdigest(),
        ]

        with self.assertRaises(ValueError):

            self.decode_request(canonical(fields))


    def test_15_invalid_signature_encoding(self):

        for signature in (
            None,
            True,
            [],
            "",
            "00" * 63,
            "00" * 65,
            "GG" * 64,
            "AB" * 64,
            "00 " * 64,
        ):

            fields = self.response_fields(
                self.response()
            )

            fields[5] = signature

            with self.assertRaises(ValueError):

                self.decode_response(canonical(fields))

        for signature in (
            bytearray(64),
            memoryview(bytes(64)),
            b"x" * 63,
            b"x" * 65,
        ):

            with self.assertRaises(ValueError):

                self.response(signature=signature)


    def test_16_bounded_binary_framing(self):

        self.assertEqual(
            self.m.MAX_FRAME_BYTES,
            MAX_FRAME_BYTES,
        )

        raw = self.m.encode_request(
            self.request("cas")
        )

        framed = self.m.encode_frame(raw)

        self.assertEqual(
            framed,
            len(raw).to_bytes(4, "big") + raw,
        )

        stream = io.BytesIO(framed + framed)

        self.assertEqual(self.m.read_frame(stream), raw)
        self.assertEqual(self.m.read_frame(stream), raw)

        self.assertIsNone(self.m.read_frame(stream))

        class FragmentedStream(io.BytesIO):

            def read(self, size=-1):

                if size < 0:
                    raise AssertionError("Unbounded read")

                return super().read(min(size, 3))

        self.assertEqual(
            self.m.read_frame(
                FragmentedStream(framed)
            ),
            raw,
        )

        maximum = b"x" * MAX_FRAME_BYTES

        self.assertEqual(
            self.m.read_frame(
                io.BytesIO(
                    self.m.encode_frame(maximum)
                )
            ),
            maximum,
        )

        for invalid in (
            b"",
            bytearray(b"x"),
            memoryview(b"x"),
            b"x" * (MAX_FRAME_BYTES + 1),
        ):

            with self.assertRaises(ValueError):

                self.m.encode_frame(invalid)

        for invalid in (
            b"\x00",
            b"\x00\x00\x00",
            b"\x00\x00\x00\x00",
            (MAX_FRAME_BYTES + 1).to_bytes(4, "big"),
            (0xffffffff).to_bytes(4, "big"),
            framed[:-1],
        ):

            with self.assertRaises(ValueError):

                self.m.read_frame(io.BytesIO(invalid))

        class HeaderOnly(io.BytesIO):

            def __init__(self):

                super().__init__(
                    (MAX_FRAME_BYTES + 1).to_bytes(
                        4, "big"
                    )
                )

                self.read_calls = 0

            def read(self, size=-1):

                self.read_calls += 1

                if self.read_calls != 1:
                    raise AssertionError(
                        "Oversized payload must not be read"
                    )

                if size != 4:
                    raise AssertionError(
                        "Expected bounded header read"
                    )

                return super().read(size)

        oversized = HeaderOnly()

        with self.assertRaises(ValueError):

            self.m.read_frame(oversized)

        self.assertEqual(oversized.read_calls, 1)

        with self.assertRaises(ValueError):

            self.decode_request(maximum + b"x")

        with self.assertRaises(ValueError):

            self.decode_response(maximum + b"x")


if __name__ == "__main__":

    unittest.main()
