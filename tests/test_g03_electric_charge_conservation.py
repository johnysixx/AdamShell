"""Charge conservation during candidate neutralization."""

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

from universe.primordial_nuclear_population import (
    LightNucleusCounts,
)

from universe.primordial_nucleosynthesis_policy import (
    PrimordialNucleosynthesisPolicy,
)


def model_types():

    from universe.primordial_charge_balance import (
        NeutralAtomCounts,
        PrimordialChargeBalance,
    )

    return NeutralAtomCounts, PrimordialChargeBalance


@pytest.fixture
def factory(monkeypatch):

    old_random = random.getstate()

    monkeypatch.setattr(
        gate_module,
        "PLANCK_ENERGY_THRESHOLD_J",
        268961224.96362746 / 2.0,
    )

    def construct(electrons=1000):

        random.seed(100774)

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

        electron_population = (
            PrimordialElectronPopulation
            .from_current_particles(
                evolution.particles,
                electrons=electrons,
            )
        )

        for _ in range(5):

            assert session.step().ok

        assert universe.physics["time"].tick == 11

        assert isotopes.record is not None

        assert (
            electron_population.nucleon_population
            is automatic.initial_population
        )

        return (
            session,
            universe,
            evolution,
            automatic,
            isotopes,
            electron_population,
        )

    try:

        yield construct

    finally:

        random.setstate(old_random)


def initial_from(bundle):

    Counts, Balance = model_types()

    return Balance.initial(
        bundle[4].record.population,
        bundle[5],
    )


@pytest.fixture
def initial(factory):

    return initial_from(
        factory()
    )


def test_capability_exists():

    Counts, Balance = model_types()

    assert callable(Balance.initial)

    assert callable(Balance.allocate)


@pytest.mark.parametrize(
    "electron_count",
    (
        0,
        1000,
        1200,
        10 ** 80 + 17,
    ),
)
def test_initial_charge(factory, electron_count):

    bundle = factory(
        electrons=electron_count
    )

    state = initial_from(bundle)

    assert state.electrons is bundle[5]

    assert state.isotopes is bundle[4].record.population

    assert state.particle_record is bundle[2].particles.record

    assert state.origin_receipt is (
        bundle[1].physical_origin_receipt
    )

    assert state.physical_tick == 11

    assert state.total_atoms == 0

    assert state.unneutralized_nuclei == 135

    assert state.free_protons == 835

    assert state.free_neutrons == 80

    assert state.free_electrons == electron_count

    assert state.bound_electrons == 0

    assert state.unneutralized_nuclear_charge_units == 165

    assert state.initial_charge_units == (
        1000 - electron_count
    )

    assert state.net_charge_units == (
        1000 - electron_count
    )

    assert type(state.net_charge_units) is int

    assert state.total_electrons == electron_count

    assert state.total_nucleons == 1150

    assert state.verify_conservation() is None


def test_complete_neutralization(initial):

    Counts, Balance = model_types()

    result = initial.allocate(
        Counts(
            hydrogen1=100,
            deuterium=10,
            helium4=20,
            lithium7=5,
        )
    )

    assert result is not initial

    assert result.isotopes is initial.isotopes

    assert result.electrons is initial.electrons

    assert result.total_atoms == 135

    assert result.unneutralized_nuclei == 0

    assert result.neutral_atom_protons == 165

    assert result.bound_electrons == 165

    assert result.free_electrons == 835

    assert result.total_electrons == 1000

    assert result.free_protons == 835

    assert result.free_neutrons == 80

    assert result.unneutralized_nuclear_charge_units == 0

    assert result.neutral_atom_charge_units == 0

    assert result.initial_charge_units == 0

    assert result.net_charge_units == 0

    assert result.total_nucleons == 1150

    assert result.verify_conservation() is None

    assert initial.total_atoms == 0

    assert initial.free_electrons == 1000


def test_successive_neutralization(initial):

    Counts, Balance = model_types()

    first = initial.allocate(
        Counts(helium4=10)
    )

    second = first.allocate(
        Counts(
            hydrogen1=25,
            helium4=5,
            deuterium=2,
        )
    )

    assert first.total_atoms == 10

    assert first.bound_electrons == 20

    assert first.free_electrons == 980

    assert second.total_atoms == 42

    assert second.bound_electrons == 57

    assert second.free_electrons == 943

    assert second.unneutralized_nuclei == 93

    assert second.unneutralized_nuclear_charge_units == 108

    assert second.atom_count_for("helium_4") == 15

    assert second.unneutralized_count_for("helium_4") == 5

    assert second.net_charge_units == first.net_charge_units

    assert second.net_charge_units == initial.net_charge_units

    assert second.total_electrons == 1000

    assert second.total_nucleons == 1150

    assert initial.total_atoms == 0

    assert first.total_atoms == 10

    assert second.verify_conservation() is None


def test_electron_exhaustion(factory):

    Counts, Balance = model_types()

    initial = initial_from(
        factory(electrons=3)
    )

    result = initial.allocate(
        Counts(lithium7=1)
    )

    assert result.free_electrons == 0

    assert result.bound_electrons == 3

    assert result.total_electrons == 3

    assert result.net_charge_units == 997

    assert result.initial_charge_units == 997

    assert result.total_atoms == 1

    with pytest.raises(
        ValueError,
        match="Insufficient free electrons",
    ):

        result.allocate(
            Counts(hydrogen1=1)
        )

    assert result.total_atoms == 1

    assert initial.free_electrons == 3

    assert initial.bound_electrons == 0


def test_isotope_exhaustion(initial):

    Counts, Balance = model_types()

    result = initial.allocate(
        Counts(helium4=20)
    )

    assert result.unneutralized_count_for("helium_4") == 0

    with pytest.raises(
        ValueError,
        match="Insufficient isotope abundance",
    ):

        result.allocate(
            Counts(helium4=1)
        )

    assert result.atom_count_for("helium_4") == 20

    assert result.bound_electrons == 40

    assert result.free_electrons == 960

    assert result.net_charge_units == 0


def test_empty_allocation_rejected(initial):

    Counts, Balance = model_types()

    with pytest.raises(
        ValueError,
        match="cannot be empty",
    ):

        initial.allocate(Counts())

    assert initial.total_atoms == 0


@pytest.mark.parametrize(
    "value,error",
    (
        (True, TypeError),
        (-1, ValueError),
        (1.0, TypeError),
        ("1", TypeError),
    ),
)
def test_invalid_atom_counts(value, error):

    Counts, Balance = model_types()

    with pytest.raises(error):

        Counts(hydrogen1=value)


def test_foreign_population_rejected(factory):

    Counts, Balance = model_types()

    first = factory()
    second = factory()

    assert (
        first[5].origin_receipt
        is not second[5].origin_receipt
    )

    with pytest.raises(
        ValueError,
        match="Foreign electron population source",
    ):

        Balance.initial(
            first[4].record.population,
            second[5],
        )


def test_immutable_balance(initial):

    Counts, Balance = model_types()

    result = initial.allocate(
        Counts(hydrogen1=1)
    )

    with pytest.raises(FrozenInstanceError):

        result.neutralized = Counts()

    with pytest.raises(FrozenInstanceError):

        result.neutralized.hydrogen1 = 2

    with pytest.raises(FrozenInstanceError):

        result.electrons.initial_electrons = 0

    assert result.total_atoms == 1

    assert result.total_electrons == 1000


def test_candidate_does_not_publish(factory):

    Counts, Balance = model_types()

    bundle = factory()

    session, universe, evolution, automatic, isotopes, electrons = (
        bundle
    )

    world = universe.world

    before = world.copy()

    history = world["cosmic_history"]

    events = tuple(history)

    record = isotopes.record

    initial = initial_from(bundle)

    result = initial.allocate(
        Counts(
            hydrogen1=100,
            deuterium=10,
            helium4=20,
            lithium7=5,
        )
    )

    assert result.total_atoms == 135

    assert result.net_charge_units == 0

    assert result.total_nucleons == 1150

    assert world == before

    assert universe.world is world

    assert world["cosmic_history"] is history

    assert len(history) == len(events) == 10

    assert all(
        item is original
        for item, original in zip(history, events)
    )

    assert isotopes.record is record

    assert "atoms" not in world

    assert "primordial_electron_population" not in world

    assert "primordial_charge_balance" not in world

    with pytest.raises(RuntimeError):

        Atoms(universe)

    assert session.step().ok

    assert universe.physics["time"].tick == 12

    assert isotopes.record is record

    assert tuple(history) == events

    assert session.failure is None


def test_direct_overallocation_rejected(initial):

    Counts, Balance = model_types()

    with pytest.raises(
        ValueError,
        match="Insufficient isotope abundance",
    ):

        replace(
            initial,
            neutralized=Counts(hydrogen1=101),
        )

    scarce = replace(
        initial.electrons,
        initial_electrons=1,
    )

    with pytest.raises(
        ValueError,
        match="Insufficient free electrons",
    ):

        Balance(
            isotopes=initial.isotopes,
            electrons=scarce,
            neutralized=Counts(helium4=1),
        )


def test_untyped_input_rejected(initial):

    Counts, Balance = model_types()

    with pytest.raises(TypeError):

        initial.allocate({"hydrogen1": 1})

    with pytest.raises(TypeError):

        initial.allocate(
            LightNucleusCounts(hydrogen1=1)
        )

    with pytest.raises(TypeError):

        replace(
            initial,
            isotopes=None,
        )

    with pytest.raises(TypeError):

        replace(
            initial,
            electrons=None,
        )

    with pytest.raises(TypeError):

        replace(
            initial,
            neutralized={},
        )

    with pytest.raises(KeyError):

        initial.atom_count_for("carbon_14")
