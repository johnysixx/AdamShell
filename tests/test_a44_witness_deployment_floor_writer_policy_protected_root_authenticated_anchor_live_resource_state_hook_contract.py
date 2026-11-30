"""A44: live resource owners reject direct serialization hooks."""

import copy
import importlib
import os
import pickle
import sqlite3
import sys
import tempfile
import threading
import unittest

from dataclasses import replace
from pathlib import Path
from unittest.mock import patch


REPOSITORY = Path(__file__).resolve().parents[1]

PREFIX = (
    "test_a44_witness_deployment_floor_"
    "writer_policy_protected_root"
)

PRODUCTION_PREFIX = (
    "core.existence.history_receipt_trust_checkpoint"
    "_protected_provisioning_witness_deployment_floor"
    "_writer_policy_protected_root"
)

A = "_authenticated_anchor"

DENIAL_MARKER = "A44_LIVE_RESOURCE_MUST_REJECT:"


def load_fixture(suffix):

    name = PREFIX + suffix

    module = importlib.import_module(name)

    expected = REPOSITORY / "tests" / (name + ".py")

    if Path(module.__file__).resolve() != expected.resolve():
        raise RuntimeError("Unexpected fixture origin.")

    return module


def load_production(suffix):

    name = PRODUCTION_PREFIX + suffix

    module = importlib.import_module(name)

    expected = REPOSITORY / (
        name.replace(".", "/") + ".py"
    )

    if Path(module.__file__).resolve() != expected.resolve():
        raise RuntimeError("Unexpected production origin.")

    return module


def slot_snapshot(owner):

    slots = type(owner).__slots__

    return tuple(
        (name, id(getattr(owner, name)))
        for name in slots
    )


def lease_snapshot(lease):

    return (
        id(lease.descriptor),
        id(lease.connection),
        lease.process_id,
        lease.thread_id,
    )


class _ResourceContract:

    def _fixture(self, layer="provider"):

        module = load_fixture(
            A + "_provider_proxy_state_hook_contract"
        )

        fixture_type = (
            module.A44ProviderStateHookContractTests
            if layer == "provider"
            else module.A44ProxyStateHookContractTests
        )

        fixture = fixture_type(
            "test_07_standard_copy_controls"
        )

        self.addCleanup(
            self._cleanup_fixture,
            fixture,
        )

        fixture.setUp()

        return fixture

    def _cleanup_fixture(self, fixture):

        self.assertTrue(
            fixture.doCleanups(),
            "Nested fixture cleanup failed.",
        )

    def _observe_denial(self, action):

        try:

            result = action()

        except TypeError:

            return True

        # Do not expose state, keys, raw resources or
        # serialization payloads in failure output.
        del result

        return False

    def _standard_guards(self, owner):

        with self.assertRaises(TypeError):
            copy.copy(owner)

        with self.assertRaises(TypeError):
            copy.deepcopy(owner)

        with self.assertRaises(TypeError):
            owner.__reduce__()

        for protocol in range(
            pickle.HIGHEST_PROTOCOL + 1
        ):

            with self.assertRaises(TypeError):
                pickle.dumps(
                    owner,
                    protocol=protocol,
                )

            with self.assertRaises(TypeError):
                owner.__reduce_ex__(protocol)

    def _context_probe(self, context, phase):

        self.assertEqual(context._phase, phase)

        before = slot_snapshot(context)

        self._standard_guards(context)

        denied = self._observe_denial(
            context.__getstate__
        )

        # A plain slots wrapper need not have a
        # setter, but if present it must reject.
        setter = getattr(
            context,
            "__setstate__",
            None,
        )

        if callable(setter):

            with self.assertRaises(TypeError):
                setter(None)

        self.assertTrue(
            slot_snapshot(context) == before,
            "Serialization probes changed context.",
        )

        self.assertEqual(context._phase, phase)

        return denied

    def _assert_context_denials(
        self,
        label,
        outcomes,
    ):

        self.assertEqual(
            [phase for phase, denied in outcomes],
            ["new", "entered", "closed"],
        )

        rejected = [
            phase
            for phase, denied in outcomes
            if denied
        ]

        self.assertEqual(
            rejected,
            ["new", "entered", "closed"],
            DENIAL_MARKER + label + ":getstate",
        )


class A44ContextStateHookContractTests(
    _ResourceContract,
    unittest.TestCase,
):

    def _authenticated_context_contract(
        self,
        layer,
        target,
        method,
        expected_class,
        label,
    ):

        fixture = self._fixture(layer)

        owner = (
            fixture.client
            if target == "client"
            else fixture.owner
        )

        owner_type = type(owner)

        original = getattr(
            owner_type,
            method,
        )

        captured = []
        outcomes = []

        def observed_context(
            instance,
            *args,
            **kwargs,
        ):

            context = original(
                instance,
                *args,
                **kwargs,
            )

            if instance is owner and not captured:

                self.assertEqual(
                    type(context).__name__,
                    expected_class,
                )

                captured.append(context)

                outcomes.append(
                    (
                        "new",
                        self._context_probe(
                            context,
                            "new",
                        ),
                    )
                )

            return context

        def held_probe():

            self.assertEqual(len(captured), 1)

            context = captured[0]

            outcomes.append(
                (
                    "entered",
                    self._context_probe(
                        context,
                        "entered",
                    ),
                )
            )

        # Observe the actual production wrapper.
        # Authentication, wire operations, storage,
        # signing and cleanup are not mocked.
        with patch.object(
            owner_type,
            method,
            new=observed_context,
        ):

            fixture._session_control(
                held_probe,
                held=True,
            )

        self.assertEqual(len(captured), 1)

        context = captured[0]

        outcomes.append(
            (
                "closed",
                self._context_probe(
                    context,
                    "closed",
                ),
            )
        )

        self.assertIsNone(context._manager)
        self.assertIsNone(context._owner)

        fixture._assert_idle(fixture.owner)
        fixture._assert_client_idle(fixture.client)

        # The RED assertion is last, after
        # successful authenticated session cleanup.
        self._assert_context_denials(
            label,
            outcomes,
        )

    def test_01_client_context_getstate(self):

        self._authenticated_context_contract(
            layer="provider",
            target="client",
            method="exclusive",
            expected_class="_OwnedClientExclusiveContext",
            label="client_context",
        )

    def test_02_provider_context_getstate(self):

        self._authenticated_context_contract(
            layer="provider",
            target="provider",
            method="hold",
            expected_class="_OwnedProviderHoldContext",
            label="provider_context",
        )

    def test_03_proxy_context_getstate(self):

        self._authenticated_context_contract(
            layer="proxy",
            target="proxy",
            method="hold",
            expected_class="_OwnedProxyHoldContext",
            label="proxy_context",
        )

    def test_04_sqlite_context_getstate(self):

        fixture = self._fixture()

        f = fixture.fixture

        module = load_production(
            "_sqlite_reference"
        )

        backend = f.backend

        key = backend._storage.fence_path

        context = backend.exclusive()

        self.assertIs(
            type(context),
            module._OwnedSQLiteExclusiveContext,
        )

        outcomes = [
            (
                "new",
                self._context_probe(context, "new"),
            )
        ]

        fixture._fence("FREE")
        fixture._database()

        with context:

            fixture._fence("BLOCKED")

            lease = module._active_leases()[key]

            outcomes.append(
                (
                    "entered",
                    self._context_probe(
                        context,
                        "entered",
                    ),
                )
            )

            self.assertIs(
                module._active_leases()[key],
                lease,
            )

            self.assertTrue(
                lease.connection.in_transaction
            )

            self.assertEqual(
                backend.read(),
                f.initial,
            )

            fixture._fence("BLOCKED")
            fixture._database()

        outcomes.append(
            (
                "closed",
                self._context_probe(
                    context,
                    "closed",
                ),
            )
        )

        self.assertIsNone(context._manager)
        self.assertIsNone(context._owner)

        self.assertFalse(module._active_leases())
        self.assertFalse(module._active_context_stacks())

        fixture._fence("FREE")
        fixture._database()

        with self.assertRaises(
            sqlite3.ProgrammingError
        ):
            lease.connection.in_transaction

        f.assert_initial()

        self._assert_context_denials(
            "sqlite_context",
            outcomes,
        )


CHILD_SOURCE = """\
import sys
reader = sys.stdin.buffer
writer = sys.stdout.buffer
while True:
    value = reader.read(1)
    if not value:
        break
    writer.write(value)
    writer.flush()
"""


class A44ProcessResourceStateHookContractTests(
    _ResourceContract,
    unittest.TestCase,
):

    def _factory(self):

        module = load_production(
            A + "_process_connection"
        )

        temporary = tempfile.TemporaryDirectory(
            prefix="a44-resource-hooks-"
        )

        self.addCleanup(temporary.cleanup)

        directory = Path(temporary.name).resolve()

        self.assertFalse(
            directory.is_relative_to(REPOSITORY)
        )

        factory = (
            module.ProtectedRootAnchorProcessConnectionFactory
            .from_command(
                command=(
                    sys._base_executable,
                    "-B",
                    "-u",
                    "-c",
                    CHILD_SOURCE,
                ),
                cwd=directory,
                io_timeout=20.0,
                session_timeout=120.0,
                exit_timeout=10.0,
            )
        )

        return module, factory

    def _exchange(
        self,
        reader,
        writer,
        value,
    ):

        self.assertEqual(writer.write(value), 1)

        writer.flush()

        self.assertEqual(
            reader.read(1),
            value,
        )

    def _closed_child(self, child):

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

    def test_01_process_context_getstate(self):

        module, factory = self._factory()

        context = factory()

        self.assertIs(
            type(context),
            module._OwnedProcessContext,
        )

        outcomes = [
            (
                "new",
                self._context_probe(
                    context,
                    "new",
                ),
            )
        ]

        with context as (reader, writer):

            self.assertIs(reader, writer)

            child = reader._process

            self.assertIsNone(child.poll())

            self._exchange(reader, writer, b"A")

            outcomes.append(
                (
                    "entered",
                    self._context_probe(
                        context,
                        "entered",
                    ),
                )
            )

            self.assertIsNone(child.poll())

            self._exchange(reader, writer, b"B")

        self._closed_child(child)

        outcomes.append(
            (
                "closed",
                self._context_probe(
                    context,
                    "closed",
                ),
            )
        )

        self.assertIsNone(context._manager)
        self.assertIsNone(context._owner)

        self.assertEqual(reader._phase, "closed")
        self.assertIsNone(reader._worker)

        self._assert_context_denials(
            "process_context",
            outcomes,
        )

    def _connection_probe(
        self,
        connection,
        phase,
    ):

        self.assertEqual(
            connection._phase,
            phase,
        )

        before = slot_snapshot(connection)

        self._standard_guards(connection)

        denied = self._observe_denial(
            connection.__getstate__
        )

        setter = getattr(
            connection,
            "__setstate__",
            None,
        )

        if callable(setter):

            with self.assertRaises(TypeError):
                setter(None)

        self.assertTrue(
            slot_snapshot(connection) == before,
            "Connection serialization changed runtime.",
        )

        return denied

    def test_02_process_connection_getstate(self):

        module, factory = self._factory()

        outcomes = []

        with factory() as (reader, writer):

            self.assertIs(reader, writer)

            self.assertIs(
                type(reader),
                module._ProcessPipeConnection,
            )

            child = reader._process

            self._exchange(reader, writer, b"A")

            outcomes.append(
                (
                    "open",
                    self._connection_probe(
                        reader,
                        "open",
                    ),
                )
            )

            self.assertIsNone(child.poll())

            self._exchange(reader, writer, b"B")

        self._closed_child(child)

        self.assertIsNone(reader._worker)

        outcomes.append(
            (
                "closed",
                self._connection_probe(
                    reader,
                    "closed",
                ),
            )
        )

        with self.assertRaises(ValueError):
            reader.read(1)

        with self.assertRaises(ValueError):
            reader.write(b"C")

        with self.assertRaises(ValueError):
            reader.flush()

        self.assertEqual(
            [
                phase
                for phase, denied in outcomes
                if denied
            ],
            ["open", "closed"],
            DENIAL_MARKER
            + "process_connection:getstate",
        )

    def test_03_factory_configuration_copy_control(self):

        module, factory = self._factory()

        variants = (
            copy.copy(factory),
            copy.deepcopy(factory),
            pickle.loads(
                pickle.dumps(
                    factory,
                    protocol=pickle.HIGHEST_PROTOCOL,
                )
            ),
            replace(factory),
        )

        self.assertEqual(
            len(
                {
                    id(item)
                    for item in (factory,) + variants
                }
            ),
            5,
        )

        for variant in variants:

            self.assertIs(
                type(variant),
                type(factory),
            )

            self.assertEqual(
                variant,
                factory,
            )

        children = []

        with factory() as (r1, w1):

            first_child = r1._process

            children.append(first_child)

            self._exchange(r1, w1, b"A")

            for variant in variants:

                with variant() as (r2, w2):

                    second_child = r2._process

                    children.append(second_child)

                    self.assertIsNot(r1, r2)

                    self.assertIsNot(
                        first_child,
                        second_child,
                    )

                    self.assertIsNot(
                        first_child.stdin,
                        second_child.stdin,
                    )

                    self.assertIsNot(
                        first_child.stdout,
                        second_child.stdout,
                    )

                    self.assertIsNone(
                        first_child.poll()
                    )

                    self.assertIsNone(
                        second_child.poll()
                    )

                    self._exchange(r2, w2, b"B")
                    self._exchange(r1, w1, b"C")

                self._closed_child(second_child)

                self.assertIsNone(
                    first_child.poll()
                )

                self._exchange(r1, w1, b"D")

        self.assertEqual(len(children), 5)

        self.assertEqual(
            len(
                {
                    id(child)
                    for child in children
                }
            ),
            5,
        )

        for child in children:
            self._closed_child(child)


class A44SQLiteLeaseStateHookContractTests(
    _ResourceContract,
    unittest.TestCase,
):

    def _lease_contract(self, hook):

        fixture = self._fixture()

        f = fixture.fixture

        module = load_production(
            "_sqlite_reference"
        )

        backend = f.backend

        key = backend._storage.fence_path

        self.assertFalse(
            key.resolve().is_relative_to(REPOSITORY)
        )

        fixture._fence("FREE")
        fixture._database()

        retired = None
        retired_before = None
        retired_connection = None

        if hook == "setstate":

            # Obtain a separate legitimately constructed
            # lease, then retire it. The setter is tested
            # independently of the getter, without
            # modifying the registered active owner.
            with backend.exclusive():

                retired = module._active_leases()[key]

                retired_connection = retired.connection

                self.assertTrue(
                    retired_connection.in_transaction
                )

            retired_before = lease_snapshot(retired)

            self.assertFalse(
                module._active_leases()
            )

            with self.assertRaises(
                sqlite3.ProgrammingError
            ):
                retired_connection.in_transaction

            fixture._fence("FREE")

        with backend.exclusive():

            lease = module._active_leases()[key]

            self.assertIs(
                type(lease),
                module._FenceLease,
            )

            connection = lease.connection

            before = lease_snapshot(lease)

            self.assertTrue(
                connection.in_transaction
            )

            self.assertEqual(
                lease.process_id,
                os.getpid(),
            )

            self.assertEqual(
                lease.thread_id,
                threading.get_ident(),
            )

            fixture._fence("BLOCKED")

            if hook == "copy":

                action = lambda: copy.copy(lease)

            elif hook == "getstate":

                action = lease.__getstate__

            elif hook == "setstate":

                self.assertIsNot(
                    retired,
                    lease,
                )

                # Meaningful state independent of
                # __getstate__ and dataclass metadata.
                # This also permits a future non-dataclass
                # implementation of the lease record.
                state = [
                    lease.descriptor,
                    lease.connection,
                    lease.process_id,
                    lease.thread_id,
                ]

                action = lambda: retired.__setstate__(state)

            elif hook == "reduce":

                action = lease.__reduce__

            elif hook == "reduce_ex":

                action = lambda: lease.__reduce_ex__(4)

            elif hook == "legacy_pickle":

                # Legacy pickle protocols are tested
                # independently below.
                action = None

            elif hook == "replace":

                action = lambda: replace(lease)

            else:

                raise RuntimeError("Unknown lease hook.")

            if hook == "legacy_pickle":

                legacy_outcomes = []

                for protocol in (0, 1):

                    rejected = self._observe_denial(
                        lambda protocol=protocol:
                            pickle.dumps(
                                lease,
                                protocol=protocol,
                            )
                    )

                    legacy_outcomes.append(rejected)

                    print(
                        "LEGACY PICKLE PROTOCOL:",
                        protocol,
                        "| REJECTED:",
                        rejected,
                    )

                denied = all(legacy_outcomes)

            else:

                denied = self._observe_denial(action)

            del action

            if hook == "setstate":

                del state

                if denied:

                    self.assertTrue(
                        lease_snapshot(retired)
                        == retired_before,
                        "Rejected state setter changed destination.",
                    )

            self.assertTrue(
                lease_snapshot(lease) == before,
                "Serialization probe changed canonical lease.",
            )

            self.assertIs(
                module._active_leases()[key],
                lease,
            )

            self.assertTrue(
                connection.in_transaction
            )

            self.assertEqual(
                backend.read(),
                f.initial,
            )

            fixture._fence("BLOCKED")
            fixture._database()

        self.assertFalse(
            module._active_leases()
        )

        self.assertFalse(
            module._active_context_stacks()
        )

        fixture._fence("FREE")

        with self.assertRaises(
            sqlite3.ProgrammingError
        ):
            connection.in_transaction

        if retired_connection is not None:

            with self.assertRaises(
                sqlite3.ProgrammingError
            ):
                retired_connection.in_transaction

        self.assertEqual(
            backend.read(),
            f.initial,
        )

        fixture._database()

        f.assert_initial()

        # Do not use any copied raw connection or
        # transferred state to perform database I/O.
        self.assertTrue(
            denied,
            DENIAL_MARKER + "sqlite_lease:" + hook,
        )

    def test_01_lease_copy(self):
        self._lease_contract("copy")

    def test_02_lease_getstate(self):
        self._lease_contract("getstate")

    def test_03_lease_setstate(self):
        self._lease_contract("setstate")

    def test_04_lease_reduce(self):
        self._lease_contract("reduce")

    def test_05_lease_reduce_ex(self):
        self._lease_contract("reduce_ex")

    def test_06_lease_replace(self):
        self._lease_contract("replace")

    def test_07_descriptor_and_peer_control(self):

        fixture = self._fixture()

        f = fixture.fixture

        module = load_production(
            "_sqlite_reference"
        )

        backend = f.backend

        descriptor = backend._storage

        key = descriptor.fence_path

        variants = (
            copy.copy(descriptor),
            copy.deepcopy(descriptor),
            replace(descriptor),
        )

        for variant in variants:

            self.assertIs(
                type(variant),
                type(descriptor),
            )

            self.assertEqual(
                variant,
                descriptor,
            )

            self.assertEqual(
                variant.path,
                descriptor.path,
            )

            self.assertEqual(
                variant.fence_path,
                key,
            )

            self.assertEqual(
                variant.identity,
                descriptor.identity,
            )

        with self.assertRaises(TypeError):
            copy.copy(backend)

        with self.assertRaisesRegex(
            ValueError,
            r"^Use explicit protected root create\(\) or open\(\)\.$",
        ):
            replace(backend)

        peer = module.SQLiteProtectedRootBackend.open(
            path=descriptor.path,
            expected_identity=backend.identity,
        )

        self.assertIsNot(
            peer,
            backend,
        )

        self.assertEqual(
            peer._storage,
            descriptor,
        )

        fixture._fence("FREE")
        fixture._database()

        outer = backend.exclusive()

        with outer:

            lease = module._active_leases()[key]

            connection = lease.connection

            fixture._fence("BLOCKED")

            with self.assertRaises(TypeError):
                copy.deepcopy(lease)

            for protocol in range(
                2, pickle.HIGHEST_PROTOCOL + 1
            ):

                with self.assertRaises(TypeError):
                    pickle.dumps(
                        lease,
                        protocol=protocol,
                    )

            inner = peer.exclusive()

            with inner:

                self.assertIs(
                    module._active_leases()[key],
                    lease,
                )

                stack = (
                    module._active_context_stacks()[key]
                )

                self.assertEqual(len(stack), 2)

                self.assertIs(stack[0], outer)
                self.assertIs(stack[1], inner)

                self.assertEqual(
                    peer.read(),
                    f.initial,
                )

                fixture._fence("BLOCKED")

            self.assertIs(
                module._active_leases()[key],
                lease,
            )

            self.assertTrue(
                connection.in_transaction
            )

            fixture._fence("BLOCKED")

            self.assertEqual(
                backend.read(),
                f.initial,
            )

            fixture._database()

        fixture._fence("FREE")

        self.assertFalse(
            module._active_leases()
        )

        self.assertFalse(
            module._active_context_stacks()
        )

        with self.assertRaises(
            sqlite3.ProgrammingError
        ):
            connection.in_transaction

        with peer.exclusive():

            fresh = module._active_leases()[key]

            self.assertIsNot(
                fresh,
                lease,
            )

            self.assertIsNot(
                fresh.connection,
                connection,
            )

            self.assertTrue(
                fresh.connection.in_transaction
            )

            fixture._fence("BLOCKED")

            self.assertEqual(
                peer.read(),
                f.initial,
            )

        fixture._fence("FREE")

        self.assertFalse(
            module._active_leases()
        )

        self.assertFalse(
            module._active_context_stacks()
        )

        fixture._database()

        f.assert_initial()

    def test_08_lease_legacy_pickle(self):
        self._lease_contract("legacy_pickle")
