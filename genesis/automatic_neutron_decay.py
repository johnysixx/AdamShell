"""Managed cumulative free-neutron decay."""

from dataclasses import dataclass

from universe.physical_record_state import CosmicHistoryEvent
from universe.free_neutron_decay import FreeNeutronDecayState
from universe.free_neutron_decay_policy import (
    FreeNeutronDecayPolicy, NeutronDecayDecision,
)
from universe.primordial_cosmology_state import PrimordialCosmologyState

KEY = "radioactive_decay"
EVENT = "primordial_free_neutrons_decayed"


@dataclass(frozen=True, slots=True, eq=False)
class NeutronDecayPublication:
    decision: NeutronDecayDecision
    event: CosmicHistoryEvent | None

    @property
    def state(self):
        return self.decision.after

    @property
    def physical_tick(self):
        return self.decision.physical_tick


class AutomaticNeutronDecay:

    __slots__ = (
        "_automatic", "_universe", "_world",
        "_policy", "_records", "_in_progress",
    )

    def __init__(self, automatic, policy):
        self._automatic = automatic
        self._universe = automatic._session.universe
        self._world = self._universe.world
        self._policy = policy
        self._records = ()
        self._in_progress = False

    @property
    def policy(self):
        return self._policy

    @property
    def record(self):
        return self._records[-1] if self._records else None

    @property
    def records(self):
        return self._records

    @classmethod
    def attach(cls, automatic, *, policy):
        from genesis.automatic_nuclear_evolution import (
            AutomaticNuclearEvolution,
        )

        if type(automatic) is not AutomaticNuclearEvolution:
            raise TypeError("Canonical automatic owner required.")

        if type(policy) is not FreeNeutronDecayPolicy:
            raise TypeError("Typed neutron decay policy required.")

        universe = automatic._verify_ownership()

        if (
            automatic._session._stepping
            or automatic._in_progress
            or universe._reference_tick_in_progress
        ):
            raise RuntimeError("Decay requires an idle session.")

        conditions = automatic.before_step()
        existing = automatic.neutron_decay

        if existing is not None:
            existing._verify()
            if existing.policy != policy:
                raise ValueError("Decay policy cannot be replaced.")
            return existing

        if conditions.physical_tick != 0:
            raise RuntimeError("Decay must be configured at physical zero.")

        if automatic.recombination is None:
            raise RuntimeError("Canonical recombination required.")

        owner = cls(automatic, policy)

        try:
            automatic._neutron_decay = owner
            owner._verify()
        except BaseException:
            automatic._neutron_decay = None
            raise

        return owner

    def _verify_owner(self):
        automatic = self._automatic
        universe = automatic._verify_ownership()

        if (
            universe is not self._universe
            or universe.world is not self._world
            or automatic.neutron_decay is not self
            or automatic.recombination is None
            or type(self._policy) is not FreeNeutronDecayPolicy
        ):
            raise RuntimeError("Canonical decay ownership changed.")

        return universe

    def _source(self):
        return self._automatic.recombination._verify()

    def _verify(self):
        self._verify_owner()

        source = self._source()
        world = self._world
        history = world.get("cosmic_history")

        if type(history) is not list:
            raise RuntimeError("Decay history missing.")

        events = tuple(
            e for e in history if getattr(e, "name", None) == EVENT
        )

        if not self._records:
            if KEY in world or events:
                raise RuntimeError("Unexpected decay publication.")

            if (
                source is not None
                and self._automatic.last_tick >= source.physical_tick
            ):
                raise RuntimeError("Canonical decay initialization missing.")

            return None, ()

        if source is None or type(self._records) is not tuple:
            raise RuntimeError("Missing canonical decay source.")

        conditions = self._automatic._evolution.cosmology.state
        prior = None
        owned_events = []

        for record in self._records:
            if type(record) is not NeutronDecayPublication:
                raise RuntimeError("Invalid decay record.")

            decision = record.decision

            if (
                type(decision) is not NeutronDecayDecision
                or type(decision.before) is not FreeNeutronDecayState
                or type(decision.after) is not FreeNeutronDecayState
                or type(decision.conditions) is not PrimordialCosmologyState
                or decision.before.recombination_record is not source
                or decision.after.recombination_record is not source
                or decision.conditions.origin_receipt is not source.origin_receipt
                or record.physical_tick > conditions.physical_tick
                or (
                    record.physical_tick == conditions.physical_tick
                    and decision.conditions is not conditions
                )
            ):
                raise RuntimeError("Canonical decay decision changed.")

            decision.before.verify_conservation()
            decision.after.verify_conservation()

            elapsed = record.physical_tick - source.physical_tick
            remaining = self._policy.remaining(
                source.state.free_neutrons, elapsed
            )

            if record.state.free_neutrons != remaining:
                raise RuntimeError("Decay population differs from policy.")

            if prior is None:
                if (
                    elapsed != 0
                    or decision.conditions is not source.decision.conditions
                    or decision.before is not decision.after
                    or record.state.decayed_neutrons != 0
                    or record.event is not None
                ):
                    raise RuntimeError("Invalid initial decay record.")
            else:
                if (
                    decision.before is not prior.state
                    or record.physical_tick <= prior.physical_tick
                    or decision.new_decays <= 0
                    or type(record.event) is not CosmicHistoryEvent
                    or record.event.name != EVENT
                ):
                    raise RuntimeError("Invalid decay history lineage.")

                owned_events.append(record.event)

            prior = record

        if (
            len(events) != len(owned_events)
            or any(a is not b for a, b in zip(events, owned_events))
            or world.get(KEY) is not prior.state
        ):
            raise RuntimeError("Canonical decay publication changed.")

        index = next(
            i for i, event in enumerate(history)
            if event is source.event
        )

        if any(
            index + offset >= len(history)
            or history[index + offset] is not event
            for offset, event in enumerate(owned_events, 1)
        ):
            raise RuntimeError("Decay event ordering changed.")

        verified_tick = max(
            prior.physical_tick, self._automatic.last_tick
        )

        expected = self._policy.remaining(
            source.state.free_neutrons,
            verified_tick - source.physical_tick,
        )

        if prior.state.free_neutrons != expected:
            raise RuntimeError("Decay population is stale.")

        return prior, tuple(owned_events)

    def _authorize(self):
        from genesis.automatic_nuclear_evolution import require_nuclear_access

        universe = self._verify_owner()

        if (
            require_nuclear_access(universe) is not self._automatic
            or not self._automatic._in_progress
            or not self._in_progress
        ):
            raise RuntimeError("Decay publication not authorized.")

    def _store(self, candidate):
        self._authorize()

        if candidate.event is not None:
            self._world["cosmic_history"].append(candidate.event)

        self._world[KEY] = candidate.state
        self._records += (candidate,)

    def _advance(self):
        from genesis.automatic_nuclear_evolution import require_nuclear_access

        universe = self._verify_owner()

        if (
            require_nuclear_access(universe) is not self._automatic
            or not self._automatic._in_progress
            or self._in_progress
        ):
            raise RuntimeError("Decay requires active physical evolution.")

        existing, _ = self._verify()
        source = self._source()

        if source is None:
            return None

        conditions = self._automatic._evolution.cosmology.state

        world = self._world
        history = world["cosmic_history"]
        before = world.copy()
        events = tuple(history)
        records = self._records

        self._in_progress = True

        try:
            state = (
                existing.state if existing is not None
                else FreeNeutronDecayState(source)
            )

            decision = self._policy.evaluate(conditions, state)

            if (
                type(decision) is not NeutronDecayDecision
                or decision.before is not state
                or decision.conditions is not conditions
            ):
                raise RuntimeError("Invalid live decay decision.")

            if existing is not None and decision.new_decays == 0:
                if decision.after is not state:
                    raise RuntimeError("Invalid no-op decay.")

                self._verify()
                return existing

            event = None

            if decision.new_decays:
                event = CosmicHistoryEvent(
                    name=EVENT,
                    description=(
                        f"{decision.new_decays} free neutrons decayed."
                    ),
                )

            candidate = NeutronDecayPublication(decision, event)

            self._store(candidate)

            verified, _ = self._verify()

            if (
                verified is not candidate
                or self._source() is not source
                or world["cosmic_history"] is not history
                or len(history) != len(events) + int(event is not None)
                or any(a is not b for a, b in zip(history, events))
                or (event is not None and history[-1] is not event)
            ):
                raise RuntimeError("Incomplete decay transaction.")

            return candidate

        except BaseException:
            self._records = records
            history[:] = events
            world.clear()
            world.update(before)
            if universe.world is not world:
                universe.world = world
            raise

        finally:
            self._in_progress = False


def verified_neutron_decay(universe):
    automatic = getattr(
        universe, "_g03_automatic_nuclear_evolution", None
    )

    owner = getattr(automatic, "neutron_decay", None)

    if owner is None:
        return None, ()

    if (
        type(owner) is not AutomaticNeutronDecay
        or owner._automatic is not automatic
        or owner._universe is not universe
    ):
        raise RuntimeError("Invalid canonical decay authority.")

    return owner._verify()
