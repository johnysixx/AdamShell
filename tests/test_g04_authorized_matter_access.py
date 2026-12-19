import pytest

from test_g03_automatic_recombination import factory, advance
from test_g03_automatic_neutron_decay import prepare
from universe.current_atomic_matter import read_current_atomic_matter
from universe.primordial_charge_balance import NeutralAtomCounts


def read(universe, owner):
    from universe.current_atomic_matter import (
        read_post_nuclear_atomic_matter,
    )
    return read_post_nuclear_atomic_matter(universe, owner)


def hook(bundle, monkeypatch, callback):
    session, universe, evolution, nuclear = bundle[:4]
    cls = type(nuclear)
    original = cls.after_step

    def wrapped(owner):
        assert owner is nuclear
        result = original(owner)
        callback(universe, owner)
        return result

    monkeypatch.setattr(cls, "after_step", wrapped)


def test_capability_exists():
    from universe.current_atomic_matter import (
        read_post_nuclear_atomic_matter,
    )
    assert callable(read_post_nuclear_atomic_matter)


def test_idle_rejected(factory):
    bundle = factory()
    advance(bundle, 21)

    with pytest.raises(RuntimeError, match="phase"):
        read(bundle[1], bundle[3])

    assert read_current_atomic_matter(bundle[1]) is not None


def test_foreign_owner(factory):
    bundle = factory()

    with pytest.raises(RuntimeError, match="Foreign"):
        read(object(), bundle[3])

    with pytest.raises(RuntimeError):
        read(bundle[1], object())


def test_actual_tick_timeline(factory, monkeypatch):
    bundle, decay = prepare(factory)
    session, universe, evolution, nuclear = bundle[:4]
    observed = {}

    def callback(world_owner, owner):
        assert session._stepping
        assert session._g02_evolution_stage == "nuclear"
        assert not owner._in_progress

        world = world_owner.world
        before = world.copy()
        history = world["cosmic_history"]
        events = tuple(history)
        reference = session.reference_tick

        with pytest.raises(RuntimeError, match="idle"):
            read_current_atomic_matter(world_owner)

        view = read(world_owner, owner)
        tick = world_owner.physics["time"].tick
        observed[tick] = view

        assert world == before
        assert world_owner.world is world
        assert world["cosmic_history"] is history
        assert len(history) == len(events)
        assert all(a is b for a, b in zip(history, events))
        assert session.reference_tick == reference

    hook(bundle, monkeypatch, callback)
    advance(bundle, 31)

    assert set(observed) == set(range(1, 32))
    assert all(observed[t] is None for t in range(1, 21))
    assert observed[21].free_neutrons == 80
    assert observed[31].free_neutrons == 40
    assert observed[31].decay_record is decay.record

    idle = read_current_atomic_matter(universe)

    assert observed[31].conditions is idle.conditions
    assert observed[31].state is idle.state
    assert observed[31].origin_receipt is idle.origin_receipt


def test_before_nuclear_update(factory, monkeypatch):
    bundle = factory()
    nuclear = bundle[3]
    cls = type(nuclear)
    original = cls.after_step
    checked = []

    def wrapped(owner):
        with pytest.raises(RuntimeError, match="clock offset"):
            read(bundle[1], owner)

        checked.append(True)
        return original(owner)

    monkeypatch.setattr(cls, "after_step", wrapped)
    advance(bundle, 1)
    assert checked == [True]


def test_wrong_phase(factory, monkeypatch):
    bundle = factory()
    session = bundle[0]

    def callback(universe, owner):
        with monkeypatch.context() as patch:
            patch.setattr(session, "_g02_evolution_stage", "after")

            with pytest.raises(RuntimeError, match="phase"):
                read(universe, owner)

    hook(bundle, monkeypatch, callback)
    advance(bundle, 1)


def test_active_nuclear_rejected(factory, monkeypatch):
    bundle = factory()

    def callback(universe, owner):
        with monkeypatch.context() as patch:
            patch.setattr(owner, "_in_progress", True)

            with pytest.raises(RuntimeError, match="in progress"):
                read(universe, owner)

    hook(bundle, monkeypatch, callback)
    advance(bundle, 1)


def test_without_decay(factory, monkeypatch):
    bundle = factory()
    observed = []

    def callback(universe, owner):
        view = read(universe, owner)
        if view is not None:
            observed.append(view)

    hook(bundle, monkeypatch, callback)
    advance(bundle, 21)

    assert len(observed) == 1
    assert observed[0].decay_record is None
    assert observed[0].total_atoms == 135


def test_charged(factory, monkeypatch):
    bundle, decay = prepare(
        factory, electrons=3,
        batch=NeutralAtomCounts(lithium7=1),
    )
    observed = []

    def callback(universe, owner):
        view = read(universe, owner)
        if view is not None:
            observed.append(view)

    hook(bundle, monkeypatch, callback)
    advance(bundle, 31)

    assert observed[-1].physical_tick == 31
    assert observed[-1].net_charge_units == 997
    assert observed[-1].total_nucleons == 1150
    assert observed[-1].decay_record is decay.record


def test_corrupt_projection(factory, monkeypatch):
    bundle = factory()
    checked = []

    def callback(universe, owner):
        if universe.physics["time"].tick == 21:
            with monkeypatch.context() as patch:
                patch.setitem(universe.world, "atoms", object())

                with pytest.raises(RuntimeError):
                    read(universe, owner)

                checked.append(True)

    hook(bundle, monkeypatch, callback)
    advance(bundle, 21)
    assert checked == [True]
