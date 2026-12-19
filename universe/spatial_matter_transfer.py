"""Conservative local matter transfer candidates.

No live publication, elapsed time or force is implied.
"""

from universe.spatial_matter_state import (
    SpatialMatterCell,
    SpatialMatterCounts,
    SpatialMatterPartition,
)


def _validate_address(address):
    if (
        type(address) is not tuple
        or len(address) != 3
        or any(type(value) is not int for value in address)
    ):
        raise TypeError("Exact three-dimensional address required.")


def transfer_spatial_matter(
    partition,
    source_address,
    destination_address,
    population,
):
    if type(partition) is not SpatialMatterPartition:
        raise TypeError("Typed spatial partition required.")

    if type(population) is not SpatialMatterCounts:
        raise TypeError("Typed transfer population required.")

    _validate_address(source_address)
    _validate_address(destination_address)

    if not any(population.counts):
        raise ValueError("Empty matter transfer.")

    distance = sum(
        abs(a - b)
        for a, b in zip(source_address, destination_address)
    )

    if distance != 1:
        raise ValueError("Adjacent distinct cells required.")

    partition.verify_conservation()

    source = next(
        (cell for cell in partition.cells
         if cell.address == source_address),
        None,
    )

    destination = next(
        (cell for cell in partition.cells
         if cell.address == destination_address),
        None,
    )

    if source is None or destination is None:
        raise ValueError("Both transfer cells must exist.")

    amount = population.counts

    if any(
        moved > available
        for moved, available in zip(amount, source.population.counts)
    ):
        raise ValueError("Insufficient source population.")

    remaining = SpatialMatterCounts(tuple(
        available - moved
        for available, moved in zip(source.population.counts, amount)
    ))

    received = SpatialMatterCounts(tuple(
        available + moved
        for available, moved in zip(destination.population.counts, amount)
    ))

    cells = tuple(
        SpatialMatterCell(cell.address, remaining)
        if cell is source else
        SpatialMatterCell(cell.address, received)
        if cell is destination else
        cell
        for cell in partition.cells
    )

    candidate = SpatialMatterPartition(partition.matter, cells)

    if candidate.population != partition.population:
        raise RuntimeError("Transfer changed global population.")

    return candidate
