"""Deterministic proportional allocation of canonical neutron decay.

Integer largest-remainder allocation; no random source,
live publication, additional clock or new decay authority.
"""

from universe.current_atomic_matter import CurrentAtomicMatter
from universe.spatial_matter_state import SpatialMatterPartition
from universe.spatial_decay_reconciliation import reconcile_spatial_decay


def allocate_local_decays(partition, count):
    if type(partition) is not SpatialMatterPartition:
        raise TypeError("Typed spatial partition required.")

    if type(count) is not int:
        raise TypeError("Exact integer decay count required.")

    partition.verify_conservation()

    available = tuple(
        cell.population.count_for("free_neutron")
        for cell in partition.cells
    )

    total = sum(available)

    if not 0 <= count <= total:
        raise ValueError("Invalid global decay count.")

    if count == 0:
        return (0,) * len(available)

    quotas = tuple(
        divmod(count * n, total)
        for n in available
    )

    allocated = [whole for whole, _ in quotas]
    remaining = count - sum(allocated)

    eligible = sorted(
        (
            i for i in range(len(available))
            if quotas[i][1] > 0
            and allocated[i] < available[i]
        ),
        key=lambda i: (
            -quotas[i][1],
            partition.cells[i].address,
        ),
    )

    if remaining > len(eligible):
        raise RuntimeError("Insufficient allocation capacity.")

    for i in eligible[:remaining]:
        allocated[i] += 1

    if (
        sum(allocated) != count
        or any(
            not 0 <= n <= capacity
            for n, capacity in zip(allocated, available)
        )
    ):
        raise RuntimeError("Local decay allocation violated.")

    return tuple(allocated)


def advance_spatial_decay(partition, matter):
    if type(partition) is not SpatialMatterPartition:
        raise TypeError("Typed spatial partition required.")

    if type(matter) is not CurrentAtomicMatter:
        raise TypeError("Typed current matter required.")

    before = partition.matter

    if (
        matter.origin_receipt is not before.origin_receipt
        or matter.recombination_record is not before.recombination_record
    ):
        raise ValueError("Foreign matter source.")

    if matter.physical_tick <= before.physical_tick:
        raise ValueError("Later physical tick required.")

    delta = before.free_neutrons - matter.free_neutrons
    allocation = allocate_local_decays(partition, delta)

    return reconcile_spatial_decay(
        partition, matter, allocation
    )
