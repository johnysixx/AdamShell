"""Interactive authenticated anchor server lifecycle contracts.

One connection owns at most one provider session.

FINISH does not release the provider context. RELEASED may
be emitted only after successful provider context cleanup.

The control acknowledgement is not a signed provider reply.
These tests establish dispatcher behavior, not independent
transport authentication or operating-system key isolation.
"""

import hashlib
import importlib
import io
import json
import secrets
import sqlite3
import unittest

from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
)

import test_a44_witness_deployment_floor_writer_policy_protected_root_authenticated_anchor_provider_contract as base

from core.existence import (
    history_receipt_trust_checkpoint_protected_provisioning_witness_deployment_floor_writer_policy_protected_root_authenticated_anchor_wire
    as wire,
)

from core.existence import (
    history_receipt_trust_checkpoint_protected_provisioning_witness_deployment_floor_writer_policy_protected_root_authenticated_anchor_provider
    as provider_module,
)

from core.existence import (
    history_receipt_trust_checkpoint_protected_provisioning_witness_deployment_floor_writer_policy_protected_root_authenticated_anchor_client
    as client_module,
)

from core.existence import (
    history_receipt_trust_checkpoint_protected_provisioning_witness_deployment_floor_writer_policy_protected_root_anchor_enrollment
    as enrollment_module,
)

from core.existence import (
    history_receipt_trust_checkpoint_protected_provisioning_witness_deployment_floor_writer_policy_protected_root_sqlite_reference
    as sqlite_root,
)


MODULE = (
    "core.existence."
    "history_receipt_trust_checkpoint_"
    "protected_provisioning_witness_deployment_floor_"
    "writer_policy_protected_root_authenticated_anchor_transport_server"
)

CONTROL_DOMAIN = (
    "AdamShell/A44/protected-root-anchor-control/v1"
)


def canonical(fields):

    return json.dumps(
        fields,
        ensure_ascii=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("ascii")


class SyntheticTransportWriteFailure(OSError):

    pass


class VerificationOnlyProvider:

    def hold(self, **kwargs):

        raise AssertionError("Unexpected local HOLD")

    def read(self, **kwargs):

        raise AssertionError("Unexpected local READ")

    def compare_and_set(self, **kwargs):

        raise AssertionError("Unexpected local CAS")

    def finish(self, **kwargs):

        raise AssertionError("Unexpected local FINISH")


class ObservedOutput(io.BytesIO):

    """Capture provider lifecycle at actual output boundaries."""

    def __init__(self, fixture, fail_on=None, failure=None):

        super().__init__()

        self.fixture = fixture
        self.fail_on = fail_on
        self.failure = failure

        self.pending = bytearray()
        self.observations = []
        self.payloads = []
        self.flush_count = 0

    def write(self, data):

        if type(data) is not bytes:

            raise AssertionError(
                "Expected immutable output bytes."
            )

        self.pending.extend(data)

        while len(self.pending) >= 4:

            size = int.from_bytes(
                self.pending[:4],
                "big",
            )

            if not 0 < size <= wire.MAX_FRAME_BYTES:

                raise AssertionError(
                    "Invalid server output frame."
                )

            if len(self.pending) < size + 4:

                break

            payload = bytes(
                self.pending[4:size + 4]
            )

            del self.pending[:size + 4]

            self.observe(payload)

        return super().write(data)

    def flush(self):

        self.flush_count += 1

        return super().flush()

    def observe(self, payload):

        fields = json.loads(
            payload.decode("ascii")
        )

        operation = fields[1]

        if operation == self.fail_on:

            raise self.failure

        f = self.fixture

        owners = (
            provider_module._active_provider_owners()
        )

        leases = sqlite_root._active_leases()

        record = (
            operation,
            f.provider._held.phase,
            bool(owners),
            bool(leases),
        )

        self.observations.append(record)
        self.payloads.append(payload)


class A44AnchorTransportServerContractTests(unittest.TestCase):

    def setUp(self):

        try:

            self.m = importlib.import_module(MODULE)

        except ModuleNotFoundError as exc:

            if exc.name != MODULE:
                raise

            self.fail(
                "TRANSPORT_SERVER_NOT_IMPLEMENTED"
            )

        self.make_fixture()

    def make_fixture(self):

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
        self.backend = self.f.backend

        self.signer = Ed25519PrivateKey.generate()

        self.enrollment = (
            enrollment_module.PinnedProtectedRootAnchorEnrollment(
                identity=self.identity,
                anchor_id="a44-transport-server-contract",
                anchor_public_key=(
                    self.signer.public_key().public_bytes_raw()
                ),
                enrollment_epoch=1,
            )
        )

        self.provider = (
            provider_module.AuthenticatedProtectedRootAnchorProvider.from_backend(
                backend=self.backend,
                enrollment=self.enrollment,
                signer=self.signer,
            )
        )

        self.client = (
            client_module.AuthenticatedProtectedRootAnchorClient.from_provider(
                provider=VerificationOnlyProvider(),
                enrollment=self.enrollment,
            )
        )

        self.session = secrets.token_bytes(32)

        self.read_challenge = secrets.token_bytes(32)
        self.cas_challenge = secrets.token_bytes(32)
        self.finish_challenge = secrets.token_bytes(32)

        self.assertEqual(
            len({
                self.session,
                self.read_challenge,
                self.cas_challenge,
                self.finish_challenge,
            }),
            4,
        )

        self.assertEqual(
            self.backend.read(),
            self.initial,
        )

        self.assertEqual(
            self.session_history(),
            (),
        )

        self.assert_clean()

    def request(
        self,
        operation,
        *,
        session=None,
        expected=None,
        replacement=None,
    ):

        if session is None:
            session = self.session

        challenge = {
            "hold": session,
            "read": self.read_challenge,
            "cas": self.cas_challenge,
            "finish": self.finish_challenge,
        }[operation]

        if operation == "cas":

            if expected is None:
                expected = self.initial.reference()

            if replacement is None:
                replacement = self.pending

        elif operation == "finish":

            if expected is None:
                expected = self.pending.reference()

        request = wire.AnchorWireRequest(
            operation=operation,
            session=session,
            challenge=challenge,
            expected=expected,
            replacement=replacement,
        )

        return wire.encode_frame(
            wire.encode_request(request)
        )

    def control(self, operation, session=None):

        if session is None:
            session = self.session

        return wire.encode_frame(
            canonical([
                CONTROL_DOMAIN,
                operation,
                session.hex(),
            ])
        )

    def hold(self):

        return self.request("hold")

    def read(self):

        return self.request("read")

    def cas(self):

        return self.request("cas")

    def finish(self):

        return self.request("finish")

    def release(self):

        return self.control("release")

    def serve(self, *frames, output=None):

        if output is None:

            output = ObservedOutput(self)

        self.output = output

        reader = io.BytesIO(
            b"".join(frames)
        )

        self.m.serve_anchor_session(
            provider=self.provider,
            identity=self.identity,
            reader=reader,
            writer=output,
        )

        self.assertFalse(reader.closed)
        self.assertFalse(output.closed)

        self.assertEqual(
            output.pending,
            b"",
        )

        return output

    def assert_clean(self):

        held = self.provider._held

        self.assertEqual(held.phase, "idle")
        self.assertIsNone(held.owner)
        self.assertIsNone(held.session)
        self.assertIsNone(held.reference)
        self.assertFalse(held.challenges)
        self.assertFalse(held.poisoned)

        self.assertFalse(
            provider_module._active_provider_owners()
        )

        self.assertFalse(
            sqlite_root._active_leases()
        )

    def session_history(self):

        database = Path(
            self.backend._storage.path
        ).resolve()

        connection = sqlite3.connect(
            database.as_uri() + "?mode=ro",
            uri=True,
        )

        try:

            return tuple(
                row[0]
                for row in connection.execute(
                    "SELECT session "
                    "FROM consumed_sessions "
                    "ORDER BY session"
                )
            )

        finally:

            connection.close()

    def assert_persistent(self, state, consumed=True):

        self.assert_clean()

        self.assertEqual(
            self.backend.read(),
            state,
        )

        self.assertEqual(
            self.session_history(),
            (self.session,) if consumed else (),
        )

    def operations(self):

        return [
            row[0]
            for row in self.output.observations
        ]

    def verify_signed_response(
        self,
        payload,
        operation,
        expected_state,
    ):

        response = wire.decode_response(
            payload,
            identity=self.identity,
        )

        challenge = {
            "hold": self.session,
            "read": self.read_challenge,
            "cas": self.cas_challenge,
            "finish": self.finish_challenge,
        }[operation]

        self.assertEqual(
            response.operation,
            operation,
        )

        self.assertEqual(
            response.session,
            self.session,
        )

        self.assertEqual(
            response.challenge,
            challenge,
        )

        expected = None
        replacement = None

        if operation == "cas":

            expected = self.initial.reference()
            replacement = self.pending.reference()

        elif operation == "finish":

            expected = expected_state.reference()

        state, reference = self.client._verify_response(
            (response.state, response.signature),
            operation=operation,
            session=self.session,
            challenge=challenge,
            expected=expected,
            replacement=replacement,
        )

        self.assertEqual(
            state,
            expected_state,
        )

        self.assertEqual(
            reference,
            expected_state.reference(),
        )

    def test_01_complete_authenticated_lifecycle(self):

        output = self.serve(
            self.hold(),
            self.read(),
            self.cas(),
            self.finish(),
            self.release(),
        )

        self.assertEqual(
            self.operations(),
            ["hold", "read", "cas", "finish", "released"],
        )

        stream = io.BytesIO(
            output.getvalue()
        )

        for operation, state in (
            ("hold", self.initial),
            ("read", self.initial),
            ("cas", self.pending),
            ("finish", self.pending),
        ):

            payload = wire.read_frame(stream)

            self.assertIsNotNone(payload)

            self.verify_signed_response(
                payload,
                operation,
                state,
            )

        self.assertEqual(
            wire.read_frame(stream),
            canonical([
                CONTROL_DOMAIN,
                "released",
                self.session.hex(),
            ]),
        )

        self.assertIsNone(
            wire.read_frame(stream)
        )

        self.assertGreaterEqual(
            output.flush_count,
            5,
        )

        self.assert_persistent(self.pending)

    def test_02_fence_held_during_finish_output(self):

        self.serve(
            self.hold(),
            self.cas(),
            self.finish(),
            self.release(),
        )

        observations = {
            row[0]: row[1:]
            for row in self.output.observations
        }

        for operation in ("hold", "cas", "finish"):

            phase, ownership, lease = (
                observations[operation]
            )

            self.assertNotEqual(phase, "idle")
            self.assertTrue(ownership)
            self.assertTrue(lease)

        self.assert_persistent(self.pending)

    def test_03_released_only_after_cleanup(self):

        self.serve(
            self.hold(),
            self.cas(),
            self.finish(),
            self.release(),
        )

        self.assertEqual(
            self.output.observations[-1],
            ("released", "idle", False, False),
        )

        self.assert_persistent(self.pending)

    def test_04_read_without_hold_rejected(self):

        with self.assertRaises(ValueError):

            self.serve(self.read())

        self.assertEqual(
            self.operations(),
            [],
        )

        self.assert_persistent(
            self.initial,
            consumed=False,
        )

    def test_05_duplicate_hold_rejected(self):

        with self.assertRaises(ValueError):

            self.serve(
                self.hold(),
                self.hold(),
            )

        self.assertEqual(
            self.operations(),
            ["hold"],
        )

        self.assert_persistent(self.initial)

    def test_06_foreign_session_rejected(self):

        foreign = bytes([
            self.session[0] ^ 1
        ]) + self.session[1:]

        with self.assertRaises(ValueError):

            self.serve(
                self.hold(),
                self.request(
                    "cas",
                    session=foreign,
                ),
            )

        self.assertEqual(
            self.operations(),
            ["hold"],
        )

        self.assert_persistent(self.initial)

    def test_07_release_before_finish_rejected(self):

        with self.assertRaises(ValueError):

            self.serve(
                self.hold(),
                self.release(),
            )

        self.assertEqual(
            self.operations(),
            ["hold"],
        )

        self.assert_persistent(self.initial)

    def test_08_operation_after_finish_rejected(self):

        with self.assertRaises(ValueError):

            self.serve(
                self.hold(),
                self.cas(),
                self.finish(),
                self.read(),
            )

        self.assertEqual(
            self.operations(),
            ["hold", "cas", "finish"],
        )

        self.assert_persistent(self.pending)

    def test_09_disconnect_before_finish(self):

        with self.assertRaises(ValueError):

            self.serve(
                self.hold(),
                self.read(),
            )

        self.assertEqual(
            self.operations(),
            ["hold", "read"],
        )

        self.assert_persistent(self.initial)

    def test_10_disconnect_after_cas_preserves_commit(self):

        with self.assertRaises(ValueError):

            self.serve(
                self.hold(),
                self.cas(),
            )

        self.assertEqual(
            self.operations(),
            ["hold", "cas"],
        )

        self.assert_persistent(self.pending)

    def test_11_malformed_frame_aborts_session(self):

        malformed = (
            wire.MAX_FRAME_BYTES + 1
        ).to_bytes(4, "big")

        with self.assertRaises(ValueError):

            self.serve(
                self.hold(),
                malformed,
            )

        self.assertEqual(
            self.operations(),
            ["hold"],
        )

        self.assert_persistent(self.initial)

    def test_12_cas_output_failure_preserves_commit(self):

        failure = SyntheticTransportWriteFailure(
            "Injected CAS output failure."
        )

        output = ObservedOutput(
            self,
            fail_on="cas",
            failure=failure,
        )

        with self.assertRaises(
            SyntheticTransportWriteFailure
        ) as caught:

            self.serve(
                self.hold(),
                self.cas(),
                self.finish(),
                self.release(),
                output=output,
            )

        self.assertIs(
            caught.exception,
            failure,
        )

        self.assertEqual(
            self.operations(),
            ["hold"],
        )

        self.assert_persistent(self.pending)


if __name__ == "__main__":

    unittest.main()
