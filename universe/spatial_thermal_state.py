"""Uncalibrated thermal observation of spatial matter.

Gas temperature follows the existing cosmological ratio.
Pressure is a model proxy, not SI pressure.
Antineutrinos are excluded from the ordinary gas population.
"""

from dataclasses import dataclass
from math import isfinite

from universe.spatial_matter_density import (
    CellMatterDensity,
    SpatialMatterDensity,
)
from universe.spatial_matter_state import SPECIES


def _gas_count(population):
    return sum(
        population.count_for(species)
        for species in SPECIES
        if species != "electron_antineutrino"
    )


def _temperature(geometry):
    value = geometry.partition.matter.conditions.temperature_ratio

    if not isfinite(value) or value <= 0:
        raise ValueError("Invalid thermal background.")

    return value


def _checked(value, populated):
    if not isfinite(value) or value < 0:
        raise ValueError("Thermal value outside model range.")

    if populated and value == 0:
        raise ValueError("Thermal value outside model range.")

    return value


def _number_density(count, volume):
    try:
        value = count / volume
    except OverflowError as error:
        raise ValueError("Thermal value outside model range.") from error

    return _checked(value, count > 0)


@dataclass(frozen=True, slots=True, eq=False)
class CellThermalState:
    density: CellMatterDensity

    def __post_init__(self):
        if type(self.density) is not CellMatterDensity:
            raise TypeError("Typed cell density required.")

        _temperature(self.density.geometry)

    @property
    def address(self):
        return self.density.address

    @property
    def physical_tick(self):
        return self.density.physical_tick

    @property
    def gas_particle_count(self):
        return _gas_count(self.density.population)

    @property
    def gas_number_density(self):
        return _number_density(
            self.gas_particle_count, self.density.volume
        )

    @property
    def background_temperature_ratio(self):
        return _temperature(self.density.geometry)

    @property
    def gas_temperature_ratio(self):
        if self.gas_particle_count == 0:
            return None

        return self.background_temperature_ratio

    @property
    def pressure_proxy(self):
        return _checked(
            self.gas_number_density
            * self.background_temperature_ratio,
            self.gas_particle_count > 0,
        )


@dataclass(frozen=True, slots=True, eq=False)
class SpatialThermalState:
    density: SpatialMatterDensity

    def __post_init__(self):
        if type(self.density) is not SpatialMatterDensity:
            raise TypeError("Typed spatial density required.")

        self.density.partition.verify_conservation()
        _temperature(self.density.geometry)

    @property
    def physical_tick(self):
        return self.density.physical_tick

    @property
    def origin_receipt(self):
        return self.density.origin_receipt

    @property
    def background_temperature_ratio(self):
        return _temperature(self.density.geometry)

    @property
    def gas_particle_count(self):
        return _gas_count(self.density.partition.population)

    @property
    def mean_pressure_proxy(self):
        number_density = _number_density(
            self.gas_particle_count,
            self.density.geometry.modeled_volume,
        )

        return _checked(
            number_density * self.background_temperature_ratio,
            self.gas_particle_count > 0,
        )

    def cell(self, address):
        return CellThermalState(self.density.cell(address))
