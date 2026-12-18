import pytest
from dataclasses import FrozenInstanceError, replace

from test_g03_automatic_recombination import factory, advance
from test_g03_automatic_neutron_decay import prepare
from universe.atomic_time import AtomicTime
from universe.primordial_charge_balance import NeutralAtomCounts


def read(universe):
    from universe.atomic_time_availability import (
        read_atomic_time_availability,
    )
    return read_atomic_time_availability(universe)


def test_capability_exists():
    from universe.atomic_time_availability import (
        read_atomic_time_availability,
    )
    assert callable(read_atomic_time_availability)


def assert_unavailable(view):
    assert view.status.value == "reference_isotope_absent"
    assert not view.reference_isotope_present
    assert view.reference_atom_count == 0
    assert not view.reference_material_available
    assert view.reference_frequency_hz == 9192631770
    assert view.clock_realized is False
    assert view.physical_time_calibrated is False
    assert view.seconds_per_tick is None


def test_before_recombination(factory):
    bundle = factory()

    for tick in (0, 6, 11, 20):
        advance(bundle, tick)
        assert read(bundle[1]) is None


def test_without_decay(factory):
    bundle = factory()
    advance(bundle, 21)

    view = read(bundle[1])

    assert_unavailable(view)
    assert view.physical_tick == 21
    assert view.matter.total_atoms == 135
    assert view.matter.state is bundle[6].record.state
    assert view.origin_receipt is bundle[1].physical_origin_receipt


def test_after_decay(factory):
    bundle, owner = prepare(factory)

    advance(bundle, 61)

    view = read(bundle[1])

    assert_unavailable(view)
    assert view.physical_tick == 61
    assert view.matter.state is owner.record.state
    assert view.matter.free_neutrons == 5
    assert view.matter.produced_antineutrinos == 75
    assert view.matter.total_atoms == 135


def test_charged_population(factory):
    bundle, owner = prepare(
        factory, electrons=3,
        batch=NeutralAtomCounts(lithium7=1),
    )

    advance(bundle, 31)

    view = read(bundle[1])

    assert_unavailable(view)
    assert view.matter.net_charge_units == 997
    assert view.matter.total_atoms == 1


def test_immutable_observation(factory):
    bundle, owner = prepare(factory)
    advance(bundle, 21)

    first = read(bundle[1])

    advance(bundle, 31)

    second = read(bundle[1])

    assert first.physical_tick == 21
    assert second.physical_tick == 31

    with pytest.raises(FrozenInstanceError):
        first.matter = second.matter

    assert_unavailable(first)
    assert_unavailable(second)


def test_no_publication(factory):
    bundle, owner = prepare(factory)
    advance(bundle, 31)

    session, universe = bundle[:2]
    world = universe.world
    before = world.copy()
    history = world["cosmic_history"]
    events = tuple(history)
    reference = session.reference_tick

    first = read(universe)
    second = read(universe)

    assert first is not second
    assert first.matter.state is second.matter.state
    assert universe.world is world
    assert world == before
    assert world["cosmic_history"] is history
    assert len(history) == len(events)
    assert all(a is b for a, b in zip(history, events))
    assert session.reference_tick == reference
    assert "atomic_time" not in world
    assert "cosmic_clouds" not in world

    names = {
        entry.name
        for entry in bundle[5].record.population.entries
    }

    assert names == {
        "hydrogen_1", "hydrogen_2", "helium_4", "lithium_7",
    }


@pytest.mark.parametrize("key", (
    "atoms", "primordial_charge_balance", "radioactive_decay",
))
def test_corrupt_projection(factory, monkeypatch, key):
    bundle, owner = prepare(factory)
    advance(bundle, 31)

    session, universe = bundle[:2]
    reference = session.reference_tick

    monkeypatch.setitem(
        universe.world, key, replace(universe.world[key])
    )

    with pytest.raises(RuntimeError):
        read(universe)

    assert session.reference_tick == reference
    assert universe.physics["time"].tick == 31


def test_legacy_clock_remains_locked(factory):
    bundle = factory()
    advance(bundle, 21)

    with pytest.raises(RuntimeError):
        AtomicTime(bundle[1])

    advance(bundle, 30)
    assert_unavailable(read(bundle[1]))


def test_failed_session_rejected(factory, monkeypatch):
    bundle, owner = prepare(factory)
    advance(bundle, 31)

    session, universe = bundle[:2]

    with monkeypatch.context() as patch:
        patch.setitem(universe.world, "radioactive_decay", object())

        with pytest.raises(RuntimeError):
            session.step()

    assert session.failure is not None

    with pytest.raises(RuntimeError):
        read(universe)
