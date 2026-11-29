"""Permanent live process crash and disconnect contracts.

Each testcase uses an independent temporary SQLite root
and separately generated test enrollment.

Actual production transport operations are exercised.
Injected crashes terminate the real provider process
without executing Python context cleanup.

A lost CAS response is never interpreted as proof
that the durable root update did not commit.
"""

import hashlib
import importlib
import json
import os
import subprocess
import sys
import time
import unittest

from pathlib import Path
from unittest.mock import patch


REPOSITORY = Path(__file__).resolve().parents[1]

FIXTURE_NAME = (
    "test_a44_witness_deployment_floor_"
    "writer_policy_protected_root_"
    "authenticated_anchor_end_to_end_transport_contract"
)

FIXTURE_SOURCE = (
    REPOSITORY / "tests" / (FIXTURE_NAME + ".py")
)

CHILD = r"""
import hashlib
import json
import os
import runpy
import sys
import time

from pathlib import Path
from unittest.mock import patch

sys.path[:] = json.loads(sys.argv[1])

source = Path(sys.argv[2]).resolve()
config = json.loads(sys.argv[3])
mode = config["crash_mode"]

directory = Path(config["directory"]).resolve()
journal = Path(config["crash_journal"]).resolve()


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


require(
    journal.is_relative_to(directory),
    "Crash journal must belong to isolated fixture.",
)

require(
    not journal.exists(),
    "Crash event journal must initially be absent.",
)

require(
    hashlib.sha256(
        source.read_bytes()
    ).hexdigest().upper() == config["fixture_hash"],
    "Unexpected integration fixture source.",
)

namespace = runpy.run_path(
    str(source),
    run_name="a44_permanent_crash_fixture",
)

load = namespace["load_production"]
serve = namespace["provider_child"]

pm = load("provider")
storage = load("storage")

for key, module in (
    ("provider", pm),
    ("storage", storage),
):
    require(
        hashlib.sha256(
            Path(module.__file__).read_bytes()
        ).hexdigest().upper()
        == config["source_hashes"][key],
        "Unexpected production source: " + key,
    )

Provider = pm.AuthenticatedProtectedRootAnchorProvider

original_signed = Provider._signed
original_write = storage._write_state

held_session = None


def event(kind, **details):
    record = {
        "kind": kind,
        "pid": os.getpid(),
        "ppid": os.getppid(),
        "mode": mode,
        **details,
    }

    with journal.open(
        "a",
        encoding="utf-8",
        newline="\n",
    ) as handle:
        handle.write(
            json.dumps(record, sort_keys=True) + "\n"
        )

        handle.flush()
        os.fsync(handle.fileno())


def crash(boundary, **details):
    event(
        "crash",
        boundary=boundary,
        **details,
    )

    if mode == "timeout_after_commit":
        # Parent must enforce the real production I/O timeout.
        # No CAS response is emitted.
        time.sleep(120)

        # Reaching this exit would indicate that the parent
        # failed to enforce its configured deadline.
        os._exit(79)

    # No Python finally blocks or normal provider cleanup.
    os._exit(77)


def observed_signed(self, **kwargs):
    global held_session

    response = original_signed(
        self,
        **kwargs,
    )

    operation = kwargs["operation"]
    session = kwargs["session"].hex()
    challenge = kwargs["challenge"].hex()
    state = kwargs["state"]

    if operation == "hold":
        held_session = session

    require(
        session == held_session,
        "Unexpected provider session.",
    )

    event(
        "signed",
        operation=operation,
        session=session,
        challenge=challenge,
        revision=state.revision,
        digest=state.reference().sha256,
    )

    boundaries = {
        "hold_crash": "hold",
        "read_crash": "read",
        "cas_after_commit": "cas",
        "finish_crash": "finish",
        "timeout_after_commit": "cas",
    }

    if boundaries.get(mode) == operation:
        crash(
            "signed_" + operation + "_before_response",
            session=session,
            revision=state.revision,
            digest=state.reference().sha256,
        )

    return response


def observed_write(connection, descriptor, state):
    reference = original_write(
        connection,
        descriptor,
        state,
    )

    if mode == "cas_before_commit":
        require(
            connection.in_transaction
            and held_session is not None
            and state.revision == 2
            and reference == state.reference(),
            "Expected actual uncommitted root update.",
        )

        event(
            "uncommitted_write",
            session=held_session,
            revision=state.revision,
            digest=reference.sha256,
            in_transaction=True,
        )

        crash(
            "sqlite_update_before_commit",
            session=held_session,
            revision=state.revision,
            digest=reference.sha256,
        )

    return reference


# Actual provider fixture constructs the production backend,
# signer, enrollment and binary protocol server.
#
# Only two exact failure injection boundaries are wrapped.
# Standard output remains exclusively binary protocol data.

with patch.object(
    Provider,
    "_signed",
    new=observed_signed,
), patch.object(
    storage,
    "_write_state",
    new=observed_write,
):
    serve(config)
"""


class A44LiveCrashRecoveryContractTests(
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

        self.addCleanup(
            self.cleanup_fixture
        )

        self.fixture.setUp()

        self.assertTrue(
            self.fixture.directory.is_dir()
        )

        self.assertFalse(
            self.fixture.directory.is_relative_to(
                REPOSITORY
            )
        )

        self.assertTrue(
            self.fixture.database.is_relative_to(
                self.fixture.directory
            )
        )

        self.assertEqual(
            len(self.fixture.enrollment_children),
            1,
        )

        self.assertEqual(
            self.fixture.children,
            [],
        )

        self.assertEqual(
            self.fixture.sessions,
            set(),
        )

        self.fixture.assert_database(1)
        self.fixture.assert_fence("FREE")

    def cleanup_fixture(self):
        self.assertTrue(
            self.fixture.doCleanups(),
            "Integration fixture cleanup failed.",
        )

    def assert_closed_process(self, child):
        self.assertIsNotNone(
            child.poll(),
            "Provider process remains alive.",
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
            "Provider process pipe leaked.",
        )

    def new_fault_transport(self, mode):
        f = self.fixture

        ProcessFactory = (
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

        journal = f.directory / "crash-events.jsonl"

        self.assertFalse(journal.exists())

        config = dict(f.config)

        config.update({
            "crash_mode": mode,
            "crash_journal": str(journal),
            "fixture_hash": hashlib.sha256(
                FIXTURE_SOURCE.read_bytes()
            ).hexdigest().upper(),
        })

        # A separate runner file avoids the Windows
        # command-line length limit and stays outside Git.

        runner = f.directory / "crash_provider.py"

        self.assertFalse(runner.exists())

        with runner.open("xb") as handle:
            handle.write(CHILD.encode("utf-8"))

        self.assertEqual(
            runner.read_bytes(),
            CHILD.encode("utf-8"),
        )

        command = (
            f.base_python,
            "-B",
            "-u",
            str(runner),
            json.dumps(f.search_path),
            str(FIXTURE_SOURCE.resolve()),
            json.dumps(config),
        )

        self.assertLess(
            len(subprocess.list2cmdline(command)),
            30000,
        )

        factory = ProcessFactory.from_command(
            command=command,
            cwd=REPOSITORY,
            io_timeout=10.0,
            session_timeout=90.0,
            exit_timeout=20.0,
        )

        proxy = Proxy.from_connection_factory(
            identity=f.initial.identity,
            connection_factory=factory,
        )

        client = Client.from_provider(
            provider=proxy,
            enrollment=f.enrollment,
        )

        self.assertIs(type(factory), ProcessFactory)
        self.assertIs(type(proxy), Proxy)
        self.assertIs(type(client), Client)

        self.assertEqual(f.children, [])

        return factory, proxy, client, journal, runner

    def exception_chain(self, exc):
        seen = set()
        chain = []

        while exc is not None and id(exc) not in seen:
            seen.add(id(exc))
            chain.append(exc)

            exc = exc.__cause__ or exc.__context__

        return chain

    def assert_replay_rejected(
        self,
        consumed_session,
        revision,
    ):
        f = self.fixture

        factory, proxy, client = f.new_transport()

        count = len(f.children)

        cm = f.modules["client"]

        # Reuse only the already-consumed client nonce.
        # Actual provider replay validation remains unchanged.

        with self.assertRaises(
            (ValueError, OSError, EOFError)
        ):
            with patch.object(
                cm.secrets,
                "token_bytes",
                return_value=consumed_session,
            ), patch.object(
                subprocess,
                "Popen",
                new=f.observed_popen,
            ):
                client.read()

        self.assertEqual(
            len(f.children),
            count + 1,
        )

        child = f.children[-1]

        self.assert_closed_process(child)

        self.assertNotEqual(
            child.returncode,
            0,
        )

        report_path = f.reports / (
            "provider-" + str(child.pid) + ".json"
        )

        self.assertTrue(
            report_path.is_file(),
            "Provider replay rejection report missing.",
        )

        report = json.loads(
            report_path.read_text(
                encoding="utf-8"
            )
        )

        self.assertEqual(
            report["status"],
            "ERROR",
        )

        self.assertEqual(
            report["pid"],
            child.pid,
        )

        self.assertEqual(
            report["ppid"],
            os.getpid(),
        )

        self.assertEqual(
            report["events"],
            [],
        )

        self.assertIn(
            "Protected provider session replay.",
            report["traceback"],
        )

        f.assert_clean_client(
            client,
            proxy,
        )

        f.assert_fence("FREE")
        f.assert_database(revision)

    def exercise_crash(
        self,
        *,
        mode,
        failure_stage,
        boundary,
        operations,
        revision,
    ):
        f = self.fixture

        (
            factory,
            proxy,
            client,
            journal,
            runner,
        ) = self.new_fault_transport(mode)

        stage = "hold"
        held_session = None
        cas_acknowledged = False
        external_kill = False
        started = None
        elapsed = None

        with self.assertRaises(
            (ValueError, OSError, EOFError)
        ) as captured:

            with patch.object(
                subprocess,
                "Popen",
                new=f.observed_popen,
            ):
                with client.exclusive():

                    self.assertEqual(
                        len(f.children),
                        1,
                    )

                    child = f.children[0]

                    self.assertIsNone(
                        child.poll()
                    )

                    held_session = client._held.session

                    self.assertIs(
                        type(held_session),
                        bytes,
                    )

                    self.assertEqual(
                        len(held_session),
                        32,
                    )

                    f.assert_fence("BLOCKED")

                    if mode == "hold_crash":
                        self.fail(
                            "Faulted HOLD unexpectedly returned."
                        )

                    if mode == "read_crash":
                        stage = "read"

                        client.read()

                        self.fail(
                            "Faulted READ unexpectedly returned."
                        )

                    stage = "cas"
                    started = time.monotonic()

                    reference = client.compare_and_set(
                        expected=f.initial.reference(),
                        replacement=f.pending,
                    )

                    elapsed = (
                        time.monotonic() - started
                    )

                    self.assertEqual(
                        reference,
                        f.pending.reference(),
                    )

                    self.assertIs(
                        type(reference),
                        type(f.pending.reference()),
                    )

                    cas_acknowledged = True

                    if mode in {
                        "cas_before_commit",
                        "cas_after_commit",
                        "timeout_after_commit",
                    }:
                        self.fail(
                            "Faulted CAS unexpectedly returned."
                        )

                    f.assert_fence("BLOCKED")

                    f.assert_database(
                        2,
                        extra_sessions={held_session},
                    )

                    if mode == "external_kill":
                        stage = "external_kill"

                        self.assertIsNone(
                            child.poll()
                        )

                        # Kill only this actual isolated
                        # provider process, never other processes.

                        child.kill()
                        child.wait(timeout=15)

                        external_kill = True
                        stage = "read_after_kill"

                        client.read()

                        self.fail(
                            "READ from dead provider returned."
                        )

                    stage = "finish"

        failure = captured.exception

        if stage == "cas" and started is not None:
            elapsed = time.monotonic() - started

        self.assertEqual(
            stage,
            failure_stage,
        )

        if mode not in {
            "external_kill",
            "timeout_after_commit",
        }:
            self.assertIsInstance(
                failure,
                ValueError,
            )

            self.assertEqual(
                str(failure),
                "Missing protected anchor transport response.",
            )

        self.assertEqual(
            len(f.children),
            1,
            "Unexpected automatic reconnect or CAS retry.",
        )

        child = f.children[0]

        self.assert_closed_process(child)

        self.assertNotEqual(
            child.returncode,
            0,
        )

        if mode not in {
            "external_kill",
            "timeout_after_commit",
        }:
            self.assertEqual(
                child.returncode,
                77,
            )

        f.assert_clean_client(
            client,
            proxy,
        )

        self.assertTrue(
            journal.is_file()
        )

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
            ),
            "Unexpected provider crash identity.",
        )

        signed = [
            record
            for record in records
            if record["kind"] == "signed"
        ]

        crashes = [
            record
            for record in records
            if record["kind"] == "crash"
        ]

        writes = [
            record
            for record in records
            if record["kind"] == "uncommitted_write"
        ]

        self.assertEqual(
            len(records),
            len(signed) + len(crashes) + len(writes),
            "Unexpected crash event type.",
        )

        self.assertEqual(
            [
                record["operation"]
                for record in signed
            ],
            operations,
        )

        self.assertTrue(signed)

        self.assertEqual(
            signed[0]["operation"],
            "hold",
        )

        self.assertEqual(
            signed[0]["revision"],
            1,
        )

        session = bytes.fromhex(
            signed[0]["session"]
        )

        self.assertEqual(
            len(session),
            32,
        )

        self.assertNotIn(
            session,
            f.sessions,
        )

        self.assertTrue(
            all(
                record["session"] == session.hex()
                for record in records
            )
        )

        if held_session is not None:
            self.assertEqual(
                session,
                held_session,
            )

        challenges = [
            bytes.fromhex(
                record["challenge"]
            )
            for record in signed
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
            len(challenges),
            len(set(challenges)),
        )

        for record in signed:
            self.assertEqual(
                record["digest"],
                self.e2e.DIGESTS[
                    record["revision"]
                ],
            )

            expected_signed_revision = (
                2
                if record["operation"] in {
                    "cas",
                    "finish",
                }
                else 1
            )

            self.assertEqual(
                record["revision"],
                expected_signed_revision,
            )

        if mode == "external_kill":
            self.assertTrue(external_kill)
            self.assertTrue(cas_acknowledged)
            self.assertEqual(crashes, [])

        else:
            self.assertEqual(
                len(crashes),
                1,
            )

            self.assertEqual(
                crashes[0]["boundary"],
                boundary,
            )

            self.assertEqual(
                records[-1],
                crashes[0],
            )

            crash_revision = (
                2 if mode == "cas_before_commit"
                else revision
            )

            self.assertEqual(
                crashes[0]["revision"],
                crash_revision,
            )

            self.assertEqual(
                crashes[0]["digest"],
                self.e2e.DIGESTS[crash_revision],
            )

        if mode == "cas_before_commit":
            self.assertEqual(
                len(writes),
                1,
            )

            self.assertIs(
                writes[0]["in_transaction"],
                True,
            )

            self.assertEqual(
                writes[0]["revision"],
                2,
            )

            self.assertEqual(
                writes[0]["digest"],
                self.e2e.DIGESTS[2],
            )

            self.assertEqual(
                records[-2],
                writes[0],
            )

        else:
            self.assertEqual(
                writes,
                [],
            )

        self.assertEqual(
            cas_acknowledged,
            mode in {
                "finish_crash",
                "external_kill",
            },
        )

        if mode == "timeout_after_commit":
            self.assertTrue(
                any(
                    isinstance(item, TimeoutError)
                    for item in self.exception_chain(
                        failure
                    )
                ),
                "Production I/O timeout was not propagated.",
            )

            self.assertIsNotNone(elapsed)

            self.assertGreaterEqual(
                elapsed,
                8.0,
            )

            self.assertLess(
                elapsed,
                60.0,
            )

            self.assertNotEqual(
                child.returncode,
                79,
                "Provider survived beyond production deadline.",
            )

        # Standard SQLite recovery may process a hot journal.
        # No manual database modifications or lease resets.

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

        self.assertEqual(
            len(f.sessions),
            1,
        )

        # Exact independent database content and replay history.

        f.assert_database(revision)

        self.assert_replay_rejected(
            session,
            revision,
        )

        self.assertEqual(
            len(f.sessions),
            1,
            "Rejected replay changed accepted session history.",
        )

        fresh = f.new_transport()

        for previous, replacement in zip(
            (factory, proxy, client),
            fresh,
        ):
            self.assertIsNot(
                previous,
                replacement,
            )

        # Recovery reads the actual durable state rather
        # than repeating an ambiguously completed CAS.

        f.exercise_read(
            fresh[2],
            fresh[1],
            expected_state,
        )

        self.assertEqual(
            len(f.children),
            3,
        )

        self.assertEqual(
            len({
                process.pid
                for process in f.children
            }),
            3,
        )

        self.assertEqual(
            len(f.sessions),
            2,
        )

        self.assertIn(
            session,
            f.sessions,
        )

        self.assertEqual(
            len(f.sessions - {session}),
            1,
        )

        self.assertEqual(
            len(f.challenges),
            len(challenges) + 3,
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

        f.assert_clean_client(
            client,
            proxy,
        )

        f.assert_clean_client(
            fresh[2],
            fresh[1],
        )

        for process in (
            f.children + f.enrollment_children
        ):
            self.assert_closed_process(process)

        self.assertEqual(
            f.children[-1].returncode,
            0,
        )

        self.assertEqual(
            runner.read_bytes(),
            CHILD.encode("utf-8"),
        )

    def test_01_hold_crash_consumes_session_durably(self):
        self.exercise_crash(
            mode="hold_crash",
            failure_stage="hold",
            boundary="signed_hold_before_response",
            operations=["hold"],
            revision=1,
        )

    def test_02_read_crash_recovers_original_root(self):
        self.exercise_crash(
            mode="read_crash",
            failure_stage="read",
            boundary="signed_read_before_response",
            operations=["hold", "read"],
            revision=1,
        )

    def test_03_crash_before_commit_rolls_back_root(self):
        self.exercise_crash(
            mode="cas_before_commit",
            failure_stage="cas",
            boundary="sqlite_update_before_commit",
            operations=["hold"],
            revision=1,
        )

    def test_04_crash_after_commit_preserves_root(self):
        self.exercise_crash(
            mode="cas_after_commit",
            failure_stage="cas",
            boundary="signed_cas_before_response",
            operations=["hold", "cas"],
            revision=2,
        )

    def test_05_finish_crash_preserves_acknowledged_cas(self):
        self.exercise_crash(
            mode="finish_crash",
            failure_stage="finish",
            boundary="signed_finish_before_response",
            operations=["hold", "cas", "finish"],
            revision=2,
        )

    def test_06_external_termination_preserves_cas(self):
        self.exercise_crash(
            mode="external_kill",
            failure_stage="read_after_kill",
            boundary="external_kill",
            operations=["hold", "cas"],
            revision=2,
        )

    def test_07_timeout_after_commit_recovers_durable_root(self):
        self.exercise_crash(
            mode="timeout_after_commit",
            failure_stage="cas",
            boundary="signed_cas_before_response",
            operations=["hold", "cas"],
            revision=2,
        )


if __name__ == "__main__":
    unittest.main()
