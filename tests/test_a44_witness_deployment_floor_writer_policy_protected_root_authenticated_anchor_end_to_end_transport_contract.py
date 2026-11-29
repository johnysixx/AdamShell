"""Live process transport integration contracts.

Each test provisions an independent temporary SQLite root.
A separate enrollment process generates the signing key.
The parent pins its public key before starting any transport.

All protocol operations use the production client, proxy,
process connection, server, provider and SQLite backend.

The parent never reads the test private key.
"""

import hashlib
import importlib
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import traceback
import unittest

from contextlib import closing
from pathlib import Path
from unittest.mock import patch


TEST_SOURCE = Path(__file__).resolve()
REPOSITORY_ROOT = TEST_SOURCE.parents[1]


PREFIX = (
    "core/existence/history_receipt_trust_checkpoint_"
    "protected_provisioning_witness_deployment_floor_"
    "writer_policy_protected_root"
)

TEST_PREFIX = (
    "test_a44_witness_deployment_floor_"
    "writer_policy_protected_root"
)

DIGESTS = {
    1: "5d6127ded545d14756e1032099fc36a7541696c91073951628257c925f58c3dd",
    2: "ddc89c7dd66249e3ae7932eb7b7246676f87cba5d62343ea40ac1d4847544012",
}

MODULE_SUFFIXES = {
    "root": "",
    "enrollment": "_anchor_enrollment",
    "sqlite": "_sqlite_reference",
    "storage": "_sqlite_storage",
    "provider": "_authenticated_anchor_provider",
    "client": "_authenticated_anchor_client",
    "wire": "_authenticated_anchor_wire",
    "server": "_authenticated_anchor_transport_server",
    "proxy": "_authenticated_anchor_transport_proxy",
    "process": "_authenticated_anchor_process_connection",
}

CHILD_BOOTSTRAP = (
    "import json,runpy,sys;"
    "sys.path[:]=json.loads(sys.argv[1]);"
    "namespace=runpy.run_path(sys.argv[2]);"
    "namespace['child_entry']("
    "sys.argv[3],json.loads(sys.argv[4]))"
)


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def source_digest(path):
    return hashlib.sha256(
        Path(path).read_bytes()
    ).hexdigest().upper()


def load_production(key):
    path = PREFIX + MODULE_SUFFIXES[key] + ".py"

    module = importlib.import_module(
        path[:-3].replace("/", ".")
    )

    actual = Path(module.__file__).resolve()
    expected = (REPOSITORY_ROOT / path).resolve()

    require(
        expected.is_file()
        and actual == expected,
        "Unexpected production module import: "
        + key
        + "; actual=" + str(actual)
        + "; expected=" + str(expected),
    )

    return module


def load_test(suffix):
    name = TEST_PREFIX + suffix

    module = importlib.import_module(name)

    actual = Path(module.__file__).resolve()

    expected = (
        REPOSITORY_ROOT / "tests" / (name + ".py")
    ).resolve()

    require(
        expected.is_file()
        and actual == expected,
        "Unexpected test fixture import: "
        + name
        + "; actual=" + str(actual)
        + "; expected=" + str(expected),
    )

    return module


def enrollment_child(config):
    from cryptography.hazmat.primitives.asymmetric.ed25519 import (
        Ed25519PrivateKey,
    )

    from cryptography.hazmat.primitives.serialization import (
        Encoding,
        PrivateFormat,
        PublicFormat,
        NoEncryption,
    )

    directory = Path(config["directory"]).resolve()
    key_path = Path(config["key_path"]).resolve()

    require(
        key_path.is_relative_to(directory),
        "Test key must belong to isolated directory.",
    )

    signer = Ed25519PrivateKey.generate()

    private_bytes = signer.private_bytes(
        Encoding.Raw,
        PrivateFormat.Raw,
        NoEncryption(),
    )

    with key_path.open("xb") as handle:
        handle.write(private_bytes)
        handle.flush()
        os.fsync(handle.fileno())

    print(
        json.dumps({
            "pid": os.getpid(),
            "ppid": os.getppid(),
            "public_key": signer.public_key().public_bytes(
                Encoding.Raw,
                PublicFormat.Raw,
            ).hex(),
        }),
        flush=True,
    )


def provider_child(config):
    from cryptography.hazmat.primitives.asymmetric.ed25519 import (
        Ed25519PrivateKey,
    )

    modules = {}

    for key, expected in config["source_hashes"].items():
        module = load_production(key)

        require(
            source_digest(module.__file__) == expected,
            "Unexpected child production source: " + key,
        )

        modules[key] = module

    rm = modules["root"]
    em = modules["enrollment"]
    sm = modules["sqlite"]
    pm = modules["provider"]
    server = modules["server"]

    require(
        sm.storage is modules["storage"],
        "Actual production storage required.",
    )

    directory = Path(config["directory"]).resolve()
    database = Path(config["database"]).resolve()
    key_path = Path(config["key_path"]).resolve()
    report_directory = Path(config["reports"]).resolve()

    require(
        all(
            path.is_relative_to(directory)
            for path in (
                database,
                key_path,
                report_directory,
            )
        ),
        "Provider must use isolated test material.",
    )

    report_path = report_directory / (
        "provider-" + str(os.getpid()) + ".json"
    )

    def write_report(record):
        temporary = report_path.with_suffix(".tmp")

        with temporary.open(
            "x",
            encoding="utf-8",
            newline="\n",
        ) as handle:
            json.dump(record, handle, sort_keys=True)
            handle.flush()
            os.fsync(handle.fileno())

        os.replace(temporary, report_path)

    events = []

    try:
        fields = config["identity"]

        identity = rm.ProtectedDeploymentIdentity(
            deployment_id=fields["deployment_id"],
            configuration_sha256=fields[
                "configuration_sha256"
            ],
            provisioning_nonce=bytes.fromhex(
                fields["provisioning_nonce"]
            ),
        )

        enrollment = em.PinnedProtectedRootAnchorEnrollment(
            identity=identity,
            anchor_id=config["anchor_id"],
            anchor_public_key=bytes.fromhex(
                config["public_key"]
            ),
            enrollment_epoch=1,
        )

        require(
            enrollment.fingerprint()
            == config["fingerprint"],
            "Pinned enrollment fingerprint mismatch.",
        )

        signer = Ed25519PrivateKey.from_private_bytes(
            key_path.read_bytes()
        )

        require(
            signer.public_key().public_bytes_raw()
            == enrollment.anchor_public_key,
            "Signer does not match pinned public key.",
        )

        backend = sm.SQLiteProtectedRootBackend.open(
            path=database,
            expected_identity=identity,
        )

        initial = backend.read()

        Provider = pm.AuthenticatedProtectedRootAnchorProvider

        provider = Provider.from_backend(
            backend=backend,
            enrollment=enrollment,
            signer=signer,
        )

        original_signed = Provider._signed

        def observed_signed(self, **kwargs):
            require(
                self is provider,
                "Unexpected signing instance.",
            )

            response = original_signed(
                self,
                **kwargs,
            )

            events.append({
                "operation": kwargs["operation"],
                "session": kwargs["session"].hex(),
                "challenge": kwargs["challenge"].hex(),
            })

            return response

        with patch.object(
            Provider,
            "_signed",
            new=observed_signed,
        ):
            server.serve_anchor_session(
                provider=provider,
                identity=identity,
                reader=sys.stdin.buffer,
                writer=sys.stdout.buffer,
            )

        require(
            provider._held.phase == "idle"
            and provider._held.session is None
            and provider._held.owner is None
            and not pm._active_provider_owners(),
            "Provider ownership not released.",
        )

        require(
            not sm._active_context_stacks()
            and not sm._active_leases(),
            "SQLite ownership not released.",
        )

        final = backend.read()

        require(
            not sm._active_context_stacks()
            and not sm._active_leases(),
            "Final backend read leaked ownership.",
        )

        write_report({
            "status": "GREEN",
            "pid": os.getpid(),
            "ppid": os.getppid(),
            "fingerprint": enrollment.fingerprint(),
            "initial_revision": initial.revision,
            "initial_digest": initial.reference().sha256,
            "final_revision": final.revision,
            "final_digest": final.reference().sha256,
            "events": events,
            "provider_cleanup": True,
            "sqlite_cleanup": True,
            "server_returned": True,
        })

    except BaseException:
        write_report({
            "status": "ERROR",
            "pid": os.getpid(),
            "ppid": os.getppid(),
            "events": events,
            "traceback": traceback.format_exc(),
        })

        raise


def child_entry(mode, config):
    if mode == "enroll":
        enrollment_child(config)

    elif mode == "serve":
        provider_child(config)

    else:
        raise RuntimeError(
            "Unknown child mode: " + mode
        )


class A44LiveEndToEndTransportContractTests(
    unittest.TestCase
):

    def setUp(self):
        self.modules = {
            key: load_production(key)
            for key in MODULE_SUFFIXES
        }

        self.fixture_module = load_test(
            "_authenticated_anchor_client_contract"
        )

        self.sqlite_contract = load_test(
            "_sqlite_context_ownership_contract"
        )

        fixture_class = (
            self.fixture_module
            .A44AuthenticatedProtectedRootAnchorClientContractTests
        )

        self.fixture = fixture_class(
            "test_01_canonical_backend_interface"
        )

        self.addCleanup(self.fixture.doCleanups)
        self.fixture.setUp()

        self.initial = self.fixture.initial
        self.pending = self.fixture.pending

        self.assertEqual(self.initial.revision, 1)
        self.assertEqual(self.pending.revision, 2)

        self.assertEqual(
            self.initial.identity,
            self.pending.identity,
        )

        self.assertEqual(
            self.initial.reference().sha256,
            DIGESTS[1],
        )

        self.assertEqual(
            self.pending.reference().sha256,
            DIGESTS[2],
        )

        temporary = tempfile.TemporaryDirectory(
            prefix="a44-live-e2e-contract-"
        )

        self.addCleanup(temporary.cleanup)

        self.directory = Path(
            temporary.name
        ).resolve()

        self.assertFalse(
            self.directory.is_relative_to(
                REPOSITORY_ROOT
            )
        )

        self.database = (
            self.directory / "anchor.sqlite3"
        )

        self.key_path = (
            self.directory / "test-signing-key.bin"
        )

        self.reports = self.directory / "reports"
        self.reports.mkdir()

        self.children = []
        self.enrollment_children = []
        self.sessions = set()
        self.challenges = set()

        self.real_popen = subprocess.Popen

        self.addCleanup(self.cleanup_children)

        self.search_path = list(dict.fromkeys([
            str(REPOSITORY_ROOT / "tests"),
            str(REPOSITORY_ROOT),
            *[
                str(Path(item or ".").resolve())
                for item in sys.path
                if isinstance(item, str)
            ],
        ]))

        self.base_python = str(
            Path(sys._base_executable).resolve()
        )

        self.assertTrue(
            Path(self.base_python).is_file()
        )

        public_key = self.create_enrollment()

        self.assertEqual(len(public_key), 32)
        self.assertTrue(self.key_path.is_file())
        self.assertEqual(
            self.key_path.stat().st_size,
            32,
        )

        self.assertNotEqual(
            public_key,
            self.fixture.pin.anchor_public_key,
        )

        self.enrollment = (
            self.modules["enrollment"]
            .PinnedProtectedRootAnchorEnrollment(
                identity=self.initial.identity,
                anchor_id="a44-permanent-live-transport",
                anchor_public_key=public_key,
                enrollment_epoch=1,
            )
        )

        self.fingerprint = (
            self.enrollment.fingerprint()
        )

        self.assertEqual(self.children, [])

        self.backend = (
            self.modules["sqlite"]
            .SQLiteProtectedRootBackend.create(
                path=self.database,
                expected_identity=self.initial.identity,
            )
        )

        self.assertEqual(
            self.backend.provision(
                state=self.initial
            ),
            self.initial.reference(),
        )

        self.fence = (
            self.backend._storage.fence_path.resolve()
        )

        self.assertNotEqual(
            self.database,
            self.fence,
        )

        self.assertTrue(
            self.fence.is_relative_to(
                self.directory
            )
        )

        self.assert_database(1)
        self.assert_fence("FREE")

        identity = self.initial.identity

        self.config = {
            "directory": str(self.directory),
            "database": str(self.database),
            "key_path": str(self.key_path),
            "reports": str(self.reports),
            "identity": {
                "deployment_id": identity.deployment_id,
                "configuration_sha256":
                    identity.configuration_sha256,
                "provisioning_nonce":
                    identity.provisioning_nonce.hex(),
            },
            "anchor_id": self.enrollment.anchor_id,
            "public_key": public_key.hex(),
            "fingerprint": self.fingerprint,
            "source_hashes": {
                key: source_digest(
                    self.modules[key].__file__
                )
                for key in (
                    "root",
                    "enrollment",
                    "sqlite",
                    "storage",
                    "provider",
                    "wire",
                    "server",
                )
            },
        }

    def command(self, mode, config):
        command = (
            self.base_python,
            "-B",
            "-u",
            "-c",
            CHILD_BOOTSTRAP,
            json.dumps(self.search_path),
            str(TEST_SOURCE),
            mode,
            json.dumps(config),
        )

        self.assertLess(
            len(subprocess.list2cmdline(command)),
            30000,
        )

        return command

    def create_enrollment(self):
        child = self.real_popen(
            self.command(
                "enroll",
                {
                    "directory": str(self.directory),
                    "key_path": str(self.key_path),
                },
            ),
            cwd=str(REPOSITORY_ROOT),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            shell=False,
            close_fds=True,
        )

        self.enrollment_children.append(child)

        try:
            try:
                stdout, stderr = child.communicate(
                    timeout=60
                )

            except subprocess.TimeoutExpired:
                child.kill()
                child.communicate(timeout=15)

                self.fail(
                    "Enrollment process timed out."
                )

        finally:
            if child.poll() is None:
                child.kill()
                child.wait(timeout=15)

            for stream in (
                child.stdout,
                child.stderr,
            ):
                if stream is not None:
                    stream.close()

        self.assertEqual(
            child.returncode,
            0,
            stderr.decode(
                "utf-8", errors="replace"
            ),
        )

        self.assertEqual(stderr, b"")

        report = json.loads(
            stdout.decode("utf-8")
        )

        self.assertEqual(
            report["pid"],
            child.pid,
        )

        self.assertEqual(
            report["ppid"],
            os.getpid(),
        )

        self.assertNotEqual(
            report["pid"],
            os.getpid(),
        )

        return bytes.fromhex(
            report["public_key"]
        )

    def observed_popen(self, *args, **kwargs):
        child = self.real_popen(
            *args,
            **kwargs,
        )

        self.children.append(child)

        return child

    def cleanup_children(self):
        processes = (
            self.children
            + self.enrollment_children
        )

        live = [
            child.pid
            for child in processes
            if child.poll() is None
        ]

        open_pipes = [
            child.pid
            for child in processes
            for stream in (
                child.stdin,
                child.stdout,
                child.stderr,
            )
            if stream is not None
            and not stream.closed
        ]

        for child in processes:
            if child.poll() is None:
                child.kill()
                child.wait(timeout=15)

            for stream in (
                child.stdin,
                child.stdout,
                child.stderr,
            ):
                if stream is not None:
                    stream.close()

        for report in sorted(
            self.reports.glob("provider-*.json")
        ):
            record = json.loads(
                report.read_text(
                    encoding="utf-8"
                )
            )

            if record.get("status") != "GREEN":
                print(
                    "FAILED CHILD REPORT:",
                    json.dumps(record, sort_keys=True),
                )

        self.assertEqual(
            live,
            [],
            "Production process cleanup leaked children.",
        )

        self.assertEqual(
            open_pipes,
            [],
            "Production process cleanup leaked pipes.",
        )

    def new_transport(self):
        ProcessFactory = (
            self.modules["process"]
            .ProtectedRootAnchorProcessConnectionFactory
        )

        Proxy = (
            self.modules["proxy"]
            .ProtectedRootAnchorTransportProxy
        )

        Client = (
            self.modules["client"]
            .AuthenticatedProtectedRootAnchorClient
        )

        count = len(self.children)

        factory = ProcessFactory.from_command(
            command=self.command(
                "serve",
                self.config,
            ),
            cwd=REPOSITORY_ROOT,
            io_timeout=20.0,
            session_timeout=90.0,
            exit_timeout=20.0,
        )

        proxy = Proxy.from_connection_factory(
            identity=self.initial.identity,
            connection_factory=factory,
        )

        client = Client.from_provider(
            provider=proxy,
            enrollment=self.enrollment,
        )

        self.assertIs(type(factory), ProcessFactory)
        self.assertIs(type(proxy), Proxy)
        self.assertIs(type(client), Client)

        self.assertEqual(
            len(self.children),
            count,
            "Transport construction must remain lazy.",
        )

        return factory, proxy, client

    def assert_fence(self, expected):
        self.assertEqual(
            self.sqlite_contract.fence_probe(
                self.fence
            ),
            expected,
        )

    def assert_database(
        self,
        revision,
        extra_sessions=(),
    ):
        expected_sessions = (
            self.sessions | set(extra_sessions)
        )

        with closing(
            sqlite3.connect(
                self.database.as_uri() + "?mode=ro",
                uri=True,
                timeout=5,
            )
        ) as connection:
            connection.execute(
                "PRAGMA query_only = ON"
            )

            rows = connection.execute(
                "SELECT payload, digest "
                "FROM root_state WHERE singleton = 1"
            ).fetchall()

            self.assertEqual(len(rows), 1)

            payload, digest = rows[0]

            self.assertIs(type(payload), bytes)
            self.assertIs(type(digest), str)

            self.assertEqual(
                hashlib.sha256(payload).hexdigest(),
                digest,
            )

            fields = json.loads(payload)

            self.assertIs(type(fields), list)
            self.assertEqual(len(fields), 8)
            self.assertIs(type(fields[4]), int)

            self.assertEqual(
                fields[4],
                revision,
            )

            self.assertEqual(
                digest,
                DIGESTS[revision],
            )

            self.assertEqual(
                connection.execute(
                    "SELECT session FROM consumed_sessions "
                    "ORDER BY session"
                ).fetchall(),
                [
                    (session,)
                    for session in sorted(
                        expected_sessions
                    )
                ],
            )

            self.assertEqual(
                connection.execute(
                    "PRAGMA quick_check"
                ).fetchall(),
                [("ok",)],
            )

    def assert_clean_client(self, client, proxy):
        self.assertEqual(client._held.phase, "idle")
        self.assertIsNone(client._held.session)
        self.assertIsNone(client._held.reference)
        self.assertFalse(client._held.poisoned)

        self.assertEqual(proxy._held.phase, "idle")
        self.assertIsNone(proxy._held.session)
        self.assertIsNone(proxy._held.owner)
        self.assertIsNone(proxy._held.reader)
        self.assertIsNone(proxy._held.writer)

    def assert_completed(
        self,
        child,
        operations,
        initial_revision,
        final_revision,
        expected_session=None,
    ):
        report_path = self.reports / (
            "provider-" + str(child.pid) + ".json"
        )

        report = None

        if report_path.is_file():
            report = json.loads(
                report_path.read_text(
                    encoding="utf-8"
                )
            )

        self.assertEqual(
            child.poll(),
            0,
            repr(report),
        )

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

        self.assertIsNotNone(report)

        self.assertEqual(
            report["status"],
            "GREEN",
        )

        self.assertEqual(
            report["pid"],
            child.pid,
        )

        self.assertEqual(
            report["ppid"],
            os.getpid(),
        )

        self.assertNotEqual(
            report["pid"],
            os.getpid(),
        )

        self.assertEqual(
            report["fingerprint"],
            self.fingerprint,
        )

        for field in (
            "provider_cleanup",
            "sqlite_cleanup",
            "server_returned",
        ):
            self.assertIs(
                report[field],
                True,
            )

        self.assertEqual(
            report["initial_revision"],
            initial_revision,
        )

        self.assertEqual(
            report["initial_digest"],
            DIGESTS[initial_revision],
        )

        self.assertEqual(
            report["final_revision"],
            final_revision,
        )

        self.assertEqual(
            report["final_digest"],
            DIGESTS[final_revision],
        )

        events = report["events"]

        self.assertEqual(
            [
                event["operation"]
                for event in events
            ],
            operations,
        )

        session = bytes.fromhex(
            events[0]["session"]
        )

        self.assertEqual(len(session), 32)

        self.assertNotIn(
            session,
            self.sessions,
        )

        if expected_session is not None:
            self.assertEqual(
                session,
                expected_session,
            )

        self.assertTrue(
            all(
                event["session"] == session.hex()
                for event in events
            )
        )

        challenges = [
            bytes.fromhex(
                event["challenge"]
            )
            for event in events
        ]

        self.assertEqual(
            challenges[0],
            session,
        )

        self.assertTrue(
            all(
                len(challenge) == 32
                for challenge in challenges
            )
        )

        self.assertEqual(
            len(set(challenges)),
            len(challenges),
        )

        self.assertFalse(
            self.challenges.intersection(
                challenges
            )
        )

        self.sessions.add(session)
        self.challenges.update(challenges)

        self.assert_database(final_revision)
        self.assert_fence("FREE")

    def exercise_read(
        self,
        client,
        proxy,
        expected,
    ):
        count = len(self.children)

        with patch.object(
            subprocess,
            "Popen",
            new=self.observed_popen,
        ):
            observed = client.read()

        self.assertEqual(
            observed,
            expected,
        )

        self.assertIs(
            type(observed),
            type(expected),
        )

        self.assertEqual(
            len(self.children),
            count + 1,
        )

        self.assert_clean_client(
            client,
            proxy,
        )

        self.assert_completed(
            self.children[-1],
            ["hold", "read", "finish"],
            expected.revision,
            expected.revision,
        )

    def exercise_held_cas(self, client, proxy):
        count = len(self.children)

        with patch.object(
            subprocess,
            "Popen",
            new=self.observed_popen,
        ):
            with client.exclusive():
                self.assertEqual(
                    len(self.children),
                    count + 1,
                )

                child = self.children[-1]

                self.assertIsNone(child.poll())

                session = client._held.session

                self.assertIs(type(session), bytes)
                self.assertEqual(len(session), 32)

                self.assertNotIn(
                    session,
                    self.sessions,
                )

                self.assert_fence("BLOCKED")

                self.assertEqual(
                    client.read(),
                    self.initial,
                )

                reference = client.compare_and_set(
                    expected=self.initial.reference(),
                    replacement=self.pending,
                )

                self.assertEqual(
                    reference,
                    self.pending.reference(),
                )

                self.assertIs(
                    type(reference),
                    type(self.pending.reference()),
                )

                self.assert_fence("BLOCKED")

                self.assert_database(
                    2,
                    extra_sessions={session},
                )

                self.assertEqual(
                    client.read(),
                    self.pending,
                )

                self.assertEqual(
                    len(self.children),
                    count + 1,
                )

                self.assertIsNone(child.poll())

                self.assert_fence("BLOCKED")

        self.assert_clean_client(
            client,
            proxy,
        )

        self.assert_completed(
            child,
            [
                "hold",
                "read",
                "cas",
                "read",
                "finish",
            ],
            1,
            2,
            expected_session=session,
        )

    def assert_final(
        self,
        expected,
        provider_count,
        challenge_count,
    ):
        self.assertEqual(
            len(self.enrollment_children),
            1,
        )

        self.assertEqual(
            len(self.children),
            provider_count,
        )

        self.assertEqual(
            len({
                child.pid
                for child in self.children
            }),
            provider_count,
        )

        self.assertEqual(
            len(self.sessions),
            provider_count,
        )

        self.assertEqual(
            len(self.challenges),
            challenge_count,
        )

        self.assertEqual(
            len(list(
                self.reports.glob("provider-*.json")
            )),
            provider_count,
        )

        self.assertEqual(
            list(self.reports.glob("*.tmp")),
            [],
        )

        self.assertEqual(
            self.backend.read(),
            expected,
        )

        sm = self.modules["sqlite"]

        self.assertFalse(
            sm._active_context_stacks()
        )

        self.assertFalse(
            sm._active_leases()
        )

        self.assert_database(
            expected.revision
        )

        self.assert_fence("FREE")

    def test_01_live_authenticated_read(self):
        factory, proxy, client = self.new_transport()

        self.exercise_read(
            client,
            proxy,
            self.initial,
        )

        self.assert_final(
            self.initial,
            provider_count=1,
            challenge_count=3,
        )

    def test_02_live_held_read_and_cas(self):
        factory, proxy, client = self.new_transport()

        self.exercise_held_cas(
            client,
            proxy,
        )

        self.assert_final(
            self.pending,
            provider_count=1,
            challenge_count=5,
        )

    def test_03_cold_transport_recovers_durable_root(self):
        first = self.new_transport()

        self.exercise_held_cas(
            first[2],
            first[1],
        )

        second = self.new_transport()

        for previous, fresh in zip(first, second):
            self.assertIsNot(previous, fresh)

        self.exercise_read(
            second[2],
            second[1],
            self.pending,
        )

        self.assert_final(
            self.pending,
            provider_count=2,
            challenge_count=8,
        )


if __name__ == "__main__":
    unittest.main()
