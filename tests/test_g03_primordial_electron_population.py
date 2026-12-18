"""Explicit electron abundance without premature atoms."""

import random

import pytest

from dataclasses import (
    FrozenInstanceError,
    replace,
    fields,
)

import universe.energy_gate as gate_module

from genesis.day0_live_session import (
    create_day0_live_session,
)

from universe.atoms import Atoms

from universe.particle_objects import ElementaryParticle

from universe.primordial_nuclear_population import (
    LightNucleusCounts,
)

from universe.primordial_nucleosynthesis_policy import (
    PrimordialNucleosynthesisPolicy,
)


def population_type():

    from universe.primordial_electron_population import (
        PrimordialElectronPopulation,
    )

    return PrimordialElectronPopulation


@pytest.fixture
def factory(monkeypatch):

    old_random = random.getstate()

    monkeypatch.setattr(
        gate_module,
        "PLANCK_ENERGY_THRESHOLD_J",
        268961224.96362746 / 2.0,
    )

    def construct():

        random.seed(100773)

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

        assert automatic.initial_population is not None

        assert evolution.particles.record.physical_tick == 6

        return (
            session,
            universe,
            evolution,
            automatic,
            catalogue,
            isotopes,
        )

    try:

        yield construct

    finally:

        random.setstate(old_random)


@pytest.fixture
def population(factory):

    bundle = factory()

    return population_type().from_current_particles(
        bundle[2].particles,
        electrons=1000,
    )


def test_capability_exists():

    cls = population_type()

    assert callable(
        cls.from_current_particles
    )


def test_exact_electron_population(factory):

    bundle = factory()

    session, universe, evolution, automatic, catalogue, isotopes = (
        bundle
    )

    result = population_type().from_current_particles(
        evolution.particles,
        electrons=1000,
    )

    assert result.nucleon_population is (
        automatic.initial_population
    )

    assert result.particle_record is evolution.particles.record

    assert result.origin_receipt is universe.physical_origin_receipt

    assert result.universe_id == universe.id

    assert result.physical_tick == 6

    electron = result.electron_definition

    assert type(electron) is ElementaryParticle

    assert electron is (
        evolution.particles.record.result
        .elementary_particles["electron"]
    )

    assert electron is (
        evolution.particles.process.elementary_particles[
            "electron"
        ]
    )

    assert electron.name == "electron"

    assert electron.family == "lepton"

    assert electron.electric_charge == "-1"

    assert result.initial_electrons == 1000

    assert result.total_electrons == 1000

    assert result.free_electrons == 1000

    assert result.bound_electrons == 0

    assert result.charge_per_electron == -1

    assert result.electron_charge_units == -1000

    assert result.nucleon_population.total_nucleons == 1150

    assert tuple(
        field.name for field in fields(result)
    ) == (
        "nucleon_population",
        "initial_electrons",
    )

    with pytest.raises(FrozenInstanceError):

        result.initial_electrons = 2000


@pytest.mark.parametrize(
    "count",
    (0, 1, 999, 1000, 10 ** 80 + 17),
)
def test_explicit_integer_counts(
    population,
    count,
):

    cls = population_type()

    result = cls(
        nucleon_population=population.nucleon_population,
        initial_electrons=count,
    )

    assert result.total_electrons == count

    assert result.free_electrons == count

    assert result.bound_electrons == 0

    assert result.electron_charge_units == -count

    assert type(result.electron_charge_units) is int

    assert result.electron_definition is (
        population.electron_definition
    )

    assert population.initial_electrons == 1000


@pytest.mark.parametrize(
    "count,error",
    (
        (True, TypeError),
        (-1, ValueError),
        (1.0, TypeError),
        ("1", TypeError),
        (None, TypeError),
    ),
)
def test_invalid_electron_counts(
    population,
    count,
    error,
):

    with pytest.raises(error):

        replace(
            population,
            initial_electrons=count,
        )

    assert population.initial_electrons == 1000


def test_stale_population_source(
    factory,
    monkeypatch,
):

    bundle = factory()

    universe = bundle[1]

    particles = bundle[2].particles

    initial = bundle[3].initial_population

    with monkeypatch.context() as patch:

        patch.setitem(
            universe.world,
            "primordial_nucleon_population",
            object(),
        )

        with pytest.raises(RuntimeError):

            population_type().from_current_particles(
                particles,
                electrons=1000,
            )

    result = population_type().from_current_particles(
        particles,
        electrons=1000,
    )

    assert result.nucleon_population is initial


def test_late_live_initialization_rejected(factory):

    bundle = factory()

    session, universe, evolution, automatic, catalogue, isotopes = (
        bundle
    )

    assert session.step().ok

    assert universe.physics["time"].tick == 7

    with pytest.raises(
        RuntimeError,
        match="particle formation tick",
    ):

        population_type().from_current_particles(
            evolution.particles,
            electrons=1000,
        )

    assert session.failure is None


@pytest.mark.parametrize(
    "fault",
    ("missing", "wrong_charge"),
)
def test_invalid_electron_definition(
    population,
    fault,
):

    record = population.particle_record

    definitions = dict(
        record.result.elementary_particles
    )

    if fault == "missing":

        del definitions["electron"]

    else:

        definitions["electron"] = replace(
            definitions["electron"],
            electric_charge="+1",
        )

    invalid_result = replace(
        record.result,
        elementary_particles=definitions,
    )

    invalid_record = replace(
        record,
        result=invalid_result,
    )

    invalid_nucleons = replace(
        population.nucleon_population,
        particle_record=invalid_record,
    )

    with pytest.raises(
        ValueError,
        match="Invalid canonical electron definition",
    ):

        population_type()(
            nucleon_population=invalid_nucleons,
            initial_electrons=1000,
        )

    assert population.electron_definition.electric_charge == "-1"


def test_invalid_population_input():

    cls = population_type()

    with pytest.raises(TypeError):

        cls(
            nucleon_population=None,
            initial_electrons=1000,
        )

    with pytest.raises(TypeError):

        cls(
            nucleon_population={},
            initial_electrons=1000,
        )


def test_candidates_do_not_publish(factory):

    bundle = factory()

    session, universe, evolution, automatic, catalogue, isotopes = (
        bundle
    )

    world = universe.world

    before_world = world.copy()

    history = world["cosmic_history"]

    events = tuple(history)

    cls = population_type()

    first = cls.from_current_particles(
        evolution.particles,
        electrons=1000,
    )

    second = cls.from_current_particles(
        evolution.particles,
        electrons=1000,
    )

    assert first is not second

    assert first.particle_record is second.particle_record

    assert first.electron_definition is second.electron_definition

    assert world == before_world

    assert universe.world is world

    assert world["cosmic_history"] is history

    assert len(history) == len(events) == 7

    assert all(
        item is original
        for item, original in zip(history, events)
    )

    assert "primordial_electron_population" not in world

    assert not hasattr(
        universe,
        "primordial_electron_population",
    )

    assert "atoms" not in world

    for _ in range(5):

        assert session.step().ok

    assert universe.physics["time"].tick == 11

    assert automatic.record is not None

    assert catalogue.record is not None

    assert isotopes.record is not None

    assert isotopes.record.population.total_isotopes == 135

    assert (
        isotopes.record.population
        .neutralization_electrons_required
        == 165
    )

    assert first.initial_electrons == 1000

    assert first.free_electrons == 1000

    assert first.bound_electrons == 0

    assert first.particle_record is evolution.particles.record

    assert "primordial_electron_population" not in world

    assert "atoms" not in world

    assert len(history) == 10

    with pytest.raises(RuntimeError):

        Atoms(universe)

    assert session.failure is None
