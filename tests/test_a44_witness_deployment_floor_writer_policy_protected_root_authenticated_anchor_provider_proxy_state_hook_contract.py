"""A44: state hooks must not transfer live anchor runtime."""

import copy
import importlib
import pickle
import secrets
import sqlite3
import subprocess
import unittest

from contextlib import closing
from dataclasses import fields, replace
from pathlib import Path
from unittest.mock import patch


PREFIX = (
    "test_a44_witness_deployment_floor_"
    "writer_policy_protected_root"
)

ANCHOR = "_authenticated_anchor"
REPOSITORY = Path(__file__).resolve().parents[1]

DENIAL_MARKER = "A44_STATE_HOOK_MUST_REJECT:"


def load_fixture(suffix):

    module = importlib.import_module(PREFIX + suffix)

    expected = (
        REPOSITORY / "tests" / (PREFIX + suffix + ".py")
    )

    if Path(module.__file__).resolve() != expected.resolve():
        raise RuntimeError("Unexpected fixture module origin.")

    return module


class _StateHookContract:

    def _cleanup_fixture(self):

        self.assertTrue(
            self.fixture.doCleanups(),
            "Diagnostic fixture cleanup failed.",
        )

    def _runtime_snapshot(self, owner):

        held = owner._held

        if self.layer == "provider":

            return (
                id(held),
                id(owner._lock),
                owner._process_id,
                held.phase,
                held.session,
                held.owner,
                held.reference,
                held.poisoned,
                frozenset(held.challenges),
            )

        return (
            id(held),
            id(owner._guard),
            owner._process_id,
            held.phase,
            held.session,
            held.owner,
            id(held.reader),
            id(held.writer),
        )

    def _assert_idle(self, owner):

        self.assertEqual(owner._held.phase, "idle")
        self.assertIsNone(owner._held.session)
        self.assertIsNone(owner._held.owner)

        if self.layer == "provider":

            self.assertIsNone(owner._held.reference)
            self.assertFalse(owner._held.poisoned)
            self.assertFalse(owner._held.challenges)

        else:

            self.assertIsNone(owner._held.reader)
            self.assertIsNone(owner._held.writer)

    def _assert_client_idle(self, client):

        self.assertEqual(client._held.phase, "idle")
        self.assertIsNone(client._held.session)
        self.assertIsNone(client._held.reference)
        self.assertFalse(client._held.poisoned)
        self.assertFalse(client._context_stack)

    def _assert_independent(self, original, peer):

        self.assertIsNot(peer, original)
        self.assertIs(type(peer), type(original))
        self.assertIsNot(peer._held, original._held)
        self.assertEqual(peer._process_id, original._process_id)

        if self.layer == "provider":

            self.assertIsNot(peer._lock, original._lock)

            self.assertIsNot(
                peer._held.challenges,
                original._held.challenges,
            )

        else:

            self.assertIsNot(peer._guard, original._guard)

        self._assert_idle(peer)

    def _standard_rejections(self):

        owner = self.owner

        before = self._runtime_snapshot(owner)

        with self.assertRaises(TypeError):
            copy.copy(owner)

        with self.assertRaises(TypeError):
            copy.deepcopy(owner)

        for protocol in range(pickle.HIGHEST_PROTOCOL + 1):

            with self.assertRaises(TypeError):
                pickle.dumps(owner, protocol=protocol)

            with self.assertRaises(TypeError):
                owner.__reduce_ex__(protocol)

        self.assertTrue(
            self._runtime_snapshot(owner) == before,
            "Standard rejections changed owner runtime.",
        )

    def _probe_state_hook(self, hook):

        owner = self.owner

        before = self._runtime_snapshot(owner)

        peer = None
        peer_before = None

        if hook == "setstate":

            # A fresh legitimate peer receives the candidate
            # state. Never overwrite the original owner.

            peer = replace(owner)

            self._assert_independent(owner, peer)

            peer_before = self._runtime_snapshot(peer)

            # Build a meaningful positional dataclass state
            # independently of __getstate__. Otherwise a
            # repaired getter could mask an unsafe setter.
            #
            # Do not print or serialize this payload.

            state = [
                getattr(owner, item.name)
                for item in fields(owner)
            ]

            action = lambda: peer.__setstate__(state)

        elif hook == "getstate":

            action = owner.__getstate__

        elif hook == "reduce":

            action = owner.__reduce__

        else:

            raise RuntimeError("Unknown state hook.")

        rejected = False

        try:

            result = action()

        except TypeError:

            rejected = True

        else:

            # Never expose serialized runtime material
            # in test output or assertion messages.

            del result

        self.assertTrue(
            self._runtime_snapshot(owner) == before,
            "State hook changed original runtime.",
        )

        if rejected and peer is not None:

            self.assertTrue(
                self._runtime_snapshot(peer) == peer_before,
                "Rejected state transfer changed destination.",
            )

            self._assert_independent(owner, peer)

        return rejected

    def _state_hook_contract(self, phase, hook):

        self.assertIn(phase, ("idle", "held"))

        result = self._session_control(
            lambda: self._probe_state_hook(hook),
            held=(phase == "held"),
        )

        # The expected RED assertion is deliberately last.
        # Session completion, authentication, fence release
        # and resource cleanup must already have succeeded.

        self.assertTrue(
            result,
            DENIAL_MARKER
            + self.layer + ":" + phase + ":" + hook,
        )

    def _runtime_injection_controls(self):

        runtime_fields = (
            ("_held", "_lock", "_process_id")
            if self.layer == "provider"
            else ("_held", "_guard", "_process_id")
        )

        metadata = {
            item.name: item
            for item in fields(self.owner)
        }

        before = self._runtime_snapshot(self.owner)

        for name in runtime_fields:

            self.assertFalse(metadata[name].init)

            with self.assertRaises(ValueError):

                replace(
                    self.owner,
                    **{name: getattr(self.owner, name)},
                )

        self.assertTrue(
            self._runtime_snapshot(self.owner) == before,
            "Rejected constructor injection changed runtime.",
        )


class A44ProviderStateHookContractTests(
    _StateHookContract,
    unittest.TestCase,
):

    layer = "provider"

    def setUp(self):

        module = load_fixture(ANCHOR + "_provider_contract")

        fixture_type = (
            module.A44AuthenticatedAnchorProviderContractTests
        )

        self.fixture = fixture_type(
            "test_01_canonical_immutable_provider_configuration"
        )

        self.addCleanup(self._cleanup_fixture)
        self.fixture.setUp()

        self.owner = self.fixture.provider
        self.client = self.fixture.client

        self.sqlite_fixture = load_fixture(
            "_sqlite_context_ownership_contract"
        )

        self.sessions = set()

        self.assertFalse(
            self.fixture.path.resolve().is_relative_to(REPOSITORY)
        )

    def _fence(self, expected):

        fence = (
            self.fixture.backend._storage.fence_path.resolve()
        )

        self.assertFalse(fence.is_relative_to(REPOSITORY))

        self.assertEqual(
            self.sqlite_fixture.fence_probe(fence),
            expected,
        )

    def _database(self):

        path = self.fixture.path.resolve()

        with closing(
            sqlite3.connect(
                path.as_uri() + "?mode=ro",
                uri=True,
                timeout=5,
            )
        ) as connection:

            connection.execute("PRAGMA query_only = ON")

            self.assertEqual(
                connection.execute(
                    "SELECT session FROM consumed_sessions "
                    "ORDER BY session"
                ).fetchall(),
                [
                    (session,)
                    for session in sorted(self.sessions)
                ],
            )

            self.assertEqual(
                connection.execute(
                    "PRAGMA quick_check"
                ).fetchall(),
                [("ok",)],
            )

    def _session_control(self, action, *, held):

        f = self.fixture

        self._assert_idle(self.owner)
        self._assert_client_idle(self.client)
        self._fence("FREE")
        self._database()

        if not held:

            result = action()
            self._assert_idle(self.owner)
            self._database()
            self._fence("FREE")

        with self.client.exclusive():

            session = self.client._held.session

            self.assertIs(type(session), bytes)
            self.assertEqual(len(session), 32)
            self.assertNotIn(session, self.sessions)

            self.sessions.add(session)

            self.assertEqual(
                self.owner._held.session,
                session,
            )

            self._fence("BLOCKED")

            if held:
                result = action()

            self.assertEqual(
                self.client.read(),
                f.initial,
            )

            self._database()
            self._fence("BLOCKED")

        self._assert_idle(self.owner)
        self._assert_client_idle(self.client)

        self._fence("FREE")
        self._database()

        f.assert_initial()

        return result

    def test_01_idle_getstate_rejected(self):
        self._state_hook_contract("idle", "getstate")

    def test_02_idle_setstate_rejected(self):
        self._state_hook_contract("idle", "setstate")

    def test_03_idle_reduce_rejected(self):
        self._state_hook_contract("idle", "reduce")

    def test_04_held_getstate_rejected(self):
        self._state_hook_contract("held", "getstate")

    def test_05_held_setstate_rejected(self):
        self._state_hook_contract("held", "setstate")

    def test_06_held_reduce_rejected(self):
        self._state_hook_contract("held", "reduce")

    def test_07_standard_copy_controls(self):

        self._session_control(
            self._standard_rejections,
            held=False,
        )

        self._session_control(
            self._standard_rejections,
            held=True,
        )

        self.assertEqual(len(self.sessions), 2)

    def test_08_replacement_and_fence_control(self):

        f = self.fixture

        self._runtime_injection_controls()

        idle_peer = replace(self.owner)

        self._assert_independent(self.owner, idle_peer)

        with self.client.exclusive():

            session = self.client._held.session
            self.sessions.add(session)

            self._fence("BLOCKED")

            held_peer = replace(self.owner)

            self._assert_independent(
                self.owner,
                held_peer,
            )

            contender = type(self.client).from_provider(
                provider=held_peer,
                enrollment=f.pin,
            )

            before = self._runtime_snapshot(self.owner)

            with self.assertRaisesRegex(
                ValueError,
                r"^Protected storage already has an active provider owner\.$",
            ):

                with contender.exclusive():
                    self.fail("Unexpected competing provider acquisition.")

            self.assertTrue(
                self._runtime_snapshot(self.owner) == before,
                "Competing provider changed original runtime.",
            )

            self._assert_idle(held_peer)
            self._assert_client_idle(contender)

            self.assertEqual(
                self.client.read(),
                f.initial,
            )

            self._database()
            self._fence("BLOCKED")

        self._assert_idle(self.owner)
        self._assert_client_idle(self.client)
        self._fence("FREE")

        for peer in (idle_peer, held_peer):

            replacement_client = type(self.client).from_provider(
                provider=peer,
                enrollment=f.pin,
            )

            with replacement_client.exclusive():

                session = replacement_client._held.session

                self.assertNotIn(session, self.sessions)
                self.sessions.add(session)

                self.assertEqual(
                    replacement_client.read(),
                    f.initial,
                )

                self._database()
                self._fence("BLOCKED")

            self._assert_idle(peer)
            self._assert_client_idle(replacement_client)
            self._fence("FREE")

        self.assertEqual(len(self.sessions), 3)
        self._database()

        f.assert_initial()


class A44ProxyStateHookContractTests(
    _StateHookContract,
    unittest.TestCase,
):

    layer = "proxy"

    def setUp(self):

        module = load_fixture(
            ANCHOR + "_end_to_end_transport_contract"
        )

        fixture_type = (
            module.A44LiveEndToEndTransportContractTests
        )

        self.fixture = fixture_type(
            "test_01_live_authenticated_read"
        )

        self.addCleanup(self._cleanup_fixture)
        self.fixture.setUp()

        (
            self.factory,
            self.owner,
            self.client,
        ) = self.fixture.new_transport()

        self.assertFalse(
            self.fixture.directory.resolve().is_relative_to(
                REPOSITORY
            )
        )

    def _session_control(self, action, *, held):

        f = self.fixture

        before_count = len(f.children)

        self._assert_idle(self.owner)
        self._assert_client_idle(self.client)

        f.assert_database(1)
        f.assert_fence("FREE")

        if not held:

            result = action()

            self.assertEqual(len(f.children), before_count)

            self._assert_idle(self.owner)

            f.assert_database(1)
            f.assert_fence("FREE")

        with patch.object(
            subprocess,
            "Popen",
            new=f.observed_popen,
        ):

            with self.client.exclusive():

                child = f.children[-1]
                session = self.client._held.session

                self.assertEqual(
                    len(f.children),
                    before_count + 1,
                )

                self.assertIsNone(child.poll())

                self.assertEqual(
                    self.owner._held.session,
                    session,
                )

                f.assert_database(
                    1,
                    extra_sessions={session},
                )

                f.assert_fence("BLOCKED")

                if held:
                    result = action()

                self.assertEqual(
                    self.client.read(),
                    f.initial,
                )

                self.assertIsNone(child.poll())

                f.assert_database(
                    1,
                    extra_sessions={session},
                )

                f.assert_fence("BLOCKED")

        f.assert_clean_client(self.client, self.owner)

        self._assert_client_idle(self.client)
        self._assert_idle(self.owner)

        f.assert_completed(
            child,
            ["hold", "read", "finish"],
            1,
            1,
            expected_session=session,
        )

        f.assert_database(1)
        f.assert_fence("FREE")

        self.assertEqual(len(f.children), before_count + 1)

        return result

    def test_01_idle_getstate_rejected(self):
        self._state_hook_contract("idle", "getstate")

    def test_02_idle_setstate_rejected(self):
        self._state_hook_contract("idle", "setstate")

    def test_03_idle_reduce_rejected(self):
        self._state_hook_contract("idle", "reduce")

    def test_04_held_getstate_rejected(self):
        self._state_hook_contract("held", "getstate")

    def test_05_held_setstate_rejected(self):
        self._state_hook_contract("held", "setstate")

    def test_06_held_reduce_rejected(self):
        self._state_hook_contract("held", "reduce")

    def test_07_standard_copy_controls(self):

        self._session_control(
            self._standard_rejections,
            held=False,
        )

        self._session_control(
            self._standard_rejections,
            held=True,
        )

        self.assertEqual(len(self.fixture.children), 2)
        self.assertEqual(len(self.fixture.sessions), 2)

    def test_08_replacement_durable_cas_control(self):

        f = self.fixture

        self._runtime_injection_controls()

        factory = replace(self.factory)

        self.assertIsNot(factory, self.factory)
        self.assertEqual(factory, self.factory)

        idle_peer = replace(self.owner)

        self._assert_independent(self.owner, idle_peer)

        def held_replacement():

            peer = replace(
                self.owner,
                _connection_factory=factory,
            )

            self._assert_independent(self.owner, peer)

            for item in (idle_peer, peer):

                with self.assertRaisesRegex(
                    ValueError,
                    r"^Anchor transport session belongs to another thread\.$",
                ):

                    item.read(
                        session=self.client._held.session,
                        challenge=secrets.token_bytes(32),
                    )

                self._assert_idle(item)

            return peer

        held_peer = self._session_control(
            held_replacement,
            held=True,
        )

        replacement_client = replace(
            self.client,
            _provider=held_peer,
        )

        self.assertIsNot(
            replacement_client._held,
            self.client._held,
        )

        self.assertIsNot(
            replacement_client._lock,
            self.client._lock,
        )

        self.assertIsNot(
            replacement_client._context_stack,
            self.client._context_stack,
        )

        self._assert_client_idle(replacement_client)

        f.exercise_held_cas(
            replacement_client,
            held_peer,
        )

        f.assert_database(2)
        f.assert_fence("FREE")

        f.exercise_read(
            self.client,
            self.owner,
            f.pending,
        )

        idle_client = type(self.client).from_provider(
            provider=idle_peer,
            enrollment=f.enrollment,
        )

        f.exercise_read(
            idle_client,
            idle_peer,
            f.pending,
        )

        self.assertEqual(len(f.children), 4)
        self.assertEqual(len(f.sessions), 4)

        self.assertEqual(len(f.enrollment_children), 1)

        for child in f.children + f.enrollment_children:

            self.assertEqual(child.poll(), 0)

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

        for client in (
            self.client,
            replacement_client,
            idle_client,
        ):
            self._assert_client_idle(client)

        for proxy in (
            self.owner,
            held_peer,
            idle_peer,
        ):
            self._assert_idle(proxy)

        f.assert_database(2)
        f.assert_fence("FREE")
