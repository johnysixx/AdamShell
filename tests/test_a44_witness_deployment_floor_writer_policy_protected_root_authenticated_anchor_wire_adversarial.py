"""Adversarial canonical anchor wire decoder contracts.

Reject malformed, ambiguous and resource-amplifying inputs
without weakening canonical object-state boundaries.

These contracts concern serialization and framing only.
They do not establish transport peer authentication,
physical key isolation or independent durable fencing.
"""

import hashlib
import io
import unittest

import test_a44_witness_deployment_floor_writer_policy_protected_root_authenticated_anchor_wire_contract as wire_contract


class A44AdversarialAnchorWireContractTests(unittest.TestCase):

    def setUp(self):

        # Compose the existing fixture instead of inheriting its
        # tests or exposing a global unittest.TestCase alias.

        self.f = (
            wire_contract.A44CanonicalAnchorWireContractTests(
                "test_01_canonical_immutable_request"
            )
        )

        self.addCleanup(self.f.doCleanups)
        self.f.setUp()

        self.m = self.f.m
        self.initial = self.f.initial
        self.pending = self.f.pending
        self.identity = self.f.identity

    def request_bytes(self):

        return wire_contract.canonical(
            self.f.request_fields(self.f.request("cas"))
        )

    def response_bytes(self):

        return wire_contract.canonical(
            self.f.response_fields(
                self.f.response("cas", self.pending)
            )
        )

    def reject_both(self, payload):

        for decoder in (
            self.f.decode_request,
            self.f.decode_response,
        ):

            with self.assertRaises(ValueError):

                decoder(payload)

    def reject_state_payload(self, payload):

        state = [
            payload.hex(),
            hashlib.sha256(payload).hexdigest(),
        ]

        request = self.f.request_fields(
            self.f.request("cas")
        )

        request[5] = state

        with self.assertRaises(ValueError):

            self.f.decode_request(
                wire_contract.canonical(request)
            )

        response = self.f.response_fields(
            self.f.response("cas", self.pending)
        )

        response[4] = state

        with self.assertRaises(ValueError):

            self.f.decode_response(
                wire_contract.canonical(response)
            )

    def test_17_noncanonical_input_types(self):

        class BytesSubclass(bytes):
            pass

        for payload, decoder in (
            (
                self.request_bytes(),
                self.f.decode_request,
            ),
            (
                self.response_bytes(),
                self.f.decode_response,
            ),
        ):

            for invalid in (
                bytearray(payload),
                memoryview(payload),
                BytesSubclass(payload),
                payload.decode("ascii"),
                None,
                True,
                7,
                [],
                {},
            ):

                with self.assertRaises(ValueError):

                    decoder(invalid)

        with self.assertRaises(ValueError):

            self.m.encode_frame(
                BytesSubclass(b"canonical")
            )

    def test_18_extreme_json_nesting(self):

        depth = 10000

        nested_array = (
            b"[" * depth
            + b"0"
            + b"]" * depth
        )

        nested_object = (
            b'{"x":' * depth
            + b"0"
            + b"}" * depth
        )

        for payload in (
            nested_array,
            nested_object,
        ):

            self.assertLess(
                len(payload),
                wire_contract.MAX_FRAME_BYTES,
            )

            self.reject_both(payload)

    def test_19_extreme_integer_rejected(self):

        reference = self.initial.reference()

        fields = self.f.request_fields(
            self.f.request("cas")
        )

        raw = wire_contract.canonical(fields)

        original_reference = (
            wire_contract.canonical([
                reference.revision,
                reference.sha256,
            ])
        )

        self.assertEqual(
            raw.count(original_reference),
            1,
        )

        oversized_reference = (
            b"["
            + b"9" * 10000
            + b',"'
            + reference.sha256.encode("ascii")
            + b'"]'
        )

        altered = raw.replace(
            original_reference,
            oversized_reference,
            1,
        )

        self.assertLess(
            len(altered),
            wire_contract.MAX_FRAME_BYTES,
        )

        with self.assertRaises(ValueError):

            self.f.decode_request(altered)

        self.reject_both(b"9" * 10000)

    def test_20_nonstandard_numeric_tokens(self):

        fields = self.f.request_fields(
            self.f.request("cas")
        )

        raw = wire_contract.canonical(fields)

        reference = self.initial.reference()

        original = wire_contract.canonical([
            reference.revision,
            reference.sha256,
        ])

        self.assertEqual(raw.count(original), 1)

        for token in (
            b"NaN",
            b"Infinity",
            b"-Infinity",
            b"1e0",
            b"1.0",
            b"1e999999",
            b"-0",
            b"01",
        ):

            substituted = (
                b"["
                + token
                + b',"'
                + reference.sha256.encode("ascii")
                + b'"]'
            )

            altered = raw.replace(
                original,
                substituted,
                1,
            )

            with self.assertRaises(ValueError):

                self.f.decode_request(altered)

    def test_21_alternative_json_escapes(self):

        import json

        for raw, decoder in (
            (
                self.request_bytes(),
                self.f.decode_request,
            ),
            (
                self.response_bytes(),
                self.f.decode_response,
            ),
        ):

            self.assertEqual(
                raw.count(b'"cas"'),
                1,
            )

            escaped = raw.replace(
                b'"cas"',
                b'"\\u0063as"',
                1,
            )

            self.assertNotEqual(escaped, raw)

            self.assertEqual(
                json.loads(escaped),
                json.loads(raw),
            )

            with self.assertRaises(ValueError):

                decoder(escaped)

            escaped_slash = raw.replace(
                b"/v1",
                b"\\/v1",
                1,
            )

            self.assertNotEqual(
                escaped_slash,
                raw,
            )

            self.assertEqual(
                json.loads(escaped_slash),
                json.loads(raw),
            )

            with self.assertRaises(ValueError):

                decoder(escaped_slash)

    def test_22_request_response_confusion(self):

        for operation in (
            "hold",
            "read",
            "cas",
            "finish",
        ):

            request = self.m.encode_request(
                self.f.request(operation)
            )

            response = self.m.encode_response(
                self.f.response(operation)
            )

            with self.assertRaises(ValueError):

                self.f.decode_response(request)

            with self.assertRaises(ValueError):

                self.f.decode_request(response)

    def test_23_invalid_decoder_identity(self):

        for identity in (
            None,
            True,
            7,
            self.identity.deployment_id,
            self.initial,
            {},
            [],
        ):

            with self.assertRaises(ValueError):

                self.m.decode_request(
                    self.request_bytes(),
                    identity=identity,
                )

            with self.assertRaises(ValueError):

                self.m.decode_response(
                    self.response_bytes(),
                    identity=identity,
                )

        # Identity is required even when the request contains
        # neither a replacement state nor a reference.

        read = self.m.encode_request(
            self.f.request("read")
        )

        with self.assertRaises(ValueError):

            self.m.decode_request(
                read,
                identity=None,
            )

    def test_24_oversized_inner_state(self):

        maximum = wire_contract.storage._MAX_STATE_BYTES

        payload = b"x" * (maximum + 1)

        self.assertLess(
            len(payload.hex()),
            wire_contract.MAX_FRAME_BYTES,
        )

        self.reject_state_payload(payload)

    def test_25_malformed_inner_state(self):

        depth = 10000

        for payload in (
            b"",
            b"\xff",
            b"null",
            b"true",
            b"{}",
            b"[]",
            b"[",
            b"[" * depth + b"0" + b"]" * depth,
        ):

            self.reject_state_payload(payload)

    def test_26_noncanonical_object_types(self):

        class OperationSubclass(str):
            pass

        class NonceSubclass(bytes):
            pass

        class SignatureSubclass(bytes):
            pass

        for changes in (
            {"operation": OperationSubclass("read")},
            {"session": NonceSubclass(b"s" * 32)},
            {"challenge": NonceSubclass(b"c" * 32)},
        ):

            fields = {
                "operation": "read",
                "session": b"s" * 32,
                "challenge": b"c" * 32,
                "expected": None,
                "replacement": None,
            }

            fields.update(changes)

            with self.assertRaises(ValueError):

                self.m.AnchorWireRequest(**fields)

        with self.assertRaises(ValueError):

            self.f.response(
                signature=SignatureSubclass(b"g" * 64)
            )

        for state in (
            {},
            [],
            self.initial.reference(),
        ):

            with self.assertRaises(ValueError):

                self.f.response(state=state)

        with self.assertRaises(ValueError):

            self.f.request(
                "cas",
                expected={"revision": 1},
            )

        with self.assertRaises(ValueError):

            self.f.request(
                "cas",
                replacement={"revision": 2},
            )

    def test_27_invalid_stream_read_results(self):

        class InvalidStream:

            def __init__(self, value):

                self.value = value
                self.calls = 0

            def read(self, size):

                if type(size) is not int or size <= 0:
                    raise AssertionError("Invalid read size")

                self.calls += 1

                if self.calls != 1:
                    raise AssertionError(
                        "Invalid stream read was retried"
                    )

                return self.value

        for value in (
            None,
            True,
            4,
            "abcd",
            bytearray(b"abcd"),
            memoryview(b"abcd"),
            b"x" * 5,
        ):

            stream = InvalidStream(value)

            with self.assertRaises(ValueError):

                self.m.read_frame(stream)

            self.assertEqual(stream.calls, 1)

        class InvalidPayloadStream:

            def __init__(self, value):

                self.value = value
                self.calls = 0

            def read(self, size):

                self.calls += 1

                if self.calls == 1:

                    if size != 4:
                        raise AssertionError("Header read size")

                    return b"\x00\x00\x00\x02"

                if self.calls == 2:

                    if size != 2:
                        raise AssertionError("Payload read size")

                    return self.value

                raise AssertionError(
                    "Invalid payload read was retried"
                )

        for value in (
            None,
            True,
            "xx",
            bytearray(b"xx"),
            memoryview(b"xx"),
            b"xxx",
        ):

            stream = InvalidPayloadStream(value)

            with self.assertRaises(ValueError):

                self.m.read_frame(stream)

            self.assertEqual(stream.calls, 2)

    def test_28_truncation_and_frame_boundaries(self):

        payload = self.request_bytes()

        framed = self.m.encode_frame(payload)

        for end in (
            1,
            2,
            3,
            4,
            5,
            len(framed) - 1,
        ):

            with self.assertRaises(ValueError):

                self.m.read_frame(
                    io.BytesIO(framed[:end])
                )

        response = self.response_bytes()

        second = self.m.encode_frame(response)

        stream = io.BytesIO(
            framed
            + second
            + b"\x00\x00"
        )

        self.assertEqual(
            self.m.read_frame(stream),
            payload,
        )

        self.assertEqual(
            stream.tell(),
            len(framed),
        )

        self.assertEqual(
            self.m.read_frame(stream),
            response,
        )

        self.assertEqual(
            stream.tell(),
            len(framed) + len(second),
        )

        with self.assertRaises(ValueError):

            self.m.read_frame(stream)

        self.assertIsNone(
            self.m.read_frame(io.BytesIO())
        )


if __name__ == "__main__":

    unittest.main()
