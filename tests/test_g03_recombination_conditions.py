"""Recombination readiness and conserved candidate allocation."""

import random

import pytest

from dataclasses import FrozenInstanceError, replace

import universe.energy_gate as gate_module

from genesis.day0_live_session import (
    create_day0_live_session,
)

from universe.atoms import Atoms

from universe.primordial_electron_population import (
    PrimordialElectronPopulation,
)

from universe.primordial_charge_balance import (
    NeutralAtomCounts,
    PrimordialChargeBalance,
)

from universe.primordial_nuclear_population import (
    LightNucleusCounts,
)

from universe.primordial_nucleosynthesis_policy import (
    PrimordialNucleosynthesisPolicy,
)


FULL = NeutralAtomCounts(
    hydrogen1=100,
    deuterium=10,
    helium4=20,
    lithium7=5,
)


def model_types():

    from universe.primordial_recombination_policy import (
        PrimordialRecombinationPolicy,
        RecombinationStatus,
    )

    return PrimordialRecombinationPolicy, RecombinationStatus


def policy(delay=3, threshold=0.30):

    Policy, Status = model_types()

    return Policy(
        min_ticks_after_isotopes=delay,
        maximum_temperature_ratio=threshold,
    )


@pytest.fixture
def factory(monkeypatch):

    old_random = random.getstate()

    monkeypatch.setattr(
        gate_module,
        "PLANCK_ENERGY_THRESHOLD_J",
        268961224.96362746 / 2.0,
    )

    def construct(electrons=1000):

        random.seed(100775)

        session = create_day0_live_session(
            capture_birth_energy=True,
            capture_quantum_entropy=True,
            managed_physical_origin=True,
        )

        universe = session.universe

        receipt = session.request_physical_origin(
            universe.meeting_place
        )

        assert receipt is not None

        evolution = session.enable_primordial_evolution(
            expansion_per_tick=0.5,
            temperature_threshold=0.5,
        )

        automatic = session.enable_automatic_nuclear_evolution(
            protons=1000,
            neutrons=150,
            policy=PrimordialNucleosynthesisPolicy(
                min_ticks_after_particles=2,
                maximum_temperature_ratio=0.4,
                minimum_energy_density_ratio=0.015,
            ),
            batch=LightNucleusCounts(
                hydrogen1=100,
                deuterium=10,
                helium4=20,
                lithium7=5,
            ),
        )

        catalogue = automatic.enable_catalogue()
        isotopes = catalogue.enable_isotopes()

        for _ in range(6):

            assert session.step().ok

        particle_conditions = evolution.cosmology.state

        electron_population = (
            PrimordialElectronPopulation.from_current_particles(
                evolution.particles,
                electrons=electrons,
            )
        )

        for _ in range(5):

            assert session.step().ok

        assert isotopes.record.physical_tick == 11

        balance = PrimordialChargeBalance.initial(
            isotopes.record.population,
            electron_population,
        )

        return (
            session,
            universe,
            evolution,
            isotopes,
            balance,
            particle_conditions,
        )

    try:

        yield construct

    finally:

        random.setstate(old_random)


def advance(bundle, target):

    session, universe, evolution, isotopes, balance, earlier = (
        bundle
    )

    while evolution.cosmology.state.physical_tick < target:

        assert session.step().ok

    assert (
        evolution.cosmology.state.physical_tick
        == universe.physics["time"].tick
        == universe.spacetime.time_axis.tick
        == target
    )

    return evolution.cosmology.state


def test_capability_exists():

    Policy, Status = model_types()

    assert callable(Policy.evaluate)


def test_recombination_timeline(factory):

    Policy, Status = model_types()

    bundle = factory()

    balance = bundle[4]

    rules = policy()

    for tick in range(11, 21):

        conditions = advance(bundle, tick)

        decision = rules.evaluate(
            conditions, balance, FULL
        )

        expected = (
            Status.WAITING_TIME
            if tick < 14
            else Status.WAITING_COOLING
        )

        assert decision.status is expected

        assert not decision.ready

        assert decision.candidate is None

        assert decision.conditions is conditions

        assert decision.balance is balance

        assert balance.total_atoms == 0

    conditions = advance(bundle, 21)

    decision = rules.evaluate(
        conditions, balance, FULL
    )

    assert decision.status is Status.READY

    assert decision.ready

    assert decision.physical_tick == 21

    assert decision.origin_receipt is balance.origin_receipt

    result = decision.candidate

    assert result.total_atoms == 135

    assert result.bound_electrons == 165

    assert result.free_electrons == 835

    assert result.total_electrons == 1000

    assert result.total_nucleons == 1150

    assert result.net_charge_units == 0

    assert result.unneutralized_nuclei == 0

    assert result.verify_conservation() is None

    assert balance.total_atoms == 0

    with pytest.raises(FrozenInstanceError):

        decision.status = Status.WAITING_TIME


def test_minimum_delay(factory):

    Policy, Status = model_types()

    bundle = factory()

    balance = bundle[4]

    rules = policy(
        delay=4,
        threshold=0.39,
    )

    conditions = advance(bundle, 14)

    assert conditions.temperature_ratio < 0.39

    decision = rules.evaluate(
        conditions, balance, FULL
    )

    assert decision.status is Status.WAITING_TIME

    conditions = advance(bundle, 15)

    decision = rules.evaluate(
        conditions, balance, FULL
    )

    assert decision.ready


def test_exact_temperature_boundary(factory):

    Policy, Status = model_types()

    bundle = factory()

    conditions = advance(bundle, 21)

    threshold = conditions.temperature_ratio

    rules = policy(
        threshold=threshold
    )

    assert rules.evaluate(
        conditions, bundle[4], FULL
    ).ready

    colder = policy(
        threshold=threshold - 0.000001
    )

    assert colder.evaluate(
        conditions, bundle[4], FULL
    ).status is Status.WAITING_COOLING


@pytest.mark.parametrize(
    "delay,threshold,error",
    (
        (True, 0.3, TypeError),
        (1.5, 0.3, TypeError),
        (0, 0.3, ValueError),
        (-1, 0.3, ValueError),
        (3, True, TypeError),
        (3, 0.0, ValueError),
        (3, 1.0, ValueError),
        (3, float("nan"), ValueError),
    ),
)
def test_invalid_configuration(delay, threshold, error):

    with pytest.raises(error):

        policy(delay, threshold)


def test_foreign_origin(factory):

    first = factory()
    second = factory()

    conditions = advance(second, 21)

    assert conditions.origin_receipt is not (
        first[4].origin_receipt
    )

    with pytest.raises(
        ValueError,
        match="Foreign recombination origin",
    ):

        policy().evaluate(
            conditions, first[4], FULL
        )


def test_conditions_before_isotopes(factory):

    bundle = factory()

    with pytest.raises(
        ValueError,
        match="precede isotope formation",
    ):

        policy().evaluate(
            bundle[5], bundle[4], FULL
        )


@pytest.mark.parametrize(
    "electrons",
    (0, 164),
)
def test_insufficient_electrons(factory, electrons):

    Policy, Status = model_types()

    bundle = factory(
        electrons=electrons
    )

    conditions = advance(bundle, 21)

    balance = bundle[4]

    decision = policy().evaluate(
        conditions, balance, FULL
    )

    assert decision.status is Status.INSUFFICIENT_ELECTRONS

    assert decision.candidate is None

    assert balance.free_electrons == electrons

    assert balance.total_atoms == 0


def test_insufficient_isotopes(factory):

    Policy, Status = model_types()

    bundle = factory()

    conditions = advance(bundle, 21)

    decision = policy().evaluate(
        conditions,
        bundle[4],
        NeutralAtomCounts(hydrogen1=101),
    )

    assert decision.status is Status.INSUFFICIENT_ISOTOPES

    assert decision.candidate is None


def test_empty_and_untyped_inputs(factory):

    bundle = factory()

    conditions = advance(bundle, 21)

    balance = bundle[4]

    rules = policy()

    with pytest.raises(ValueError):

        rules.evaluate(
            conditions,
            balance,
            NeutralAtomCounts(),
        )

    for arguments in (
        (None, balance, FULL),
        (conditions, None, FULL),
        (conditions, balance, {"hydrogen1": 1}),
    ):

        with pytest.raises(TypeError):

            rules.evaluate(*arguments)


def test_partial_charged_recombination(factory):

    Policy, Status = model_types()

    bundle = factory(electrons=3)

    conditions = advance(bundle, 21)

    balance = bundle[4]

    rules = policy()

    first = rules.evaluate(
        conditions,
        balance,
        NeutralAtomCounts(lithium7=1),
    )

    assert first.ready

    candidate = first.candidate

    assert candidate.total_atoms == 1

    assert candidate.free_electrons == 0

    assert candidate.bound_electrons == 3

    assert candidate.net_charge_units == 997

    assert candidate.total_nucleons == 1150

    second = rules.evaluate(
        conditions,
        candidate,
        NeutralAtomCounts(hydrogen1=1),
    )

    assert second.status is Status.INSUFFICIENT_ELECTRONS

    assert second.candidate is None

    assert balance.free_electrons == 3

    assert balance.total_atoms == 0


def test_pure_candidate_no_publication(factory):

    bundle = factory()

    session, universe, evolution, isotopes, balance, earlier = (
        bundle
    )

    conditions = advance(bundle, 21)

    world = universe.world

    before = world.copy()

    history = world["cosmic_history"]

    events = tuple(history)

    source = isotopes.record

    reference = session.reference_tick

    rules = policy()

    first = rules.evaluate(
        conditions, balance, FULL
    )

    second = rules.evaluate(
        conditions, balance, FULL
    )

    assert first.ready and second.ready

    assert first.candidate is not second.candidate

    assert first.candidate.isotopes is balance.isotopes

    assert second.candidate.electrons is balance.electrons

    assert first.candidate.total_atoms == 135

    assert world == before

    assert universe.world is world

    assert world["cosmic_history"] is history

    assert tuple(history) == events

    assert len(history) == 10

    assert session.reference_tick == reference

    assert evolution.cosmology.state is conditions

    assert isotopes.record is source

    assert "atoms" not in world

    assert "primordial_electron_population" not in world

    assert "primordial_charge_balance" not in world

    with pytest.raises(RuntimeError):

        Atoms(universe)

    advance(bundle, 22)

    assert session.failure is None

    assert isotopes.record is source

    assert tuple(history) == events

    assert "atoms" not in world
