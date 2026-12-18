"""One-shot primordial nuclear population publication.

This publishes a model allocation, not a calibrated
nuclear reaction network.

The existing AtomicNuclei catalogue and later epochs
remain locked. Automatic evolution is integrated separately.
"""

from dataclasses import dataclass

from universe.physical_record_state import CosmicHistoryEvent

from universe.physical_epoch_boundary import (
    require_clear_primordial_epoch,
)

from universe.primordial_nucleon_population import (
    PrimordialNucleonPopulation,
    _canonical_source,
)

from universe.primordial_nuclear_population import (
    LightNucleusCounts,
    NuclearPopulationState,
)

from universe.primordial_nucleosynthesis_policy import (
    NucleosynthesisDecision,
    PrimordialNucleosynthesisPolicy,
)


_OWNER = "primordial_nuclear_formation"
_KEY = "primordial_nuclear_population"
_EVENT = "primordial_nuclear_population_allocated"


@dataclass(frozen=True, slots=True, eq=False)
class PrimordialNuclearFormationRecord:

    decision: NucleosynthesisDecision

    batch: LightNucleusCounts

    state: NuclearPopulationState

    event: CosmicHistoryEvent

    @property
    def physical_tick(self):

        return self.decision.physical_tick

    @property
    def origin_receipt(self):

        return self.decision.origin_receipt


class PrimordialNuclearFormation:

    __slots__ = (
        "_universe",
        "_world",
        "_particles",
        "_population",
        "_policy",
        "_batch",
        "_record",
        "_in_progress",
    )

    def __init__(
        self,
        universe,
        particles,
        population,
        policy,
        batch,
    ):

        self._universe = universe
        self._world = universe.world
        self._particles = particles
        self._population = population
        self._policy = policy
        self._batch = batch
        self._record = None
        self._in_progress = False

    @property
    def record(self):

        return self._record

    @property
    def policy(self):

        return self._policy

    @property
    def batch(self):

        return self._batch

    @property
    def initial_population(self):

        return self._population

    @classmethod
    def attach(cls, particles, *, policy, batch):

        if cls is not PrimordialNuclearFormation:

            raise TypeError(
                "Canonical nuclear formation class required."
            )

        if type(policy) is not PrimordialNucleosynthesisPolicy:

            raise TypeError(
                "Typed nucleosynthesis policy required."
            )

        if type(batch) is not LightNucleusCounts:

            raise TypeError(
                "Typed nuclear allocation batch required."
            )

        universe, conditions, record = (
            _canonical_source(particles)
        )

        from genesis.automatic_nuclear_evolution import (
            require_nuclear_access,
        )

        require_nuclear_access(universe)

        population = getattr(
            universe,
            "primordial_nucleon_population",
            None,
        )

        if (
            type(population) is not PrimordialNucleonPopulation
            or universe.world.get("primordial_nucleon_population")
            is not population
            or population.particle_record is not record
        ):

            raise RuntimeError(
                "Canonical initial nucleon population required."
            )

        require_clear_primordial_epoch(universe)

        # Validate the complete allocation before installation.
        NuclearPopulationState.initial(
            population
        ).allocate(batch)

        policy.evaluate(
            record.conditions,
            population,
        )

        if hasattr(universe, _OWNER):

            existing = getattr(universe, _OWNER)

            if (
                type(existing) is not cls
                or existing._universe is not universe
                or existing._particles is not particles
                or existing._population is not population
                or existing._in_progress
            ):

                raise RuntimeError(
                    "Invalid nuclear formation owner."
                )

            existing._binding()

            if (
                existing.policy != policy
                or existing.batch != batch
            ):

                raise ValueError(
                    "Nuclear formation configuration "
                    "cannot be replaced."
                )

            return existing

        history = universe.world["cosmic_history"]

        if (
            _KEY in universe.world
            or any(
                getattr(event, "name", None) == _EVENT
                for event in history
            )
        ):

            raise RuntimeError(
                "Existing nuclear population cannot be adopted."
            )

        if conditions.physical_tick != record.physical_tick:

            raise RuntimeError(
                "Nuclear configuration must attach at "
                "the particle formation tick."
            )

        owner = cls(
            universe,
            particles,
            population,
            policy,
            batch,
        )

        try:

            setattr(universe, _OWNER, owner)

            owner._binding()

            return owner

        except BaseException:

            if getattr(universe, _OWNER, None) is owner:

                delattr(universe, _OWNER)

            raise

    def _binding(self):

        universe, conditions, particle_record = (
            _canonical_source(self._particles)
        )

        if (
            universe is not self._universe
            or universe.world is not self._world
            or getattr(universe, _OWNER, None) is not self
            or getattr(
                universe,
                "primordial_nucleon_population",
                None,
            ) is not self._population
            or self._world.get("primordial_nucleon_population")
            is not self._population
            or self._population.particle_record
            is not particle_record
        ):

            raise RuntimeError(
                "Nuclear formation binding is not current."
            )

        require_clear_primordial_epoch(universe)

        history = self._world["cosmic_history"]

        events = [
            event
            for event in history
            if getattr(event, "name", None) == _EVENT
        ]

        if self._record is None:

            if _KEY in self._world or events:

                raise RuntimeError(
                    "Unowned nuclear population publication."
                )

        else:

            record = self._record

            if (
                type(record) is not PrimordialNuclearFormationRecord
                or type(record.state) is not NuclearPopulationState
                or type(record.decision) is not NucleosynthesisDecision
                or self._world.get(_KEY) is not record.state
                or record.state.initial_population
                is not self._population
                or record.batch is not self._batch
                or record.state.bound != self._batch
                or record.decision.population
                is not self._population
                or not record.decision.ready
                or record.origin_receipt
                is not conditions.origin_receipt
                or record.physical_tick > conditions.physical_tick
                or not isinstance(record.event, CosmicHistoryEvent)
                or len(events) != 1
                or events[0] is not record.event
            ):

                raise RuntimeError(
                    "Canonical nuclear publication is not current."
                )

            expected = self._policy.evaluate(
                record.decision.conditions,
                self._population,
            )

            if (
                not expected.ready
                or expected.status is not record.decision.status
                or (
                    record.physical_tick == conditions.physical_tick
                    and record.decision.conditions is not conditions
                )
            ):

                raise RuntimeError(
                    "Canonical nuclear decision is not current."
                )

        return conditions

    def _publish(self, candidate):

        from genesis.automatic_nuclear_evolution import (
            require_nuclear_access,
        )

        require_nuclear_access(self._universe)

        if not self._in_progress or self._record is not None:

            raise RuntimeError(
                "Nuclear publication requires active transaction."
            )

        self._world["cosmic_history"].append(
            candidate.event
        )

        self._world[_KEY] = candidate.state

        self._record = candidate

    def form_if_ready(self):

        from genesis.automatic_nuclear_evolution import (
            require_nuclear_access,
        )

        require_nuclear_access(self._universe)

        if self._in_progress:

            raise RuntimeError(
                "Nuclear allocation already in progress."
            )

        conditions = self._binding()

        if self._record is not None:

            return self._record

        decision = self._policy.evaluate(
            conditions,
            self._population,
        )

        if not decision.ready:

            return None

        universe = self._universe
        world = self._world
        history = world["cosmic_history"]

        world_before = world.copy()

        events_before = tuple(history)

        self._in_progress = True

        try:

            candidate_state = (
                NuclearPopulationState
                .initial(self._population)
                .allocate(self._batch)
            )

            candidate = PrimordialNuclearFormationRecord(
                decision=decision,
                batch=self._batch,
                state=candidate_state,
                event=CosmicHistoryEvent(
                    name=_EVENT,
                    description=(
                        "Primordial nuclear population allocated "
                        "under explicit conservation constraints."
                    ),
                ),
            )

            if self._binding() is not conditions:

                raise RuntimeError(
                    "Nuclear conditions changed during allocation."
                )

            self._publish(candidate)

            if (
                self._binding() is not conditions
                or self._record is not candidate
                or world.get("cosmic_history") is not history
                or len(history) != len(events_before) + 1
                or any(
                    actual is not previous
                    for actual, previous in zip(
                        history, events_before
                    )
                )
                or history[-1] is not candidate.event
                or candidate_state.total_protons
                != self._population.initial_protons
                or candidate_state.total_neutrons
                != self._population.initial_neutrons
                or candidate_state.total_nucleons
                != self._population.total_nucleons
            ):

                raise RuntimeError(
                    "Incomplete nuclear population publication."
                )

            return candidate

        except BaseException:

            self._record = None

            history[:] = events_before

            world.clear()
            world.update(world_before)

            if universe.world is not world:

                universe.world = world

            raise

        finally:

            self._in_progress = False
