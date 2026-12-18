"""Exact conservation of free and bound nucleons."""

import random

from dataclasses import FrozenInstanceError, replace

import pytest

import universe.energy_gate as gate_module

from genesis.day0_live_session import (
    create_day0_live_session,
)

from universe.primordial_nucleon_population import (
    PrimordialNucleonPopulation,
)


def model_types():

    from universe.primordial_nuclear_population import (
        LightNucleusCounts,
        NuclearPopulationState,
    )

    return LightNucleusCounts, NuclearPopulationState


@pytest.fixture
def factory(monkeypatch):

    old_random = random.getstate()

    monkeypatch.setattr(
        gate_module,
        "PLANCK_ENERGY_THRESHOLD_J",
        268961224.96362746 / 2.0,
    )

    def construct(protons=1000, neutrons=150):

        random.seed(100764)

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

        owner = evolution.particles

        assert owner.record.physical_tick == 6

        population = PrimordialNucleonPopulation.attach(
            owner,
            protons=protons,
            neutrons=neutrons,
        )

        return session, world, owner, population

    try:

        yield construct

    finally:

        random.setstate(old_random)


@pytest.fixture
def initial(factory):

    Counts, State = model_types()

    session, world, owner, population = factory()

    return State.initial(population)


def assert_conserved(state):

    origin = state.initial_population

    assert state.free_protons >= 0

    assert state.free_neutrons >= 0

    assert (
        state.free_protons
        + state.bound.bound_protons
        == origin.initial_protons
    )

    assert (
        state.free_neutrons
        + state.bound.bound_neutrons
        == origin.initial_neutrons
    )

    assert state.total_protons == origin.initial_protons

    assert state.total_neutrons == origin.initial_neutrons

    assert state.total_nucleons == origin.total_nucleons

    assert (
        state.free_nucleons
        + state.bound_nucleons
        == origin.total_nucleons
    )


def test_initial_balance(factory):

    Counts, State = model_types()

    session, world, owner, population = factory()

    state = State.initial(population)

    assert state.initial_population is population

    assert state.particle_record is owner.record

    assert state.origin_receipt is world.physical_origin_receipt

    assert state.universe_id == world.id

    assert state.bound == Counts()

    assert state.free_protons == 1000

    assert state.free_neutrons == 150

    assert state.free_nucleons == 1150

    assert state.bound_nucleons == 0

    assert_conserved(state)


def test_mixed_allocation(initial):

    Counts, State = model_types()

    batch = Counts(
        hydrogen1=100,
        deuterium=10,
        helium4=20,
        lithium7=5,
    )

    candidate = initial.allocate(batch)

    assert candidate is not initial

    assert candidate.bound == batch

    assert candidate.bound.total_nuclei == 135

    assert candidate.bound.bound_protons == 165

    assert candidate.bound.bound_neutrons == 70

    assert candidate.bound_nucleons == 235

    assert candidate.free_protons == 835

    assert candidate.free_neutrons == 80

    assert candidate.free_nucleons == 915

    assert candidate.total_nucleons == 1150

    assert candidate.initial_population is (
        initial.initial_population
    )

    assert candidate.particle_record is initial.particle_record

    assert initial.bound.total_nuclei == 0

    assert initial.free_protons == 1000

    assert initial.free_neutrons == 150

    assert_conserved(initial)

    assert_conserved(candidate)


def test_successive_allocations(initial):

    Counts, State = model_types()

    first = initial.allocate(
        Counts(helium4=25)
    )

    second = first.allocate(
        Counts(
            hydrogen1=100,
            deuterium=10,
            helium4=5,
        )
    )

    combined = initial.allocate(
        Counts(
            hydrogen1=100,
            deuterium=10,
            helium4=30,
        )
    )

    assert second.bound == combined.bound

    assert second.free_protons == 830

    assert second.free_neutrons == 80

    assert first.bound.helium4 == 25

    assert first.free_protons == 950

    assert first.free_neutrons == 100

    assert_conserved(first)

    assert_conserved(second)


@pytest.mark.parametrize(
    "species,count,message",
    (
        ("hydrogen1", 1001, "Insufficient free protons"),
        ("helium4", 76, "Insufficient free neutrons"),
    ),
)
def test_insufficient_nucleons(
    initial,
    species,
    count,
    message,
):

    Counts, State = model_types()

    batch = Counts(**{species: count})

    with pytest.raises(ValueError, match=message):

        initial.allocate(batch)

    assert initial.free_protons == 1000

    assert initial.free_neutrons == 150

    assert initial.bound.total_nuclei == 0

    assert_conserved(initial)


@pytest.mark.parametrize(
    "species,value,error",
    (
        ("hydrogen1", True, TypeError),
        ("deuterium", -1, ValueError),
        ("helium4", 1.0, TypeError),
        ("lithium7", "1", TypeError),
        ("deuterium", None, TypeError),
        ("helium4", float("inf"), TypeError),
    ),
)
def test_invalid_nucleus_counts(species, value, error):

    Counts, State = model_types()

    with pytest.raises(error):

        Counts(**{species: value})


def test_empty_batch_is_rejected(initial):

    Counts, State = model_types()

    with pytest.raises(
        ValueError,
        match="cannot be empty",
    ):

        initial.allocate(Counts())

    assert_conserved(initial)


def test_untyped_objects_are_rejected(initial):

    Counts, State = model_types()

    with pytest.raises(TypeError):

        State.initial(object())

    with pytest.raises(TypeError):

        initial.allocate(
            {"helium4": 1}
        )

    with pytest.raises(TypeError):

        State(
            initial_population=initial.initial_population,
            bound={"helium4": 1},
        )


def test_direct_overallocation_is_rejected(initial):

    Counts, State = model_types()

    for invalid in (
        Counts(hydrogen1=1001),
        Counts(helium4=76),
    ):

        with pytest.raises(ValueError):

            State(
                initial_population=initial.initial_population,
                bound=invalid,
            )

        with pytest.raises(ValueError):

            replace(initial, bound=invalid)

    assert_conserved(initial)


def test_states_are_immutable(initial):

    Counts, State = model_types()

    candidate = initial.allocate(
        Counts(deuterium=1)
    )

    with pytest.raises(FrozenInstanceError):

        candidate.bound = Counts()

    with pytest.raises(FrozenInstanceError):

        candidate.bound.deuterium = 2

    assert_conserved(candidate)


def test_large_integer_conservation(factory):

    Counts, State = model_types()

    quantity = 10 ** 80 + 17

    session, world, owner, population = factory(
        protons=2 * quantity + 1,
        neutrons=2 * quantity + 3,
    )

    state = State.initial(population)

    candidate = state.allocate(
        Counts(helium4=quantity)
    )

    assert candidate.bound.helium4 == quantity

    assert candidate.bound_nucleons == 4 * quantity

    assert candidate.free_protons == 1

    assert candidate.free_neutrons == 3

    assert type(candidate.total_nucleons) is int

    assert_conserved(candidate)


def test_candidate_calculation_does_not_publish(factory):

    Counts, State = model_types()

    session, world, owner, population = factory()

    before_world = world.world.copy()

    history = world.world["cosmic_history"]

    events = tuple(history)

    record = owner.record

    initial = State.initial(population)

    first = initial.allocate(
        Counts(helium4=1)
    )

    alternative = initial.allocate(
        Counts(deuterium=1)
    )

    assert first is not alternative

    assert first.initial_population is population

    assert alternative.initial_population is population

    assert world.world == before_world

    assert world.world["cosmic_history"] is history

    assert tuple(history) == events

    assert owner.record is record

    assert world.primordial_nucleon_population is population

    assert world.world[
        "primordial_nucleon_population"
    ] is population

    assert "atomic_nuclei" not in world.world

    assert "atoms" not in world.world

    assert session.reference_tick == 6

    assert world.physics["time"].tick == 6

    assert world.spacetime.time_axis.tick == 6

    assert session.failure is None

    assert_conserved(first)

    assert_conserved(alternative)


def test_exact_exhaustion(factory):

    Counts, State = model_types()

    session, world, owner, population = factory(
        protons=2,
        neutrons=2,
    )

    initial = State.initial(population)

    candidate = initial.allocate(
        Counts(helium4=1)
    )

    assert candidate.free_protons == 0

    assert candidate.free_neutrons == 0

    assert candidate.bound_nucleons == 4

    assert candidate.total_nucleons == 4

    with pytest.raises(ValueError):

        candidate.allocate(
            Counts(hydrogen1=1)
        )

    assert_conserved(candidate)
