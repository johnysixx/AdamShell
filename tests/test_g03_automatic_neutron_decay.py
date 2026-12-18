import pytest
from dataclasses import replace

from test_g03_automatic_recombination import factory, advance
from genesis.automatic_nuclear_evolution import AutomaticNuclearEvolution
from universe.free_neutron_decay_policy import FreeNeutronDecayPolicy
from universe.primordial_charge_balance import NeutralAtomCounts
from universe.physical_record_state import CosmicHistoryEvent
from universe.radioactive_decay import RadioactiveDecay
from universe.atomic_time import AtomicTime

KEY = "radioactive_decay"
EVENT = "primordial_free_neutrons_decayed"
POLICY = FreeNeutronDecayPolicy(half_life_ticks=10)


def prepare(factory, **kwargs):
    bundle = factory(**kwargs)
    owner = bundle[3].enable_neutron_decay(policy=POLICY)
    return bundle, owner


def test_capability_exists():
    assert callable(getattr(
        AutomaticNuclearEvolution, "enable_neutron_decay", None
    ))


def test_decay_timeline(factory):
    bundle, owner = prepare(factory)
    universe = bundle[1]

    advance(bundle, 20)
    assert owner.record is None
    assert KEY not in universe.world

    advance(bundle, 21)
    atoms = bundle[6].record
    first = owner.record

    assert first.event is None
    assert first.state.free_neutrons == 80
    assert len(universe.world["cosmic_history"]) == 11

    for tick, remaining in (
        (22, 76), (26, 60), (31, 40),
        (41, 20), (51, 10), (61, 5),
    ):
        advance(bundle, tick)
        state = owner.record.state

        assert universe.world[KEY] is state
        assert state.free_neutrons == remaining
        assert state.produced_antineutrinos == 80 - remaining
        assert state.total_nucleons == 1150
        assert state.net_charge_units == 0
        assert state.tracked_lepton_number == 1000
        assert state.total_atoms == 135
        assert universe.world["atoms"] is atoms.state
        assert universe.world["primordial_charge_balance"] is atoms.state
        assert bundle[6].record is atoms
        assert state.verify_conservation() is None

    assert first.state.free_neutrons == 80
    assert atoms.state.free_neutrons == 80

    owned = tuple(r.event for r in owner.records if r.event is not None)
    events = tuple(
        e for e in universe.world["cosmic_history"]
        if e.name == EVENT
    )

    assert len(owned) == len(events)
    assert all(a is b for a, b in zip(owned, events))
    assert sum(r.decision.new_decays for r in owner.records) == 75

    with pytest.raises(RuntimeError):
        RadioactiveDecay(universe)

    with pytest.raises(RuntimeError):
        AtomicTime(universe)


def test_previous_mode(factory):
    bundle = factory()
    advance(bundle, 31)
    assert bundle[3].neutron_decay is None
    assert KEY not in bundle[1].world


def test_configuration(factory):
    bundle = factory(enabled=False)

    with pytest.raises(RuntimeError, match="recombination"):
        bundle[3].enable_neutron_decay(policy=POLICY)

    bundle = factory()

    with pytest.raises(TypeError):
        bundle[3].enable_neutron_decay(policy=None)

    owner = bundle[3].enable_neutron_decay(policy=POLICY)

    assert bundle[3].enable_neutron_decay(policy=POLICY) is owner

    with pytest.raises(ValueError):
        bundle[3].enable_neutron_decay(
            policy=FreeNeutronDecayPolicy(half_life_ticks=20)
        )


def test_late_configuration(factory):
    bundle = factory()
    advance(bundle, 1)

    with pytest.raises(RuntimeError, match="physical zero"):
        bundle[3].enable_neutron_decay(policy=POLICY)


def test_direct_publication_denied(factory):
    bundle, owner = prepare(factory)
    advance(bundle, 21)

    with pytest.raises(RuntimeError):
        owner._advance()

    with pytest.raises(RuntimeError):
        owner._store(owner.record)


@pytest.mark.parametrize("fault", ("before", "after"))
def test_rollback(factory, monkeypatch, fault):
    bundle, owner = prepare(factory)
    advance(bundle, 21)

    session, universe = bundle[:2]
    first = owner.record
    records = owner.records
    history = universe.world["cosmic_history"]
    events = tuple(history)
    original = type(owner)._store

    def fail(self, candidate):
        if fault == "after":
            original(self, candidate)
            assert self.record is candidate
        raise RuntimeError("DECAY_TRANSACTION_FAILURE")

    with monkeypatch.context() as patch:
        patch.setattr(type(owner), "_store", fail)

        with pytest.raises(RuntimeError, match="DECAY_TRANSACTION_FAILURE"):
            session.step()

    assert owner.record is first
    assert owner.records is records
    assert universe.world[KEY] is first.state
    assert universe.world["cosmic_history"] is history
    assert len(history) == len(events)
    assert all(a is b for a, b in zip(history, events))
    assert first.state.free_neutrons == 80
    assert universe.physics["time"].tick == 22
    assert bundle[3].last_tick == 21
    assert not owner._in_progress
    assert session.failure is not None


@pytest.mark.parametrize("fault", ("projection", "event", "missing"))
def test_stale_publication(factory, monkeypatch, fault):
    bundle, owner = prepare(factory)
    advance(bundle, 22)

    session, universe = bundle[:2]
    record = owner.record

    if fault == "projection":
        monkeypatch.setitem(universe.world, KEY, replace(record.state))
    elif fault == "missing":
        monkeypatch.delitem(universe.world, KEY)
    else:
        monkeypatch.setitem(
            universe.world,
            "cosmic_history",
            [
                replace(e) if e is record.event else e
                for e in universe.world["cosmic_history"]
            ],
        )

    reference = session.reference_tick

    with pytest.raises(RuntimeError):
        session.step()

    assert session.reference_tick == reference
    assert universe.physics["time"].tick == 22
    assert owner.record is record
    assert session.failure is not None


@pytest.mark.parametrize("fault", ("projection", "event"))
def test_orphan_publication(factory, monkeypatch, fault):
    bundle, owner = prepare(factory)
    session, universe = bundle[:2]

    if fault == "projection":
        monkeypatch.setitem(universe.world, KEY, object())
    else:
        monkeypatch.setitem(
            universe.world,
            "cosmic_history",
            list(universe.world["cosmic_history"]) + [
                CosmicHistoryEvent(name=EVENT, description="Orphan")
            ],
        )

    with pytest.raises(RuntimeError):
        session.step()

    assert universe.physics["time"].tick == 0
    assert owner.record is None


def test_charged_universe(factory):
    bundle, owner = prepare(
        factory, electrons=3,
        batch=NeutralAtomCounts(lithium7=1),
    )

    advance(bundle, 31)

    state = owner.record.state

    assert state.free_neutrons == 40
    assert state.produced_antineutrinos == 40
    assert state.net_charge_units == 997
    assert state.total_atoms == 1
    assert state.tracked_lepton_number == 3
    assert state.total_nucleons == 1150
