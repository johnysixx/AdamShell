import pytest
from dataclasses import replace

from test_g03_automatic_recombination import factory, advance
from universe.free_neutron_decay import FreeNeutronDecayState


def policy(half=10):
    from universe.free_neutron_decay_policy import FreeNeutronDecayPolicy
    return FreeNeutronDecayPolicy(half_life_ticks=half)


def prepared(factory):
    bundle = factory()
    advance(bundle, 21)
    return bundle, FreeNeutronDecayState(bundle[6].record)


def evaluate(rules, bundle, state, tick):
    advance(bundle, tick)
    return rules.evaluate(bundle[2].cosmology.state, state)


def test_capability_exists():
    assert callable(policy().evaluate)


def test_half_life_timeline(factory):
    bundle, state = prepared(factory)
    rules = policy()

    for tick, remaining in (
        (21, 80), (26, 60), (31, 40),
        (41, 20), (51, 10), (61, 5),
    ):
        decision = evaluate(rules, bundle, state, tick)
        result = decision.after

        assert decision.physical_tick == tick
        assert result.free_neutrons == remaining
        assert result.decayed_neutrons == 80 - remaining
        assert result.total_nucleons == 1150
        assert result.net_charge_units == 0
        assert result.tracked_lepton_number == 1000
        assert result.total_atoms == 135

    assert state.free_neutrons == 80


def test_incremental_and_idempotent(factory):
    bundle, state = prepared(factory)
    rules = policy()

    first = evaluate(rules, bundle, state, 31)
    second = evaluate(rules, bundle, first.after, 41)

    assert first.new_decays == 40
    assert second.new_decays == 20
    assert second.after.decayed_neutrons == 60

    repeated = evaluate(rules, bundle, second.after, 41)

    assert repeated.new_decays == 0
    assert repeated.after is second.after

    direct = evaluate(rules, bundle, state, 41)
    assert direct.after.decayed_neutrons == second.after.decayed_neutrons


@pytest.mark.parametrize("value,error", (
    (True, TypeError),
    (1.5, TypeError),
    (0, ValueError),
    (-1, ValueError),
))
def test_invalid_half_life(value, error):
    with pytest.raises(error):
        policy(value)


def test_foreign_origin(factory):
    first, state = prepared(factory)
    second, other = prepared(factory)

    with pytest.raises(ValueError, match="Foreign decay origin"):
        policy().evaluate(second[2].cosmology.state, state)


def test_conditions_before_recombination(factory):
    bundle = factory()
    advance(bundle, 20)
    earlier = bundle[2].cosmology.state

    advance(bundle, 21)
    state = FreeNeutronDecayState(bundle[6].record)

    with pytest.raises(ValueError, match="precede recombination"):
        policy().evaluate(earlier, state)


def test_forged_initial_conditions(factory):
    bundle, state = prepared(factory)
    conditions = replace(bundle[2].cosmology.state)

    with pytest.raises(ValueError, match="identity mismatch"):
        policy().evaluate(conditions, state)


def test_state_ahead_of_time(factory):
    bundle, state = prepared(factory)
    future = state.decay(40)

    with pytest.raises(ValueError, match="ahead"):
        policy().evaluate(bundle[2].cosmology.state, future)


def test_exact_large_population():
    rules = policy()
    count = 2 ** 1000

    assert rules.remaining(count, 0) == count
    assert rules.remaining(count, 5) == 3 * count // 4
    assert rules.remaining(count, 10) == count // 2
    assert rules.remaining(count, 20) == count // 4
    assert rules.remaining(count, 10 ** 80) == 0
    assert rules.remaining(0, 100) == 0
    assert rules.remaining(80, 100) == 0

    for args, error in (
        ((True, 1), TypeError),
        ((80, 1.5), TypeError),
        ((-1, 0), ValueError),
        ((80, -1), ValueError),
    ):
        with pytest.raises(error):
            rules.remaining(*args)


def test_no_live_publication(factory):
    bundle, state = prepared(factory)
    advance(bundle, 31)

    session, universe, evolution = bundle[:3]
    world = universe.world
    before = world.copy()
    history = world["cosmic_history"]
    events = tuple(history)
    reference = session.reference_tick

    decision = policy().evaluate(evolution.cosmology.state, state)

    assert decision.new_decays == 40
    assert decision.after.produced_antineutrinos == 40
    assert world == before
    assert tuple(history) == events
    assert world["cosmic_history"] is history
    assert world["atoms"] is state.source
    assert session.reference_tick == reference
    assert bundle[6].record is state.recombination_record
    assert state.source.free_neutrons == 80
    assert "radioactive_decay" not in world
    assert "atomic_time" not in world
