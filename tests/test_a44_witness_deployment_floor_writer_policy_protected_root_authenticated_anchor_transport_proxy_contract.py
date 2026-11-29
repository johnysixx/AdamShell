"""Interactive protected anchor transport proxy contracts.

The proxy owns the connection context for one provider session.
It transports canonical signed envelopes but does not replace
the authenticated anchor client's cryptographic verification.

The connection must be discarded on protocol or I/O failure.
An ambiguous CAS result must never trigger an automatic retry.

Scripted transcripts test client-side lifecycle behavior only.
They do not establish live remote fencing or peer authentication.
"""

import importlib
import io
import secrets
import unittest

from dataclasses import replace

import test_a44_witness_deployment_floor_writer_policy_protected_root_authenticated_anchor_transport_server_contract as base


wire = base.wire

MODULE = (
    "core.existence."
    "history_receipt_trust_checkpoint_"
    "protected_provisioning_witness_deployment_floor_"
    "writer_policy_protected_root_authenticated_anchor_transport_proxy"
)


class InjectedBodyFailure(RuntimeError):

    pass


class RecordedConnection:

    """A deterministic connection context with scripted replies."""

    def __init__(self, payloads, *, suppress=False):

        self.reader = io.BytesIO(
            b"".join(
                wire.encode_frame(payload)
                for payload in payloads
            )
        )

        self.writer = io.BytesIO()

        self.suppress = suppress

        self.enters = 0
        self.exits = 0

        self.exit_type = None
        self.exit_exception = None
        self.sent = None

    def __enter__(self):

        self.enters += 1

        if self.enters != 1:

            raise AssertionError(
                "Connection context reused."
            )

        return self.reader, self.writer

    def __exit__(self, exc_type, exc, tb):

        self.exits += 1

        if self.exits != 1:

            raise AssertionError(
                "Connection context exited more than once."
            )

        self.exit_type = exc_type
        self.exit_exception = exc

        try:

            self.sent = self.writer.getvalue()

        finally:

            self.reader.close()
            self.writer.close()

        return self.suppress


class RecordedConnectionFactory:

    def __init__(self, *connections):

        self.connections = list(connections)
        self.calls = 0

    def __call__(self):

        self.calls += 1

        if self.calls > len(self.connections):

            raise AssertionError(
                "Unexpected connection retry."
            )

        return self.connections[self.calls - 1]


class A44AnchorTransportProxyContractTests(unittest.TestCase):

    def setUp(self):

        try:

            self.m = importlib.import_module(MODULE)

        except ModuleNotFoundError as exc:

            if exc.name != MODULE:
                raise

            self.fail(
                "TRANSPORT_PROXY_NOT_IMPLEMENTED"
            )

        self.make_fixture()

    def make_fixture(self):

        self.f = (
            base.A44AnchorTransportServerContractTests(
                "test_01_complete_authenticated_lifecycle"
            )
        )

        self.addCleanup(self.f.doCleanups)

        self.f.setUp()

        self.initial = self.f.initial
        self.pending = self.f.pending
        self.identity = self.f.identity
        self.session = self.f.session

        output = self.f.serve(
            self.f.hold(),
            self.f.read(),
            self.f.cas(),
            self.f.finish(),
            self.f.release(),
        )

        self.responses = tuple(output.payloads)

        self.assertEqual(
            len(self.responses),
            5,
        )

        self.f.assert_persistent(self.pending)

        for index, operation, state in (
            (0, "hold", self.initial),
            (1, "read", self.initial),
            (2, "cas", self.pending),
            (3, "finish", self.pending),
        ):

            self.f.verify_signed_response(
                self.responses[index],
                operation,
                state,
            )

    def make_proxy(self, *connections):

        factory = RecordedConnectionFactory(
            *connections
        )

        proxy = (
            self.m.ProtectedRootAnchorTransportProxy
            .from_connection_factory(
                identity=self.identity,
                connection_factory=factory,
            )
        )

        return proxy, factory

    def setup_proxy(self, payloads=None, *, suppress=False):

        if payloads is None:
            payloads = self.responses

        connection = RecordedConnection(
            payloads,
            suppress=suppress,
        )

        proxy, factory = self.make_proxy(
            connection
        )

        return proxy, factory, connection

    def read(self, proxy, session=None):

        return proxy.read(
            session=(
                self.session
                if session is None
                else session
            ),
            challenge=self.f.read_challenge,
        )

    def cas(self, proxy):

        return proxy.compare_and_set(
            session=self.session,
            challenge=self.f.cas_challenge,
            expected=self.initial.reference(),
            replacement=self.pending,
        )

    def finish(self, proxy):

        return proxy.finish(
            session=self.session,
            challenge=self.f.finish_challenge,
            expected=self.pending.reference(),
        )

    def assert_reply(self, result, index):

        envelope = wire.decode_response(
            self.responses[index],
            identity=self.identity,
        )

        self.assertIs(type(result), tuple)

        self.assertEqual(
            result,
            (envelope.state, envelope.signature),
        )

    def sent_payloads(self, connection):

        self.assertIsNotNone(connection.sent)

        reader = io.BytesIO(connection.sent)

        result = []

        while True:

            payload = wire.read_frame(reader)

            if payload is None:
                break

            result.append(payload)

        return result

    def assert_sent(self, connection, *frames):

        self.assertEqual(
            connection.sent,
            b"".join(frames),
        )

    def assert_closed(self, connection, factory, calls=1):

        self.assertEqual(factory.calls, calls)

        self.assertEqual(connection.enters, 1)
        self.assertEqual(connection.exits, 1)

        self.assertTrue(connection.reader.closed)
        self.assertTrue(connection.writer.closed)

    def foreign_session(self):

        return bytes([
            self.session[0] ^ 1
        ]) + self.session[1:]

    def mutate_response(self, index, **changes):

        response = wire.decode_response(
            self.responses[index],
            identity=self.identity,
        )

        payloads = list(self.responses)

        payloads[index] = wire.encode_response(
            replace(response, **changes)
        )

        return payloads

    def run_operations(self, proxy):

        self.assert_reply(self.read(proxy), 1)
        self.assert_reply(self.cas(proxy), 2)
        self.assert_reply(self.finish(proxy), 3)

    def test_01_complete_proxy_lifecycle(self):

        proxy, factory, connection = self.setup_proxy()

        self.assertEqual(factory.calls, 0)

        with proxy.hold(
            session=self.session
        ) as held:

            self.assert_reply(held, 0)

            self.assertEqual(connection.enters, 1)
            self.assertEqual(connection.exits, 0)

            self.run_operations(proxy)

            self.assertEqual(connection.exits, 0)

            self.assertEqual(
                connection.writer.getvalue(),
                b"".join((
                    self.f.hold(),
                    self.f.read(),
                    self.f.cas(),
                    self.f.finish(),
                )),
            )

        self.assert_closed(connection, factory)

        self.assert_sent(
            connection,
            self.f.hold(),
            self.f.read(),
            self.f.cas(),
            self.f.finish(),
            self.f.release(),
        )

        self.assertIsNone(connection.exit_type)

    def test_02_operations_outside_hold_rejected(self):

        proxy, factory, connection = self.setup_proxy()

        for operation in (
            self.read,
            self.cas,
            self.finish,
        ):

            with self.assertRaises(ValueError):

                operation(proxy)

        self.assertEqual(factory.calls, 0)
        self.assertEqual(connection.enters, 0)

    def test_03_nested_hold_rejected(self):

        proxy, factory, connection = self.setup_proxy()

        with proxy.hold(session=self.session):

            with self.assertRaises(ValueError):

                with proxy.hold(
                    session=self.foreign_session()
                ):

                    self.fail("Unexpected nested HOLD.")

            self.assertEqual(factory.calls, 1)

            self.run_operations(proxy)

        self.assert_closed(connection, factory)

        self.assert_sent(
            connection,
            self.f.hold(),
            self.f.read(),
            self.f.cas(),
            self.f.finish(),
            self.f.release(),
        )

    def test_04_foreign_session_rejected_before_send(self):

        proxy, factory, connection = self.setup_proxy()

        with proxy.hold(session=self.session):

            with self.assertRaises(ValueError):

                self.read(
                    proxy,
                    session=self.foreign_session(),
                )

            self.assertEqual(
                connection.writer.getvalue(),
                self.f.hold(),
            )

            self.run_operations(proxy)

        self.assert_closed(connection, factory)

        self.assert_sent(
            connection,
            self.f.hold(),
            self.f.read(),
            self.f.cas(),
            self.f.finish(),
            self.f.release(),
        )

    def test_05_wrong_response_operation(self):

        replies = self.mutate_response(
            1,
            operation="finish",
        )

        proxy, factory, connection = (
            self.setup_proxy(replies)
        )

        with self.assertRaises(ValueError):

            with proxy.hold(session=self.session):

                self.read(proxy)

        self.assert_closed(connection, factory)

        self.assert_sent(
            connection,
            self.f.hold(),
            self.f.read(),
        )

    def test_06_wrong_response_session(self):

        replies = self.mutate_response(
            1,
            session=self.foreign_session(),
        )

        proxy, factory, connection = (
            self.setup_proxy(replies)
        )

        with self.assertRaises(ValueError):

            with proxy.hold(session=self.session):

                self.read(proxy)

        self.assert_closed(connection, factory)

        self.assert_sent(
            connection,
            self.f.hold(),
            self.f.read(),
        )

    def test_07_wrong_response_challenge(self):

        challenge = self.f.read_challenge

        wrong = bytes([
            challenge[0] ^ 1
        ]) + challenge[1:]

        replies = self.mutate_response(
            1,
            challenge=wrong,
        )

        proxy, factory, connection = (
            self.setup_proxy(replies)
        )

        with self.assertRaises(ValueError):

            with proxy.hold(session=self.session):

                self.read(proxy)

        self.assert_closed(connection, factory)

        self.assert_sent(
            connection,
            self.f.hold(),
            self.f.read(),
        )

    def test_08_missing_hold_response(self):

        proxy, factory, connection = (
            self.setup_proxy(())
        )

        with self.assertRaises(ValueError):

            with proxy.hold(session=self.session):

                self.fail(
                    "HOLD succeeded without a response."
                )

        self.assert_closed(connection, factory)

        self.assert_sent(
            connection,
            self.f.hold(),
        )

    def test_09_missing_cas_response_never_retried(self):

        proxy, factory, connection = (
            self.setup_proxy(
                self.responses[:2]
            )
        )

        with self.assertRaises(ValueError):

            with proxy.hold(session=self.session):

                self.assert_reply(self.read(proxy), 1)

                self.cas(proxy)

        self.assert_closed(connection, factory)

        self.assert_sent(
            connection,
            self.f.hold(),
            self.f.read(),
            self.f.cas(),
        )

        # The real server generated this transcript before
        # the reply was deliberately removed from the script.
        # Its committed state therefore remains observable.

        self.f.assert_persistent(self.pending)

    def test_10_missing_release_acknowledgement(self):

        proxy, factory, connection = (
            self.setup_proxy(
                self.responses[:4]
            )
        )

        with self.assertRaises(ValueError):

            with proxy.hold(session=self.session):

                self.run_operations(proxy)

        self.assert_closed(connection, factory)

        self.assert_sent(
            connection,
            self.f.hold(),
            self.f.read(),
            self.f.cas(),
            self.f.finish(),
            self.f.release(),
        )

    def test_11_noncanonical_release_acknowledgement(self):

        replies = (
            self.responses[:4]
            + (self.responses[4] + b" ",)
        )

        proxy, factory, connection = (
            self.setup_proxy(replies)
        )

        with self.assertRaises(ValueError):

            with proxy.hold(session=self.session):

                self.run_operations(proxy)

        self.assert_closed(connection, factory)

        self.assert_sent(
            connection,
            self.f.hold(),
            self.f.read(),
            self.f.cas(),
            self.f.finish(),
            self.f.release(),
        )

    def test_12_foreign_release_acknowledgement(self):

        foreign = base.canonical([
            base.CONTROL_DOMAIN,
            "released",
            self.foreign_session().hex(),
        ])

        replies = self.responses[:4] + (foreign,)

        proxy, factory, connection = (
            self.setup_proxy(replies)
        )

        with self.assertRaises(ValueError):

            with proxy.hold(session=self.session):

                self.run_operations(proxy)

        self.assert_closed(connection, factory)

        self.assert_sent(
            connection,
            self.f.hold(),
            self.f.read(),
            self.f.cas(),
            self.f.finish(),
            self.f.release(),
        )

    def test_13_body_exception_preserved(self):

        proxy, factory, connection = self.setup_proxy()

        failure = InjectedBodyFailure(
            "Injected client body failure."
        )

        with self.assertRaises(
            InjectedBodyFailure
        ) as caught:

            with proxy.hold(session=self.session):

                self.assert_reply(self.read(proxy), 1)

                raise failure

        self.assertIs(
            caught.exception,
            failure,
        )

        self.assert_closed(connection, factory)

        self.assert_sent(
            connection,
            self.f.hold(),
            self.f.read(),
        )

        self.assertIs(
            connection.exit_exception,
            failure,
        )

    def test_14_normal_exit_without_finish_rejected(self):

        proxy, factory, connection = self.setup_proxy()

        with self.assertRaises(ValueError):

            with proxy.hold(session=self.session):

                self.assert_reply(self.read(proxy), 1)

        self.assert_closed(connection, factory)

        self.assert_sent(
            connection,
            self.f.hold(),
            self.f.read(),
        )

    def test_15_connection_cannot_suppress_body_exception(self):

        proxy, factory, connection = self.setup_proxy(
            suppress=True,
        )

        failure = InjectedBodyFailure(
            "Connection must not suppress this error."
        )

        with self.assertRaises(
            InjectedBodyFailure
        ) as caught:

            with proxy.hold(session=self.session):

                raise failure

        self.assertIs(
            caught.exception,
            failure,
        )

        self.assert_closed(connection, factory)

        self.assert_sent(
            connection,
            self.f.hold(),
        )

    def test_16_fresh_connection_for_next_session(self):

        second_session = secrets.token_bytes(32)

        self.assertNotEqual(
            second_session,
            self.session,
        )

        second_finish_challenge = secrets.token_bytes(32)

        self.assertNotEqual(
            second_session,
            second_finish_challenge,
        )

        second_hold = wire.AnchorWireRequest(
            operation="hold",
            session=second_session,
            challenge=second_session,
        )

        second_finish = wire.AnchorWireRequest(
            operation="finish",
            session=second_session,
            challenge=second_finish_challenge,
            expected=self.pending.reference(),
        )

        second_release = base.canonical([
            base.CONTROL_DOMAIN,
            "release",
            second_session.hex(),
        ])

        second_frames = (
            wire.encode_frame(
                wire.encode_request(second_hold)
            ),
            wire.encode_frame(
                wire.encode_request(second_finish)
            ),
            wire.encode_frame(second_release),
        )

        output = self.f.serve(*second_frames)

        second_responses = tuple(output.payloads)

        self.assertEqual(
            len(second_responses),
            3,
        )

        second_hold_response = wire.decode_response(
            second_responses[0],
            identity=self.identity,
        )

        second_finish_response = wire.decode_response(
            second_responses[1],
            identity=self.identity,
        )

        first_connection = RecordedConnection(
            self.responses
        )

        second_connection = RecordedConnection(
            second_responses
        )

        proxy, factory = self.make_proxy(
            first_connection,
            second_connection,
        )

        with proxy.hold(
            session=self.session
        ) as held:

            self.assert_reply(held, 0)
            self.run_operations(proxy)

        self.assert_closed(
            first_connection,
            factory,
        )

        with proxy.hold(
            session=second_session
        ) as held:

            self.assertEqual(
                held,
                (
                    second_hold_response.state,
                    second_hold_response.signature,
                ),
            )

            result = proxy.finish(
                session=second_session,
                challenge=second_finish_challenge,
                expected=self.pending.reference(),
            )

            self.assertEqual(
                result,
                (
                    second_finish_response.state,
                    second_finish_response.signature,
                ),
            )

        self.assert_closed(
            second_connection,
            factory,
            calls=2,
        )

        self.assert_sent(
            second_connection,
            *second_frames,
        )

        self.assertEqual(
            first_connection.exits,
            1,
        )

        self.assertEqual(
            self.f.backend.read(),
            self.pending,
        )

        self.assertEqual(
            self.f.session_history(),
            tuple(sorted((
                self.session,
                second_session,
            ))),
        )

        self.f.assert_clean()


if __name__ == "__main__":

    unittest.main()
