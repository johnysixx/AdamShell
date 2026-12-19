"""Relative spatial geometry derived from canonical matter snapshots.

Lengths and volumes use uncalibrated model units, not SI units.
No independent clock, expansion policy or matter authority.
"""

from dataclasses import dataclass
from math import hypot, isfinite

from universe.spatial_matter_state import SpatialMatterPartition


def _positive_number(value):
    if type(value) not in (int, float):
        raise TypeError("Exact numeric length required.")

    try:
        value = float(value)
    except OverflowError as error:
        raise ValueError("Length outside model range.") from error

    if not isfinite(value) or value <= 0.0:
        raise ValueError("Positive finite geometry required.")

    return value


@dataclass(frozen=True, slots=True, eq=False)
class ExpandingSpatialGeometry:
    partition: SpatialMatterPartition
    reference_cell_edge: float

    def __post_init__(self):
        if type(self.partition) is not SpatialMatterPartition:
            raise TypeError("Typed spatial partition required.")

        self.partition.verify_conservation()

        edge = _positive_number(self.reference_cell_edge)
        object.__setattr__(self, "reference_cell_edge", edge)

        _positive_number(self.scale_factor)
        _positive_number(self.physical_cell_edge)
        _positive_number(self.physical_cell_volume)
        _positive_number(self.modeled_volume)

    @property
    def physical_tick(self):
        return self.partition.physical_tick

    @property
    def origin_receipt(self):
        return self.partition.origin_receipt

    @property
    def scale_factor(self):
        return self.partition.matter.conditions.scale_factor

    @property
    def physical_cell_edge(self):
        return self.reference_cell_edge * self.scale_factor

    @property
    def physical_cell_volume(self):
        edge = self.physical_cell_edge
        return edge * edge * edge

    @property
    def modeled_volume(self):
        return len(self.partition.cells) * self.physical_cell_volume

    def distance_between(self, first, second):
        addresses = tuple(c.address for c in self.partition.cells)

        for address in (first, second):
            if (
                type(address) is not tuple
                or len(address) != 3
                or any(type(x) is not int for x in address)
            ):
                raise TypeError("Exact integer address required.")

            if address not in addresses:
                raise ValueError("Unknown spatial cell.")

        if first == second:
            return 0.0

        try:
            distance = hypot(*(
                a - b for a, b in zip(first, second)
            )) * self.physical_cell_edge
        except OverflowError as error:
            raise ValueError("Distance outside model range.") from error

        return _positive_number(distance)
