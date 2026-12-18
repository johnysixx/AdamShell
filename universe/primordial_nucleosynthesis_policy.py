"""Explicit model conditions for primordial nucleosynthesis.

These normalized thresholds are model inputs, not measured
physical constants or calibrated reaction rates.

Evaluation is pure. It does not publish nuclear reactions,
advance clocks, or unlock the nuclear epoch.
"""

import math

from dataclasses import dataclass
from enum import Enum

from universe.primordial_cosmology_state import (
    PrimordialCosmologyState,
)

from universe.primordial_nucleon_population import (
    PrimordialNucleonPopulation,
)


class NucleosynthesisStatus(Enum):

    WAITING_FOR_PARTICLE_AGE = "waiting_for_particle_age"

    TOO_HOT = "too_hot"

    TOO_DILUTE = "too_dilute"

    READY = "ready"


def _ratio(name, value):

    if type(value) not in (int, float):

        raise TypeError(
            name + " must be numeric."
        )

    try:

        normalized = float(value)

    except OverflowError as error:

        raise ValueError(
            name + " must be finite."
        ) from error

    if not (
        math.isfinite(normalized)
        and 0.0 < normalized < 1.0
    ):

        raise ValueError(
            name + " must be between zero and one."
        )

    return normalized


@dataclass(frozen=True, slots=True, eq=False)
class NucleosynthesisDecision:

    conditions: PrimordialCosmologyState

    population: PrimordialNucleonPopulation

    status: NucleosynthesisStatus

    @property
    def ready(self):

        return self.status is NucleosynthesisStatus.READY

    @property
    def physical_tick(self):

        return self.conditions.physical_tick

    @property
    def ticks_since_particles(self):

        return (
            self.physical_tick
            - self.population.physical_tick
        )

    @property
    def origin_receipt(self):

        return self.conditions.origin_receipt


@dataclass(frozen=True, slots=True)
class PrimordialNucleosynthesisPolicy:

    min_ticks_after_particles: int

    maximum_temperature_ratio: float

    minimum_energy_density_ratio: float

    def __post_init__(self):

        if type(self.min_ticks_after_particles) is not int:

            raise TypeError(
                "Particle age must be an integer."
            )

        if self.min_ticks_after_particles < 1:

            raise ValueError(
                "Nuclei must follow the particle epoch."
            )

        temperature = _ratio(
            "Maximum temperature ratio",
            self.maximum_temperature_ratio,
        )

        density = _ratio(
            "Minimum energy density ratio",
            self.minimum_energy_density_ratio,
        )

        if density > temperature ** 4:

            raise ValueError(
                "No possible radiation-dominated "
                "nucleosynthesis window."
            )

        object.__setattr__(
            self,
            "maximum_temperature_ratio",
            temperature,
        )

        object.__setattr__(
            self,
            "minimum_energy_density_ratio",
            density,
        )

    def evaluate(self, conditions, population):

        if type(conditions) is not PrimordialCosmologyState:

            raise TypeError(
                "Typed cosmological conditions required."
            )

        if type(population) is not PrimordialNucleonPopulation:

            raise TypeError(
                "Typed initial nucleon population required."
            )

        formation = population.particle_record.conditions

        if (
            conditions.origin_receipt
            is not formation.origin_receipt
        ):

            raise RuntimeError(
                "Foreign physical origin."
            )

        age = (
            conditions.physical_tick
            - formation.physical_tick
        )

        if age < 0:

            raise RuntimeError(
                "Conditions precede particle formation."
            )

        if age == 0 and conditions is not formation:

            raise RuntimeError(
                "Noncanonical particle formation conditions."
            )

        if (
            self.maximum_temperature_ratio
            >= formation.temperature_ratio
        ):

            raise ValueError(
                "Nucleosynthesis temperature must be "
                "below particle formation temperature."
            )

        if (
            conditions.temperature_ratio
            != 1.0 / conditions.scale_factor
            or conditions.energy_density_ratio
            != conditions.temperature_ratio ** 4
        ):

            raise RuntimeError(
                "Radiation conditions are inconsistent."
            )

        if age > 0 and not (
            conditions.scale_factor > formation.scale_factor
            and conditions.temperature_ratio
            < formation.temperature_ratio
            and conditions.energy_density_ratio
            < formation.energy_density_ratio
        ):

            raise RuntimeError(
                "Conditions do not follow primordial expansion."
            )

        if age < self.min_ticks_after_particles:

            status = (
                NucleosynthesisStatus
                .WAITING_FOR_PARTICLE_AGE
            )

        elif (
            conditions.energy_density_ratio
            < self.minimum_energy_density_ratio
        ):

            status = NucleosynthesisStatus.TOO_DILUTE

        elif (
            conditions.temperature_ratio
            > self.maximum_temperature_ratio
        ):

            status = NucleosynthesisStatus.TOO_HOT

        else:

            status = NucleosynthesisStatus.READY

        return NucleosynthesisDecision(
            conditions=conditions,
            population=population,
            status=status,
        )
