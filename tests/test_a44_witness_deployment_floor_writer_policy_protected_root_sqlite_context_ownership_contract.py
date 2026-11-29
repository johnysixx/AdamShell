"""Persistent SQLite fence and context ownership contracts.

A rejected context exit must not consume the original context,
mutate its lease, or release the real SQLite writer fence.

A live nested operation must retain its fence until it completes.
Process teardown is never counted as successful owner cleanup.

Each scenario runs in an isolated Python process. The parent
independently inspects the persistent root and fence databases.
"""

import hashlib
import importlib
import inspect
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import threading
import traceback
import unittest

from contextlib import closing
from pathlib import Path
from unittest.mock import patch


PREFIX = (
    "core.existence.history_receipt_trust_checkpoint_"
    "protected_provisioning_witness_deployment_floor_"
    "writer_policy_protected_root"
)

SQLITE_MODULE = PREFIX + "_sqlite_reference"
STORAGE_MODULE = PREFIX + "_sqlite_storage"

FIXTURE_MODULE = (
    "test_a44_witness_deployment_floor_writer_policy_"
    "protected_root_authenticated_anchor_provider_contract"
)

KNOWN_DIGESTS = {
    1: "5d6127ded545d14756e1032099fc36a7541696c91073951628257c925f58c3dd",
    2: "ddc89c7dd66249e3ae7932eb7b7246676f87cba5d62343ea40ac1d4847544012",
}

SCENARIOS = {
    "S01": "normal_control",
    "S02": "exception_control",
    "S03": "nested_control",
    "S04": "foreign_normal",
    "S05": "foreign_exceptional",
    "S06": "nested_normal",
    "S07": "nested_exceptional",
    "S08": "foreign_pid",
    "S09": "peer_nested",
    "S10": "callback_cas",
}

EXPECTED_REVISIONS = {
    name: 2 if name in {"S02", "S10"} else 1
    for name in SCENARIOS
}

NESTED = {
    "S03", "S06", "S07", "S09",
}

RETURNED_FALSE = {
    "status": "returned",
    "value": "False",
}

RETURNED_TRUE = {
    "status": "returned",
    "value": "True",
}

CHILD_BOOTSTRAP = (
    "import json,runpy,sys;"
    "sys.path[:]=json.loads(sys.argv[1]);"
    "namespace=runpy.run_path(sys.argv[2]);"
    "namespace['child_entry'](sys.argv[3],sys.argv[4])"
)


class CallerFailure(RuntimeError):
    pass


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def capture(action, primary=None):
    try:
        value = action()

        return {
            "status": "returned",
            "value": repr(value),
        }

    except BaseException as exc:
        return {
            "status": "error",
            "exception": type(exc).__name__,
            "message": str(exc),
            "notes": list(getattr(exc, "__notes__", ())),
            "same_primary": exc is primary,
        }


def foreign(action):
    results = []

    def worker():
        results.append(capture(action))

    thread = threading.Thread(
        target=worker,
        daemon=True,
        name="a44-sqlite-contract-owner-probe",
    )

    thread.start()
    thread.join(timeout=15)

    require(
        not thread.is_alive()
        and len(results) == 1,
        "Bounded foreign thread did not complete.",
    )

    return results[0]


def fence_probe(path):
    def attempt():
        try:
            with closing(
                sqlite3.connect(
                    path.as_uri() + "?mode=rw",
                    uri=True,
                    timeout=0.15,
                    isolation_level=None,
                )
            ) as connection:

                connection.execute("BEGIN IMMEDIATE")
                connection.execute("ROLLBACK")

            return "FREE"

        except sqlite3.OperationalError as exc:
            code = getattr(
                exc, "sqlite_errorcode", None
            )

            if (
                type(code) is int
                and (code & 255) in (
                    sqlite3.SQLITE_BUSY,
                    sqlite3.SQLITE_LOCKED,
                )
            ):
                return "BLOCKED"

            raise

    result = foreign(attempt)

    require(
        result["status"] == "returned"
        and result["value"] in {
            repr("FREE"),
            repr("BLOCKED"),
        },
        "Independent SQLite fence probe failed.",
    )

    return (
        "FREE"
        if result["value"] == repr("FREE")
        else "BLOCKED"
    )


def context_state(context):
    if context is None:
        return None

    generator = getattr(context, "gen", None)

    if generator is not None:
        return inspect.getgeneratorstate(generator)

    return getattr(context, "_phase", "UNKNOWN")


def child_main(name, directory):
    mode = SCENARIOS[name]

    sm = importlib.import_module(SQLITE_MODULE)
    storage = importlib.import_module(STORAGE_MODULE)
    fm = importlib.import_module(FIXTURE_MODULE)

    for module in (sm, storage):
        require(
            Path(module.__file__).resolve()
            == Path(
                module.__name__.replace(".", "/") + ".py"
            ).resolve(),
            "Unexpected production module import.",
        )

    require(
        Path(fm.__file__).resolve()
        == Path(
            "tests", FIXTURE_MODULE + ".py"
        ).resolve(),
        "Unexpected provider fixture import.",
    )

    fixture = fm.A44AuthenticatedAnchorProviderContractTests(
        "test_01_canonical_immutable_provider_configuration"
    )

    fixture.setUp()

    backend = fixture.backend
    Backend = sm.SQLiteProtectedRootBackend

    require(
        type(backend) is Backend
        and sm.storage is storage,
        "Actual production SQLite backend required.",
    )

    initial = fixture.initial
    pending = fixture.pending

    require(
        initial.reference().sha256 == KNOWN_DIGESTS[1]
        and pending.reference().sha256 == KNOWN_DIGESTS[2],
        "Unexpected canonical fixture states.",
    )

    directory = Path(directory).resolve()
    database = Path(fixture.path).resolve()
    fence = backend._storage.fence_path.resolve()

    require(
        database != fence
        and database.is_relative_to(directory)
        and fence.is_relative_to(directory),
        "Databases must belong to isolated fixture.",
    )

    require(
        backend.read() == initial
        and not sm._active_leases()
        and fence_probe(fence) == "FREE",
        "Invalid initial root or fence state.",
    )

    outer = backend.exclusive()
    inner = None

    primary = CallerFailure(
        "A44 exact owner failure."
    )

    foreign_primary = CallerFailure(
        "A44 foreign failure."
    )

    observations = {}
    attack = None
    before_attack = None
    after_attack = None
    owner_exit = None
    inner_exit = None
    continuation = None
    cas_result = None
    callback_count = 0
    expected_revision = EXPECTED_REVISIONS[name]

    def observe(label):
        require(
            label not in observations,
            "Duplicate fence observation.",
        )

        state = fence_probe(fence)
        observations[label] = state

        print(
            "FENCE:",
            label,
            state,
            flush=True,
        )

        return state

    def snapshot():
        leases = []

        for key, lease in sm._active_leases().items():
            leases.append({
                "key": str(key),
                "lease_id": id(lease),
                "connection_id": id(lease.connection),
                "process_id": lease.process_id,
                "thread_id": lease.thread_id,
            })

        return {
            "outer_state": context_state(outer),
            "inner_state": context_state(inner),
            "leases": sorted(
                leases,
                key=lambda item: item["key"],
            ),
        }

    def commit_cas():
        reference = backend.compare_and_set(
            expected=initial.reference(),
            replacement=pending,
        )

        require(
            reference == pending.reference(),
            "Unexpected durable CAS reference.",
        )

        return True

    def read_initial():
        return backend.read() == initial

    def reject_args(exceptional):
        if exceptional:
            return (
                type(foreign_primary),
                foreign_primary,
                None,
            )

        return (None, None, None)

    outer.__enter__()

    require(
        context_state(outer) in {
            "GEN_SUSPENDED", "entered"
        }
        and len(sm._active_leases()) == 1
        and observe("outer_entered") == "BLOCKED",
        "Actual outer writer fence not acquired.",
    )

    if name in NESTED:
        peer = backend

        if name == "S09":
            peer = Backend.open(
                path=database,
                expected_identity=initial.identity,
            )

            require(
                peer is not backend
                and peer._storage == backend._storage,
                "Distinct backend must share exact storage.",
            )

        inner = peer.exclusive()
        inner.__enter__()

        require(
            context_state(inner) in {
                "GEN_SUSPENDED", "entered"
            }
            and len(sm._active_leases()) == 1
            and observe("nested_entered") == "BLOCKED",
            "Nested context must share actual writer fence.",
        )

    if name == "S01":
        require(
            read_initial(),
            "Normal owner read failed.",
        )

        with backend.exclusive():
            require(
                len(sm._active_leases()) == 1,
                "Unexpected duplicate nested lease.",
            )

        observe("normal_before_exit")

    elif name == "S02":
        require(
            commit_cas() is True,
            "Control CAS failed.",
        )

        observe("committed_before_exception")

        def owner_exceptional_exit():
            outer.__exit__(
                type(primary), primary, None
            )

            raise primary

        owner_exit = capture(
            owner_exceptional_exit,
            primary=primary,
        )

    elif name == "S03":
        inner_exit = capture(
            lambda: inner.__exit__(
                type(primary), primary, None
            )
        )

        observe("nested_closed")

        continuation = capture(read_initial)

    elif name == "S10":
        original_write = storage._write_state

        def observed_write(*args, **kwargs):
            nonlocal attack
            nonlocal before_attack
            nonlocal after_attack
            nonlocal callback_count

            callback_count += 1

            require(
                callback_count == 1,
                "Unexpected repeated storage callback.",
            )

            require(
                observe("cas_before_reentry") == "BLOCKED",
                "CAS started without actual fence.",
            )

            before_attack = snapshot()

            attack = capture(
                lambda: outer.__exit__(
                    None, None, None
                )
            )

            after_attack = snapshot()

            observe("cas_after_reentry")

            return original_write(*args, **kwargs)

        with patch.object(
            storage,
            "_write_state",
            new=observed_write,
        ):
            cas_result = capture(commit_cas)

        require(
            callback_count == 1,
            "Actual CAS callback not reached exactly once.",
        )

    else:
        target = inner if inner is not None else outer

        exceptional = name in {"S05", "S07"}

        before_attack = snapshot()

        if name == "S08":
            actual_pid = os.getpid()

            with patch.object(
                os,
                "getpid",
                return_value=actual_pid + 1,
            ):
                attack = capture(
                    lambda: target.__exit__(
                        *reject_args(False)
                    )
                )

        else:
            attack = foreign(
                lambda: target.__exit__(
                    *reject_args(exceptional)
                )
            )

        after_attack = snapshot()

        observe("after_unauthorized_exit")

        if inner is not None:
            inner_exit = capture(
                lambda: inner.__exit__(
                    None, None, None
                )
            )

            observe("after_legitimate_inner_exit")

        if (
            attack["status"] == "error"
            and attack["exception"] == "ValueError"
            and before_attack == after_attack
            and observations["after_unauthorized_exit"]
            == "BLOCKED"
        ):
            continuation = capture(read_initial)

    if owner_exit is None:
        owner_exit = capture(
            lambda: outer.__exit__(
                None, None, None
            )
        )

    final_snapshot = snapshot()

    final_fence = observe("after_owner_exit")

    public_cleanup = (
        not final_snapshot["leases"]
        and final_fence == "FREE"
    )

    fresh_root = None

    if public_cleanup:
        expected_state = (
            initial
            if expected_revision == 1
            else pending
        )

        fresh_root = capture(
            lambda: backend.read() == expected_state
        )

        observe("after_fresh_read")

    result = {
        "name": name,
        "mode": mode,
        "pid": os.getpid(),
        "ppid": os.getppid(),
        "attack": attack,
        "before_attack": before_attack,
        "after_attack": after_attack,
        "owner_exit": owner_exit,
        "inner_exit": inner_exit,
        "continuation": continuation,
        "cas_result": cas_result,
        "callback_count": callback_count,
        "final_snapshot": final_snapshot,
        "fence_probes": observations,
        "final_fence": final_fence,
        "public_cleanup": public_cleanup,
        "fresh_root": fresh_root,
        "primary_notes": list(
            getattr(primary, "__notes__", ())
        ),
        "foreign_notes": list(
            getattr(foreign_primary, "__notes__", ())
        ),
        "database": str(database),
        "fence": str(fence),
        "expected_revision": expected_revision,
    }

    print(
        "RESULT_JSON:",
        json.dumps(result, sort_keys=True),
        flush=True,
    )

    # Never perform emergency production cleanup.
    # Preserve databases for independent parent inspection.
    # OS process teardown is not successful owner cleanup.

    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(0)


def child_entry(name, directory):
    try:
        child_main(name, directory)

    except BaseException:
        traceback.print_exc()
        sys.stdout.flush()
        sys.stderr.flush()
        os._exit(3)


class A44SQLiteContextOwnershipContractTests(
    unittest.TestCase
):

    def assert_persistent_databases(
        self,
        result,
        directory,
    ):
        database = Path(
            result["database"]
        ).resolve()

        fence = Path(
            result["fence"]
        ).resolve()

        root = Path(directory).resolve()

        self.assertTrue(database.is_file())
        self.assertTrue(fence.is_file())
        self.assertNotEqual(database, fence)
        self.assertTrue(database.is_relative_to(root))
        self.assertTrue(fence.is_relative_to(root))

        with closing(
            sqlite3.connect(
                database.as_uri() + "?mode=ro",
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

            revision = EXPECTED_REVISIONS[
                result["name"]
            ]

            self.assertEqual(
                fields[4],
                revision,
            )

            self.assertEqual(
                result["expected_revision"],
                revision,
            )

            self.assertEqual(
                digest,
                KNOWN_DIGESTS[revision],
            )

            sessions = connection.execute(
                "SELECT session FROM consumed_sessions"
            ).fetchall()

            self.assertEqual(sessions, [])

        with closing(
            sqlite3.connect(
                fence.as_uri() + "?mode=rw",
                uri=True,
                timeout=2,
                isolation_level=None,
            )
        ) as connection:

            connection.execute("BEGIN IMMEDIATE")
            connection.execute("ROLLBACK")

        print("PERSISTENT REVISION:", revision)
        print("PERSISTENT DIGEST:", digest)
        print("DURABLE AUTHENTICATED SESSIONS: 0")

        print(
            "FENCE FREE AFTER PROCESS EXIT: True"
        )

    def run_isolated(self, name):
        with tempfile.TemporaryDirectory(
            prefix="a44-sqlite-context-contract-"
        ) as directory:

            root = Path(directory).resolve()

            self.assertFalse(
                root.is_relative_to(
                    Path.cwd().resolve()
                )
            )

            environment = os.environ.copy()

            for variable in (
                "TMP", "TEMP", "TMPDIR"
            ):
                environment[variable] = str(root)

            search_path = list(dict.fromkeys([
                str(Path("tests").resolve()),
                str(Path.cwd().resolve()),
                *[
                    str(
                        Path(item or ".").resolve()
                    )
                    for item in sys.path
                    if isinstance(item, str)
                ],
            ]))

            command = [
                sys._base_executable,
                "-B",
                "-u",
                "-c",
                CHILD_BOOTSTRAP,
                json.dumps(search_path),
                str(Path(__file__).resolve()),
                name,
                str(root),
            ]

            self.assertLess(
                len(
                    subprocess.list2cmdline(command)
                ),
                30000,
            )

            child = subprocess.Popen(
                command,
                cwd=str(Path.cwd()),
                env=environment,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                shell=False,
                close_fds=True,
            )

            try:
                try:
                    stdout, stderr = child.communicate(
                        timeout=120
                    )

                except subprocess.TimeoutExpired:
                    child.kill()

                    stdout, stderr = child.communicate(
                        timeout=15
                    )

                    print(
                        stdout.decode(
                            "utf-8", errors="replace"
                        )
                    )

                    print(
                        stderr.decode(
                            "utf-8", errors="replace"
                        )
                    )

                    self.fail(
                        "SQLITE_OWNERSHIP_CHILD_TIMEOUT: "
                        + name
                    )

            finally:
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

            self.assertIsNotNone(child.poll())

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

            output = stdout.decode(
                "utf-8", errors="replace"
            )

            print(output, flush=True)

            if stderr:
                print(
                    stderr.decode(
                        "utf-8", errors="replace"
                    ),
                    flush=True,
                )

            self.assertEqual(
                child.returncode,
                0,
                "Unexpected SQLite diagnostic harness failure.",
            )

            self.assertEqual(stderr, b"")

            reports = [
                line.removeprefix("RESULT_JSON: ")
                for line in output.splitlines()
                if line.startswith("RESULT_JSON: ")
            ]

            self.assertEqual(len(reports), 1)

            result = json.loads(reports[0])

            self.assertEqual(result["name"], name)

            self.assertEqual(
                result["mode"],
                SCENARIOS[name],
            )

            self.assertEqual(
                result["pid"],
                child.pid,
            )

            self.assertEqual(
                result["ppid"],
                os.getpid(),
            )

            self.assertNotEqual(
                child.pid,
                os.getpid(),
            )

            self.assert_persistent_databases(
                result,
                root,
            )

            return result

    def assert_common(self, result):
        self.assertEqual(
            result["primary_notes"],
            [],
        )

        self.assertEqual(
            result["foreign_notes"],
            [],
        )

        self.assertEqual(
            result["fence_probes"]["outer_entered"],
            "BLOCKED",
        )

        self.assertEqual(
            result["final_snapshot"]["leases"],
            [],
        )

        self.assertIn(
            result["final_snapshot"]["outer_state"],
            {"GEN_CLOSED", "closed"},
        )

        if result["name"] in NESTED:
            self.assertIn(
                result["final_snapshot"]["inner_state"],
                {"GEN_CLOSED", "closed"},
            )

            self.assertEqual(
                result["inner_exit"],
                RETURNED_FALSE,
            )

        else:
            self.assertIsNone(
                result["final_snapshot"]["inner_state"]
            )

            self.assertIsNone(
                result["inner_exit"]
            )

        if result["name"] != "S02":
            self.assertEqual(
                result["owner_exit"],
                RETURNED_FALSE,
            )

    def assert_successful_cleanup(self, result):
        self.assertTrue(
            result["public_cleanup"],
            "Legitimate owner cleanup must release fence.",
        )

        self.assertEqual(
            result["final_fence"],
            "FREE",
        )

        self.assertEqual(
            result["fresh_root"],
            RETURNED_TRUE,
        )

        self.assertEqual(
            result["fence_probes"]["after_owner_exit"],
            "FREE",
        )

        self.assertEqual(
            result["fence_probes"]["after_fresh_read"],
            "FREE",
        )

    def assert_exact_historical_defect(self, result):
        name = result["name"]

        before = result["before_attack"]
        after = result["after_attack"]
        attack = result["attack"]
        probes = result["fence_probes"]

        self.assertIn(
            name,
            {
                "S04", "S05", "S06", "S07",
                "S08", "S09", "S10",
            },
        )

        self.assertEqual(
            before["outer_state"],
            "GEN_SUSPENDED",
        )

        self.assertEqual(
            len(before["leases"]),
            1,
        )

        self.assertEqual(
            result["owner_exit"],
            RETURNED_FALSE,
        )

        if name in {"S04", "S05"}:
            self.assertEqual(
                attack,
                {
                    "status": "error",
                    "exception": "ValueError",
                    "message":
                        "Protected SQLite fence operation failed.",
                    "notes": [],
                    "same_primary": False,
                },
            )

            self.assertEqual(
                after,
                {
                    "outer_state": "GEN_CLOSED",
                    "inner_state": None,
                    "leases": [],
                },
            )

            self.assertEqual(
                probes["after_unauthorized_exit"],
                "BLOCKED",
            )

            self.assertEqual(
                result["final_fence"],
                "BLOCKED",
            )

            self.assertFalse(
                result["public_cleanup"]
            )

            self.assertIsNone(
                result["fresh_root"]
            )

            self.assertIsNone(
                result["continuation"]
            )

        elif name in {"S06", "S07", "S09"}:
            self.assertEqual(
                before["inner_state"],
                "GEN_SUSPENDED",
            )

            self.assertEqual(
                after["outer_state"],
                "GEN_SUSPENDED",
            )

            self.assertEqual(
                after["inner_state"],
                "GEN_CLOSED",
            )

            self.assertEqual(
                before["leases"],
                after["leases"],
            )

            self.assertEqual(
                attack,
                RETURNED_FALSE,
            )

            self.assertEqual(
                probes["after_unauthorized_exit"],
                "BLOCKED",
            )

            self.assertEqual(
                probes["after_legitimate_inner_exit"],
                "BLOCKED",
            )

            self.assertIsNone(
                result["continuation"]
            )

            self.assert_successful_cleanup(result)

        elif name == "S08":
            self.assertEqual(
                attack,
                RETURNED_FALSE,
            )

            self.assertEqual(
                after,
                {
                    "outer_state": "GEN_CLOSED",
                    "inner_state": None,
                    "leases": [],
                },
            )

            self.assertEqual(
                probes["after_unauthorized_exit"],
                "FREE",
            )

            self.assertIsNone(
                result["continuation"]
            )

            self.assert_successful_cleanup(result)

        elif name == "S10":
            self.assertEqual(
                attack,
                RETURNED_FALSE,
            )

            self.assertEqual(
                after,
                {
                    "outer_state": "GEN_CLOSED",
                    "inner_state": None,
                    "leases": [],
                },
            )

            self.assertEqual(
                probes["cas_before_reentry"],
                "BLOCKED",
            )

            self.assertEqual(
                probes["cas_after_reentry"],
                "FREE",
            )

            self.assertEqual(
                result["callback_count"],
                1,
            )

            self.assertEqual(
                result["cas_result"],
                RETURNED_TRUE,
            )

            self.assertEqual(
                result["expected_revision"],
                2,
            )

            self.assert_successful_cleanup(result)

        self.fail(
            "SQLITE_CONTEXT_OWNERSHIP_BROKEN"
        )

    def exercise(self, name):
        result = self.run_isolated(name)

        self.assert_common(result)

        probes = result["fence_probes"]

        if name in {"S01", "S02", "S03"}:
            self.assertIsNone(result["attack"])
            self.assertIsNone(result["before_attack"])
            self.assertIsNone(result["after_attack"])

            self.assertEqual(
                result["callback_count"],
                0,
            )

            if name == "S01":
                self.assertEqual(
                    probes["normal_before_exit"],
                    "BLOCKED",
                )

            elif name == "S02":
                self.assertEqual(
                    probes["committed_before_exception"],
                    "BLOCKED",
                )

                self.assertEqual(
                    result["owner_exit"],
                    {
                        "status": "error",
                        "exception": "CallerFailure",
                        "message": "A44 exact owner failure.",
                        "notes": [],
                        "same_primary": True,
                    },
                )

            else:
                self.assertEqual(
                    probes["nested_entered"],
                    "BLOCKED",
                )

                self.assertEqual(
                    probes["nested_closed"],
                    "BLOCKED",
                )

                self.assertEqual(
                    result["continuation"],
                    RETURNED_TRUE,
                )

            self.assert_successful_cleanup(result)

            return

        before = result["before_attack"]
        after = result["after_attack"]
        attack = result["attack"]

        self.assertIsInstance(before, dict)
        self.assertIsInstance(after, dict)
        self.assertIsInstance(attack, dict)

        self.assertEqual(
            len(before["leases"]),
            1,
        )

        # Historical RED classification is intentionally exact.
        # Unrelated failures cannot masquerade as the known defect.

        if (
            before != after
            and before["outer_state"] == "GEN_SUSPENDED"
        ):
            self.assert_exact_historical_defect(result)

        # Final contract: unauthorized exit is rejected before
        # changing context, lease, or persistent fence ownership.

        self.assertEqual(
            attack["status"],
            "error",
        )

        self.assertEqual(
            attack["exception"],
            "ValueError",
        )

        self.assertEqual(
            attack["notes"],
            [],
        )

        self.assertFalse(
            attack["same_primary"]
        )

        self.assertEqual(
            before,
            after,
            "Rejected exit must preserve complete ownership.",
        )

        self.assertIn(
            before["outer_state"],
            {"GEN_SUSPENDED", "entered"},
        )

        if name == "S10":
            self.assertEqual(
                result["callback_count"],
                1,
            )

            self.assertEqual(
                probes["cas_before_reentry"],
                "BLOCKED",
            )

            self.assertEqual(
                probes["cas_after_reentry"],
                "BLOCKED",
                "Fence must survive active CAS callback.",
            )

            self.assertEqual(
                result["cas_result"],
                RETURNED_TRUE,
            )

        else:
            self.assertEqual(
                result["callback_count"],
                0,
            )

            self.assertEqual(
                probes["after_unauthorized_exit"],
                "BLOCKED",
            )

            self.assertEqual(
                result["continuation"],
                RETURNED_TRUE,
                "Original owner must retain operation capability.",
            )

            if name in NESTED:
                self.assertEqual(
                    probes["after_legitimate_inner_exit"],
                    "BLOCKED",
                )

        self.assert_successful_cleanup(result)

    def test_01_normal_owner_control(self):
        self.exercise("S01")

    def test_02_owner_exception_after_cas_control(self):
        self.exercise("S02")

    def test_03_nested_owner_exception_control(self):
        self.exercise("S03")

    def test_04_foreign_normal_exit(self):
        self.exercise("S04")

    def test_05_foreign_exceptional_exit(self):
        self.exercise("S05")

    def test_06_nested_foreign_normal_exit(self):
        self.exercise("S06")

    def test_07_nested_foreign_exceptional_exit(self):
        self.exercise("S07")

    def test_08_foreign_pid_exit(self):
        self.exercise("S08")

    def test_09_peer_backend_nested_foreign_exit(self):
        self.exercise("S09")

    def test_10_reentrant_exit_during_durable_cas(self):
        self.exercise("S10")


if __name__ == "__main__":
    unittest.main()
