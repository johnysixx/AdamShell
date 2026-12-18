import pytest
from dataclasses import FrozenInstanceError, replace

from test_g03_automatic_recombination import factory, advance
from test_g03_automatic_neutron_decay import prepare
from universe.primordial_charge_balance import NeutralAtomCounts


def read(universe):
    from universe.current_atomic_matter import read_current_atomic_matter
    return read_current_atomic_matter(universe)


def test_capability_exists():
    from universe.current_atomic_matter import read_current_atomic_matter
    assert callable(read_current_atomic_matter)


def test_before_recombination(factory):
    bundle, owner = prepare(factory)

    for tick in (0, 6, 11, 20):
        advance(bundle, tick)
        assert read(bundle[1]) is None


def test_without_decay(factory):
    bundle = factory()
    advance(bundle, 31)

    view = read(bundle[1])

    assert view.physical_tick == 31
    assert view.state is bundle[6].record.state
    assert view.decay_record is None
    assert view.free_neutrons == 80
    assert view.total_atoms == 135
    assert view.total_protons == 1000
    assert view.total_neutrons == 150
    assert view.produced_antineutrinos == 0


def test_current_decay_timeline(factory):
    bundle, owner = prepare(factory)

    for tick, decayed in (
        (21, 0), (31, 40), (41, 60), (61, 75),
    ):
        advance(bundle, tick)
        view = read(bundle[1])

        assert view.physical_tick == tick
        assert view.state is owner.record.state
        assert view.decay_record is owner.record
        assert view.recombination_record is bundle[6].record

        assert view.free_neutrons == 80 - decayed
        assert view.free_protons == 835 + decayed
        assert view.free_electrons == 835 + decayed
        assert view.total_protons == 1000 + decayed
        assert view.total_neutrons == 150 - decayed
        assert view.total_electrons == 1000 + decayed
        assert view.produced_antineutrinos == decayed
        assert view.total_nucleons == 1150
        assert view.bound_electrons == 165
        assert view.net_charge_units == 0
        assert view.total_atoms == 135
        assert view.atom_count_for("helium_4") == 20
        assert view.verify_conservation() is None


def test_charged_population(factory):
    bundle, owner = prepare(
        factory, electrons=3,
        batch=NeutralAtomCounts(lithium7=1),
    )
    advance(bundle, 31)
    view = read(bundle[1])

    assert view.net_charge_units == 997
    assert view.total_electrons == 43
    assert view.total_atoms == 1
    assert view.total_nucleons == 1150


def test_immutable_observation(factory):
    bundle, owner = prepare(factory)
    advance(bundle, 21)

    first = read(bundle[1])

    advance(bundle, 31)

    second = read(bundle[1])

    assert first.free_neutrons == 80
    assert first.physical_tick == 21
    assert second.free_neutrons == 40
    assert second.physical_tick == 31

    with pytest.raises(FrozenInstanceError):
        first.conditions = second.conditions


def test_no_publication(factory):
    bundle, owner = prepare(factory)
    advance(bundle, 31)

    session, universe = bundle[:2]
    world = universe.world
    before = world.copy()
    history = world["cosmic_history"]
    events = tuple(history)
    reference = session.reference_tick
    record = owner.record

    first = read(universe)
    second = read(universe)

    assert first is not second
    assert first.state is second.state is record.state
    assert world == before
    assert universe.world is world
    assert world["cosmic_history"] is history
    assert len(history) == len(events)
    assert all(a is b for a, b in zip(history, events))
    assert session.reference_tick == reference
    assert owner.record is record
    assert "atomic_time" not in world
    assert "cosmic_clouds" not in world


@pytest.mark.parametrize("key", (
    "atoms", "primordial_charge_balance", "radioactive_decay",
))
def test_corrupt_projection(factory, monkeypatch, key):
    bundle, owner = prepare(factory)
    advance(bundle, 31)
    universe = bundle[1]

    monkeypatch.setitem(
        universe.world, key, replace(universe.world[key])
    )

    reference = bundle[0].reference_tick

    with pytest.raises(RuntimeError):
        read(universe)

    assert bundle[0].reference_tick == reference
    assert universe.physics["time"].tick == 31


def test_foreign_source():
    with pytest.raises(RuntimeError):
        read(object())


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
