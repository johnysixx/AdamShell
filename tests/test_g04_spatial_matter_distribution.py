import pytest

from test_g03_automatic_recombination import factory, advance
from test_g03_automatic_neutron_decay import prepare
from test_g04_spatial_matter_state import observed

from universe.current_atomic_matter import read_current_atomic_matter
from universe.primordial_charge_balance import NeutralAtomCounts
from universe.spatial_matter_state import SpatialMatterCounts

A = (0, 0, 0)
B = (1, 0, 0)
C = (2, 0, 0)

LAYOUT = ((A, 1), (B, 1), (C, 1))


def distribute(*args):
    from universe.spatial_matter_distribution import (
        distribute_spatial_matter,
    )
    return distribute_spatial_matter(*args)


def current(*args):
    from universe.spatial_matter_distribution import (
        distribute_current_atomic_matter,
    )
    return distribute_current_atomic_matter(*args)


def test_capability_exists():
    from universe.spatial_matter_distribution import (
        distribute_spatial_matter,
    )
    assert callable(distribute_spatial_matter)


def test_uniform(observed):
    result = distribute(observed, LAYOUT)

    assert tuple(c.address for c in result.cells) == (A, B, C)

    assert tuple(
        c.population.count_for("atom_hydrogen_1")
        for c in result.cells
    ) == (34, 33, 33)

    assert tuple(
        c.population.count_for("free_neutron")
        for c in result.cells
    ) == (27, 27, 26)

    assert result.population == SpatialMatterCounts.from_matter(observed)
    assert result.matter is observed


def test_weighted(observed):
    result = distribute(observed, ((A, 1), (B, 2), (C, 1)))

    assert tuple(
        c.population.count_for("atom_hydrogen_1")
        for c in result.cells
    ) == (25, 50, 25)

    assert tuple(
        c.population.count_for("free_neutron")
        for c in result.cells
    ) == (20, 40, 20)

    assert result.population.total_nucleons == 1150


def test_order_independent(observed):
    first = distribute(observed, LAYOUT)
    second = distribute(observed, tuple(reversed(LAYOUT)))

    assert first.cells == second.cells
    assert first.population == second.population


def test_single_cell(observed):
    result = distribute(observed, ((A, 99),))

    assert len(result.cells) == 1
    assert result.cells[0].population == result.population
    assert result.population == SpatialMatterCounts.from_matter(observed)


@pytest.mark.parametrize("layout", (
    (),
    [(A, 1)],
    ((A, 1), (A, 2)),
    ((A, True),),
    ((A, 0),),
    (((True, 0, 0), 1),),
))
def test_invalid_layout(observed, layout):
    with pytest.raises((TypeError, ValueError)):
        distribute(observed, layout)


def test_invalid_matter():
    with pytest.raises(TypeError):
        distribute(object(), LAYOUT)


def test_charged(factory):
    bundle, owner = prepare(
        factory, electrons=3,
        batch=NeutralAtomCounts(lithium7=1),
    )
    advance(bundle, 31)

    matter = read_current_atomic_matter(bundle[1])
    result = distribute(matter, LAYOUT)

    assert result.population == SpatialMatterCounts.from_matter(matter)
    assert result.population.net_charge_units == 997
    assert result.population.total_atoms == 1
    assert result.population.total_nucleons == 1150
    assert result.population.tracked_lepton_number == 3


def test_decay(factory):
    bundle, owner = prepare(factory)
    advance(bundle, 61)

    matter = read_current_atomic_matter(bundle[1])
    result = distribute(matter, LAYOUT)

    assert result.population.produced_antineutrinos == 75
    assert result.population.count_for("free_neutron") == 5
    assert result.population.total_nucleons == 1150

    assert tuple(
        c.population.produced_antineutrinos
        for c in result.cells
    ) == (25, 25, 25)


def test_no_publication(factory):
    bundle = factory()
    advance(bundle, 21)

    session, universe = bundle[:2]
    world = universe.world
    before = world.copy()
    history = world["cosmic_history"]
    events = tuple(history)
    reference = session.reference_tick

    result = current(universe, LAYOUT)

    assert result.physical_tick == 21
    assert result.population.total_nucleons == 1150
    assert universe.world is world
    assert world == before
    assert world["cosmic_history"] is history
    assert len(history) == len(events)
    assert all(a is b for a, b in zip(history, events))
    assert session.reference_tick == reference
    assert "spatial_matter" not in world
    assert "cosmic_clouds" not in world


def test_before_recombination(factory):
    bundle = factory()

    with pytest.raises(RuntimeError, match="unavailable"):
        current(bundle[1], LAYOUT)
