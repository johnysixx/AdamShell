import pytest
from dataclasses import FrozenInstanceError

from test_g03_automatic_recombination import factory, advance
from test_g03_automatic_neutron_decay import prepare
from test_g04_spatial_matter_state import observed

from universe.current_atomic_matter import read_current_atomic_matter
from universe.primordial_charge_balance import NeutralAtomCounts

from universe.spatial_matter_state import (
    SpatialMatterCell,
    SpatialMatterCounts,
    SpatialMatterPartition,
)

A = (0, 0, 0)
B = (1, 0, 0)
C = (2, 0, 0)

ZERO = SpatialMatterCounts((0,) * 12)
AMOUNT = SpatialMatterCounts((
    2, 1, 1, 1, 0, 0, 0, 0, 4, 3, 4, 0,
))


def move(*args):
    from universe.spatial_matter_transfer import transfer_spatial_matter
    return transfer_spatial_matter(*args)


def make_partition(matter):
    total = SpatialMatterCounts.from_matter(matter)

    return SpatialMatterPartition(matter, (
        SpatialMatterCell(A, total),
        SpatialMatterCell(B, ZERO),
        SpatialMatterCell(C, ZERO),
    ))


@pytest.fixture
def partition(observed):
    return make_partition(observed)


def test_capability_exists():
    from universe.spatial_matter_transfer import transfer_spatial_matter
    assert callable(transfer_spatial_matter)


def test_transfer(partition):
    result = move(partition, A, B, AMOUNT)

    assert result is not partition
    assert result.matter is partition.matter
    assert result.cells[1].population == AMOUNT
    assert result.cells[2] is partition.cells[2]
    assert result.population == partition.population
    assert result.physical_tick == partition.physical_tick
    assert result.origin_receipt is partition.origin_receipt

    assert result.cells[0].population.counts == tuple(
        a - b for a, b in zip(partition.population.counts, AMOUNT.counts)
    )

    assert partition.cells[1].population == ZERO


def test_reverse(partition):
    result = move(partition, A, B, AMOUNT)
    restored = move(result, B, A, AMOUNT)

    assert restored.cells == partition.cells
    assert restored.population == partition.population


def test_all_matter(partition):
    result = move(partition, A, B, partition.population)

    assert result.cells[0].population == ZERO
    assert result.cells[1].population == partition.population


@pytest.mark.parametrize("address", (
    (True, 0, 0), [0, 0, 0], (0, 0),
))
def test_invalid_address(partition, address):
    with pytest.raises(TypeError):
        move(partition, address, B, AMOUNT)


@pytest.mark.parametrize("destination", (
    A, C, (0, 1, 0),
))
def test_invalid_route(partition, destination):
    before = partition.cells

    with pytest.raises(ValueError):
        move(partition, A, destination, AMOUNT)

    assert partition.cells is before


@pytest.mark.parametrize("amount", (ZERO, object()))
def test_invalid_amount(partition, amount):
    with pytest.raises((TypeError, ValueError)):
        move(partition, A, B, amount)


def test_insufficient(partition):
    counts = list(partition.population.counts)
    counts[8] += 1
    before = partition.cells

    with pytest.raises(ValueError, match="Insufficient"):
        move(partition, A, B, SpatialMatterCounts(tuple(counts)))

    assert partition.cells is before
    assert partition.cells[1].population == ZERO


def test_immutable(partition):
    result = move(partition, A, B, AMOUNT)

    with pytest.raises(FrozenInstanceError):
        result.cells = partition.cells

    with pytest.raises(FrozenInstanceError):
        result.cells[0].population = ZERO


def test_charged(factory):
    bundle, owner = prepare(
        factory, electrons=3,
        batch=NeutralAtomCounts(lithium7=1),
    )

    advance(bundle, 31)

    universe = bundle[1]
    partition = make_partition(read_current_atomic_matter(universe))

    amount = SpatialMatterCounts((
        0, 0, 0, 1, 5, 2, 1, 1, 7, 3, 2, 4,
    ))

    result = move(partition, A, B, amount)

    assert result.cells[1].population == amount
    assert amount.net_charge_units > 0
    assert result.population.net_charge_units == 997
    assert result.population.total_nucleons == 1150
    assert result.population.tracked_lepton_number == 3


def test_decay(factory):
    bundle, owner = prepare(factory)
    advance(bundle, 61)

    session, universe = bundle[:2]
    partition = make_partition(read_current_atomic_matter(universe))

    world = universe.world
    before = world.copy()
    history = world["cosmic_history"]
    events = tuple(history)
    reference = session.reference_tick

    amount = SpatialMatterCounts((
        0, 0, 0, 0, 0, 0, 0, 0, 20, 5, 20, 75,
    ))

    result = move(partition, A, B, amount)

    assert result.cells[0].population.count_for("free_neutron") == 0
    assert result.cells[1].population.produced_antineutrinos == 75
    assert result.population.total_nucleons == 1150
    assert result.population.net_charge_units == 0

    assert universe.world is world
    assert world == before
    assert world["cosmic_history"] is history
    assert len(history) == len(events)
    assert all(a is b for a, b in zip(history, events))
    assert session.reference_tick == reference
    assert "spatial_matter" not in world
    assert "cosmic_clouds" not in world
