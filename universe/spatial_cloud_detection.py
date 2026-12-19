"""Connected overdense regions of existing spatial matter.

Cloud candidates are observations, not independent matter owners.
No gravitational binding or collapse is asserted.
"""

from dataclasses import dataclass
from fractions import Fraction
from math import isfinite

from universe.spatial_matter_density import SpatialMatterDensity
from universe.spatial_matter_state import SPECIES, SpatialMatterCounts


def _neighbors(address):
    for axis in range(3):
        for direction in (-1, 1):
            candidate = list(address)
            candidate[axis] += direction
            yield tuple(candidate)


def _components(addresses):
    remaining = set(addresses)
    components = []

    while remaining:
        first = min(remaining)
        remaining.remove(first)
        component = {first}
        frontier = [first]

        while frontier:
            address = frontier.pop()

            for neighbor in _neighbors(address):
                if neighbor in remaining:
                    remaining.remove(neighbor)
                    component.add(neighbor)
                    frontier.append(neighbor)

        components.append(tuple(sorted(component)))

    return tuple(sorted(components))


@dataclass(frozen=True, slots=True, eq=False)
class CosmicCloudCandidate:
    density: SpatialMatterDensity
    addresses: tuple

    def __post_init__(self):
        if type(self.density) is not SpatialMatterDensity:
            raise TypeError("Typed spatial density required.")

        if type(self.addresses) is not tuple or not self.addresses:
            raise ValueError("Nonempty immutable cloud addresses required.")

        for address in self.addresses:
            self.density.cell(address)

        if self.addresses != tuple(sorted(set(self.addresses))):
            raise ValueError("Unique sorted cloud addresses required.")

        if len(_components(self.addresses)) != 1:
            raise ValueError("Connected cloud required.")

        self.density.partition.verify_conservation()

    @property
    def physical_tick(self):
        return self.density.physical_tick

    @property
    def origin_receipt(self):
        return self.density.origin_receipt

    @property
    def population(self):
        populations = tuple(
            self.density.cell(a).population.counts
            for a in self.addresses
        )

        return SpatialMatterCounts(tuple(
            sum(p[i] for p in populations)
            for i in range(len(SPECIES))
        ))

    @property
    def volume(self):
        return (
            len(self.addresses)
            * self.density.geometry.physical_cell_volume
        )


@dataclass(frozen=True, slots=True)
class CosmicCloudDetectionPolicy:
    minimum_nucleon_contrast: float
    minimum_nucleons: int
    minimum_atoms: int
    minimum_cells: int

    def __post_init__(self):
        value = self.minimum_nucleon_contrast

        if type(value) not in (int, float):
            raise TypeError("Numeric density contrast required.")

        try:
            value = float(value)
        except OverflowError as error:
            raise ValueError("Invalid density contrast.") from error

        if not isfinite(value) or value <= 0:
            raise ValueError("Positive density contrast required.")

        object.__setattr__(self, "minimum_nucleon_contrast", value)

        for name in (
            "minimum_nucleons", "minimum_atoms", "minimum_cells"
        ):
            value = getattr(self, name)

            if type(value) is not int:
                raise TypeError("Integer cloud threshold required.")

            if value <= 0:
                raise ValueError("Positive cloud threshold required.")

    def detect(self, density):
        if type(density) is not SpatialMatterDensity:
            raise TypeError("Typed spatial density required.")

        partition = density.partition
        partition.verify_conservation()

        total = partition.population.total_nucleons

        if total == 0:
            return ()

        threshold = Fraction(self.minimum_nucleon_contrast)
        number = len(partition.cells)

        eligible = tuple(
            cell.address
            for cell in partition.cells
            if Fraction(
                cell.population.total_nucleons * number, total
            ) - 1 >= threshold
        )

        result = []

        for addresses in _components(eligible):
            if len(addresses) < self.minimum_cells:
                continue

            cloud = CosmicCloudCandidate(density, addresses)
            population = cloud.population

            if (
                population.total_nucleons >= self.minimum_nucleons
                and population.total_atoms >= self.minimum_atoms
            ):
                result.append(cloud)

        return tuple(result)
