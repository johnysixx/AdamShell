"""Model readiness for primordial nucleosynthesis."""

import random

from dataclasses import FrozenInstanceError, replace

import pytest

import universe.energy_gate as gate_module

from genesis.day0_live_session import (
    create_day0_live_session,
)

from universe.atomic_nuclei import AtomicNuclei

from universe.primordial_nucleon_population import (
    PrimordialNucleonPopulation,
)


def model_types():

    from universe.primordial_nucleosynthesis_policy import (
        PrimordialNucleosynthesisPolicy,
        NucleosynthesisStatus,
    )

    return (
        PrimordialNucleosynthesisPolicy,
        NucleosynthesisStatus,
    )


@pytest.fixture
def factory(monkeypatch):

    old_random = random.getstate()

    monkeypatch.setattr(
        gate_module,
        "PLANCK_ENERGY_THRESHOLD_J",
        268961224.96362746 / 2.0,
    )

    def construct():

        random.seed(100765)

        session = create_day0_live_session(
            capture_birth_energy=True,
            capture_quantum_entropy=True,
            managed_physical_origin=True,
        )

        world = session.universe

        receipt = session.request_physical_origin(
            world.meeting_place
        )

        assert receipt is not None

        evolution = session.enable_primordial_evolution(
            expansion_per_tick=0.5,
            temperature_threshold=0.5,
        )

        for _ in range(6):

            assert session.step().ok

        assert evolution.particles.record.physical_tick == 6

        population = PrimordialNucleonPopulation.attach(
            evolution.particles,
            protons=1000,
            neutrons=150,
        )

        return session, world, evolution, population

    try:

        yield construct

    finally:

        random.setstate(old_random)


def default_policy():

    Policy, Status = model_types()

    return Policy(
        min_ticks_after_particles=2,
        maximum_temperature_ratio=0.4,
        minimum_energy_density_ratio=0.015,
    )


def advance(bundle, target):

    session, world, evolution, population = bundle

    while evolution.cosmology.state.physical_tick < target:

        assert session.step().ok

    assert (
        evolution.cosmology.state.physical_tick
        == world.physics["time"].tick
        == world.spacetime.time_axis.tick
        == target
    )

    return evolution.cosmology.state


def test_policy_exists_and_is_explicit():

    Policy, Status = model_types()

    policy = default_policy()

    assert policy.min_ticks_after_particles == 2

    assert policy.maximum_temperature_ratio == 0.4

    assert policy.minimum_energy_density_ratio == 0.015

    with pytest.raises(TypeError):

        Policy()


def test_complete_readiness_window(factory):

    Policy, Status = model_types()

    bundle = factory()

    session, world, evolution, population = bundle

    policy = default_policy()

    expected = {
        6: Status.WAITING_FOR_PARTICLE_AGE,
        7: Status.WAITING_FOR_PARTICLE_AGE,
        8: Status.TOO_HOT,
        9: Status.TOO_HOT,
        10: Status.TOO_HOT,
        11: Status.READY,
        12: Status.READY,
        13: Status.READY,
        14: Status.READY,
        15: Status.TOO_DILUTE,
        16: Status.TOO_DILUTE,
    }

    for tick, status in expected.items():

        state = advance(bundle, tick)

        decision = policy.evaluate(
            state,
            population,
        )

        assert decision.status is status

        assert decision.ready is (
            status is Status.READY
        )

        assert decision.conditions is state

        assert decision.population is population

        assert decision.physical_tick == tick

        assert decision.ticks_since_particles == tick - 6

        assert decision.origin_receipt is (
            world.physical_origin_receipt
        )

    assert session.failure is None

    assert population.total_nucleons == 1150


def test_exact_boundaries_are_inclusive(factory):

    Policy, Status = model_types()

    bundle = factory()

    population = bundle[3]

    state = advance(bundle, 11)

    policy = Policy(
        min_ticks_after_particles=5,
        maximum_temperature_ratio=state.temperature_ratio,
        minimum_energy_density_ratio=state.energy_density_ratio,
    )

    decision = policy.evaluate(
        state,
        population,
    )

    assert decision.status is Status.READY

    assert decision.ticks_since_particles == 5

    assert policy.evaluate(
        advance(bundle, 12),
        population,
    ).status is Status.TOO_DILUTE


@pytest.mark.parametrize(
    "field,value,error",
    (
        ("min_ticks_after_particles", 0, ValueError),
        ("min_ticks_after_particles", True, TypeError),
        ("min_ticks_after_particles", 1.5, TypeError),
        ("maximum_temperature_ratio", 0.0, ValueError),
        ("maximum_temperature_ratio", 1.0, ValueError),
        ("maximum_temperature_ratio", float("nan"), ValueError),
        ("minimum_energy_density_ratio", 0.0, ValueError),
        ("minimum_energy_density_ratio", float("inf"), ValueError),
        ("minimum_energy_density_ratio", 0.5, ValueError),
    ),
)
def test_invalid_policy(field, value, error):

    Policy, Status = model_types()

    policy = default_policy()

    with pytest.raises(error):

        replace(
            policy,
            **{field: value},
        )


def test_foreign_origin_is_rejected(factory):

    first = factory()
    second = factory()

    assert (
        first[3].origin_receipt
        is not second[3].origin_receipt
    )

    state = advance(second, 11)

    with pytest.raises(
        RuntimeError,
        match="Foreign physical origin",
    ):

        default_policy().evaluate(
            state,
            first[3],
        )


def test_preparticle_conditions_are_rejected(factory):

    bundle = factory()

    population = bundle[3]

    previous = replace(
        population.particle_record.conditions,
        physical_tick=5,
    )

    with pytest.raises(
        RuntimeError,
        match="precede particle formation",
    ):

        default_policy().evaluate(
            previous,
            population,
        )


def test_copied_formation_conditions_are_rejected(factory):

    bundle = factory()

    population = bundle[3]

    copied = replace(
        population.particle_record.conditions
    )

    with pytest.raises(
        RuntimeError,
        match="Noncanonical",
    ):

        default_policy().evaluate(
            copied,
            population,
        )


def test_inconsistent_radiation_conditions_are_rejected(factory):

    bundle = factory()

    population = bundle[3]

    state = advance(bundle, 11)

    invalid = replace(
        state,
        energy_density_ratio=0.5,
    )

    with pytest.raises(
        RuntimeError,
        match="Radiation conditions",
    ):

        default_policy().evaluate(
            invalid,
            population,
        )


def test_evaluation_does_not_publish(factory):

    bundle = factory()

    session, world, evolution, population = bundle

    state = advance(bundle, 11)

    before_world = world.world.copy()

    history = world.world["cosmic_history"]

    events = tuple(history)

    record = evolution.particles.record

    policy = default_policy()

    for _ in range(10):

        assert policy.evaluate(
            state,
            population,
        ).ready

    assert world.world == before_world

    assert world.world["cosmic_history"] is history

    assert tuple(history) == events

    assert evolution.particles.record is record

    assert world.primordial_nucleon_population is population

    assert "atomic_nuclei" not in world.world

    assert "atoms" not in world.world

    assert len(history) == 7

    assert len(world.big_bang.phases) == 6

    assert world.physics["time"].tick == 11

    assert session.failure is None

    with pytest.raises(RuntimeError):

        AtomicNuclei(world)


def test_untyped_inputs_are_rejected(factory):

    bundle = factory()

    state = advance(bundle, 11)

    population = bundle[3]

    policy = default_policy()

    with pytest.raises(TypeError):

        policy.evaluate(
            object(),
            population,
        )

    with pytest.raises(TypeError):

        policy.evaluate(
            state,
            object(),
        )


def test_nuclear_temperature_must_follow_particles(factory):

    bundle = factory()

    population = bundle[3]

    state = advance(bundle, 11)

    policy = replace(
        default_policy(),
        maximum_temperature_ratio=0.5,
    )

    with pytest.raises(
        ValueError,
        match="below particle formation temperature",
    ):

        policy.evaluate(
            state,
            population,
        )


def test_policy_and_decision_are_immutable(factory):

    bundle = factory()

    state = advance(bundle, 11)

    population = bundle[3]

    policy = default_policy()

    decision = policy.evaluate(
        state,
        population,
    )

    with pytest.raises(FrozenInstanceError):

        policy.maximum_temperature_ratio = 0.9

    with pytest.raises(FrozenInstanceError):

        decision.status = None

    assert decision.ready
