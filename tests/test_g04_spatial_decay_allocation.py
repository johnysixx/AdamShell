import pytest

from test_g03_automatic_recombination import factory, advance
from test_g03_automatic_neutron_decay import prepare
from test_g04_spatial_decay_reconciliation import transition, split

from universe.current_atomic_matter import read_current_atomic_matter
from universe.primordial_charge_balance import NeutralAtomCounts
from universe.spatial_matter_state import SpatialMatterPartition


def allocate(*args):
    from universe.spatial_decay_allocation import allocate_local_decays
    return allocate_local_decays(*args)


def evolve(*args):
    from universe.spatial_decay_allocation import advance_spatial_decay
    return advance_spatial_decay(*args)


def test_capability_exists():
    from universe.spatial_decay_allocation import advance_spatial_decay
    assert callable(advance_spatial_decay)


def test_proportional(transition):
    _, partition, _ = transition
    assert allocate(partition, 40) == (25, 15, 0)
    assert allocate(partition, 20) == (13, 7, 0)


def test_all_neutrons(transition):
    _, partition, _ = transition
    assert allocate(partition, 80) == (50, 30, 0)


def test_zero(transition):
    _, partition, _ = transition
    assert allocate(partition, 0) == (0, 0, 0)


@pytest.mark.parametrize("count", (True, -1, 81, 1.5))
def test_invalid_count(transition, count):
    _, partition, _ = transition

    with pytest.raises((TypeError, ValueError)):
        allocate(partition, count)


def test_tie_independent_of_order(transition):
    _, partition, _ = transition

    reversed_partition = SpatialMatterPartition(
        partition.matter, tuple(reversed(partition.cells))
    )

    assert allocate(partition, 4) == (3, 1, 0)
    assert allocate(reversed_partition, 4) == (0, 1, 3)


def test_every_possible_count(transition):
    _, partition, _ = transition

    for count in range(81):
        result = allocate(partition, count)

        assert sum(result) == count
        assert 0 <= result[0] <= 50
        assert 0 <= result[1] <= 30
        assert result[2] == 0
        assert result == allocate(partition, count)


def test_automatic_transition(transition):
    bundle, partition, matter = transition
    session, universe = bundle[:2]

    world = universe.world
    before = world.copy()
    history = world["cosmic_history"]
    events = tuple(history)
    reference = session.reference_tick

    result = evolve(partition, matter)

    assert result.matter is matter
    assert result.physical_tick == 31
    assert result.cells[0].population.count_for("free_neutron") == 25
    assert result.cells[1].population.count_for("free_neutron") == 15
    assert result.cells[0].population.produced_antineutrinos == 25
    assert result.cells[1].population.produced_antineutrinos == 15
    assert result.cells[2] is partition.cells[2]
    assert result.population.total_nucleons == 1150
    assert result.population.net_charge_units == 0
    assert partition.population.count_for("free_neutron") == 80

    assert universe.world is world
    assert world == before
    assert world["cosmic_history"] is history
    assert len(history) == len(events)
    assert all(a is b for a, b in zip(history, events))
    assert session.reference_tick == reference
    assert "spatial_matter" not in world
    assert "cosmic_clouds" not in world


def test_sequential(transition):
    bundle, partition, matter = transition
    first = evolve(partition, matter)

    advance(bundle, 41)
    latest = read_current_atomic_matter(bundle[1])
    second = evolve(first, latest)

    assert second.physical_tick == 41
    assert second.population.count_for("free_neutron") == 20
    assert second.population.produced_antineutrinos == 60
    assert second.population.total_nucleons == 1150
    assert second.cells[0].population.count_for("free_neutron") == 12
    assert second.cells[1].population.count_for("free_neutron") == 8


def test_without_decay(factory):
    bundle = factory()
    partition = split(bundle)

    advance(bundle, 31)
    matter = read_current_atomic_matter(bundle[1])
    result = evolve(partition, matter)

    assert result.physical_tick == 31
    assert result.population == partition.population
    assert all(a is b for a, b in zip(
        result.cells, partition.cells
    ))


def test_foreign(transition, factory):
    _, partition, _ = transition

    other, owner = prepare(factory)
    advance(other, 31)

    with pytest.raises(ValueError, match="Foreign"):
        evolve(partition, read_current_atomic_matter(other[1]))


def test_same_tick(transition):
    _, partition, _ = transition

    with pytest.raises(ValueError, match="Later physical"):
        evolve(partition, partition.matter)


def test_charged(factory):
    bundle, owner = prepare(
        factory, electrons=3,
        batch=NeutralAtomCounts(lithium7=1),
    )

    partition = split(bundle)
    advance(bundle, 31)

    result = evolve(
        partition, read_current_atomic_matter(bundle[1])
    )

    assert result.population.total_nucleons == 1150
    assert result.population.net_charge_units == 997
    assert result.population.tracked_lepton_number == 3
    assert result.population.total_atoms == 1
