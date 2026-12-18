"""Opt-in automatic primordial nuclear allocation.

The coordinator runs only after successful G02 evolution.
Counts and thresholds are explicit model inputs.

The initial nucleon population is historical. The current
free and bound balances belong to the nuclear record once
allocation has completed.
"""

from dataclasses import dataclass

from genesis.primordial_evolution_access import (
    require_post_access,
)

from universe.primordial_nucleon_population import (
    PrimordialNucleonPopulation,
    _validate_counts,
)

from universe.primordial_nuclear_population import (
    LightNucleusCounts,
)

from universe.primordial_nucleosynthesis_policy import (
    PrimordialNucleosynthesisPolicy,
)

from universe.primordial_nuclear_formation import (
    PrimordialNuclearFormation,
)

from universe.physical_epoch_boundary import (
    require_clear_primordial_epoch,
)


_OWNER = "_g03_automatic_nuclear_evolution"

_POPULATION = "primordial_nucleon_population"

_FORMATION = "primordial_nuclear_formation"

_PUBLICATION = "primordial_nuclear_population"

_EVENT = "primordial_nuclear_population_allocated"


@dataclass(frozen=True, slots=True)
class NuclearEvolutionConfiguration:

    protons: int
    neutrons: int
    policy: PrimordialNucleosynthesisPolicy
    batch: LightNucleusCounts

    def __post_init__(self):

        _validate_counts(
            self.protons,
            self.neutrons,
        )

        if type(self.policy) is not PrimordialNucleosynthesisPolicy:

            raise TypeError(
                "Typed nucleosynthesis policy required."
            )

        if type(self.batch) is not LightNucleusCounts:

            raise TypeError(
                "Typed nuclear allocation batch required."
            )

        if not self.batch.total_nuclei:

            raise ValueError(
                "Nuclear allocation cannot be empty."
            )

        if (
            self.batch.bound_protons > self.protons
            or self.batch.bound_neutrons > self.neutrons
        ):

            raise ValueError(
                "Nuclear allocation exceeds initial population."
            )


class AutomaticNuclearEvolution:

    __slots__ = (
        "_session",
        "_evolution",
        "_world",
        "_configuration",
        "_population",
        "_formation",
        "_last_tick",
        "_electron_count",
        "_recombination",
        "_neutron_decay",
        "_electrons",
        "_catalogue",
        "_in_progress",
    )

    def __init__(self, session, evolution, configuration):

        self._session = session
        self._evolution = evolution
        self._world = session.universe.world

        self._configuration = configuration

        self._population = None
        self._formation = None

        self._catalogue = None
        self._electron_count = None
        self._recombination = None
        self._neutron_decay = None
        self._electrons = None
        self._last_tick = 0
        self._in_progress = False

    @property
    def catalogue(self):

        return self._catalogue

    def enable_catalogue(self):

        from genesis.nuclear_catalogue import (
            CanonicalNuclearCatalogue,
        )

        return CanonicalNuclearCatalogue.attach(self)

    @property
    def electron_population(self):

        """Canonical initial electron population, if published."""

        return self._electrons

    @property
    def configured_electron_count(self):

        return self._electron_count

    def enable_electrons(self, *, electrons):

        """Select explicit electron abundance at physical zero.

        None represents disabled mode internally. Zero is a
        valid configured electron abundance, not disabled mode.
        """

        from universe.primordial_electron_population import (
            _validate_electron_count,
        )

        _validate_electron_count(electrons)

        universe = self._verify_ownership()

        session = self._session

        if (
            session._stepping
            or self._in_progress
            or universe._reference_tick_in_progress
        ):

            raise RuntimeError(
                "Electron configuration requires an idle session."
            )

        conditions = self.before_step()

        if self._electron_count is not None:

            if electrons != self._electron_count:

                raise ValueError(
                    "Electron configuration cannot be replaced."
                )

            return self

        if (
            conditions.physical_tick != 0
            or self._population is not None
            or self._formation is not None
            or self._electrons is not None
            or self._evolution.particles.record is not None
        ):

            raise RuntimeError(
                "Electrons must be configured at physical zero."
            )

        try:

            self._electron_count = electrons

            self._verify_electron_population()

        except BaseException:

            self._electron_count = None

            raise

        return self

    def _verify_electron_population(self):

        from universe.primordial_electron_population import (
            PrimordialElectronPopulation,
            _validate_electron_count,
        )

        universe = self._verify_ownership()

        world = self._world

        key = "primordial_electron_population"

        configured = self._electron_count

        if configured is not None:

            _validate_electron_count(configured)

        if configured is None or self._population is None:

            if (
                self._electrons is not None
                or hasattr(universe, key)
                or key in world
            ):

                raise RuntimeError(
                    "Unexpected electron population."
                )

            return None

        population = self._electrons

        if (
            type(population) is not PrimordialElectronPopulation
            or getattr(universe, key, None) is not population
            or world.get(key) is not population
            or population.nucleon_population is not self._population
            or population.particle_record
            is not self._evolution.particles.record
            or population.origin_receipt
            is not universe.physical_origin_receipt
            or population.initial_electrons != configured
            or population.physical_tick
            != self._population.physical_tick
            or population.electron_definition
            is not self._evolution.particles.process
            .elementary_particles.get("electron")
            or population.total_electrons != configured
            or population.free_electrons != configured
            or population.bound_electrons != 0
        ):

            raise RuntimeError(
                "Canonical electron population binding changed."
            )

        return population

    def _publish_electrons(self):

        """Publish only within initial nucleon initialization.

        The caller owns the shared rollback boundary.
        """

        from universe.primordial_electron_population import (
            PrimordialElectronPopulation,
        )

        universe = self._verify_ownership()

        if (
            require_nuclear_access(universe) is not self
            or not self._in_progress
            or self._electron_count is None
            or self._population is None
            or self._formation is None
            or self._formation.record is not None
            or self._electrons is not None
        ):

            raise RuntimeError(
                "Electron publication requires active initialization."
            )

        key = "primordial_electron_population"

        if (
            hasattr(universe, key)
            or key in self._world
        ):

            raise RuntimeError(
                "Existing electron population cannot be adopted."
            )

        candidate = (
            PrimordialElectronPopulation.from_current_particles(
                self._evolution.particles,
                electrons=self._electron_count,
            )
        )

        if (
            candidate.nucleon_population is not self._population
            or candidate.particle_record
            is not self._evolution.particles.record
        ):

            raise RuntimeError(
                "Invalid initial electron source."
            )

        setattr(universe, key, candidate)

        self._world[key] = candidate

        self._electrons = candidate

        if self._verify_electron_population() is not candidate:

            raise RuntimeError(
                "Incomplete electron publication."
            )

        return candidate

    @property
    def recombination(self):

        return self._recombination

    def enable_recombination(self, *, policy, batch):

        from genesis.automatic_recombination import (
            AutomaticRecombination,
        )

        return AutomaticRecombination.attach(
            self,
            policy=policy,
            batch=batch,
        )

    @property
    def neutron_decay(self):
        return self._neutron_decay

    def enable_neutron_decay(self, *, policy):
        from genesis.automatic_neutron_decay import AutomaticNeutronDecay
        return AutomaticNeutronDecay.attach(self, policy=policy)

    @property
    def configuration(self):

        return self._configuration

    @property
    def initial_population(self):

        return self._population

    @property
    def formation(self):

        return self._formation

    @property
    def record(self):

        if self._formation is None:

            return None

        return self._formation.record

    @property
    def last_tick(self):

        return self._last_tick

    @classmethod
    def attach(
        cls,
        session,
        *,
        protons,
        neutrons,
        policy,
        batch,
    ):

        if cls is not AutomaticNuclearEvolution:

            raise TypeError(
                "Canonical automatic nuclear owner required."
            )

        universe = session.universe

        if (
            session.failure is not None
            or session.runtime.failed_reference_tick
            is not None
            or session._stepping
            or universe._reference_tick_in_progress
        ):

            raise RuntimeError(
                "Nuclear evolution requires a healthy idle session."
            )

        evolution = session.primordial_evolution

        if evolution is None:

            raise RuntimeError(
                "Automatic primordial evolution required."
            )

        state = evolution.before_step()

        configuration = NuclearEvolutionConfiguration(
            protons=protons,
            neutrons=neutrons,
            policy=policy,
            batch=batch,
        )

        if (
            policy.maximum_temperature_ratio
            >= evolution.particles.temperature_threshold
        ):

            raise ValueError(
                "Nuclear temperature must follow particles."
            )

        existing = session.automatic_nuclear_evolution

        if existing is not None:

            if type(existing) is not cls:

                raise RuntimeError(
                    "Invalid automatic nuclear owner."
                )

            existing.before_step()

            if existing.configuration != configuration:

                raise ValueError(
                    "Nuclear evolution configuration "
                    "cannot be replaced."
                )

            return existing

        if (
            hasattr(universe, _OWNER)
            or hasattr(session, _OWNER)
            or state.physical_tick != 0
            or evolution.particles.record is not None
        ):

            raise RuntimeError(
                "Nuclear evolution must attach at physical zero."
            )

        require_clear_primordial_epoch(universe)

        if (
            hasattr(universe, _POPULATION)
            or hasattr(universe, _FORMATION)
            or _POPULATION in universe.world
            or _PUBLICATION in universe.world
            or any(
                getattr(event, "name", None) == _EVENT
                for event in universe.world["cosmic_history"]
            )
        ):

            raise RuntimeError(
                "Existing nuclear state cannot be adopted."
            )

        owner = cls(
            session,
            evolution,
            configuration,
        )

        try:

            setattr(session, _OWNER, owner)
            setattr(universe, _OWNER, owner)

            owner.before_step()

            return owner

        except BaseException:

            if getattr(session, _OWNER, None) is owner:

                delattr(session, _OWNER)

            if getattr(universe, _OWNER, None) is owner:

                delattr(universe, _OWNER)

            raise

    def _verify_ownership(self):

        session = self._session

        universe = session.universe

        self._evolution._verify_ownership()

        if (
            session.automatic_nuclear_evolution is not self
            or getattr(universe, _OWNER, None) is not self
            or session.primordial_evolution
            is not self._evolution
            or universe.world is not self._world
        ):

            raise RuntimeError(
                "Automatic nuclear ownership changed."
            )

        if (
            session.failure is not None
            or session.runtime.failed_reference_tick
            is not None
        ):

            raise RuntimeError(
                "Automatic nuclear evolution stopped."
            )

        return universe

    def _verify_population_bindings(self):

        universe = self._verify_ownership()

        require_clear_primordial_epoch(universe)

        self._verify_electron_population()

        world = self._world

        history = world["cosmic_history"]

        events = [
            event
            for event in history
            if getattr(event, "name", None) == _EVENT
        ]

        if self._population is None:

            if (
                self._formation is not None
                or hasattr(universe, _POPULATION)
                or hasattr(universe, _FORMATION)
                or _POPULATION in world
                or _PUBLICATION in world
                or events
            ):

                raise RuntimeError(
                    "Unexpected nuclear state before initialization."
                )

            return

        if (
            type(self._population)
            is not PrimordialNucleonPopulation
            or type(self._formation)
            is not PrimordialNuclearFormation
            or getattr(universe, _POPULATION, None)
            is not self._population
            or world.get(_POPULATION) is not self._population
            or getattr(universe, _FORMATION, None)
            is not self._formation
            or self._formation.initial_population
            is not self._population
            or self._population.particle_record
            is not self._evolution.particles.record
            or self._formation.policy
            is not self._configuration.policy
            or self._formation.batch
            is not self._configuration.batch
        ):

            raise RuntimeError(
                "Automatic nuclear population binding changed."
            )

        record = self.record

        if record is None:

            if _PUBLICATION in world or events:

                raise RuntimeError(
                    "Unexpected nuclear publication."
                )

        elif (
            world.get(_PUBLICATION) is not record.state
            or record.state.initial_population
            is not self._population
            or len(events) != 1
            or events[0] is not record.event
        ):

            raise RuntimeError(
                "Automatic nuclear record binding changed."
            )

    def before_step(self):

        self._verify_ownership()

        if self._in_progress:

            raise RuntimeError(
                "Nuclear evolution already in progress."
            )

        conditions = self._evolution.before_step()

        if conditions.physical_tick != self._last_tick:

            raise RuntimeError(
                "Automatic nuclear clock offset changed."
            )

        self._verify_population_bindings()

        return conditions

    def _initialize_population(self, conditions):

        universe = self._verify_ownership()
        world = self._world
        particles = self._evolution.particles

        record = particles.record

        if (
            record is None
            or record.conditions is not conditions
            or record.physical_tick != conditions.physical_tick
        ):

            raise RuntimeError(
                "Population must initialize at particle formation."
            )

        self._verify_population_bindings()

        world_before = world.copy()

        history = world["cosmic_history"]

        events_before = tuple(history)

        config = self._configuration

        try:

            population = PrimordialNucleonPopulation.attach(
                particles,
                protons=config.protons,
                neutrons=config.neutrons,
            )

            formation = PrimordialNuclearFormation.attach(
                particles,
                policy=config.policy,
                batch=config.batch,
            )

            self._population = population
            self._formation = formation

            if self._electron_count is not None:

                self._publish_electrons()

            self._verify_population_bindings()

            if (
                formation.record is not None
                or tuple(history) != events_before
                or world.get("cosmic_history") is not history
            ):

                raise RuntimeError(
                    "Unexpected publication during initialization."
                )

        except BaseException:

            self._population = None
            self._formation = None
            self._electrons = None

            for name in (
                _POPULATION,
                _FORMATION,
                "primordial_electron_population",
            ):

                if hasattr(universe, name):

                    delattr(universe, name)

            history[:] = events_before

            world.clear()
            world.update(world_before)

            if universe.world is not world:

                universe.world = world

            raise

    def after_step(self):

        universe = self._verify_ownership()

        require_post_access(
            universe,
            "nuclear",
        )

        if self._in_progress:

            raise RuntimeError(
                "Nuclear evolution already in progress."
            )

        conditions = self._evolution.before_step()

        if conditions.physical_tick != self._last_tick + 1:

            raise RuntimeError(
                "Nuclear evolution requires one physical tick."
            )

        self._verify_population_bindings()

        self._in_progress = True

        try:

            if self._population is None:

                if self._evolution.particles.record is not None:

                    self._initialize_population(conditions)

            else:

                if self._catalogue is None:

                    self._formation.form_if_ready()

                else:

                    self._catalogue.form_with_population(
                        self._formation
                    )

            if self._recombination is not None:

                self._recombination._advance()

            if self._neutron_decay is not None:

                self._neutron_decay._advance()

            self._verify_population_bindings()

            if self._evolution.before_step() is not conditions:

                raise RuntimeError(
                    "Nuclear evolution changed cosmological time."
                )

            self._last_tick = conditions.physical_tick

            return self.record

        finally:

            self._in_progress = False


def require_nuclear_access(universe):

    """Guard the G03 managed mutation entry points."""

    owner = getattr(universe, _OWNER, None)

    evolution = getattr(
        universe,
        "_g02_automatic_evolution",
        None,
    )

    if owner is None:

        if (
            evolution is not None
            and evolution.session.automatic_nuclear_evolution
            is not None
        ):

            raise RuntimeError(
                "Automatic nuclear ownership changed."
            )

        return None

    if type(owner) is not AutomaticNuclearEvolution:

        raise RuntimeError(
            "Invalid automatic nuclear authority."
        )

    owner._verify_ownership()

    require_post_access(
        universe,
        "nuclear",
    )

    if not owner._in_progress:

        raise RuntimeError(
            "Nuclear mutation requires active evolution."
        )

    return owner
