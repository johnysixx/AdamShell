"""Isotope classification must not duplicate nuclear matter."""

import random

import pytest

from dataclasses import FrozenInstanceError, replace, fields

import universe.energy_gate as gate_module

from genesis.day0_live_session import (
    create_day0_live_session,
)

from universe.isotopes import Isotopes

from universe.atoms import Atoms

from universe.primordial_nuclear_population import (
    LightNucleusCounts,
)

from universe.primordial_nucleosynthesis_policy import (
    PrimordialNucleosynthesisPolicy,
)

from universe.primordial_isotope_definitions import (
    PrimordialIsotopeDefinitions,
)


def population_type():

    from universe.primordial_isotope_population import (
        PrimordialIsotopePopulation,
    )

    return PrimordialIsotopePopulation


@pytest.fixture
def factory(monkeypatch):

    old_random = random.getstate()

    monkeypatch.setattr(
        gate_module,
        "PLANCK_ENERGY_THRESHOLD_J",
        268961224.96362746 / 2.0,
    )

    def construct(sparse=False):

        random.seed(100771)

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

        batch = (
            LightNucleusCounts(helium4=1)
            if sparse else
            LightNucleusCounts(
                hydrogen1=100,
                deuterium=10,
                helium4=20,
                lithium7=5,
            )
        )

        automatic = session.enable_automatic_nuclear_evolution(
            protons=1000,
            neutrons=150,
            policy=PrimordialNucleosynthesisPolicy(
                min_ticks_after_particles=2,
                maximum_temperature_ratio=0.4,
                minimum_energy_density_ratio=0.015,
            ),
            batch=batch,
        )

        catalogue = automatic.enable_catalogue()

        for _ in range(11):

            assert session.step().ok

        assert catalogue.record is not None

        return (
            session,
            universe,
            evolution,
            automatic,
            catalogue,
        )

    try:

        yield construct

    finally:

        random.setstate(old_random)


@pytest.fixture
def population(factory):

    bundle = factory()

    return population_type().from_record(
        bundle[4].record
    )


def test_capability_exists():

    cls = population_type()

    assert callable(cls.from_record)

    assert callable(cls.count_for)


def test_exact_population_balance(factory):

    session, universe, evolution, automatic, catalogue = (
        factory()
    )

    result = population_type().from_record(
        catalogue.record
    )

    assert result.nuclear_catalogue is catalogue.record

    assert result.nuclear_population is automatic.record.state

    assert result.initial_population is automatic.initial_population

    assert result.particle_record is evolution.particles.record

    assert result.origin_receipt is universe.physical_origin_receipt

    assert result.physical_tick == 11

    assert result.definition_count == 4

    assert result.total_isotopes == 135

    assert result.stable_isotopes == 135

    assert result.radioactive_isotopes == 0

    assert result.bound_protons == 165

    assert result.bound_neutrons == 70

    assert result.bound_nucleons == 235

    assert result.free_protons == 835

    assert result.free_neutrons == 80

    assert result.free_nucleons == 915

    assert result.total_protons == 1000

    assert result.total_neutrons == 150

    assert result.total_nucleons == 1150

    assert result.neutralization_electrons_required == 165

    assert result.verify_conservation() is None

    assert result.positive_abundance_species == (
        "hydrogen_1",
        "hydrogen_2",
        "helium_4",
        "lithium_7",
    )


@pytest.mark.parametrize(
    "name,nucleus_name,count",
    (
        ("hydrogen_1", "hydrogen_nucleus", 100),
        ("hydrogen_2", "deuterium_nucleus", 10),
        ("helium_4", "helium_nucleus", 20),
        ("lithium_7", "trace_lithium_nucleus", 5),
    ),
)
def test_exact_species_identity(
    population,
    name,
    nucleus_name,
    count,
):

    entry = population.definition_for(name)

    assert entry is population.definitions.definition_for(
        name
    )

    assert entry.nucleus is (
        population.nuclear_catalogue.definition_for(
            nucleus_name
        )
    )

    assert population.count_for(name) == count

    assert population.count_for(name) == (
        population.nuclear_catalogue.count_for(
            nucleus_name
        )
    )

    assert entry.stability == "stable"


def test_zero_abundance_is_not_matter(factory):

    bundle = factory(sparse=True)

    result = population_type().from_record(
        bundle[4].record
    )

    assert result.definition_count == 4

    assert result.total_isotopes == 1

    assert result.positive_abundance_species == (
        "helium_4",
    )

    assert result.count_for("hydrogen_1") == 0

    assert result.count_for("hydrogen_2") == 0

    assert result.count_for("helium_4") == 1

    assert result.count_for("lithium_7") == 0

    assert result.bound_protons == 2

    assert result.bound_neutrons == 2

    assert result.bound_nucleons == 4

    assert result.free_protons == 998

    assert result.free_neutrons == 148

    assert result.free_nucleons == 1146

    assert result.total_nucleons == 1150

    assert result.neutralization_electrons_required == 2

    assert result.verify_conservation() is None


def test_population_has_no_independent_counters(population):

    assert tuple(
        field.name for field in fields(population)
    ) == (
        "nuclear_catalogue",
        "definitions",
    )

    assert population.entries is (
        population.definitions.entries
    )

    with pytest.raises(FrozenInstanceError):

        population.definitions = None

    with pytest.raises(FrozenInstanceError):

        population.nuclear_catalogue = None

    assert population.total_isotopes == 135

    assert population.total_nucleons == 1150


def test_unknown_isotope_is_rejected(population):

    for name in (
        "carbon_14",
        "caesium_133",
        "uranium_238",
        "nonexistent",
    ):

        with pytest.raises(KeyError):

            population.count_for(name)

        with pytest.raises(KeyError):

            population.definition_for(name)


def test_invalid_input_is_rejected(population):

    cls = population_type()

    with pytest.raises(TypeError):

        cls.from_record(None)

    with pytest.raises(TypeError):

        cls(
            nuclear_catalogue=population.nuclear_catalogue,
            definitions={},
        )

    with pytest.raises(TypeError):

        replace(
            population,
            nuclear_catalogue=None,
        )


def test_foreign_definitions_are_rejected(factory):

    first = factory()
    second = factory()

    first_record = first[4].record
    second_record = second[4].record

    assert first_record is not second_record

    assert first_record.origin_receipt is not (
        second_record.origin_receipt
    )

    foreign = PrimordialIsotopeDefinitions.from_record(
        second_record
    )

    with pytest.raises(
        ValueError,
        match="Foreign isotope definition source",
    ):

        population_type()(
            nuclear_catalogue=first_record,
            definitions=foreign,
        )

    correct = PrimordialIsotopeDefinitions.from_record(
        first_record
    )

    candidate = population_type()(
        nuclear_catalogue=first_record,
        definitions=correct,
    )

    assert candidate.definitions is correct

    assert candidate.total_nucleons == 1150


def test_projection_does_not_publish_or_create_matter(factory):

    session, universe, evolution, automatic, catalogue = (
        factory()
    )

    record = catalogue.record

    world = universe.world

    before_world = world.copy()

    history = world["cosmic_history"]

    events = tuple(history)

    cls = population_type()

    first = cls.from_record(record)

    second = cls.from_record(record)

    assert first is not second

    assert first.nuclear_catalogue is record

    assert second.nuclear_catalogue is record

    assert first.nuclear_population is second.nuclear_population

    assert first.total_isotopes == second.total_isotopes == 135

    assert first.total_nucleons == second.total_nucleons == 1150

    assert universe.world is world

    assert world == before_world

    assert world["cosmic_history"] is history

    assert len(history) == 9

    assert all(
        actual is original
        for actual, original in zip(history, events)
    )

    assert "isotopes" not in world

    assert "atoms" not in world

    assert "primordial_isotope_population" not in world

    assert not hasattr(
        universe,
        "primordial_isotope_population",
    )

    assert not any(
        "electron" in key.lower()
        for key in world
        if isinstance(key, str)
    )

    for layer in (Isotopes, Atoms):

        with pytest.raises(RuntimeError):

            layer(universe)

    assert session.step().ok

    assert catalogue.record is record

    assert automatic.record is record.nuclear_record

    assert first.total_nucleons == 1150

    assert tuple(history) == events

    assert session.failure is None
