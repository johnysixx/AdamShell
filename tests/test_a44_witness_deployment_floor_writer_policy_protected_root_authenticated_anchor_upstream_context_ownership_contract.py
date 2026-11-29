"""Public context ownership contracts for authenticated anchors.

Each scenario executes in a separate process because an unauthorized
generator exit can leave a reentrant lock permanently acquired.

Production cleanup is observed before process teardown. The parent
independently verifies the persistent root and consumed session.

The controls exercise real authenticated clients, real providers and
real SQLite state. No production lock is manually released.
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
import unittest

from contextlib import closing
from pathlib import Path
from unittest.mock import patch


PREFIX = (
    "core.existence.history_receipt_trust_checkpoint_"
    "protected_provisioning_witness_deployment_floor_"
    "writer_policy_protected_root"
)

CLIENT_MODULE = PREFIX + "_authenticated_anchor_client"
PROVIDER_MODULE = PREFIX + "_authenticated_anchor_provider"
SQLITE_MODULE = PREFIX + "_sqlite_reference"

FIXTURE_MODULE = (
    "test_a44_witness_deployment_floor_writer_policy_"
    "protected_root_authenticated_anchor_provider_contract"
)

INITIAL_DIGEST = (
    "5d6127ded545d14756e1032099fc36a7541696c91073951628257c925f58c3dd"
)

PENDING_DIGEST = (
    "ddc89c7dd66249e3ae7932eb7b7246676f87cba5d62343ea40ac1d4847544012"
)

SCENARIOS = {
    "Z01": ("client", "control", True, False),
    "Z02": ("provider", "control", False, False),
    "Z03": ("client", "normal", False, False),
    "Z04": ("client", "exceptional", False, False),
    "Z05": ("client", "normal", True, False),
    "Z06": ("client", "exceptional", True, False),
    "Z07": ("provider", "normal", False, False),
    "Z08": ("provider", "exceptional", False, False),
    "Z09": ("provider", "normal", False, True),
    "Z10": ("provider", "pid", False, False),
    "Z11": ("client", "pid", False, False),
}

CHILD_BOOTSTRAP = (
    "import json,runpy,sys;"
    "sys.path[:]=json.loads(sys.argv[1]);"
    "namespace=runpy.run_path(sys.argv[2]);"
    "namespace['child_main'](sys.argv[3],sys.argv[4])"
)


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def capture(operation):
    try:
        return ("returned", operation())

    except BaseException as exc:
        return ("error", exc)


def describe(outcome):
    if outcome is None:
        return None

    status, value = outcome

    if status == "error":
        return {
            "status": status,
            "exception": type(value).__name__,
            "message": str(value),
        }

    return {
        "status": status,
        "value": repr(value),
    }


def normal_return(outcome):
    return (
        outcome is not None
        and outcome[0] == "returned"
        and not outcome[1]
    )


def foreign_thread(operation):
    outcomes = []

    def worker():
        outcomes.append(capture(operation))

    thread = threading.Thread(
        target=worker,
        daemon=True,
        name="a44-upstream-ownership-contract",
    )

    thread.start()
    thread.join(timeout=10)

    require(
        not thread.is_alive(),
        "Foreign context operation blocked.",
    )

    require(
        len(outcomes) == 1,
        "Invalid foreign-thread result inventory.",
    )

    return outcomes[0]


def foreign_lock_probe(lock):
    def probe():
        acquired = lock.acquire(
            blocking=False
        )

        if acquired:
            lock.release()

        return acquired

    status, value = foreign_thread(probe)

    require(
        status == "returned"
        and type(value) is bool,
        "Nonblocking lock probe failed.",
    )

    return value


def context_state(context):
    generator = getattr(
        context,
        "gen",
        None,
    )

    if generator is not None:
        return inspect.getgeneratorstate(
            generator
        )

    phase = getattr(
        context,
        "_phase",
        None,
    )

    require(
        type(phase) is str,
        "Unrecognized public context lifecycle.",
    )

    return phase


class ForeignFailure(RuntimeError):
    pass


def child_main(name, directory):
    kind, mode, nested, after_finish = (
        SCENARIOS[name]
    )

    fixture_module = importlib.import_module(
        FIXTURE_MODULE
    )

    cm = importlib.import_module(
        CLIENT_MODULE
    )

    pm = importlib.import_module(
        PROVIDER_MODULE
    )

    sm = importlib.import_module(
        SQLITE_MODULE
    )

    for module in (cm, pm, sm):
        expected_path = Path(
            module.__name__.replace(".", "/")
            + ".py"
        ).resolve()

        require(
            Path(module.__file__).resolve()
            == expected_path,
            "Unexpected production module source.",
        )

    f = fixture_module.A44AuthenticatedAnchorProviderContractTests(
        "test_01_canonical_immutable_provider_configuration"
    )

    f.setUp()

    client = f.client
    provider = f.provider
    backend = f.backend

    require(
        type(client)
        is cm.AuthenticatedProtectedRootAnchorClient,
        "Actual production authenticated client required.",
    )

    require(
        type(provider)
        is pm.AuthenticatedProtectedRootAnchorProvider,
        "Actual production authenticated provider required.",
    )

    require(
        type(backend)
        is sm.SQLiteProtectedRootBackend,
        "Actual production SQLite backend required.",
    )

    database = Path(f.path).resolve()

    directory = Path(directory).resolve()

    require(
        database.is_relative_to(directory)
        and backend._storage.fence_path.resolve()
        .is_relative_to(directory),
        "Diagnostic databases must belong to isolated fixture.",
    )

    require(
        f.initial.reference().sha256 == INITIAL_DIGEST
        and f.pending.reference().sha256 == PENDING_DIGEST,
        "Unexpected canonical fixture state.",
    )

    require(
        backend.read() == f.initial
        and not pm._active_provider_owners()
        and not sm._active_leases(),
        "Initial root and registry state invalid.",
    )

    session = b"s" * 32

    expected_state = f.initial

    outer = None

    if kind == "client":
        outer = client.exclusive()
        outer.__enter__()

        session = client._held.session

        require(
            type(session) is bytes
            and len(session) == 32,
            "Canonical client session required.",
        )

        if nested:
            context = client.exclusive()
            context.__enter__()

            require(
                client._held.session == session,
                "Nested client session changed.",
            )

        else:
            context = outer

    else:
        context = provider.hold(
            session=session
        )

        reply = context.__enter__()

        state, reference = client._verify_response(
            reply,
            operation="hold",
            session=session,
            challenge=session,
        )

        require(
            state == f.initial
            and reference == f.initial.reference(),
            "Authentic provider HOLD required.",
        )

    require(
        len(pm._active_provider_owners()) == 1
        and len(sm._active_leases()) == 1,
        "Expected active provider ownership and SQLite fence.",
    )

    if kind == "client":
        require(
            not foreign_lock_probe(client._lock),
            "Original client owner must hold RLock.",
        )

    def snapshot():
        ch = client._held
        ph = provider._held

        return (
            ch.phase,
            ch.session,
            ch.reference,
            ch.poisoned,

            ph.phase,
            ph.session,
            ph.reference,
            ph.owner,
            ph.poisoned,
            frozenset(ph.challenges),

            dict(pm._active_provider_owners()),
            dict(sm._active_leases()),
        )

    def verify_provider(
        reply,
        operation,
        challenge,
        expected_state,
        expected=None,
        replacement=None,
    ):
        state, reference = client._verify_response(
            reply,
            operation=operation,
            session=session,
            challenge=challenge,
            expected=expected,
            replacement=replacement,
        )

        require(
            state == expected_state
            and reference == expected_state.reference(),
            "Invalid authenticated provider operation: "
            + operation,
        )

    def provider_operations():
        nonlocal expected_state

        reply = provider.read(
            session=session,
            challenge=b"r" * 32,
        )

        verify_provider(
            reply,
            "read",
            b"r" * 32,
            f.initial,
        )

        reply = provider.compare_and_set(
            session=session,
            challenge=b"c" * 32,
            expected=f.initial.reference(),
            replacement=f.pending,
        )

        expected_state = f.pending

        verify_provider(
            reply,
            "cas",
            b"c" * 32,
            f.pending,
            expected=f.initial.reference(),
            replacement=f.pending.reference(),
        )

        reply = provider.finish(
            session=session,
            challenge=b"f" * 32,
            expected=f.pending.reference(),
        )

        verify_provider(
            reply,
            "finish",
            b"f" * 32,
            f.pending,
            expected=f.pending.reference(),
        )

        require(
            provider._held.phase == "finished",
            "Provider FINISH did not complete.",
        )

    def client_operations():
        nonlocal expected_state

        require(
            client.read() == f.initial,
            "Authenticated client READ failed.",
        )

        reference = client.compare_and_set(
            expected=f.initial.reference(),
            replacement=f.pending,
        )

        expected_state = f.pending

        require(
            reference == f.pending.reference(),
            "Authenticated client CAS failed.",
        )

        require(
            client.read() == f.pending,
            "Authenticated client pending root mismatch.",
        )

    if after_finish:
        provider_operations()

    before = snapshot()
    lifecycle_before = context_state(context)

    require(
        lifecycle_before in {
            "GEN_SUSPENDED",
            "entered",
        },
        "Context must be actively entered.",
    )

    foreign_failure = ForeignFailure(
        "Unauthorized upstream exceptional exit."
    )

    outcome = None
    rejected = True

    if mode != "control":
        args = (
            (
                type(foreign_failure),
                foreign_failure,
                None,
            )
            if mode == "exceptional"
            else (None, None, None)
        )

        def unauthorized_exit():
            return context.__exit__(*args)

        if mode == "pid":
            original_pid = os.getpid()

            with patch.object(
                os,
                "getpid",
                return_value=original_pid + 1,
            ):
                outcome = capture(
                    unauthorized_exit
                )

        else:
            outcome = foreign_thread(
                unauthorized_exit
            )

        rejected = (
            outcome[0] == "error"
            and isinstance(outcome[1], ValueError)
        )

    after = snapshot()
    lifecycle_after = context_state(context)

    state_preserved = after == before

    context_preserved = (
        lifecycle_after == lifecycle_before
    )

    notes = list(
        getattr(
            foreign_failure,
            "__notes__",
            (),
        )
    )

    continued = False

    if (
        rejected
        and state_preserved
        and context_preserved
        and not notes
    ):
        if not after_finish:
            if kind == "client":
                client_operations()

            else:
                provider_operations()

        continued = True

    owner_outcome = capture(
        lambda: context.__exit__(
            None, None, None
        )
    )

    outer_outcome = None

    if nested:
        outer_outcome = capture(
            lambda: outer.__exit__(
                None, None, None
            )
        )

    client_lock_free = foreign_lock_probe(
        client._lock
    )

    provider_lock_free = foreign_lock_probe(
        provider._lock
    )

    client_idle = (
        client._held.phase == "idle"
        and client._held.session is None
        and client._held.reference is None
        and not client._held.poisoned
    )

    provider_idle = (
        provider._held.phase == "idle"
        and provider._held.owner is None
        and provider._held.session is None
        and provider._held.reference is None
        and not provider._held.challenges
        and not provider._held.poisoned
    )

    registries_clean = (
        not pm._active_provider_owners()
        and not sm._active_leases()
    )

    owner_success = (
        normal_return(owner_outcome)
        and (
            not nested
            or normal_return(outer_outcome)
        )
    )

    public_cleanup = (
        owner_success
        and client_idle
        and provider_idle
        and client_lock_free
        and provider_lock_free
        and registries_clean
    )

    healthy = (
        rejected
        and state_preserved
        and context_preserved
        and not notes
        and continued
        and public_cleanup
    )

    if healthy:
        require(
            backend.read() == expected_state,
            "Persistent root unreadable after owner cleanup.",
        )

    result = {
        "name": name,
        "kind": kind,
        "mode": mode,
        "nested": nested,
        "after_finish": after_finish,
        "pid": os.getpid(),
        "ppid": os.getppid(),

        "foreign_exit": describe(outcome),
        "foreign_exception_notes": notes,
        "exact_rejection": rejected,

        "lifecycle_before": lifecycle_before,
        "lifecycle_after": lifecycle_after,
        "context_preserved": context_preserved,
        "state_preserved": state_preserved,
        "client_poisoned_after": after[3],

        "owner_continued": continued,
        "owner_exit": describe(owner_outcome),
        "outer_owner_exit": describe(outer_outcome),
        "owner_success": owner_success,

        "client_lock_free": client_lock_free,
        "provider_lock_free": provider_lock_free,
        "client_idle": client_idle,
        "provider_idle": provider_idle,
        "registries_clean": registries_clean,
        "public_cleanup": public_cleanup,
        "healthy": healthy,

        "database": str(database),
        "expected_revision": expected_state.revision,
        "expected_digest": expected_state.reference().sha256,
        "expected_session": session.hex(),
    }

    print(
        "RESULT_JSON:",
        json.dumps(
            result,
            sort_keys=True,
        ),
        flush=True,
    )

    # Intentionally preserve the fixture database for independent
    # parent inspection. No emergency lock release or state reset
    # is allowed to change the observed production result.

    sys.stdout.flush()
    sys.stderr.flush()

    os._exit(0)


class A44UpstreamContextOwnershipContractTests(
    unittest.TestCase
):

    def assert_database(self, result, directory):
        database = Path(
            result["database"]
        ).resolve()

        self.assertTrue(database.is_file())

        self.assertTrue(
            database.is_relative_to(
                Path(directory).resolve()
            )
        )

        uri = database.as_uri() + "?mode=ro"

        with closing(
            sqlite3.connect(
                uri,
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

            payload, stored_digest = rows[0]

            self.assertIs(type(payload), bytes)
            self.assertIs(type(stored_digest), str)

            self.assertEqual(
                hashlib.sha256(payload).hexdigest(),
                stored_digest,
            )

            state = json.loads(payload)

            self.assertIs(type(state), list)
            self.assertEqual(len(state), 8)

            revision = state[4]

            self.assertIs(type(revision), int)

            self.assertEqual(
                revision,
                result["expected_revision"],
            )

            self.assertEqual(
                stored_digest,
                result["expected_digest"],
            )

            known = {
                1: INITIAL_DIGEST,
                2: PENDING_DIGEST,
            }

            self.assertIn(revision, known)

            self.assertEqual(
                stored_digest,
                known[revision],
            )

            session = bytes.fromhex(
                result["expected_session"]
            )

            self.assertEqual(len(session), 32)

            sessions = connection.execute(
                "SELECT session FROM consumed_sessions "
                "ORDER BY session"
            ).fetchall()

            self.assertEqual(
                sessions,
                [(session,)],
            )

            print("PERSISTENT REVISION:", revision)
            print("PERSISTENT DIGEST:", stored_digest)
            print("PERSISTENT CONSUMED SESSIONS: 1")

    def run_isolated(self, name):
        with tempfile.TemporaryDirectory(
            prefix="a44-upstream-context-contract-"
        ) as directory:

            root = Path(directory).resolve()

            self.assertFalse(
                root.is_relative_to(
                    Path.cwd().resolve()
                )
            )

            environment = os.environ.copy()

            for variable in (
                "TMP", "TEMP", "TMPDIR",
            ):
                environment[variable] = str(root)

            search_path = [
                str(Path("tests").resolve()),
                str(Path.cwd().resolve()),
                *sys.path,
            ]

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
                len(subprocess.list2cmdline(command)),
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

                    self.fail(
                        "DIAGNOSTIC_CHILD_TIMEOUT: "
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
                "utf-8",
                errors="replace",
            )

            errors = stderr.decode(
                "utf-8",
                errors="replace",
            )

            print(output, flush=True)

            if errors:
                print(errors, flush=True)

            self.assertEqual(
                child.returncode,
                0,
                "Diagnostic harness failure.",
            )

            self.assertEqual(
                stderr,
                b"",
                "Unexpected diagnostic stderr.",
            )

            reports = [
                line.removeprefix("RESULT_JSON: ")
                for line in output.splitlines()
                if line.startswith("RESULT_JSON: ")
            ]

            self.assertEqual(len(reports), 1)

            result = json.loads(reports[0])

            kind, mode, nested, finished = (
                SCENARIOS[name]
            )

            self.assertEqual(result["name"], name)
            self.assertEqual(result["kind"], kind)
            self.assertEqual(result["mode"], mode)
            self.assertEqual(result["nested"], nested)
            self.assertEqual(
                result["after_finish"],
                finished,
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

            self.assert_database(
                result,
                root,
            )

            return result

    def assert_exact_historical_defect(
        self,
        name,
        result,
    ):
        # Only the previously audited failure is classified as
        # expected RED. Unrelated harness or production failures
        # must fail with their own distinct assertion.

        self.assertFalse(
            result["context_preserved"]
        )

        self.assertEqual(
            result["lifecycle_before"],
            "GEN_SUSPENDED",
        )

        self.assertEqual(
            result["lifecycle_after"],
            "GEN_CLOSED",
        )

        self.assertFalse(
            result["owner_continued"]
        )

        self.assertEqual(
            result["state_preserved"],
            name == "Z05",
        )

        self.assertEqual(
            result["client_poisoned_after"],
            name == "Z06",
        )

        lock_leak = name in {
            "Z03", "Z04", "Z05", "Z06",
        }

        self.assertEqual(
            result["client_lock_free"],
            not lock_leak,
        )

        self.assertTrue(
            result["provider_lock_free"]
        )

        self.assertTrue(
            result["registries_clean"]
        )

        self.assertTrue(result["client_idle"])
        self.assertTrue(result["provider_idle"])

        self.assertEqual(
            result["public_cleanup"],
            not lock_leak,
        )

        self.assertEqual(
            result["owner_success"],
            name != "Z06",
        )

        notes = (
            [
                "Secondary provider fence cleanup "
                "failure: ValueError"
            ]
            if name in {"Z04", "Z08"}
            else []
        )

        self.assertEqual(
            result["foreign_exception_notes"],
            notes,
        )

        self.assertEqual(
            result["expected_revision"],
            2 if name == "Z09" else 1,
        )

        if lock_leak:
            expected_outcome = {
                "status": "error",
                "exception": "RuntimeError",
                "message":
                    "cannot release un-acquired lock",
            }

        elif name == "Z08":
            expected_outcome = {
                "status": "returned",
                "value": "False",
            }

        elif name in {"Z10", "Z11"}:
            expected_outcome = {
                "status": "error",
                "exception": "ValueError",
                "message":
                    "Inherited provider instance is forbidden.",
            }

        else:
            expected_outcome = {
                "status": "error",
                "exception": "ValueError",
                "message":
                    "Protected provider session owner mismatch.",
            }

        self.assertEqual(
            result["foreign_exit"],
            expected_outcome,
        )

        self.assertEqual(
            result["exact_rejection"],
            not lock_leak and name != "Z08",
        )

        self.assertEqual(
            result["owner_exit"],
            {
                "status": "returned",
                "value": "False",
            },
        )

        if name == "Z06":
            self.assertEqual(
                result["outer_owner_exit"],
                {
                    "status": "error",
                    "exception": "ValueError",
                    "message":
                        "Authenticated held session is poisoned.",
                },
            )

        elif name == "Z05":
            self.assertEqual(
                result["outer_owner_exit"],
                {
                    "status": "returned",
                    "value": "False",
                },
            )

        else:
            self.assertIsNone(
                result["outer_owner_exit"]
            )

        self.fail(
            "UPSTREAM_CONTEXT_EXIT_CONSUMED"
        )

    def exercise(self, name):
        result = self.run_isolated(name)

        control = name in {"Z01", "Z02"}

        if (
            not control
            and not result["healthy"]
            and not result["context_preserved"]
        ):
            self.assert_exact_historical_defect(
                name,
                result,
            )

        # Required behavior. These assertions remain unchanged
        # after the client and provider production repairs.

        self.assertTrue(
            result["healthy"],
            "Public ownership contract not satisfied.",
        )

        self.assertTrue(result["exact_rejection"])
        self.assertTrue(result["context_preserved"])
        self.assertTrue(result["state_preserved"])

        self.assertFalse(
            result["client_poisoned_after"]
        )

        self.assertEqual(
            result["foreign_exception_notes"],
            [],
        )

        self.assertTrue(result["owner_continued"])
        self.assertTrue(result["owner_success"])
        self.assertTrue(result["client_lock_free"])
        self.assertTrue(result["provider_lock_free"])
        self.assertTrue(result["client_idle"])
        self.assertTrue(result["provider_idle"])
        self.assertTrue(result["registries_clean"])
        self.assertTrue(result["public_cleanup"])

        self.assertEqual(
            result["expected_revision"],
            2,
        )

        self.assertEqual(
            result["expected_digest"],
            PENDING_DIGEST,
        )

        if control:
            self.assertIsNone(
                result["foreign_exit"]
            )

        else:
            self.assertEqual(
                result["foreign_exit"]["status"],
                "error",
            )

            self.assertEqual(
                result["foreign_exit"]["exception"],
                "ValueError",
            )

    def test_01_nested_client_control(self):
        self.exercise("Z01")

    def test_02_provider_control(self):
        self.exercise("Z02")

    def test_03_client_foreign_normal_exit(self):
        self.exercise("Z03")

    def test_04_client_foreign_exceptional_exit(self):
        self.exercise("Z04")

    def test_05_client_nested_foreign_normal_exit(self):
        self.exercise("Z05")

    def test_06_client_nested_foreign_exceptional_exit(self):
        self.exercise("Z06")

    def test_07_provider_foreign_normal_exit(self):
        self.exercise("Z07")

    def test_08_provider_foreign_exceptional_exit(self):
        self.exercise("Z08")

    def test_09_provider_foreign_exit_after_finish(self):
        self.exercise("Z09")

    def test_10_provider_foreign_pid_exit(self):
        self.exercise("Z10")

    def test_11_client_foreign_pid_exit(self):
        self.exercise("Z11")


if __name__ == "__main__":
    unittest.main()
