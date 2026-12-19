import pytest
from dataclasses import replace

from test_g03_automatic_recombination import factory, advance
from test_g03_automatic_neutron_decay import prepare
from test_g04_spatial_matter_transfer import make_partition

from universe.current_atomic_matter import read_current_atomic_matter
from universe.primordial_charge_balance import NeutralAtomCounts
from universe.spatial_matter_state import SpatialMatterCounts
from universe.spatial_matter_transfer import transfer_spatial_matter


def reconcile(*args):
    from universe.spatial_decay_reconciliation import (
        reconcile_spatial_decay,
    )
    return reconcile_spatial_decay(*args)


def split(bundle):
    advance(bundle, 21)
    matter = read_current_atomic_matter(bundle[1])
    partition = make_partition(matter)

    return transfer_spatial_matter(
        partition, (0, 0, 0), (1, 0, 0),
        SpatialMatterCounts((
            0, 0, 0, 0, 0, 0, 0, 0, 0, 30, 0, 0,
        )),
    )


@pytest.fixture
def transition(factory):
    bundle, owner = prepare(factory)
    partition = split(bundle)

    advance(bundle, 31)
    matter = read_current_atomic_matter(bundle[1])

    return bundle, partition, matter


def test_capability_exists():
    from universe.spatial_decay_reconciliation import (
        reconcile_spatial_decay,
    )
    assert callable(reconcile_spatial_decay)


def test_local_decay(transition):
    bundle, partition, matter = transition
    result = reconcile(partition, matter, (25, 15, 0))

    assert result.matter is matter
    assert result.physical_tick == 31
    assert result.cells[2] is partition.cells[2]
    assert result.population.count_for("free_neutron") == 40
    assert result.population.total_nucleons == 1150

    for old, new, n in zip(
        partition.cells, result.cells, (25, 15, 0)
    ):
        expected = list(old.population.counts)
        expected[8] += n
        expected[9] -= n
        expected[10] += n
        expected[11] += n

        assert new.address == old.address
        assert new.population.counts == tuple(expected)
        assert new.population.net_charge_units == old.population.net_charge_units
        assert new.population.total_nucleons == old.population.total_nucleons
        assert new.population.tracked_lepton_number == old.population.tracked_lepton_number

    assert partition.population.count_for("free_neutron") == 80


def test_next_tick_range(transition):
    bundle, partition, matter = transition
    first = reconcile(partition, matter, (25, 15, 0))

    advance(bundle, 41)
    latest = read_current_atomic_matter(bundle[1])

    second = reconcile(first, latest, (10, 10, 0))

    assert second.physical_tick == 41
    assert second.population.count_for("free_neutron") == 20
    assert second.population.produced_antineutrinos == 60
    assert second.population.total_nucleons == 1150


def test_without_decay(factory):
    bundle = factory()
    partition = split(bundle)

    advance(bundle, 31)
    matter = read_current_atomic_matter(bundle[1])
    result = reconcile(partition, matter, (0, 0, 0))

    assert result.physical_tick == 31
    assert result.population == partition.population
    assert all(a is b for a, b in zip(
        result.cells, partition.cells
    ))


@pytest.mark.parametrize("allocation", (
    [25, 15, 0],
    (40, 0),
    (True, 39, 0),
    (41, -1, 0),
    (39, 0, 0),
))
def test_invalid_allocation(transition, allocation):
    _, partition, matter = transition

    with pytest.raises((TypeError, ValueError)):
        reconcile(partition, matter, allocation)


def test_local_overdraw(transition):
    _, partition, matter = transition

    with pytest.raises(ValueError, match="Insufficient local"):
        reconcile(partition, matter, (0, 40, 0))


def test_foreign_source(transition, factory):
    _, partition, _ = transition

    other, owner = prepare(factory)
    advance(other, 31)
    foreign = read_current_atomic_matter(other[1])

    with pytest.raises(ValueError, match="Foreign"):
        reconcile(partition, foreign, (25, 15, 0))


def test_backward(transition):
    _, partition, matter = transition
    result = reconcile(partition, matter, (25, 15, 0))

    with pytest.raises(ValueError, match="Later physical"):
        reconcile(result, partition.matter, (0, 0, 0))


def test_same_tick(transition):
    _, partition, _ = transition

    with pytest.raises(ValueError, match="Later physical"):
        reconcile(partition, partition.matter, (0, 0, 0))


def test_no_publication(transition):
    bundle, partition, matter = transition
    session, universe = bundle[:2]

    world = universe.world
    before = world.copy()
    history = world["cosmic_history"]
    events = tuple(history)
    reference = session.reference_tick

    reconcile(partition, matter, (25, 15, 0))

    assert universe.world is world
    assert world == before
    assert world["cosmic_history"] is history
    assert len(history) == len(events)
    assert all(a is b for a, b in zip(history, events))
    assert session.reference_tick == reference
    assert "spatial_matter" not in world
    assert "cosmic_clouds" not in world


def test_charged(factory):
    bundle, owner = prepare(
        factory, electrons=3,
        batch=NeutralAtomCounts(lithium7=1),
    )

    partition = split(bundle)
    advance(bundle, 31)

    matter = read_current_atomic_matter(bundle[1])
    result = reconcile(partition, matter, (25, 15, 0))

    assert result.population.net_charge_units == 997
    assert result.population.tracked_lepton_number == 3
    assert result.population.total_atoms == 1
    assert result.population.total_nucleons == 1150


def test_mode_change(transition):
    _, partition, matter = transition
    invalid = replace(matter, decay_record=None)

    with pytest.raises(ValueError, match="Decay mode"):
        reconcile(partition, invalid, (0, 0, 0))
