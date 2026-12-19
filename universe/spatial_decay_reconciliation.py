"""Conservative local reconciliation of free neutron decay.

This module constructs immutable candidates only.
It does not choose decay locations or publish live state.
"""

from universe.current_atomic_matter import CurrentAtomicMatter
from universe.spatial_matter_state import (
    SpatialMatterCell,
    SpatialMatterCounts,
    SpatialMatterPartition,
)


def reconcile_spatial_decay(partition, matter, decays):
    if type(partition) is not SpatialMatterPartition:
        raise TypeError("Typed spatial partition required.")

    if type(matter) is not CurrentAtomicMatter:
        raise TypeError("Typed current matter required.")

    partition.verify_conservation()
    matter.verify_conservation()

    before = partition.matter

    if (
        matter.origin_receipt is not before.origin_receipt
        or matter.recombination_record is not before.recombination_record
    ):
        raise ValueError("Foreign matter source.")

    if matter.physical_tick <= before.physical_tick:
        raise ValueError("Later physical tick required.")

    if (
        (before.decay_record is None)
        != (matter.decay_record is None)
    ):
        raise ValueError("Decay mode changed.")

    if type(decays) is not tuple:
        raise TypeError("Immutable local decay counts required.")

    if len(decays) != len(partition.cells):
        raise ValueError("One decay count per cell required.")

    if any(type(n) is not int for n in decays):
        raise TypeError("Integer decay counts required.")

    if any(n < 0 for n in decays):
        raise ValueError("Negative local decay count.")

    delta = before.free_neutrons - matter.free_neutrons

    if delta < 0 or sum(decays) != delta:
        raise ValueError("Global decay count mismatch.")

    expected = list(partition.population.counts)
    expected[8] += delta
    expected[9] -= delta
    expected[10] += delta
    expected[11] += delta

    target = SpatialMatterCounts.from_matter(matter)

    if SpatialMatterCounts(tuple(expected)) != target:
        raise ValueError("Unexpected global species transition.")

    cells = []

    for cell, count in zip(partition.cells, decays):
        if count == 0:
            cells.append(cell)
            continue

        values = list(cell.population.counts)

        if count > values[9]:
            raise ValueError("Insufficient local free neutrons.")

        values[8] += count
        values[9] -= count
        values[10] += count
        values[11] += count

        local = SpatialMatterCounts(tuple(values))

        for name in (
            "total_nucleons",
            "net_charge_units",
            "tracked_lepton_number",
            "total_atoms",
        ):
            if getattr(local, name) != getattr(cell.population, name):
                raise RuntimeError("Local conservation violation.")

        cells.append(SpatialMatterCell(cell.address, local))

    result = SpatialMatterPartition(matter, tuple(cells))

    if result.population != target:
        raise RuntimeError("Global reconciliation failed.")

    return result
