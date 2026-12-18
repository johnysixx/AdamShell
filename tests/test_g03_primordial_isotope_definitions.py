"""Primordial isotope definitions preserve nuclear identity."""

import random

import pytest

from dataclasses import FrozenInstanceError, replace

import universe.energy_gate as gate_module

from genesis.day0_live_session import (
    create_day0_live_session,
)

from universe.chemical_objects import Isotope

from universe.isotopes import Isotopes

from universe.atoms import Atoms

from universe.primordial_nuclear_population import (
    LightNucleusCounts,
)

from universe.primordial_nucleosynthesis_policy import (
    PrimordialNucleosynthesisPolicy,
)


def model_types():

    from universe.primordial_isotope_definitions import (
        PrimordialIsotopeDefinition,
        PrimordialIsotopeDefinitions,
    )

    return (
        PrimordialIsotopeDefinition,
        PrimordialIsotopeDefinitions,
    )


@pytest.fixture
def factory(monkeypatch):

    old_random = random.getstate()

    monkeypatch.setattr(
        gate_module,
        "PLANCK_ENERGY_THRESHOLD_J",
        268961224.96362746 / 2.0,
    )

    def construct(sparse=False):

        random.seed(100770)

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
def definitions(factory):

    Entry, Definitions = model_types()

    bundle = factory()

    return Definitions.from_record(
        bundle[4].record
    )


def test_capability_exists():

    Entry, Definitions = model_types()

    assert callable(Definitions.from_record)

    assert callable(Definitions.definition_for)


def test_exact_definitions(factory):

    Entry, Definitions = model_types()

    session, universe, evolution, automatic, catalogue = (
        factory()
    )

    record = catalogue.record

    result = Definitions.from_record(record)

    assert result.nuclear_catalogue is record

    assert result.origin_receipt is universe.physical_origin_receipt

    assert result.physical_tick == 11

    assert result.definition_count == 4

    expected = (
        ("hydrogen_1", "hydrogen_nucleus", 1, 0),
        ("hydrogen_2", "deuterium_nucleus", 1, 1),
        ("helium_4", "helium_nucleus", 2, 2),
        ("lithium_7", "trace_lithium_nucleus", 3, 4),
    )

    assert tuple(
        entry.name for entry in result.entries
    ) == tuple(
        item[0] for item in expected
    )

    for name, nucleus_name, p, n in expected:

        entry = result.definition_for(name)

        assert type(entry.isotope) is Isotope

        assert entry.nucleus is record.definition_for(
            nucleus_name
        )

        assert entry.atomic_number == p

        assert entry.mass_number == p + n

        assert entry.isotope.protons == p

        assert entry.isotope.neutrons == n

        assert entry.stability == "stable"

    assert (
        result.definition_for("hydrogen_1").isotope.element
        is result.definition_for("hydrogen_2").isotope.element
    )

    for name in (
        "carbon_14",
        "caesium_133",
        "uranium_238",
    ):

        with pytest.raises(KeyError):

            result.definition_for(name)

    assert record.total_nuclei == 135

    assert record.population.total_nucleons == 1150


def test_zero_abundance(factory):

    Entry, Definitions = model_types()

    bundle = factory(sparse=True)

    record = bundle[4].record

    result = Definitions.from_record(record)

    assert result.definition_count == 4

    assert record.total_nuclei == 1

    assert record.count_for("helium_nucleus") == 1

    assert record.count_for("hydrogen_nucleus") == 0

    assert record.count_for("deuterium_nucleus") == 0

    assert record.count_for("trace_lithium_nucleus") == 0

    assert record.population.bound_nucleons == 4

    assert record.population.total_nucleons == 1150


def test_no_publication(factory):

    Entry, Definitions = model_types()

    session, universe, evolution, automatic, catalogue = (
        factory()
    )

    record = catalogue.record

    history = universe.world["cosmic_history"]

    events = tuple(history)

    before_world = universe.world.copy()

    first = Definitions.from_record(record)

    second = Definitions.from_record(record)

    assert first.nuclear_catalogue is record

    assert second.nuclear_catalogue is record

    assert universe.world == before_world

    assert universe.world["cosmic_history"] is history

    assert tuple(history) == events

    assert len(history) == 9

    assert catalogue.record is record

    assert automatic.record is record.nuclear_record

    assert "isotopes" not in universe.world

    assert "atoms" not in universe.world

    with pytest.raises(FrozenInstanceError):

        first.entries = ()

    with pytest.raises(FrozenInstanceError):

        first.entries[0].isotope = None

    for layer in (Isotopes, Atoms):

        with pytest.raises(RuntimeError):

            layer(universe)

    assert session.step().ok

    assert catalogue.record is record

    assert session.failure is None


@pytest.mark.parametrize(
    "mass",
    (True, 1.0, 1.5),
)
def test_invalid_mass(definitions, mass):

    entry = definitions.definition_for(
        "hydrogen_1"
    )

    invalid = replace(
        entry.isotope,
        mass_number=mass,
    )

    with pytest.raises(
        TypeError,
        match="mass number must be an integer",
    ):

        replace(
            entry,
            isotope=invalid,
        )


@pytest.mark.parametrize(
    "stability",
    ("radioactive", "unknown"),
)
def test_wrong_stability(definitions, stability):

    entry = definitions.definition_for(
        "lithium_7"
    )

    invalid = replace(
        entry.isotope,
        stability=stability,
    )

    with pytest.raises(
        ValueError,
        match="Invalid primordial isotope stability",
    ):

        replace(
            entry,
            isotope=invalid,
        )


def test_mismatched_composition(definitions):

    entry = definitions.definition_for(
        "helium_4"
    )

    invalid = replace(
        entry.isotope,
        mass_number=3,
    )

    with pytest.raises(
        ValueError,
        match="does not match canonical nucleus",
    ):

        replace(
            entry,
            isotope=invalid,
        )


def test_foreign_nucleus(definitions):

    original = definitions.entries[0]

    foreign = replace(original.nucleus)

    assert foreign is not original.nucleus

    replacement = replace(
        original,
        nucleus=foreign,
    )

    with pytest.raises(
        ValueError,
        match="nucleus identity mismatch",
    ):

        replace(
            definitions,
            entries=(
                replacement,
                *definitions.entries[1:],
            ),
        )


@pytest.mark.parametrize(
    "fault",
    ("missing", "duplicate", "mutable"),
)
def test_invalid_inventory(definitions, fault):

    entries = definitions.entries

    if fault == "missing":

        invalid = entries[:-1]
        error = ValueError

    elif fault == "duplicate":

        invalid = (
            entries[0],
            entries[0],
            entries[2],
            entries[3],
        )

        error = ValueError

    else:

        invalid = list(entries)
        error = TypeError

    with pytest.raises(error):

        replace(
            definitions,
            entries=invalid,
        )


def test_invalid_record():

    Entry, Definitions = model_types()

    with pytest.raises(TypeError):

        Definitions.from_record(None)
