"""Deterministic initial comoving matter distribution.

Weights are dimensionless model inputs, not physical densities.
No live state, matter creation or new time authority.
"""

from universe.current_atomic_matter import (
    CurrentAtomicMatter,
    read_current_atomic_matter,
)
from universe.spatial_matter_state import (
    SpatialMatterCell,
    SpatialMatterCounts,
    SpatialMatterPartition,
)


def distribute_spatial_matter(matter, layout):
    if type(matter) is not CurrentAtomicMatter:
        raise TypeError("Typed current matter required.")

    if type(layout) is not tuple:
        raise TypeError("Immutable spatial layout required.")

    if not layout:
        raise ValueError("Empty spatial layout.")

    addresses = set()

    for entry in layout:
        if type(entry) is not tuple or len(entry) != 2:
            raise TypeError("Address and weight pair required.")

        address, weight = entry

        if (
            type(address) is not tuple
            or len(address) != 3
            or any(type(x) is not int for x in address)
        ):
            raise TypeError("Integer spatial address required.")

        if type(weight) is not int:
            raise TypeError("Integer distribution weight required.")

        if weight <= 0:
            raise ValueError("Positive distribution weight required.")

        if address in addresses:
            raise ValueError("Duplicate spatial address.")

        addresses.add(address)

    ordered = tuple(sorted(layout))
    total_weight = sum(weight for _, weight in ordered)
    population = SpatialMatterCounts.from_matter(matter)

    allocated = [[] for _ in ordered]

    for count in population.counts:
        quotas = [
            divmod(count * weight, total_weight)
            for _, weight in ordered
        ]

        amounts = [whole for whole, _ in quotas]
        remaining = count - sum(amounts)

        ranking = sorted(
            range(len(ordered)),
            key=lambda i: (-quotas[i][1], ordered[i][0]),
        )

        for i in ranking[:remaining]:
            amounts[i] += 1

        if sum(amounts) != count:
            raise RuntimeError("Species allocation mismatch.")

        for row, amount in zip(allocated, amounts):
            row.append(amount)

    cells = tuple(
        SpatialMatterCell(
            address,
            SpatialMatterCounts(tuple(values)),
        )
        for (address, _), values in zip(ordered, allocated)
    )

    result = SpatialMatterPartition(matter, cells)

    if result.population != population:
        raise RuntimeError("Initial distribution violated conservation.")

    return result


def distribute_current_atomic_matter(universe, layout):
    matter = read_current_atomic_matter(universe)

    if matter is None:
        raise RuntimeError("Canonical atomic matter unavailable.")

    return distribute_spatial_matter(matter, layout)
