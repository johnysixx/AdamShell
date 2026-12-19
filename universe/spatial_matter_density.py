"""Number densities derived from expanding spatial matter.

Volumes use uncalibrated model units.
Nucleon density is not calibrated mass density.
"""

from dataclasses import dataclass
from math import isfinite

from universe.expanding_spatial_geometry import ExpandingSpatialGeometry


def _density(count, volume):
    try:
        result = count / volume
    except OverflowError as error:
        raise ValueError("Density outside model range.") from error

    if not isfinite(result) or (count > 0 and result <= 0):
        raise ValueError("Density outside model range.")

    return result


@dataclass(frozen=True, slots=True, eq=False)
class CellMatterDensity:
    geometry: ExpandingSpatialGeometry
    address: tuple

    def __post_init__(self):
        if type(self.geometry) is not ExpandingSpatialGeometry:
            raise TypeError("Typed expanding geometry required.")

        if (
            type(self.address) is not tuple
            or len(self.address) != 3
            or any(type(x) is not int for x in self.address)
        ):
            raise TypeError("Exact integer spatial address required.")

        self.geometry.partition.verify_conservation()
        self.population

    @property
    def population(self):
        for cell in self.geometry.partition.cells:
            if cell.address == self.address:
                return cell.population

        raise ValueError("Unknown spatial cell.")

    @property
    def physical_tick(self):
        return self.geometry.physical_tick

    @property
    def volume(self):
        return self.geometry.physical_cell_volume

    def species_density(self, species):
        return _density(
            self.population.count_for(species), self.volume
        )

    @property
    def atom_density(self):
        return _density(self.population.total_atoms, self.volume)

    @property
    def proton_density(self):
        return _density(self.population.total_protons, self.volume)

    @property
    def neutron_density(self):
        return _density(self.population.total_neutrons, self.volume)

    @property
    def electron_density(self):
        return _density(self.population.total_electrons, self.volume)

    @property
    def nucleon_density(self):
        return _density(self.population.total_nucleons, self.volume)


@dataclass(frozen=True, slots=True, eq=False)
class SpatialMatterDensity:
    geometry: ExpandingSpatialGeometry

    def __post_init__(self):
        if type(self.geometry) is not ExpandingSpatialGeometry:
            raise TypeError("Typed expanding geometry required.")

        self.geometry.partition.verify_conservation()

    @property
    def partition(self):
        return self.geometry.partition

    @property
    def physical_tick(self):
        return self.geometry.physical_tick

    @property
    def origin_receipt(self):
        return self.geometry.origin_receipt

    def cell(self, address):
        return CellMatterDensity(self.geometry, address)

    @property
    def mean_nucleon_density(self):
        return _density(
            self.partition.population.total_nucleons,
            self.geometry.modeled_volume,
        )

    def nucleon_contrast(self, address):
        local = self.cell(address).population.total_nucleons
        total = self.partition.population.total_nucleons

        if total == 0:
            return None

        return local * len(self.partition.cells) / total - 1.0
