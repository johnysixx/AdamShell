"""Explicit initial electron abundance.

The population references the existing elementary electron
definition and the same physical origin as the nucleons.

These are immutable initial-population candidates.
Construction does not publish particles, change clocks,
perform recombination or establish runtime ownership.

Electron abundance is an explicit input, not a result of
a calibrated particle production or energy balance.
"""

from dataclasses import dataclass

from universe.particle_objects import ElementaryParticle

from universe.particles_process_state import (
    ParticlesProcessState,
)

from universe.primordial_particle_formation import (
    PrimordialParticleFormationRecord,
)

from universe.primordial_nucleon_population import (
    PrimordialNucleonPopulation,
    _canonical_source,
)


def _validate_electron_count(count):

    if type(count) is not int:

        raise TypeError(
            "Electron count must be an integer."
        )

    if count < 0:

        raise ValueError(
            "Electron count cannot be negative."
        )


def _electron_definition(record):

    if type(record) is not PrimordialParticleFormationRecord:

        raise TypeError(
            "Typed particle formation record required."
        )

    if (
        record.physical_tick <= 0
        or record.result.state
        is not ParticlesProcessState.FORMED
    ):

        raise ValueError(
            "Completed particle formation required."
        )

    electron = record.result.elementary_particles.get(
        "electron"
    )

    if (
        type(electron) is not ElementaryParticle
        or electron.name != "electron"
        or electron.type != "elementary_particle"
        or electron.family != "lepton"
        or electron.electric_charge != "-1"
        or electron.role != "charged_lepton"
        or electron.state != "available"
        or electron.origin
        != "early_universe_particle_formation"
    ):

        raise ValueError(
            "Invalid canonical electron definition."
        )

    return electron


@dataclass(frozen=True, slots=True, eq=False)
class PrimordialElectronPopulation:

    nucleon_population: PrimordialNucleonPopulation

    initial_electrons: int

    def __post_init__(self):

        if type(self.nucleon_population) is not (
            PrimordialNucleonPopulation
        ):

            raise TypeError(
                "Typed initial nucleon population required."
            )

        _validate_electron_count(
            self.initial_electrons
        )

        _electron_definition(
            self.particle_record
        )

    @classmethod
    def from_current_particles(
        cls,
        owner,
        *,
        electrons,
    ):

        """Build a candidate at the actual particle epoch.

        The live source must be canonical at the time
        of construction. This method does not install
        or publish the candidate.
        """

        _validate_electron_count(electrons)

        universe, conditions, record = (
            _canonical_source(owner)
        )

        population = getattr(
            universe,
            "primordial_nucleon_population",
            None,
        )

        if (
            type(population)
            is not PrimordialNucleonPopulation
            or universe.world.get(
                "primordial_nucleon_population"
            ) is not population
            or population.particle_record is not record
        ):

            raise RuntimeError(
                "Canonical initial nucleon population required."
            )

        if (
            conditions.physical_tick != record.physical_tick
            or conditions is not record.conditions
        ):

            raise RuntimeError(
                "Electron initialization requires "
                "the particle formation tick."
            )

        candidate = cls(
            nucleon_population=population,
            initial_electrons=electrons,
        )

        if (
            owner.process.elementary_particles.get("electron")
            is not candidate.electron_definition
        ):

            raise RuntimeError(
                "Canonical electron definition identity changed."
            )

        current_world, current_conditions, current_record = (
            _canonical_source(owner)
        )

        if (
            current_world is not universe
            or current_conditions is not conditions
            or current_record is not record
            or universe.world.get(
                "primordial_nucleon_population"
            ) is not population
            or getattr(
                universe,
                "primordial_nucleon_population",
                None,
            ) is not population
        ):

            raise RuntimeError(
                "Electron source changed during initialization."
            )

        return candidate

    @property
    def particle_record(self):

        return self.nucleon_population.particle_record

    @property
    def origin_receipt(self):

        return self.nucleon_population.origin_receipt

    @property
    def universe_id(self):

        return self.nucleon_population.universe_id

    @property
    def physical_tick(self):

        return self.nucleon_population.physical_tick

    @property
    def electron_definition(self):

        return _electron_definition(
            self.particle_record
        )

    @property
    def total_electrons(self):

        return self.initial_electrons

    @property
    def free_electrons(self):

        # This object represents initial conditions,
        # not future atom or ion populations.

        return self.initial_electrons

    @property
    def bound_electrons(self):

        return 0

    @property
    def charge_per_electron(self):

        return -1

    @property
    def electron_charge_units(self):

        return (
            self.initial_electrons
            * self.charge_per_electron
        )
