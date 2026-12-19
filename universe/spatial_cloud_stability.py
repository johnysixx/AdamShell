"""Relative virial-inspired cloud diagnostics.

Not a proof of binding, equilibrium or collapse.
No intra-cell gravity, momentum or calibrated energy.
"""

from dataclasses import dataclass
from enum import Enum
from fractions import Fraction
from itertools import combinations
from math import isfinite

from universe.spatial_cloud_detection import CosmicCloudCandidate
from universe.spatial_thermal_state import SpatialThermalState


class CloudStabilityRegime(Enum):
    UNRESOLVED = "unresolved"
    GRAVITY_DOMINANT = "gravity_dominant"
    THERMAL_DOMINANT = "thermal_dominant"
    BALANCED = "balanced"


def _coefficient(value):
    if type(value) not in (int, float):
        raise TypeError("Numeric stability coefficient required.")

    try:
        value = float(value)
    except OverflowError as error:
        raise ValueError("Invalid stability coefficient.") from error

    if not isfinite(value) or value < 0:
        raise ValueError("Invalid stability coefficient.")

    return value


@dataclass(frozen=True, slots=True, eq=False)
class CloudStabilityObservation:
    cloud: CosmicCloudCandidate
    gravity_coupling: float
    thermal_coefficient: float

    def __post_init__(self):
        if type(self.cloud) is not CosmicCloudCandidate:
            raise TypeError("Typed cloud candidate required.")

        self.cloud.density.partition.verify_conservation()

        for name in ("gravity_coupling", "thermal_coefficient"):
            object.__setattr__(
                self, name, _coefficient(getattr(self, name))
            )

    @property
    def physical_tick(self):
        return self.cloud.physical_tick

    @property
    def origin_receipt(self):
        return self.cloud.origin_receipt

    @property
    def occupied_cells(self):
        return tuple(
            address for address in self.cloud.addresses
            if self.cloud.density.cell(
                address
            ).population.total_nucleons > 0
        )

    @property
    def spatially_resolved(self):
        return len(self.occupied_cells) >= 2

    @property
    def gas_particle_count(self):
        thermal = SpatialThermalState(self.cloud.density)

        return sum(
            thermal.cell(address).gas_particle_count
            for address in self.cloud.addresses
        )

    @property
    def gravitational_proxy(self):
        density = self.cloud.density
        geometry = density.geometry
        result = Fraction(0)

        for first, second in combinations(self.occupied_cells, 2):
            a = density.cell(first).population.total_nucleons
            b = density.cell(second).population.total_nucleons

            distance = geometry.distance_between(first, second)
            result += Fraction(a * b) / Fraction(distance)

        return Fraction(self.gravity_coupling) * result

    @property
    def thermal_support_proxy(self):
        thermal = SpatialThermalState(self.cloud.density)

        return (
            3 * Fraction(self.thermal_coefficient)
            * self.gas_particle_count
            * Fraction(thermal.background_temperature_ratio)
        )

    @property
    def support_ratio(self):
        gravity = self.gravitational_proxy

        if not self.spatially_resolved or gravity == 0:
            return None

        return self.thermal_support_proxy / gravity

    @property
    def regime(self):
        if not self.spatially_resolved:
            return CloudStabilityRegime.UNRESOLVED

        gravity = self.gravitational_proxy
        thermal = self.thermal_support_proxy

        if gravity == thermal == 0:
            return CloudStabilityRegime.UNRESOLVED

        if abs(gravity - thermal) <= (
            max(gravity, thermal) * Fraction(1, 10**12)
        ):
            return CloudStabilityRegime.BALANCED

        if gravity > thermal:
            return CloudStabilityRegime.GRAVITY_DOMINANT

        return CloudStabilityRegime.THERMAL_DOMINANT
