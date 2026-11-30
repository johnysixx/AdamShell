"""SQLite reference protected root backend.

The state database commits independently from the shared SQLite
coordination fence.

Cooperating backend instances use the same storage pair.

The fence is reentrant for the current thread and storage pair.
Independent threads and processes acquire the SQLite writer
transaction before entering the protected operation.

Runtime policy state remains represented by canonical immutable
protected root objects.

The database pair and filesystem are trusted. This reference
does not provide hardware rollback resistance, distributed
consensus, or protection against trusted storage replacement.
"""

import os
import threading

from contextlib import contextmanager
from dataclasses import dataclass, field

from core.existence import (
    history_receipt_trust_checkpoint_protected_provisioning_witness_deployment_floor_writer_policy_protected_root_sqlite_storage
    as storage,
)


root = storage.root
durable = storage.durable


@dataclass(frozen=True, slots=True, init=False)
class _FenceLease:

    # A live lease is not a reconstructible configuration record.
    descriptor: storage._Storage = field(init=False)
    connection: object = field(init=False, repr=False)
    process_id: int = field(init=False)
    thread_id: int = field(init=False)

    def __init__(
        self,
        descriptor: storage._Storage,
        connection: object,
        process_id: int,
        thread_id: int,
    ) -> None:
        object.__setattr__(self, "descriptor", descriptor)
        object.__setattr__(self, "connection", connection)
        object.__setattr__(self, "process_id", process_id)
        object.__setattr__(self, "thread_id", thread_id)

    def __copy__(self):
        raise TypeError("SQLite fence lease copying is forbidden.")

    def __deepcopy__(self, memo):
        raise TypeError("SQLite fence lease deep copying is forbidden.")

    def __reduce__(self):
        raise TypeError("SQLite fence lease serialization is forbidden.")

    def __reduce_ex__(self, protocol):
        raise TypeError("SQLite fence lease serialization is forbidden.")

    def __getstate__(self):
        raise TypeError("SQLite fence lease serialization is forbidden.")

    def __setstate__(self, state):
        raise TypeError("SQLite fence lease serialization is forbidden.")


# Synchronization bookkeeping only.
# No canonical policy or protected root state is cached here.

_LOCAL = threading.local()


def _active_leases():

    pid = os.getpid()

    previous_pid = getattr(_LOCAL, "pid", None)
    leases = getattr(_LOCAL, "leases", None)

    if previous_pid != pid:

        if leases:
            raise ValueError(
                "Inherited active protected fence is forbidden."
            )

        _LOCAL.pid = pid
        _LOCAL.leases = {}

    elif leases is None:

        _LOCAL.leases = {}

    return _LOCAL.leases


def _require_current_lease(lease, descriptor):

    if lease.descriptor != descriptor:

        raise ValueError(
            "Nested protected storage identity mismatch."
        )

    if (
        lease.process_id != os.getpid()
        or lease.thread_id != threading.get_ident()
    ):

        raise ValueError(
            "Protected fence holder identity mismatch."
        )

    if not lease.connection.in_transaction:

        raise ValueError(
            "Protected fence transaction is not active."
        )

    storage._check_pair(descriptor)

    storage._validate_metadata(
        lease.connection,
        descriptor,
        "fence",
    )


@contextmanager
def _exclusive(descriptor):

    # Exceptions raised by the caller's protected operation must
    # not be confused with errors acquiring or releasing a fence.

    body_error = None

    try:

        storage._check_pair(descriptor)

        leases = _active_leases()

        key = descriptor.fence_path

        existing = leases.get(key)

        if existing is not None:

            _require_current_lease(
                existing,
                descriptor,
            )

            try:

                yield

            except BaseException as exc:

                body_error = exc
                raise

            return

        # This transaction remains active for the complete outer
        # authorization operation. It never writes root state.

        with storage._transaction(
            descriptor.fence_path,
            write=True,
        ) as connection:

            lease = _FenceLease(
                descriptor=descriptor,
                connection=connection,
                process_id=os.getpid(),
                thread_id=threading.get_ident(),
            )

            _require_current_lease(
                lease,
                descriptor,
            )

            # Validate the independently stored root after
            # acquiring the shared coordination fence.

            with storage._transaction(
                descriptor.path,
            ) as state_connection:

                storage._read_state(
                    state_connection,
                    descriptor,
                )

            leases[key] = lease

            try:

                yield

            except BaseException as exc:

                body_error = exc
                raise

            finally:

                del leases[key]

    except Exception as exc:

        if exc is body_error:
            raise

        raise ValueError(
            "Protected SQLite fence operation failed."
        ) from exc


def _active_context_stacks():

    """Return owner-local context stacks keyed by the fence path."""

    pid = os.getpid()

    previous_pid = getattr(_LOCAL, "context_pid", None)
    stacks = getattr(_LOCAL, "context_stacks", None)

    if previous_pid != pid:

        if stacks:

            raise ValueError(
                "Inherited active SQLite contexts are forbidden."
            )

        _LOCAL.context_pid = pid
        _LOCAL.context_stacks = {}

    elif stacks is None:

        _LOCAL.context_stacks = {}

    return _LOCAL.context_stacks


class _OwnedSQLiteExclusiveContext:

    """Single-use, owner-bound public SQLite fence context.

    Context stacks are shared by cooperating backend instances
    using the same fence path in the current process and thread.

    The original generator and SQLite transaction implementation
    remain responsible for acquiring and releasing the actual fence.
    """

    __slots__ = (
        "_key",
        "_manager",
        "_process_id",
        "_owner",
        "_guard",
        "_phase",
    )

    def __init__(self, *, key, manager):

        self._key = key
        self._manager = manager
        self._process_id = os.getpid()
        self._owner = None
        self._guard = threading.RLock()
        self._phase = "new"

    def _require_process(self):

        if os.getpid() != self._process_id:

            raise ValueError(
                "SQLite context belongs to another process."
            )

    def _retire(self, stacks, stack, key):

        with self._guard:

            if (
                stacks.get(key) is not stack
                or not stack
                or stack[-1] is not self
            ):

                raise RuntimeError(
                    "Protected SQLite context stack is inconsistent."
                )

            stack.pop()

            if not stack:

                del stacks[key]

            self._phase = "closed"
            self._owner = None
            self._manager = None
            self._key = None

    def __enter__(self):

        self._require_process()

        with self._guard:

            if self._phase != "new":

                raise ValueError(
                    "SQLite context cannot be entered again."
                )

            stacks = _active_context_stacks()
            key = self._key
            stack = stacks.get(key)

            if stack is not None:

                if (
                    not stack
                    or stack[-1]._phase != "entered"
                ):

                    raise ValueError(
                        "SQLite context lifecycle is active."
                    )

            else:

                stack = []
                stacks[key] = stack

            self._owner = threading.current_thread()
            self._phase = "entering"
            manager = self._manager

            # Register before invoking any acquisition or
            # nested lease-validation callbacks.
            stack.append(self)

        try:

            value = manager.__enter__()

        except BaseException:

            self._retire(stacks, stack, key)
            raise

        with self._guard:

            self._phase = "entered"

        return value

    def __exit__(self, exc_type, exc, traceback):

        # Reject invalid ownership before touching the original
        # context manager or the owner-local lease registry.
        self._require_process()

        with self._guard:

            if self._owner is not threading.current_thread():

                raise ValueError(
                    "SQLite context belongs to another thread."
                )

            if self._phase != "entered":

                raise ValueError(
                    "SQLite context is not available for exit."
                )

            stacks = _active_context_stacks()
            key = self._key
            stack = stacks.get(key)

            if (
                stack is None
                or not stack
                or stack[-1] is not self
            ):

                raise ValueError(
                    "Cannot exit SQLite context during a nested operation."
                )

            # Keep the stack registration until the original
            # generator and transaction cleanup have completed.
            self._phase = "closing"
            manager = self._manager

        try:

            return manager.__exit__(
                exc_type,
                exc,
                traceback,
            )

        finally:

            self._retire(stacks, stack, key)

    def __copy__(self):

        raise TypeError(
            "SQLite context copying is forbidden."
        )

    def __deepcopy__(self, memo):

        raise TypeError(
            "SQLite context deep copying is forbidden."
        )

    def __reduce_ex__(self, protocol):

        raise TypeError(
            "SQLite context serialization is forbidden."
        )

    def __reduce__(self):
        raise TypeError('SQLite context serialization is forbidden.')

    def __getstate__(self):
        raise TypeError('SQLite context serialization is forbidden.')

    def __setstate__(self, state):
        raise TypeError('SQLite context serialization is forbidden.')


@dataclass(
    frozen=True,
    slots=True,
    init=False,
    eq=False,
)
class SQLiteProtectedRootBackend(root.ProtectedRootBackend):

    """Persistent reference implementation of ProtectedRootBackend."""

    _storage: storage._Storage = field(repr=False)

    def __init__(self, *args, **kwargs):

        raise ValueError(
            "Use explicit protected root create() or open()."
        )

    @classmethod
    def _construct(cls, descriptor):

        if cls is not SQLiteProtectedRootBackend:

            raise ValueError(
                "Expected canonical SQLite protected backend class."
            )

        if type(descriptor) is not storage._Storage:

            raise ValueError(
                "Expected canonical protected storage descriptor."
            )

        instance = object.__new__(cls)

        object.__setattr__(
            instance,
            "_storage",
            descriptor,
        )

        return instance

    @classmethod
    def create(cls, *, path, expected_identity):

        with durable._operation(
            "SQLite protected root creation"
        ):

            if cls is not SQLiteProtectedRootBackend:

                raise ValueError(
                    "Unsupported protected backend subclass."
                )

            descriptor = storage._create(
                path,
                expected_identity,
            )

            return cls._construct(descriptor)

    @classmethod
    def open(cls, *, path, expected_identity):

        with durable._operation(
            "SQLite protected root opening"
        ):

            if cls is not SQLiteProtectedRootBackend:

                raise ValueError(
                    "Unsupported protected backend subclass."
                )

            descriptor = storage._open(
                path,
                expected_identity,
            )

            return cls._construct(descriptor)

    @property
    def identity(self):

        return self._storage.identity

    def exclusive(self):

        return _OwnedSQLiteExclusiveContext(
            key=self._storage.fence_path,
            manager=self._exclusive_context(),
        )

    @contextmanager
    def _exclusive_context(self):

        with _exclusive(self._storage):

            yield

    def _require_initialized(self, connection):

        state = storage._read_state(
            connection,
            self._storage,
        )

        if state is None:

            raise ValueError(
                "Protected root has not been provisioned."
            )

        return state

    def read(self):

        with durable._operation(
            "SQLite protected root read"
        ):

            with self.exclusive():

                with storage._transaction(
                    self._storage.path,
                ) as connection:

                    state = self._require_initialized(
                        connection
                    )

                return state

    def provision(self, *, state):

        with durable._operation(
            "SQLite protected root provisioning"
        ):

            if type(state) is not root.ProtectedDurableRootState:

                raise ValueError(
                    "Expected canonical initial root state."
                )

            if state.identity != self.identity:

                raise ValueError(
                    "Initial protected deployment identity mismatch."
                )

            if (
                state.revision != 1
                or state.durable_state.prepared is not None
            ):

                raise ValueError(
                    "Provisioning requires stable root revision one."
                )

            with self.exclusive():

                with storage._transaction(
                    self._storage.path,
                    write=True,
                ) as connection:

                    existing = storage._read_state(
                        connection,
                        self._storage,
                    )

                    if existing is not None:

                        raise ValueError(
                            "Protected root already provisioned."
                        )

                    reference = storage._write_state(
                        connection,
                        self._storage,
                        state,
                    )

                    if reference != state.reference():

                        raise ValueError(
                            "Provisioning commitment mismatch."
                        )

                # The state database COMMIT has completed.
                # The independent fence remains held.

                return reference

    def compare_and_set(self, *, expected, replacement):

        with durable._operation(
            "SQLite protected root compare-and-set"
        ):

            if type(expected) is not root.ProtectedRootReference:

                raise ValueError(
                    "Expected canonical protected root reference."
                )

            if (
                type(replacement)
                is not root.ProtectedDurableRootState
            ):

                raise ValueError(
                    "Expected canonical replacement root state."
                )

            with self.exclusive():

                with storage._transaction(
                    self._storage.path,
                    write=True,
                ) as connection:

                    previous = self._require_initialized(
                        connection
                    )

                    if expected != previous.reference():

                        raise ValueError(
                            "Protected root reference is stale."
                        )

                    root._validate_transition(
                        previous,
                        replacement,
                    )

                    reference = storage._write_state(
                        connection,
                        self._storage,
                        replacement,
                    )

                    if reference != replacement.reference():

                        raise ValueError(
                            "Replacement commitment mismatch."
                        )

                # Return only after the independent root state
                # transaction has committed successfully.

                return reference

    def __copy__(self):

        raise TypeError(
            "Protected backend copying is forbidden."
        )

    def __deepcopy__(self, memo):

        raise TypeError(
            "Protected backend deep copying is forbidden."
        )

    def __reduce_ex__(self, protocol):

        raise TypeError(
            "Protected backend serialization is forbidden."
        )
