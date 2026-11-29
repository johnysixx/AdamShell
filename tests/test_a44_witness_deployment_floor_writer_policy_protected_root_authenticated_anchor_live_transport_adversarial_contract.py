"""Permanent adversarial process transport contracts.

Each testcase uses an independent SQLite root and independently
generated test enrollment.

The production server, provider, signer, process connection,
transport proxy and authenticated client remain in use.

Only the selected test response or enrollment is modified.
No production verification is disabled.

The initial enrollment binding is a trusted provisioning boundary.
RELEASED is an unsigned transport control acknowledgement.
"""

import hashlib
import importlib
import json
import os
import runpy
import sqlite3
import struct
import subprocess
import sys
import unittest

from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from cryptography.exceptions import InvalidSignature


TEST_SOURCE = Path(__file__).resolve()
REPOSITORY = TEST_SOURCE.parents[1]

FIXTURE_NAME = (
    "test_a44_witness_deployment_floor_"
    "writer_policy_protected_root_"
    "authenticated_anchor_end_to_end_transport_contract"
)

FIXTURE_SOURCE = (
    REPOSITORY / "tests" / (FIXTURE_NAME + ".py")
)

CHILD_BOOTSTRAP = (
    "import hashlib,json,runpy,sys;"
    "from pathlib import Path;"
    "sys.path[:]=json.loads(sys.argv[1]);"
    "source=Path(sys.argv[2]);"
    "config=json.loads(sys.argv[3]);"
    "actual=hashlib.sha256(source.read_bytes()).hexdigest().upper();"
    "actual==config['contract_hash'] or "
    "sys.exit('Unexpected adversarial contract source');"
    "namespace=runpy.run_path(str(source));"
    "namespace['adversarial_child'](config)"
)

SIGNATURE_ERROR = (
    "Invalid protected root operation signature."
)

SCENARIOS = {
    "F01": (
        "wrong_client_pin", "hold",
        ["hold"], 1, False,
        SIGNATURE_ERROR,
    ),
    "F02": (
        "hold_signature", "hold",
        ["hold"], 1, False,
        SIGNATURE_ERROR,
    ),
    "F03": (
        "read_state", "read",
        ["hold", "read"], 1, False,
        SIGNATURE_ERROR,
    ),
    "F04": (
        "read_replay", "read2",
        ["hold", "read", "read"], 1, False,
        "Anchor response challenge mismatch.",
    ),
    "F05": (
        "foreign_session", "read",
        ["hold", "read"], 1, False,
        "Anchor response session mismatch.",
    ),
    "F06": (
        "foreign_challenge", "read",
        ["hold", "read"], 1, False,
        "Anchor response challenge mismatch.",
    ),
    "F07": (
        "truncated_frame", "read",
        ["hold", "read"], 1, False,
        "Truncated protected anchor wire frame.",
    ),
    "F08": (
        "oversized_frame", "read",
        ["hold", "read"], 1, False,
        "Invalid protected anchor wire frame size.",
    ),
    "F09": (
        "foreign_release", "release",
        ["hold", "cas", "finish", "released"],
        2, True,
        "Invalid protected anchor RELEASED acknowledgement.",
    ),
    "F10": (
        "nonzero_after_release", "release",
        ["hold", "cas", "finish", "released"],
        2, True,
        "Protected anchor child exited with code 79.",
    ),
    "F11": (
        "cas_signature", "cas",
        ["hold", "cas"], 2, False,
        SIGNATURE_ERROR,
    ),
    "F12": (
        "foreign_first_binding", "hold",
        ["hold"], 1, False,
        SIGNATURE_ERROR,
    ),
}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest().upper()


def canonical(value):
    return json.dumps(
        value,
        ensure_ascii=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("ascii")


def flip_hex(value):
    raw = bytes.fromhex(value)

    require(bool(raw), "Empty mutation field.")

    return (
        bytes([raw[0] ^ 1]) + raw[1:]
    ).hex()


def adversarial_child(config):
    # No diagnostic text is written to stdout.
    # Standard output belongs exclusively to binary frames.

    mode = config["adversarial_mode"]

    directory = Path(config["directory"]).resolve()
    journal = Path(config["adversarial_journal"]).resolve()

    require(
        journal.is_relative_to(directory)
        and not journal.exists(),
        "Fresh isolated adversarial journal required.",
    )

    require(
        sha(FIXTURE_SOURCE.read_bytes())
        == config["fixture_hash"],
        "Unexpected integration fixture source.",
    )

    namespace = runpy.run_path(
        str(FIXTURE_SOURCE),
        run_name="a44_permanent_adversarial_fixture",
    )

    load = namespace["load_production"]
    provider_child = namespace["provider_child"]

    root = load("root")
    em = load("enrollment")
    wire = load("wire")
    server = load("server")

    for key, module in (
        ("root", root),
        ("enrollment", em),
        ("wire", wire),
        ("server", server),
    ):
        require(
            sha(Path(module.__file__).read_bytes())
            == config["source_hashes"][key],
            "Unexpected production source: " + key,
        )

    require(
        wire.MAX_FRAME_BYTES == 512 * 1024,
        "Unexpected frame limit.",
    )

    fields = config["identity"]

    identity = root.ProtectedDeploymentIdentity(
        deployment_id=fields["deployment_id"],
        configuration_sha256=fields[
            "configuration_sha256"
        ],
        provisioning_nonce=bytes.fromhex(
            fields["provisioning_nonce"]
        ),
    )

    def event(kind, **details):
        record = {
            "kind": kind,
            "mode": mode,
            "pid": os.getpid(),
            "ppid": os.getppid(),
            **details,
        }

        with journal.open(
            "a",
            encoding="utf-8",
            newline="\n",
        ) as handle:
            handle.write(
                json.dumps(
                    record,
                    sort_keys=True,
                ) + "\n"
            )

            handle.flush()
            os.fsync(handle.fileno())

    if mode == "foreign_first_binding":
        from cryptography.hazmat.primitives.asymmetric.ed25519 import (
            Ed25519PrivateKey,
        )

        from cryptography.hazmat.primitives.serialization import (
            Encoding,
            PrivateFormat,
            NoEncryption,
        )

        original_key = config["public_key"]
        original_fingerprint = config["fingerprint"]

        signer = Ed25519PrivateKey.generate()
        public = signer.public_key().public_bytes_raw()

        require(
            public.hex() != original_key,
            "Foreign test key must differ.",
        )

        foreign_path = (
            directory / "foreign-test-signing-key.bin"
        )

        require(
            foreign_path.is_relative_to(directory),
            "Foreign key outside test fixture.",
        )

        with foreign_path.open("xb") as handle:
            handle.write(
                signer.private_bytes(
                    Encoding.Raw,
                    PrivateFormat.Raw,
                    NoEncryption(),
                )
            )

            handle.flush()
            os.fsync(handle.fileno())

        alternate = (
            em.PinnedProtectedRootAnchorEnrollment(
                identity=identity,
                anchor_id=config["anchor_id"],
                anchor_public_key=public,
                enrollment_epoch=1,
            )
        )

        config["key_path"] = str(foreign_path)
        config["public_key"] = public.hex()
        config["fingerprint"] = alternate.fingerprint()

        require(
            config["fingerprint"] != original_fingerprint,
            "Foreign enrollment fingerprint must differ.",
        )

        event(
            "foreign_enrollment",
            original_public_key=original_key,
            foreign_public_key=config["public_key"],
            original_fingerprint=original_fingerprint,
            foreign_fingerprint=config["fingerprint"],
        )

    class AdversarialWriter:

        def __init__(self, writer):
            self.writer = writer
            self.buffer = bytearray()
            self.first_read = None
            self.read_count = 0
            self.mutation_count = 0

        def write(self, raw):
            require(
                type(raw) is bytes and bool(raw),
                "Unexpected original frame write.",
            )

            self.buffer.extend(raw)

            require(
                len(self.buffer)
                <= wire.MAX_FRAME_BYTES + 4,
                "Original response exceeds frame limit.",
            )

            return len(raw)

        def emit(self, raw):
            offset = 0

            while offset < len(raw):
                count = self.writer.write(
                    raw[offset:]
                )

                require(
                    type(count) is int
                    and 0 < count <= len(raw) - offset,
                    "Invalid underlying write result.",
                )

                offset += count

            self.writer.flush()

        def flush(self):
            original_frame = bytes(self.buffer)
            self.buffer.clear()

            require(
                len(original_frame) >= 5,
                "Incomplete original production frame.",
            )

            declared = struct.unpack(
                ">I", original_frame[:4]
            )[0]

            payload = original_frame[4:]

            require(
                declared == len(payload)
                and 0 < declared <= wire.MAX_FRAME_BYTES,
                "Invalid original production frame.",
            )

            original = json.loads(
                payload.decode("ascii")
            )

            require(
                type(original) is list
                and len(original) in (3, 6)
                and canonical(original) == payload,
                "Original response must be canonical.",
            )

            operation = original[1]
            session = original[2]

            challenge = None
            revision = None
            state_digest = None

            changed = list(original)
            outgoing = original_frame

            mutation = None
            exit_code = None

            if operation == "released":
                require(
                    len(original) == 3
                    and original[0]
                    == "AdamShell/A44/protected-root-anchor-control/v1",
                    "Unexpected RELEASED envelope.",
                )

                if mode == "foreign_release":
                    changed[2] = flip_hex(changed[2])
                    mutation = mode

                elif mode == "nonzero_after_release":
                    mutation = mode
                    exit_code = 79

            else:
                require(
                    len(original) == 6
                    and operation in (
                        "hold", "read", "cas", "finish"
                    ),
                    "Unexpected signed response.",
                )

                decoded = wire.decode_response(
                    payload,
                    identity=identity,
                )

                challenge = decoded.challenge.hex()
                revision = decoded.state.revision
                state_digest = (
                    decoded.state.reference().sha256
                )

                require(
                    decoded.operation == operation
                    and decoded.session.hex() == session
                    and challenge == original[3]
                    and state_digest == original[4][1]
                    and len(bytes.fromhex(original[5])) == 64,
                    "Original signed response mismatch.",
                )

                if operation == "read":
                    self.read_count += 1

                    if self.read_count == 1:
                        self.first_read = payload

                if operation == "hold" and mode in {
                    "wrong_client_pin",
                    "foreign_first_binding",
                }:
                    mutation = mode

                elif (
                    operation == "hold"
                    and mode == "hold_signature"
                ):
                    changed[5] = flip_hex(changed[5])
                    mutation = mode

                elif (
                    operation == "read"
                    and mode == "read_state"
                ):
                    changed[4] = list(
                        config["replacement_state"]
                    )

                    require(
                        changed[4] != original[4],
                        "Replacement root did not change.",
                    )

                    mutation = mode

                elif (
                    operation == "read"
                    and mode == "read_replay"
                    and self.read_count == 2
                ):
                    require(
                        self.first_read is not None,
                        "Prior signed READ unavailable.",
                    )

                    replayed = json.loads(
                        self.first_read.decode("ascii")
                    )

                    require(
                        replayed[1] == "read"
                        and replayed[2] == session
                        and replayed[3] != challenge,
                        "Expected prior distinct READ challenge.",
                    )

                    outgoing = wire.encode_frame(
                        self.first_read
                    )

                    mutation = mode

                elif (
                    operation == "read"
                    and mode == "foreign_session"
                ):
                    changed[2] = flip_hex(changed[2])
                    mutation = mode

                elif (
                    operation == "read"
                    and mode == "foreign_challenge"
                ):
                    changed[3] = flip_hex(changed[3])
                    mutation = mode

                elif (
                    operation == "read"
                    and mode == "truncated_frame"
                ):
                    outgoing = original_frame[:-1]
                    mutation = mode
                    exit_code = 78

                elif (
                    operation == "read"
                    and mode == "oversized_frame"
                ):
                    outgoing = struct.pack(
                        ">I",
                        wire.MAX_FRAME_BYTES + 1,
                    )

                    mutation = mode
                    exit_code = 78

                elif (
                    operation == "cas"
                    and mode == "cas_signature"
                ):
                    changed[5] = flip_hex(changed[5])
                    mutation = mode

            if changed != original:
                altered_payload = canonical(changed)

                if operation != "released":
                    altered = wire.decode_response(
                        altered_payload,
                        identity=identity,
                    )

                    require(
                        altered.operation == operation,
                        "Mutation changed operation.",
                    )

                    if mode == "read_state":
                        require(
                            altered.state.revision == 2
                            and altered.state.reference().sha256
                            == config["replacement_state"][1],
                            "Replacement state is not canonical.",
                        )

                outgoing = wire.encode_frame(
                    altered_payload
                )

            if mutation is not None:
                self.mutation_count += 1

                require(
                    self.mutation_count == 1,
                    "Mutation occurred more than once.",
                )

            event(
                "frame",
                operation=operation,
                session=session,
                challenge=challenge,
                revision=revision,
                digest=state_digest,
                mutation=mutation,
                original_frame_sha256=sha(original_frame),
                outgoing_frame_sha256=sha(outgoing),
                original_frame_bytes=len(original_frame),
                outgoing_frame_bytes=len(outgoing),
                original_declared_size=declared,
                outgoing_declared_size=struct.unpack(
                    ">I", outgoing[:4]
                )[0],
                provider_fingerprint=config["fingerprint"],
            )

            self.emit(outgoing)

            if exit_code is not None:
                os._exit(exit_code)

    original_serve = server.serve_anchor_session

    def observed_serve(
        *,
        provider,
        identity,
        reader,
        writer,
    ):
        return original_serve(
            provider=provider,
            identity=identity,
            reader=reader,
            writer=AdversarialWriter(writer),
        )

    # The production server remains responsible for
    # request handling, fencing and actual durable CAS.

    with patch.object(
        server,
        "serve_anchor_session",
        new=observed_serve,
    ):
        provider_child(config)


class A44LiveAdversarialTransportContractTests(
    unittest.TestCase
):

    def setUp(self):
        self.e2e = importlib.import_module(
            FIXTURE_NAME
        )

        self.assertEqual(
            Path(self.e2e.__file__).resolve(),
            FIXTURE_SOURCE.resolve(),
        )

        fixture_class = (
            self.e2e
            .A44LiveEndToEndTransportContractTests
        )

        self.fixture = fixture_class(
            "test_01_live_authenticated_read"
        )

        self.addCleanup(self.cleanup_fixture)
        self.fixture.setUp()

        f = self.fixture

        self.assertTrue(
            f.directory.is_dir()
        )

        self.assertFalse(
            f.directory.is_relative_to(REPOSITORY)
        )

        self.assertTrue(
            f.database.is_relative_to(f.directory)
        )

        self.assertEqual(
            len(f.enrollment_children), 1
        )

        self.assertEqual(f.children, [])
        self.assertEqual(f.sessions, set())

        f.assert_database(1)
        f.assert_fence("FREE")

        snapshot = self.registry_snapshot()

        self.assertIsNone(
            self.binding_fingerprint(snapshot)
        )

        self.assertEqual(snapshot[1], ())

    def cleanup_fixture(self):
        self.assertTrue(
            self.fixture.doCleanups(),
            "End-to-end fixture cleanup failed.",
        )

    def assert_closed(self, child):
        self.assertIsNotNone(
            child.poll(),
            "Actual child remains alive.",
        )

        self.assertTrue(
            all(
                stream is None or stream.closed
                for stream in (
                    child.stdin,
                    child.stdout,
                    child.stderr,
                )
            ),
            "Actual child pipe remains open.",
        )

    def registry_snapshot(self):
        f = self.fixture

        with closing(
            sqlite3.connect(
                f.database.as_uri() + "?mode=ro",
                uri=True,
                timeout=5,
            )
        ) as connection:
            connection.execute(
                "PRAGMA query_only = ON"
            )

            metadata = connection.execute(
                "SELECT singleton, enrollment, history_digest "
                "FROM session_metadata"
            ).fetchall()

            sessions = connection.execute(
                "SELECT session FROM consumed_sessions "
                "ORDER BY session"
            ).fetchall()

        self.assertEqual(len(metadata), 1)
        self.assertEqual(metadata[0][0], 1)

        return metadata[0], tuple(sessions)

    def binding_fingerprint(self, snapshot):
        enrollment = snapshot[0][1]

        if enrollment is None:
            return None

        self.assertIs(type(enrollment), bytes)

        fields = json.loads(
            enrollment.decode("ascii")
        )

        self.assertIs(type(fields), list)
        self.assertEqual(len(fields), 6)

        self.assertEqual(
            fields[0],
            "AdamShell/A44/protected-root-anchor-session-registry/v2",
        )

        self.assertEqual(
            canonical(fields), enrollment
        )

        fingerprint = fields[-1]

        self.assertIs(type(fingerprint), str)
        self.assertEqual(len(fingerprint), 64)

        self.assertEqual(
            bytes.fromhex(fingerprint).hex(),
            fingerprint,
        )

        return fingerprint

    def new_adversarial_transport(self, mode):
        f = self.fixture

        Factory = (
            f.modules["process"]
            .ProtectedRootAnchorProcessConnectionFactory
        )

        Proxy = (
            f.modules["proxy"]
            .ProtectedRootAnchorTransportProxy
        )

        Client = (
            f.modules["client"]
            .AuthenticatedProtectedRootAnchorClient
        )

        Enrollment = (
            f.modules["enrollment"]
            .PinnedProtectedRootAnchorEnrollment
        )

        payload, digest = (
            f.modules["storage"]._encode_state(
                f.pending
            )
        )

        self.assertIs(type(payload), bytes)

        self.assertEqual(
            hashlib.sha256(payload).hexdigest(),
            digest,
        )

        self.assertEqual(
            digest,
            f.pending.reference().sha256,
        )

        journal = (
            f.directory / "adversarial-events.jsonl"
        )

        self.assertFalse(journal.exists())

        self.assertTrue(
            journal.is_relative_to(f.directory)
        )

        config = dict(f.config)

        config.update({
            "adversarial_mode": mode,
            "adversarial_journal": str(journal),
            "fixture_hash": sha(
                FIXTURE_SOURCE.read_bytes()
            ),
            "contract_hash": sha(
                TEST_SOURCE.read_bytes()
            ),
            "replacement_state": [
                payload.hex(),
                digest,
            ],
        })

        command = (
            f.base_python,
            "-B",
            "-u",
            "-c",
            CHILD_BOOTSTRAP,
            json.dumps(f.search_path),
            str(TEST_SOURCE),
            json.dumps(config),
        )

        self.assertLess(
            len(subprocess.list2cmdline(command)),
            30000,
        )

        enrollment = f.enrollment

        if mode == "wrong_client_pin":
            alternate_key = (
                f.fixture.pin.anchor_public_key
            )

            self.assertNotEqual(
                alternate_key,
                f.enrollment.anchor_public_key,
            )

            enrollment = Enrollment(
                identity=f.initial.identity,
                anchor_id=f.enrollment.anchor_id,
                anchor_public_key=alternate_key,
                enrollment_epoch=f.enrollment.enrollment_epoch,
            )

            self.assertNotEqual(
                enrollment.fingerprint(),
                f.fingerprint,
            )

            self.assertEqual(
                config["fingerprint"],
                f.fingerprint,
            )

            self.assertEqual(
                config["public_key"],
                f.enrollment.anchor_public_key.hex(),
            )

        factory = Factory.from_command(
            command=command,
            cwd=REPOSITORY,
            io_timeout=15.0,
            session_timeout=90.0,
            exit_timeout=20.0,
        )

        proxy = Proxy.from_connection_factory(
            identity=f.initial.identity,
            connection_factory=factory,
        )

        client = Client.from_provider(
            provider=proxy,
            enrollment=enrollment,
        )

        self.assertIs(type(factory), Factory)
        self.assertIs(type(proxy), Proxy)
        self.assertIs(type(client), Client)

        self.assertEqual(
            f.children, [],
            "Transport construction is not lazy.",
        )

        return factory, proxy, client, journal

    def exception_chain(self, exc):
        chain = []
        seen = set()

        while exc is not None and id(exc) not in seen:
            seen.add(id(exc))
            chain.append(exc)

            exc = exc.__cause__ or exc.__context__

        return chain

    def verify_records(
        self,
        child,
        journal,
        mode,
        operations,
        held_session,
    ):
        f = self.fixture

        self.assertTrue(journal.is_file())

        records = [
            json.loads(line)
            for line in journal.read_text(
                encoding="utf-8"
            ).splitlines()
            if line
        ]

        self.assertTrue(records)

        self.assertTrue(
            all(
                record["pid"] == child.pid
                and record["ppid"] == os.getpid()
                and record["mode"] == mode
                for record in records
            )
        )

        frames = [
            item for item in records
            if item["kind"] == "frame"
        ]

        foreign = [
            item for item in records
            if item["kind"] == "foreign_enrollment"
        ]

        self.assertEqual(
            len(records),
            len(frames) + len(foreign),
        )

        self.assertEqual(
            [item["operation"] for item in frames],
            operations,
        )

        mutations = [
            item for item in frames
            if item["mutation"] is not None
        ]

        self.assertEqual(len(mutations), 1)

        changed = mutations[0]

        self.assertEqual(changed["mutation"], mode)
        self.assertEqual(changed, frames[-1])

        session = bytes.fromhex(
            frames[0]["session"]
        )

        self.assertEqual(len(session), 32)
        self.assertNotIn(session, f.sessions)

        self.assertTrue(
            all(
                item["session"] == session.hex()
                for item in frames
            )
        )

        if held_session is not None:
            self.assertEqual(session, held_session)

        signed = [
            item for item in frames
            if item["operation"] != "released"
        ]

        challenges = [
            bytes.fromhex(item["challenge"])
            for item in signed
        ]

        self.assertEqual(challenges[0], session)

        self.assertTrue(
            all(
                len(challenge) == 32
                for challenge in challenges
            )
        )

        self.assertEqual(
            len(challenges),
            len(set(challenges)),
        )

        for item in signed:
            expected_revision = (
                2 if item["operation"] in {
                    "cas", "finish"
                }
                else 1
            )

            self.assertEqual(
                item["revision"],
                expected_revision,
            )

            self.assertEqual(
                item["digest"],
                self.e2e.DIGESTS[expected_revision],
            )

        for item in frames:
            self.assertEqual(
                item["original_frame_bytes"],
                item["original_declared_size"] + 4,
            )

            self.assertGreater(
                item["original_declared_size"], 0
            )

            self.assertLessEqual(
                item["original_declared_size"],
                512 * 1024,
            )

            if item["mutation"] is None:
                self.assertEqual(
                    item["original_frame_sha256"],
                    item["outgoing_frame_sha256"],
                )

        if mode == "foreign_first_binding":
            self.assertEqual(len(foreign), 1)

            self.assertEqual(
                foreign[0]["original_fingerprint"],
                f.fingerprint,
            )

            self.assertEqual(
                foreign[0]["original_public_key"],
                f.enrollment.anchor_public_key.hex(),
            )

            self.assertNotEqual(
                foreign[0]["foreign_public_key"],
                foreign[0]["original_public_key"],
            )

            fingerprint = foreign[0][
                "foreign_fingerprint"
            ]

            self.assertNotEqual(
                fingerprint,
                f.fingerprint,
            )

        else:
            self.assertEqual(foreign, [])
            fingerprint = f.fingerprint

        self.assertTrue(
            all(
                item["provider_fingerprint"] == fingerprint
                for item in frames
            )
        )

        if mode in {
            "wrong_client_pin",
            "foreign_first_binding",
            "nonzero_after_release",
        }:
            self.assertEqual(
                changed["original_frame_sha256"],
                changed["outgoing_frame_sha256"],
            )

        else:
            self.assertNotEqual(
                changed["original_frame_sha256"],
                changed["outgoing_frame_sha256"],
            )

        if mode == "read_replay":
            self.assertEqual(len(signed), 3)

            self.assertEqual(
                changed["outgoing_frame_sha256"],
                signed[1]["original_frame_sha256"],
            )

            self.assertNotEqual(
                changed["challenge"],
                signed[1]["challenge"],
            )

        if mode == "truncated_frame":
            self.assertEqual(
                changed["outgoing_frame_bytes"],
                changed["original_frame_bytes"] - 1,
            )

            self.assertEqual(
                changed["outgoing_declared_size"],
                changed["original_declared_size"],
            )

        if mode == "oversized_frame":
            self.assertEqual(
                changed["outgoing_frame_bytes"], 4
            )

            self.assertEqual(
                changed["outgoing_declared_size"],
                512 * 1024 + 1,
            )

        if mode == "nonzero_after_release":
            self.assertEqual(
                changed["operation"], "released"
            )

            self.assertEqual(child.returncode, 79)

        if mode == "truncated_frame":
            self.assertEqual(child.returncode, 78)

        elif mode == "oversized_frame":
            # The client rejects the oversized header before
            # reading a body. Process cleanup may terminate
            # the child before its injected exit executes.
            self.assertIn(child.returncode, (1, 78))

        return session, challenges, fingerprint

    def reject_incompatible_recovery(
        self,
        fresh,
        before,
    ):
        f = self.fixture

        with self.assertRaises(ValueError) as caught:
            with patch.object(
                subprocess,
                "Popen",
                new=f.observed_popen,
            ):
                fresh[2].read()

        self.assertEqual(
            str(caught.exception),
            "Missing protected anchor transport response.",
        )

        self.assertEqual(len(f.children), 2)

        child = f.children[-1]

        self.assert_closed(child)
        self.assertNotEqual(child.returncode, 0)

        report_path = f.reports / (
            "provider-" + str(child.pid) + ".json"
        )

        self.assertTrue(report_path.is_file())

        report = json.loads(
            report_path.read_text(
                encoding="utf-8"
            )
        )

        self.assertEqual(report["status"], "ERROR")
        self.assertEqual(report["pid"], child.pid)
        self.assertEqual(report["ppid"], os.getpid())
        self.assertEqual(report["events"], [])

        self.assertIn(
            "Integrated session registry enrollment mismatch.",
            report["traceback"],
        )

        f.assert_clean_client(fresh[2], fresh[1])
        f.assert_fence("FREE")

        self.assertEqual(
            self.registry_snapshot(),
            before,
            "Rejected enrollment changed registry binding or history.",
        )

        self.assertEqual(
            f.backend.read(),
            f.initial,
        )

        self.assertEqual(len(f.sessions), 1)
        f.assert_database(1)

    def exercise_adversarial(self, scenario):
        f = self.fixture

        (
            mode,
            expected_stage,
            operations,
            revision,
            expected_acknowledged,
            expected_error,
        ) = SCENARIOS[scenario]

        factory, proxy, client, journal = (
            self.new_adversarial_transport(mode)
        )

        stage = "hold"
        acknowledged = False
        held_session = None

        with self.assertRaises(ValueError) as caught:
            with patch.object(
                subprocess,
                "Popen",
                new=f.observed_popen,
            ):
                with client.exclusive():
                    self.assertEqual(len(f.children), 1)

                    self.assertIsNone(
                        f.children[0].poll()
                    )

                    held_session = client._held.session

                    self.assertIs(
                        type(held_session), bytes
                    )

                    self.assertEqual(
                        len(held_session), 32
                    )

                    f.assert_fence("BLOCKED")

                    if expected_stage == "hold":
                        self.fail(
                            "Adversarial HOLD was accepted."
                        )

                    if mode in {
                        "foreign_release",
                        "nonzero_after_release",
                        "cas_signature",
                    }:
                        stage = "cas"

                        reference = client.compare_and_set(
                            expected=f.initial.reference(),
                            replacement=f.pending,
                        )

                        self.assertEqual(
                            reference,
                            f.pending.reference(),
                        )

                        acknowledged = True

                        if mode == "cas_signature":
                            self.fail(
                                "Altered CAS signature was accepted."
                            )

                        f.assert_fence("BLOCKED")

                        f.assert_database(
                            2,
                            extra_sessions={held_session},
                        )

                        stage = "release"

                    elif mode == "read_replay":
                        stage = "read"

                        self.assertEqual(
                            client.read(),
                            f.initial,
                        )

                        stage = "read2"

                        client.read()

                        self.fail(
                            "Stale signed READ was accepted."
                        )

                    else:
                        stage = "read"

                        client.read()

                        self.fail(
                            "Adversarial READ was accepted."
                        )

                self.fail(
                    "Adversarial session completed successfully."
                )

        failure = caught.exception

        self.assertEqual(stage, expected_stage)

        self.assertEqual(
            str(failure),
            expected_error,
        )

        if expected_error == SIGNATURE_ERROR:
            self.assertTrue(
                any(
                    isinstance(item, InvalidSignature)
                    for item in self.exception_chain(
                        failure
                    )
                ),
                "Actual Ed25519 signature rejection required.",
            )

        self.assertEqual(
            acknowledged,
            expected_acknowledged,
        )

        self.assertEqual(
            len(f.children), 1,
            "Automatic reconnect or blind CAS retry.",
        )

        child = f.children[0]

        self.assert_closed(child)
        f.assert_clean_client(client, proxy)

        session, challenges, fingerprint = (
            self.verify_records(
                child,
                journal,
                mode,
                operations,
                held_session,
            )
        )

        f.assert_fence("FREE")

        expected_state = (
            f.pending
            if revision == 2
            else f.initial
        )

        self.assertEqual(
            f.backend.read(),
            expected_state,
        )

        sm = f.modules["sqlite"]

        self.assertFalse(
            sm._active_context_stacks()
        )

        self.assertFalse(
            sm._active_leases()
        )

        f.sessions.add(session)
        f.challenges.update(challenges)

        f.assert_database(revision)

        after_rejection = self.registry_snapshot()

        self.assertEqual(
            self.binding_fingerprint(
                after_rejection
            ),
            fingerprint,
        )

        self.assertEqual(
            after_rejection[1],
            ((session,),),
        )

        fresh = f.new_transport()

        for previous, replacement in zip(
            (factory, proxy, client),
            fresh,
        ):
            self.assertIsNot(
                previous, replacement
            )

        if mode == "foreign_first_binding":
            self.assertNotEqual(
                fingerprint,
                f.fingerprint,
            )

            self.reject_incompatible_recovery(
                fresh,
                after_rejection,
            )

            self.assertEqual(len(f.sessions), 1)

            self.assertEqual(
                self.registry_snapshot(),
                after_rejection,
            )

        else:
            self.assertEqual(
                fingerprint,
                f.fingerprint,
            )

            f.exercise_read(
                fresh[2],
                fresh[1],
                expected_state,
            )

            self.assertEqual(len(f.children), 2)
            self.assertEqual(len(f.sessions), 2)

            self.assertIn(session, f.sessions)

            self.assertEqual(
                len(f.sessions - {session}), 1
            )

            self.assertEqual(
                len(f.challenges),
                len(challenges) + 3,
            )

            final_registry = (
                self.registry_snapshot()
            )

            self.assertEqual(
                final_registry[0][1],
                after_rejection[0][1],
            )

            self.assertEqual(
                self.binding_fingerprint(
                    final_registry
                ),
                f.fingerprint,
            )

            self.assertEqual(
                f.children[-1].returncode, 0
            )

        self.assertEqual(len(f.children), 2)

        self.assertEqual(
            len({
                process.pid
                for process in f.children
            }),
            2,
        )

        self.assertEqual(
            f.backend.read(),
            expected_state,
        )

        self.assertFalse(
            sm._active_context_stacks()
        )

        self.assertFalse(
            sm._active_leases()
        )

        f.assert_database(revision)
        f.assert_fence("FREE")

        f.assert_clean_client(client, proxy)
        f.assert_clean_client(fresh[2], fresh[1])

        for process in (
            f.children + f.enrollment_children
        ):
            self.assert_closed(process)

    def test_01_wrong_client_pin_preserves_trusted_binding(self):
        self.exercise_adversarial("F01")

    def test_02_altered_hold_signature_is_rejected(self):
        self.exercise_adversarial("F02")

    def test_03_altered_canonical_read_root_is_rejected(self):
        self.exercise_adversarial("F03")

    def test_04_prior_signed_read_replay_is_rejected(self):
        self.exercise_adversarial("F04")

    def test_05_foreign_response_session_is_rejected(self):
        self.exercise_adversarial("F05")

    def test_06_foreign_response_challenge_is_rejected(self):
        self.exercise_adversarial("F06")

    def test_07_truncated_wire_frame_is_rejected(self):
        self.exercise_adversarial("F07")

    def test_08_oversized_wire_frame_is_rejected(self):
        self.exercise_adversarial("F08")

    def test_09_foreign_released_preserves_committed_root(self):
        self.exercise_adversarial("F09")

    def test_10_nonzero_exit_after_released_is_rejected(self):
        self.exercise_adversarial("F10")

    def test_11_altered_cas_signature_preserves_durable_commit(self):
        self.exercise_adversarial("F11")

    def test_12_foreign_first_binding_cannot_be_replaced(self):
        self.exercise_adversarial("F12")


if __name__ == "__main__":
    unittest.main()
