import pytest
from dataclasses import FrozenInstanceError, replace

from test_g03_automatic_recombination import factory, advance
from universe.primordial_charge_balance import NeutralAtomCounts


def model():
    from universe.free_neutron_decay import FreeNeutronDecayState
    return FreeNeutronDecayState


@pytest.fixture
def initial(factory):
    bundle = factory()
    advance(bundle, 21)
    return model()(bundle[6].record)


def test_capability_exists():
    assert callable(model().decay)


def test_initial_state(initial):
    assert initial.free_neutrons == 80
    assert initial.free_protons == 835
    assert initial.free_electrons == 835
    assert initial.total_protons == 1000
    assert initial.total_neutrons == 150
    assert initial.total_electrons == 1000
    assert initial.total_nucleons == 1150
    assert initial.total_atoms == 135
    assert initial.produced_antineutrinos == 0
    assert initial.net_charge_units == 0


@pytest.mark.parametrize("count", (1, 40, 80))
def test_decay_conservation(initial, count):
    result = initial.decay(count)

    assert result.free_neutrons == 80 - count
    assert result.free_protons == 835 + count
    assert result.free_electrons == 835 + count
    assert result.total_protons == 1000 + count
    assert result.total_neutrons == 150 - count
    assert result.total_electrons == 1000 + count
    assert result.produced_antineutrinos == count

    assert result.total_nucleons == 1150
    assert result.total_atoms == 135
    assert result.bound_electrons == 165
    assert result.net_charge_units == 0
    assert result.tracked_lepton_number == 1000

    assert result.antineutrino_definition.name == "electron_antineutrino"
    assert result.antineutrino_definition.electric_charge == "0"

    assert result.source is initial.source
    assert result.origin_receipt is initial.origin_receipt
    assert initial.free_neutrons == 80
    assert result.verify_conservation() is None


@pytest.mark.parametrize("count,error", (
    (True, TypeError),
    (1.5, TypeError),
    (-1, ValueError),
    (0, ValueError),
))
def test_invalid_decay(initial, count, error):
    with pytest.raises(error):
        initial.decay(count)


def test_successive_decay(initial):
    first = initial.decay(30)
    second = first.decay(50)

    assert first.free_neutrons == 50
    assert second.free_neutrons == 0
    assert second.produced_antineutrinos == 80
    assert second.total_electrons == 1080
    assert initial.free_neutrons == 80


def test_overallocation(initial):
    with pytest.raises(ValueError):
        initial.decay(81)
    with pytest.raises(ValueError):
        initial.decay(80).decay(1)
    with pytest.raises(ValueError):
        replace(initial, decayed_neutrons=81)


def test_immutable_state(initial):
    result = initial.decay(1)
    with pytest.raises(FrozenInstanceError):
        result.decayed_neutrons = 50


def test_charged_initial_universe(factory):
    bundle = factory(
        electrons=3,
        batch=NeutralAtomCounts(lithium7=1),
    )
    advance(bundle, 21)

    state = model()(bundle[6].record)
    result = state.decay(1)

    assert result.net_charge_units == state.net_charge_units == 997
    assert result.total_atoms == 1
    assert result.total_nucleons == 1150
    assert result.tracked_lepton_number == 3


def test_no_live_publication(factory):
    bundle = factory()
    advance(bundle, 21)

    universe = bundle[1]
    owner = bundle[6]
    record = owner.record
    world = universe.world
    before = world.copy()
    history = world["cosmic_history"]
    events = tuple(history)

    result = model()(record).decay(80)

    assert result.free_neutrons == 0
    assert world == before
    assert universe.world is world
    assert world["cosmic_history"] is history
    assert tuple(history) == events
    assert owner.record is record
    assert record.state.free_neutrons == 80
    assert "radioactive_decay" not in world
    assert "atomic_time" not in world

    advance(bundle, 22)
    assert owner.record is record
    assert record.state.free_neutrons == 80
