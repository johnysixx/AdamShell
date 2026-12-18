"""Explicit primordial nucleon population.

Counts are supplied model inputs, not inferred from the
Big Bang energy receipt.

The initial population belongs to the canonical particle
formation record. No nuclear reactions, mass-energy
conversion, or automatic population generation occur here.
"""

from dataclasses import dataclass

from universe.particle_objects import CompositeParticle

from universe.particles_process_state import (
    ParticlesProcessState,
)

from universe.physical_record_state import CosmicHistoryEvent

from universe.physical_formation_result_state import (
    ParticleFormationResult,
)

from universe.primordial_particle_formation import (
    PrimordialParticleFormation,
    PrimordialParticleFormationRecord,
)


_KEY = "primordial_nucleon_population"


def _validate_counts(protons, neutrons):

    for name, count in (
        ("protons", protons),
        ("neutrons", neutrons),
    ):

        if type(count) is not int:

            raise TypeError(
                name + " must be an integer count."
            )

        if count < 0:

            raise ValueError(
                name + " cannot be negative."
            )

    if protons + neutrons == 0:

        raise ValueError(
            "Initial nucleon population cannot be empty."
        )


def _validate_nucleon_definitions(record):

    if not isinstance(
        record,
        PrimordialParticleFormationRecord,
    ):

        raise TypeError(
            "A canonical particle formation record is required."
        )

    result = record.result

    if (
        not isinstance(result, ParticleFormationResult)
        or result.state is not ParticlesProcessState.FORMED
        or record.physical_tick <= 0
    ):

        raise RuntimeError(
            "Invalid particle formation record."
        )

    registry = result.composite_particles

    if set(registry) != {"proton", "neutron"}:

        raise RuntimeError(
            "Complete nucleon definitions are required."
        )

    expected = {
        "proton": (
            ("up_quark", "up_quark", "down_quark"),
            "+1",
        ),
        "neutron": (
            ("up_quark", "down_quark", "down_quark"),
            "0",
        ),
    }

    for name, (composition, charge) in expected.items():

        particle = registry[name]

        if (
            not isinstance(particle, CompositeParticle)
            or particle.name != name
            or particle.family != "baryon"
            or particle.state != "formed"
            or particle.composition != composition
            or particle.electric_charge != charge
        ):

            raise RuntimeError(
                "Invalid nucleon definition: " + name
            )


def _canonical_source(owner):

    if type(owner) is not PrimordialParticleFormation:

        raise TypeError(
            "Canonical primordial particle owner required."
        )

    universe = owner._universe

    automatic = getattr(
        universe,
        "_g02_automatic_evolution",
        None,
    )

    if automatic is not None:

        automatic._verify_ownership()

        session = automatic.session

        if (
            automatic.particles is not owner
            or session.failure is not None
            or session.runtime.failed_reference_tick
            is not None
        ):

            raise RuntimeError(
                "Population requires a healthy completed step."
            )

        if session._stepping:

            from genesis.automatic_nuclear_evolution import (
                require_nuclear_access,
            )

            if require_nuclear_access(universe) is None:

                raise RuntimeError(
                    "Population requires a healthy completed step."
                )

    process = owner.process

    if (
        owner._active_conditions is not None
        or process._formation_in_progress
    ):

        raise RuntimeError(
            "Particle formation is still in progress."
        )

    conditions = owner._binding()

    record = owner.record

    if record is None:

        raise RuntimeError(
            "Canonical particles have not formed."
        )

    _validate_nucleon_definitions(record)

    result = record.result

    world = universe.world

    history = world.get("cosmic_history")

    if (
        process.result is not result
        or process.state is not ParticlesProcessState.FORMED
        or result.particle_state is not process.particle_state
        or world.get("particles") is not process.public_state
        or record.conditions.origin_receipt
        is not conditions.origin_receipt
        or record.physical_tick > conditions.physical_tick
        or not isinstance(history, list)
        or not isinstance(record.event, CosmicHistoryEvent)
        or record.event.name != "particles_formed"
        or sum(event is record.event for event in history) != 1
        or sum(
            getattr(event, "name", None) == "particles_formed"
            for event in history
        ) != 1
    ):

        raise RuntimeError(
            "Canonical particle publication is not current."
        )

    if (
        conditions.physical_tick == record.physical_tick
        and record.conditions is not conditions
    ):

        raise RuntimeError(
            "Particle formation conditions are not canonical."
        )

    for name in (
        "elementary_particles",
        "composite_particles",
        "fields",
        "interactions",
    ):

        live = getattr(process, name)
        recorded = getattr(result, name)

        if (
            set(live) != set(recorded)
            or any(
                live[key] is not recorded[key]
                for key in recorded
            )
        ):

            raise RuntimeError(
                "Canonical particle registry changed."
            )

    if not (
        process.particle_state.protons_formed
        and process.particle_state.neutrons_formed
        and process.particle_state.nucleons_formed
    ):

        raise RuntimeError(
            "Canonical nucleons are not available."
        )

    return universe, conditions, record


@dataclass(frozen=True, slots=True, eq=False)
class PrimordialNucleonPopulation:

    particle_record: PrimordialParticleFormationRecord

    initial_protons: int
    initial_neutrons: int

    def __post_init__(self):

        _validate_counts(
            self.initial_protons,
            self.initial_neutrons,
        )

        _validate_nucleon_definitions(
            self.particle_record
        )

    @property
    def origin_receipt(self):

        return self.particle_record.conditions.origin_receipt

    @property
    def universe_id(self):

        return self.origin_receipt.universe_id

    @property
    def physical_tick(self):

        return self.particle_record.physical_tick

    @property
    def proton_definition(self):

        return (
            self.particle_record
            .result.composite_particles["proton"]
        )

    @property
    def neutron_definition(self):

        return (
            self.particle_record
            .result.composite_particles["neutron"]
        )

    @property
    def free_protons(self):

        return self.initial_protons

    @property
    def free_neutrons(self):

        return self.initial_neutrons

    @property
    def total_nucleons(self):

        return self.free_protons + self.free_neutrons

    @staticmethod
    def _publish(universe, candidate):

        from genesis.automatic_nuclear_evolution import (
            require_nuclear_access,
        )

        require_nuclear_access(universe)

        setattr(universe, _KEY, candidate)

        universe.world[_KEY] = candidate

    @classmethod
    def attach(cls, owner, *, protons, neutrons):

        """Publish one explicit population at particle formation."""

        if cls is not PrimordialNucleonPopulation:

            raise TypeError(
                "Canonical population class required."
            )

        _validate_counts(protons, neutrons)

        universe, conditions, record = (
            _canonical_source(owner)
        )

        from genesis.automatic_nuclear_evolution import (
            require_nuclear_access,
        )

        require_nuclear_access(universe)

        world = universe.world

        if (
            "atomic_nuclei" in world
            or "atoms" in world
            or any(
                getattr(event, "name", None)
                == "light_atomic_nuclei_formed"
                for event in world["cosmic_history"]
            )
        ):

            raise RuntimeError(
                "Unexpected later physical formation."
            )

        has_owner = hasattr(universe, _KEY)

        has_publication = _KEY in world

        if has_owner or has_publication:

            existing = getattr(universe, _KEY, None)

            if (
                type(existing) is not cls
                or world.get(_KEY) is not existing
                or existing.particle_record is not record
            ):

                raise RuntimeError(
                    "Invalid existing nucleon population."
                )

            if (
                existing.initial_protons != protons
                or existing.initial_neutrons != neutrons
            ):

                raise ValueError(
                    "Initial nucleon counts cannot be replaced."
                )

            return existing

        if conditions.physical_tick != record.physical_tick:

            raise RuntimeError(
                "Initial population must attach at the "
                "canonical particle formation tick."
            )

        if getattr(
            universe,
            "_g03_population_attaching",
            False,
        ):

            raise RuntimeError(
                "Population publication already in progress."
            )

        universe._g03_population_attaching = True

        try:

            candidate = cls(
                particle_record=record,
                initial_protons=protons,
                initial_neutrons=neutrons,
            )

            cls._publish(universe, candidate)

            current_universe, current_conditions, current_record = (
                _canonical_source(owner)
            )

            if (
                current_universe is not universe
                or current_conditions is not conditions
                or current_record is not record
                or universe.world is not world
                or getattr(universe, _KEY, None)
                is not candidate
                or world.get(_KEY) is not candidate
            ):

                raise RuntimeError(
                    "Incomplete nucleon population publication."
                )

            return candidate

        except BaseException:

            world.pop(_KEY, None)

            if hasattr(universe, _KEY):

                delattr(universe, _KEY)

            raise

        finally:

            universe._g03_population_attaching = False
