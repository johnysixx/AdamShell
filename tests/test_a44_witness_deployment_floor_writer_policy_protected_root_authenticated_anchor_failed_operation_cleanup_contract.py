"""Authenticated provider failed-operation cleanup contracts.

Successful operation callbacks must not consume an active context.

Failed operations must leave the legitimate owner able to terminate
the context without losing the original exception, leaking a provider
owner, retaining a SQLite fence, or undoing a committed CAS.

Each scenario executes in an isolated process. Production cleanup
is measured before process teardown. Persistent state is independently
verified by the parent process.
"""

import hashlib
import importlib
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

KNOWN_DIGESTS = {
    1: "5d6127ded545d14756e1032099fc36a7541696c91073951628257c925f58c3dd",
    2: "ddc89c7dd66249e3ae7932eb7b7246676f87cba5d62343ea40ac1d4847544012",
}

SCENARIOS = {
    "U01": ("provider", None, False),
    "U02": ("client", None, False),
    "U03": ("provider", "read", False),
    "U04": ("provider", "cas", False),
    "U05": ("provider", "finish", False),
    "U06": ("provider", "read", True),
    "U07": ("client", "read", False),
    "U08": ("client", "cas", False),
    "U09": ("client", "finish", False),
}

CHILD_BOOTSTRAP = (
    "import json,runpy,sys;"
    "sys.path[:]=json.loads(sys.argv[1]);"
    "namespace=runpy.run_path(sys.argv[2]);"
    "namespace['child_main'](sys.argv[3],sys.argv[4])"
)


class InjectedSigningFailure(RuntimeError):
    pass


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def capture(operation):
    try:
        return ("returned", operation())

    except BaseException as exc:
        return ("error", exc)


def describe(outcome):
    status, value = outcome

    if status == "error":
        return {
            "status": status,
            "exception": type(value).__name__,
            "message": str(value),
            "notes": list(getattr(value, "__notes__", ())),
        }

    return {
        "status": status,
        "value": repr(value),
    }


def probe_lock(lock):
    outcomes = []

    def worker():
        acquired = lock.acquire(blocking=False)

        if acquired:
            lock.release()

        outcomes.append(acquired)

    thread = threading.Thread(
        target=worker,
        daemon=True,
        name="a44-failed-cleanup-lock-probe",
    )

    thread.start()
    thread.join(timeout=5)

    require(
        not thread.is_alive()
        and len(outcomes) == 1
        and type(outcomes[0]) is bool,
        "Independent lock probe failed.",
    )

    return outcomes[0]


def child_main(name, directory):
    kind, operation_to_fail, caught = SCENARIOS[name]

    cm = importlib.import_module(CLIENT_MODULE)
    pm = importlib.import_module(PROVIDER_MODULE)
    sm = importlib.import_module(SQLITE_MODULE)
    fm = importlib.import_module(FIXTURE_MODULE)

    for module in (cm, pm, sm):
        expected_path = Path(
            module.__name__.replace(".", "/") + ".py"
        ).resolve()

        require(
            Path(module.__file__).resolve() == expected_path,
            "Unexpected imported production source.",
        )

    require(
        Path(fm.__file__).resolve()
        == Path("tests", FIXTURE_MODULE + ".py").resolve(),
        "Unexpected imported provider fixture.",
    )

    fixture = fm.A44AuthenticatedAnchorProviderContractTests(
        "test_01_canonical_immutable_provider_configuration"
    )

    fixture.setUp()

    client = fixture.client
    provider = fixture.provider
    backend = fixture.backend

    Provider = pm.AuthenticatedProtectedRootAnchorProvider
    Backend = sm.SQLiteProtectedRootBackend

    require(
        type(client) is cm.AuthenticatedProtectedRootAnchorClient
        and type(provider) is Provider
        and type(backend) is Backend,
        "Actual production objects required.",
    )

    directory = Path(directory).resolve()
    database = Path(fixture.path).resolve()

    require(
        database.is_relative_to(directory)
        and backend._storage.fence_path.resolve()
        .is_relative_to(directory),
        "All databases must belong to isolated fixture.",
    )

    initial = fixture.initial
    pending = fixture.pending

    require(
        {
            1: initial.reference().sha256,
            2: pending.reference().sha256,
        } == KNOWN_DIGESTS,
        "Unexpected canonical fixture states.",
    )

    require(
        backend.read() == initial
        and not pm._active_provider_owners()
        and not sm._active_leases(),
        "Initial root or ownership registry invalid.",
    )

    session = b"s" * 32

    context = (
        client.exclusive()
        if kind == "client"
        else provider.hold(session=session)
    )

    primary = InjectedSigningFailure(
        "A44 injected signing failure: "
        + str(operation_to_fail)
    )

    injected = []
    callbacks = []

    body_error = None
    failure_phase = None
    failure_poisoned = None

    original_signed = Provider._signed
    original_cas = Backend.compare_and_set
    original_held_read = Provider._read_held_state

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
            ph.owner,
            ph.reference,
            ph.poisoned,
            frozenset(ph.challenges),
            dict(pm._active_provider_owners()),
            dict(sm._active_leases()),
            context._phase,
            context._owner,
            context._manager,
        )

    def check_reentrancy(label):
        before = snapshot()

        failure = RuntimeError(
            "Unauthorized reentrant context exit."
        )

        for action in (
            context.__enter__,
            lambda: context.__exit__(
                None, None, None
            ),
            lambda: context.__exit__(
                type(failure), failure, None
            ),
        ):
            outcome = capture(action)

            require(
                outcome[0] == "error"
                and isinstance(outcome[1], ValueError),
                "Reentrant context access accepted: " + label,
            )

            require(
                snapshot() == before,
                "Reentrant callback mutated active session: "
                + label,
            )

        require(
            not getattr(failure, "__notes__", ()),
            "Unauthorized exception mutated.",
        )

        callbacks.append({
            "label": label,
            "client_phase": client._held.phase,
            "provider_phase": provider._held.phase,
            "context_phase": context._phase,
        })

    def observed_signed(self, **kwargs):
        require(
            self is provider,
            "Unexpected provider signing callback.",
        )

        operation = kwargs["operation"]

        if operation_to_fail is None:
            check_reentrancy("sign:" + operation)

        elif operation == operation_to_fail:
            injected.append({
                "operation": operation,
                "provider_phase": provider._held.phase,
                "client_phase": client._held.phase,
            })

            raise primary

        return original_signed(self, **kwargs)

    def observed_cas(self, **kwargs):
        require(
            self is backend,
            "Unexpected backend CAS callback.",
        )

        if operation_to_fail is None:
            check_reentrancy("storage:cas")

        return original_cas(self, **kwargs)

    def observed_held_read(self):
        require(
            self is provider,
            "Unexpected held-state callback.",
        )

        if (
            operation_to_fail is None
            and provider._held.phase == "finished"
        ):
            check_reentrancy("release:validate")

        return original_held_read(self)

    def verify_reply(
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
            "Invalid authenticated operation: " + operation,
        )

    def provider_body(reply):
        verify_reply(
            reply,
            "hold",
            session,
            initial,
        )

        reply = provider.read(
            session=session,
            challenge=b"r" * 32,
        )

        verify_reply(
            reply,
            "read",
            b"r" * 32,
            initial,
        )

        reply = provider.compare_and_set(
            session=session,
            challenge=b"c" * 32,
            expected=initial.reference(),
            replacement=pending,
        )

        verify_reply(
            reply,
            "cas",
            b"c" * 32,
            pending,
            expected=initial.reference(),
            replacement=pending.reference(),
        )

        reply = provider.finish(
            session=session,
            challenge=b"f" * 32,
            expected=pending.reference(),
        )

        verify_reply(
            reply,
            "finish",
            b"f" * 32,
            pending,
            expected=pending.reference(),
        )

    def client_body():
        require(
            client.read() == initial,
            "Authenticated client initial read mismatch.",
        )

        reference = client.compare_and_set(
            expected=initial.reference(),
            replacement=pending,
        )

        require(
            reference == pending.reference(),
            "Authenticated client CAS mismatch.",
        )

        require(
            client.read() == pending,
            "Authenticated client pending read mismatch.",
        )

    def lifecycle():
        nonlocal session
        nonlocal body_error
        nonlocal failure_phase
        nonlocal failure_poisoned

        with context as reply:
            if kind == "client":
                session = client._held.session

                require(
                    type(session) is bytes
                    and len(session) == 32,
                    "Invalid authenticated client session.",
                )

            require(
                len(pm._active_provider_owners()) == 1
                and len(sm._active_leases()) == 1,
                "Actual provider ownership and fence required.",
            )

            try:
                if kind == "client":
                    client_body()

                else:
                    provider_body(reply)

            except BaseException as exc:
                body_error = exc
                failure_phase = provider._held.phase
                failure_poisoned = provider._held.poisoned

                if not (caught and exc is primary):
                    raise

    with (
        patch.object(
            Provider,
            "_signed",
            new=observed_signed,
        ),
        patch.object(
            Backend,
            "compare_and_set",
            new=observed_cas,
        ),
        patch.object(
            Provider,
            "_read_held_state",
            new=observed_held_read,
        ),
    ):
        outcome = capture(lifecycle)

    if operation_to_fail is None:
        require(
            not injected,
            "Unexpected failure injection.",
        )

        if outcome[0] == "error":
            raise outcome[1]

        labels = [item["label"] for item in callbacks]

        expected = (
            [
                "sign:hold",
                "sign:read",
                "storage:cas",
                "sign:cas",
                "sign:read",
                "sign:finish",
                "release:validate",
            ]
            if kind == "client"
            else [
                "sign:hold",
                "sign:read",
                "storage:cas",
                "sign:cas",
                "sign:finish",
                "release:validate",
            ]
        )

        require(
            labels == expected,
            "Unexpected production callback inventory.",
        )

    else:
        require(
            injected == [{
                "operation": operation_to_fail,
                "provider_phase": "in_flight",
                "client_phase": (
                    "in_flight"
                    if kind == "client"
                    else "idle"
                ),
            }],
            "Exact injected signing boundary not reached.",
        )

        if not (
            kind == "client"
            and operation_to_fail == "finish"
        ):
            require(
                body_error is primary
                and failure_poisoned is True,
                "Exact primary operation failure not observed.",
            )

    ch = client._held
    ph = provider._held

    client_idle = (
        ch.phase == "idle"
        and ch.session is None
        and ch.reference is None
        and not ch.poisoned
    )

    provider_idle = (
        ph.phase == "idle"
        and ph.session is None
        and ph.owner is None
        and ph.reference is None
        and not ph.challenges
        and not ph.poisoned
    )

    owners = len(pm._active_provider_owners())
    leases = len(sm._active_leases())

    client_lock_free = probe_lock(client._lock)
    provider_lock_free = probe_lock(provider._lock)

    context_closed = (
        context._phase == "closed"
        and context._manager is None
        and context._owner is None
    )

    cleanup = (
        client_idle
        and provider_idle
        and owners == 0
        and leases == 0
        and client_lock_free
        and provider_lock_free
        and context_closed
    )

    primary_preserved = (
        outcome[0] == "error"
        and outcome[1] is primary
    )

    notes = list(getattr(primary, "__notes__", ()))

    if operation_to_fail is None:
        expected_outcome = outcome[0] == "returned"

    elif caught:
        expected_outcome = (
            outcome[0] == "error"
            and isinstance(outcome[1], ValueError)
            and str(outcome[1])
            == "Protected provider session is poisoned."
        )

    else:
        expected_outcome = primary_preserved

    revision = (
        1 if operation_to_fail == "read" else 2
    )

    if cleanup:
        require(
            backend.read() == (
                initial if revision == 1 else pending
            ),
            "Durable state mismatch after public cleanup.",
        )

    healthy = (
        cleanup
        and expected_outcome
        and not notes
    )

    result = {
        "name": name,
        "kind": kind,
        "failure": operation_to_fail,
        "caught": caught,
        "pid": os.getpid(),
        "ppid": os.getppid(),

        "callbacks": callbacks,
        "injected": injected,

        "body_error_is_primary": body_error is primary,
        "failure_phase": failure_phase,
        "failure_poisoned": failure_poisoned,

        "outcome": describe(outcome),
        "primary_preserved": primary_preserved,
        "primary_notes": notes,
        "expected_outcome": expected_outcome,

        "client_phase": ch.phase,
        "provider_phase": ph.phase,
        "provider_poisoned": ph.poisoned,
        "context_phase": context._phase,

        "client_idle": client_idle,
        "provider_idle": provider_idle,
        "client_lock_free": client_lock_free,
        "provider_lock_free": provider_lock_free,

        "active_provider_owners": owners,
        "active_sqlite_leases": leases,
        "context_closed": context_closed,
        "public_cleanup": cleanup,
        "healthy": healthy,

        "database": str(database),
        "revision": revision,
        "digest": KNOWN_DIGESTS[revision],
        "session": session.hex(),
    }

    print(
        "RESULT_JSON:",
        json.dumps(result, sort_keys=True),
        flush=True,
    )

    # Preserve the database for independent parent inspection.
    # Do not manually release any production resource.
    # OS process teardown is not production cleanup.

    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(0)


class A44FailedOperationCleanupContractTests(
    unittest.TestCase
):

    def assert_database(self, result, directory):
        database = Path(result["database"]).resolve()

        self.assertTrue(database.is_file())

        self.assertTrue(
            database.is_relative_to(
                Path(directory).resolve()
            )
        )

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

            state = json.loads(payload)

            self.assertIs(type(state), list)
            self.assertEqual(len(state), 8)
            self.assertIs(type(state[4]), int)

            self.assertEqual(
                state[4],
                result["revision"],
            )

            self.assertEqual(
                digest,
                result["digest"],
            )

            self.assertEqual(
                digest,
                KNOWN_DIGESTS[state[4]],
            )

            session = bytes.fromhex(
                result["session"]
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

            print("PERSISTENT REVISION:", state[4])
            print("PERSISTENT DIGEST:", digest)
            print("PERSISTENT CONSUMED SESSIONS: 1")

    def run_isolated(self, name):
        with tempfile.TemporaryDirectory(
            prefix="a44-failed-operation-cleanup-"
        ) as directory:

            root = Path(directory).resolve()

            self.assertFalse(
                root.is_relative_to(
                    Path.cwd().resolve()
                )
            )

            environment = os.environ.copy()

            for variable in (
                "TMP",
                "TEMP",
                "TMPDIR",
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

                    print(
                        stdout.decode(
                            "utf-8",
                            errors="replace",
                        )
                    )

                    print(
                        stderr.decode(
                            "utf-8",
                            errors="replace",
                        )
                    )

                    self.fail(
                        "FAILED_OPERATION_CHILD_TIMEOUT: "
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

            print(output, flush=True)

            if stderr:
                print(
                    stderr.decode(
                        "utf-8",
                        errors="replace",
                    ),
                    flush=True,
                )

            self.assertEqual(
                child.returncode,
                0,
                "Unexpected diagnostic harness failure.",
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

            kind, failure, caught = SCENARIOS[name]

            self.assertEqual(result["name"], name)
            self.assertEqual(result["kind"], kind)
            self.assertEqual(result["failure"], failure)
            self.assertEqual(result["caught"], caught)

            self.assertEqual(result["pid"], child.pid)
            self.assertEqual(result["ppid"], os.getpid())
            self.assertNotEqual(child.pid, os.getpid())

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
        # Only the exact R.9D observation is accepted as RED.
        # Harness failures and unrelated defects use different
        # assertion messages.

        self.assertIn(
            name,
            {
                "U03", "U04", "U05", "U06",
                "U07", "U08", "U09",
            },
        )

        self.assertFalse(result["healthy"])
        self.assertEqual(result["callbacks"], [])

        self.assertTrue(result["client_idle"])
        self.assertTrue(result["client_lock_free"])
        self.assertTrue(result["provider_lock_free"])

        self.assertEqual(
            result["revision"],
            1 if result["failure"] == "read" else 2,
        )

        if name == "U09":
            self.assertIsNone(result["failure_phase"])
            self.assertIsNone(result["failure_poisoned"])
            self.assertFalse(
                result["body_error_is_primary"]
            )

        else:
            self.assertEqual(
                result["failure_phase"],
                "in_flight",
            )

            self.assertTrue(
                result["failure_poisoned"]
            )

            self.assertTrue(
                result["body_error_is_primary"]
            )

        if result["kind"] == "provider":
            self.assertFalse(result["public_cleanup"])
            self.assertFalse(result["provider_idle"])
            self.assertFalse(result["context_closed"])

            self.assertEqual(
                result["context_phase"],
                "entered",
            )

            self.assertEqual(
                result["provider_phase"],
                "in_flight",
            )

            self.assertTrue(
                result["provider_poisoned"]
            )

            self.assertEqual(
                result["active_provider_owners"],
                1,
            )

            self.assertEqual(
                result["active_sqlite_leases"],
                1,
            )

            self.assertFalse(
                result["primary_preserved"]
            )

            self.assertEqual(
                result["primary_notes"],
                [],
            )

            self.assertEqual(
                result["outcome"],
                {
                    "status": "error",
                    "exception": "ValueError",
                    "message":
                        "Cannot exit provider HOLD during an operation.",
                    "notes": [],
                },
            )

        else:
            self.assertTrue(result["public_cleanup"])
            self.assertTrue(result["provider_idle"])
            self.assertTrue(result["context_closed"])

            self.assertEqual(
                result["context_phase"],
                "closed",
            )

            self.assertEqual(
                result["provider_phase"],
                "idle",
            )

            self.assertFalse(
                result["provider_poisoned"]
            )

            self.assertEqual(
                result["active_provider_owners"],
                0,
            )

            self.assertEqual(
                result["active_sqlite_leases"],
                0,
            )

            self.assertTrue(
                result["primary_preserved"]
            )

            notes = [
                "Secondary protected root transport "
                "cleanup failure: ValueError"
            ]

            self.assertEqual(
                result["primary_notes"],
                notes,
            )

            self.assertEqual(
                result["outcome"],
                {
                    "status": "error",
                    "exception": "InjectedSigningFailure",
                    "message":
                        "A44 injected signing failure: "
                        + result["failure"],
                    "notes": notes,
                },
            )

        self.fail(
            "FAILED_OPERATION_CLEANUP_BLOCKED"
        )

    def exercise(self, name):
        result = self.run_isolated(name)

        kind, failure, caught = SCENARIOS[name]

        if failure is not None and not result["healthy"]:
            self.assert_exact_historical_defect(
                name,
                result,
            )

        # Required final contract. These assertions must remain
        # unchanged when the production state machine is repaired.

        self.assertTrue(
            result["healthy"],
            "Failed-operation cleanup contract not satisfied.",
        )

        self.assertTrue(result["public_cleanup"])
        self.assertTrue(result["context_closed"])
        self.assertTrue(result["client_idle"])
        self.assertTrue(result["provider_idle"])
        self.assertTrue(result["client_lock_free"])
        self.assertTrue(result["provider_lock_free"])

        self.assertEqual(
            result["client_phase"],
            "idle",
        )

        self.assertEqual(
            result["provider_phase"],
            "idle",
        )

        self.assertEqual(
            result["context_phase"],
            "closed",
        )

        self.assertFalse(
            result["provider_poisoned"]
        )

        self.assertEqual(
            result["active_provider_owners"],
            0,
        )

        self.assertEqual(
            result["active_sqlite_leases"],
            0,
        )

        self.assertEqual(
            result["primary_notes"],
            [],
        )

        revision = 1 if failure == "read" else 2

        self.assertEqual(
            result["revision"],
            revision,
        )

        self.assertEqual(
            result["digest"],
            KNOWN_DIGESTS[revision],
        )

        if failure is None:
            self.assertEqual(result["injected"], [])

            self.assertEqual(
                result["outcome"],
                {
                    "status": "returned",
                    "value": "None",
                },
            )

            labels = [
                item["label"]
                for item in result["callbacks"]
            ]

            expected_labels = (
                [
                    "sign:hold",
                    "sign:read",
                    "storage:cas",
                    "sign:cas",
                    "sign:read",
                    "sign:finish",
                    "release:validate",
                ]
                if kind == "client"
                else [
                    "sign:hold",
                    "sign:read",
                    "storage:cas",
                    "sign:cas",
                    "sign:finish",
                    "release:validate",
                ]
            )

            self.assertEqual(
                labels,
                expected_labels,
            )

            for callback in result["callbacks"]:
                if callback["label"] == "sign:hold":
                    self.assertEqual(
                        callback["context_phase"],
                        "entering",
                    )

                    self.assertEqual(
                        callback["provider_phase"],
                        "acquiring",
                    )

                elif callback["label"] == "release:validate":
                    self.assertEqual(
                        callback["context_phase"],
                        "closing",
                    )

                    self.assertEqual(
                        callback["provider_phase"],
                        "finished",
                    )

                else:
                    self.assertEqual(
                        callback["provider_phase"],
                        "in_flight",
                    )

            return

        self.assertEqual(
            len(result["injected"]),
            1,
        )

        if not (
            kind == "client" and failure == "finish"
        ):
            self.assertTrue(
                result["body_error_is_primary"]
            )

            self.assertTrue(
                result["failure_poisoned"]
            )

            self.assertNotEqual(
                result["failure_phase"],
                "in_flight",
            )

        if caught:
            self.assertEqual(
                result["outcome"],
                {
                    "status": "error",
                    "exception": "ValueError",
                    "message":
                        "Protected provider session is poisoned.",
                    "notes": [],
                },
            )

        else:
            self.assertTrue(
                result["primary_preserved"]
            )

            self.assertEqual(
                result["outcome"],
                {
                    "status": "error",
                    "exception": "InjectedSigningFailure",
                    "message":
                        "A44 injected signing failure: "
                        + failure,
                    "notes": [],
                },
            )

    def test_01_provider_callback_control(self):
        self.exercise("U01")

    def test_02_client_callback_control(self):
        self.exercise("U02")

    def test_03_provider_read_failure_cleanup(self):
        self.exercise("U03")

    def test_04_provider_committed_cas_failure_cleanup(self):
        self.exercise("U04")

    def test_05_provider_finish_failure_cleanup(self):
        self.exercise("U05")

    def test_06_provider_caught_failure_cleanup(self):
        self.exercise("U06")

    def test_07_client_read_failure_cleanup(self):
        self.exercise("U07")

    def test_08_client_committed_cas_failure_cleanup(self):
        self.exercise("U08")

    def test_09_client_finish_failure_cleanup(self):
        self.exercise("U09")


if __name__ == "__main__":
    unittest.main()
