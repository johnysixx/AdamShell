import pytest
from dataclasses import FrozenInstanceError

from test_g03_automatic_recombination import factory, advance
from test_g03_automatic_neutron_decay import prepare
from universe.current_atomic_matter import read_current_atomic_matter
from universe.primordial_charge_balance import NeutralAtomCounts


def api():
    from universe import spatial_matter_state
    return spatial_matter_state


@pytest.fixture
def observed(factory):
    bundle = factory()
    advance(bundle, 21)
    return read_current_atomic_matter(bundle[1])


def test_capability_exists():
    assert callable(api().partition_current_atomic_matter)


def test_neutral(observed):
    pop = api().SpatialMatterCounts.from_matter(observed)

    assert pop.counts == (
        100, 10, 20, 5,
        0, 0, 0, 0,
        835, 80, 835, 0,
    )
    assert pop.total_nucleons == 1150
    assert pop.total_atoms == 135
    assert pop.net_charge_units == 0


def test_charged(factory):
    bundle, owner = prepare(
        factory, electrons=3,
        batch=NeutralAtomCounts(lithium7=1),
    )
    advance(bundle, 31)

    pop = api().SpatialMatterCounts.from_matter(
        read_current_atomic_matter(bundle[1])
    )

    assert pop.counts == (
        0, 0, 0, 1,
        100, 10, 20, 4,
        875, 40, 40, 40,
    )
    assert pop.total_nucleons == 1150
    assert pop.net_charge_units == 997
    assert pop.tracked_lepton_number == 3


def test_decay(factory):
    bundle, owner = prepare(factory)
    advance(bundle, 61)

    pop = api().SpatialMatterCounts.from_matter(
        read_current_atomic_matter(bundle[1])
    )

    assert pop.count_for("free_neutron") == 5
    assert pop.count_for("free_proton") == 910
    assert pop.count_for("free_electron") == 910
    assert pop.produced_antineutrinos == 75
    assert pop.total_protons == 1075
    assert pop.total_neutrons == 75
    assert pop.total_nucleons == 1150
    assert pop.tracked_lepton_number == 1000


def test_split(observed):
    m = api()
    total = m.SpatialMatterCounts.from_matter(observed)
    first = tuple(n // 2 for n in total.counts)
    second = tuple(n - a for n, a in zip(total.counts, first))

    cells = (
        m.SpatialMatterCell((0, 0, 0), m.SpatialMatterCounts(first)),
        m.SpatialMatterCell((1, 0, 0), m.SpatialMatterCounts(second)),
    )

    partition = m.SpatialMatterPartition(observed, cells)

    assert partition.population == total
    assert partition.matter is observed
    assert partition.physical_tick == 21
    assert partition.origin_receipt is observed.origin_receipt
    assert partition.verify_conservation() is None


def test_duplicate(observed):
    m = api()
    pop = m.SpatialMatterCounts.from_matter(observed)
    cell = m.SpatialMatterCell((0, 0, 0), pop)

    with pytest.raises(ValueError, match="Duplicate"):
        m.SpatialMatterPartition(observed, (cell, cell))


@pytest.mark.parametrize("address", (
    (True, 0, 0), [0, 0, 0],
))
def test_invalid_address(address):
    m = api()

    with pytest.raises(TypeError):
        m.SpatialMatterCell(
            address, m.SpatialMatterCounts((0,) * 12)
        )


@pytest.mark.parametrize("counts", (
    (True,) + (0,) * 11,
    (-1,) + (0,) * 11,
))
def test_invalid_counts(counts):
    with pytest.raises((TypeError, ValueError)):
        api().SpatialMatterCounts(counts)


@pytest.mark.parametrize("delta", (-1, 1))
def test_wrong_inventory(observed, delta):
    m = api()
    pop = m.SpatialMatterCounts.from_matter(observed)

    counts = list(pop.counts)
    counts[8] += delta

    cell = m.SpatialMatterCell(
        (0, 0, 0), m.SpatialMatterCounts(tuple(counts))
    )

    with pytest.raises(ValueError, match="conservation"):
        m.SpatialMatterPartition(observed, (cell,))

    # Substitute H1 + Li7 for two He4, or reverse.
    # All aggregate proton/neutron/electron totals stay equal.
    counts = list(pop.counts)
    counts[0] += delta
    counts[3] += delta
    counts[2] -= 2 * delta

    altered = m.SpatialMatterCounts(tuple(counts))

    assert altered.total_protons == pop.total_protons
    assert altered.total_neutrons == pop.total_neutrons
    assert altered.total_electrons == pop.total_electrons
    assert altered.total_atoms == pop.total_atoms

    with pytest.raises(ValueError, match="conservation"):
        m.SpatialMatterPartition(
            observed, (m.SpatialMatterCell((0, 0, 0), altered),)
        )


def test_immutable(observed):
    m = api()
    pop = m.SpatialMatterCounts.from_matter(observed)
    cell = m.SpatialMatterCell((0, 0, 0), pop)
    partition = m.SpatialMatterPartition(observed, (cell,))

    for obj, name, value in (
        (pop, "counts", ()),
        (cell, "address", (1, 0, 0)),
        (partition, "cells", ()),
    ):
        with pytest.raises(FrozenInstanceError):
            setattr(obj, name, value)


def test_read_no_publication(factory):
    m = api()
    bundle = factory()
    advance(bundle, 21)

    session, universe = bundle[:2]
    matter = read_current_atomic_matter(universe)
    pop = m.SpatialMatterCounts.from_matter(matter)

    world = universe.world
    before = world.copy()
    history = world["cosmic_history"]
    events = tuple(history)
    reference = session.reference_tick

    partition = m.partition_current_atomic_matter(
        universe, (m.SpatialMatterCell((0, 0, 0), pop),)
    )

    assert partition.matter.state is matter.state
    assert universe.world is world
    assert world == before
    assert world["cosmic_history"] is history
    assert len(history) == len(events)
    assert all(a is b for a, b in zip(history, events))
    assert session.reference_tick == reference
    assert "cosmic_clouds" not in world
    assert "spatial_matter" not in world
