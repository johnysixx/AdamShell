"""Canonical automatic initial electron publication."""

import random

import pytest

from dataclasses import replace

import universe.energy_gate as gate_module

from genesis.day0_live_session import (
    create_day0_live_session,
)

from genesis.automatic_nuclear_evolution import (
    AutomaticNuclearEvolution,
)

from universe.atoms import Atoms

from universe.primordial_electron_population import (
    PrimordialElectronPopulation,
)

from universe.primordial_charge_balance import (
    PrimordialChargeBalance,
)

from universe.primordial_nuclear_population import (
    LightNucleusCounts,
)

from universe.primordial_nucleosynthesis_policy import (
    PrimordialNucleosynthesisPolicy,
)


KEY = "primordial_electron_population"

NUCLEONS = "primordial_nucleon_population"

FORMATION = "primordial_nuclear_formation"


@pytest.fixture
def factory(monkeypatch):

    old_random = random.getstate()

    monkeypatch.setattr(
        gate_module,
        "PLANCK_ENERGY_THRESHOLD_J",
        268961224.96362746 / 2.0,
    )

    def construct(electrons=None):

        random.seed(100776)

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

        if electrons is not None:

            assert automatic.enable_electrons(
                electrons=electrons
            ) is automatic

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


def advance(bundle, target):

    session, universe, evolution, automatic, catalogue, isotopes = (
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


def assert_electrons_absent(bundle):

    universe = bundle[1]
    automatic = bundle[3]

    assert automatic.electron_population is None

    assert KEY not in universe.world

    assert not hasattr(universe, KEY)


def test_capability_exists():

    assert callable(
        getattr(
            AutomaticNuclearEvolution,
            "enable_electrons",
            None,
        )
    )


@pytest.mark.parametrize(
    "electron_count",
    (0, 1000, 1200),
)
def test_automatic_electron_timeline(factory, electron_count):

    bundle = factory(electrons=electron_count)

    session, universe, evolution, automatic, catalogue, isotopes = (
        bundle
    )

    assert automatic.configured_electron_count == electron_count

    assert automatic.enable_electrons(
        electrons=electron_count
    ) is automatic

    for tick in range(6):

        advance(bundle, tick)

        assert_electrons_absent(bundle)

        assert automatic.initial_population is None

    advance(bundle, 6)

    population = automatic.electron_population

    assert type(population) is PrimordialElectronPopulation

    assert universe.world[KEY] is population

    assert getattr(universe, KEY) is population

    assert population.nucleon_population is (
        automatic.initial_population
    )

    assert population.particle_record is evolution.particles.record

    assert population.origin_receipt is (
        universe.physical_origin_receipt
    )

    assert population.electron_definition is (
        evolution.particles.process.elementary_particles["electron"]
    )

    assert population.physical_tick == 6

    assert population.initial_electrons == electron_count

    assert population.free_electrons == electron_count

    assert population.bound_electrons == 0

    assert population.electron_charge_units == -electron_count

    assert automatic.last_tick == 6

    assert len(universe.world["cosmic_history"]) == 7

    assert automatic.record is None

    advance(bundle, 11)

    assert isotopes.record is not None

    balance = PrimordialChargeBalance.initial(
        isotopes.record.population,
        population,
    )

    assert balance.electrons is population

    assert balance.net_charge_units == 1000 - electron_count

    assert balance.total_nucleons == 1150

    assert balance.total_electrons == electron_count

    assert balance.total_atoms == 0

    assert balance.verify_conservation() is None

    history = universe.world["cosmic_history"]

    events = tuple(history)

    assert len(history) == 10

    for tick in range(12, 24):

        advance(bundle, tick)

        assert automatic.electron_population is population

        assert universe.world[KEY] is population

        assert getattr(universe, KEY) is population

        assert population.free_electrons == electron_count

        assert len(history) == len(events)

        assert all(
            item is original
            for item, original in zip(history, events)
        )

        assert "atoms" not in universe.world

        assert "primordial_charge_balance" not in universe.world

    assert automatic.enable_electrons(
        electrons=electron_count
    ) is automatic

    with pytest.raises(RuntimeError):

        Atoms(universe)

    assert session.failure is None


@pytest.mark.parametrize(
    "count,error",
    (
        (True, TypeError),
        (-1, ValueError),
        (1.0, TypeError),
        ("1", TypeError),
    ),
)
def test_invalid_configuration(factory, count, error):

    bundle = factory()

    automatic = bundle[3]

    with pytest.raises(error):

        automatic.enable_electrons(electrons=count)

    assert automatic.configured_electron_count is None

    assert_electrons_absent(bundle)

    assert automatic.enable_electrons(
        electrons=1000
    ) is automatic


def test_late_configuration_rejected(factory):

    bundle = factory()

    advance(bundle, 1)

    automatic = bundle[3]

    with pytest.raises(
        RuntimeError,
        match="physical zero",
    ):

        automatic.enable_electrons(electrons=1000)

    assert automatic.configured_electron_count is None

    assert_electrons_absent(bundle)


def test_configuration_cannot_be_replaced(factory):

    bundle = factory(electrons=1000)

    automatic = bundle[3]

    with pytest.raises(
        ValueError,
        match="cannot be replaced",
    ):

        automatic.enable_electrons(electrons=1200)

    advance(bundle, 6)

    population = automatic.electron_population

    with pytest.raises(ValueError):

        automatic.enable_electrons(electrons=1200)

    assert population.initial_electrons == 1000

    assert automatic.electron_population is population


def test_direct_publication_denied(factory):

    bundle = factory(electrons=1000)

    automatic = bundle[3]

    with pytest.raises(RuntimeError):

        automatic._publish_electrons()

    assert_electrons_absent(bundle)

    advance(bundle, 6)

    population = automatic.electron_population

    with pytest.raises(RuntimeError):

        automatic._publish_electrons()

    assert automatic.electron_population is population

    assert bundle[0].failure is None


@pytest.mark.parametrize(
    "fault",
    ("before_publication", "after_publication"),
)
def test_shared_initialization_rollback(
    factory,
    monkeypatch,
    fault,
):

    bundle = factory(electrons=1000)

    session, universe, evolution, automatic, catalogue, isotopes = (
        bundle
    )

    advance(bundle, 5)

    world = universe.world

    history = world["cosmic_history"]

    events = tuple(history)

    cls = type(automatic)

    original = cls._publish_electrons

    marker = "G03_ELECTRON_INITIALIZATION_FAILURE"

    def fail(self):

        assert self.initial_population is not None

        assert self.formation is not None

        if fault == "after_publication":

            population = original(self)

            assert world[KEY] is population

            assert getattr(universe, KEY) is population

            assert self.electron_population is population

        raise RuntimeError(marker)

    with monkeypatch.context() as patch:

        patch.setattr(
            cls,
            "_publish_electrons",
            fail,
        )

        with pytest.raises(
            RuntimeError,
            match=marker,
        ):

            session.step()

    assert_electrons_absent(bundle)

    assert automatic.configured_electron_count == 1000

    assert automatic.initial_population is None

    assert automatic.formation is None

    assert automatic.record is None

    assert catalogue.record is None

    assert isotopes.record is None

    assert not hasattr(universe, NUCLEONS)

    assert not hasattr(universe, FORMATION)

    assert NUCLEONS not in world

    assert "atoms" not in world

    assert universe.world is world

    assert world["cosmic_history"] is history

    assert len(history) == len(events) + 1 == 7

    assert all(
        item is original_event
        for item, original_event in zip(history, events)
    )

    assert history[-1] is evolution.particles.record.event

    assert evolution.particles.record.physical_tick == 6

    assert "particles" in world

    assert universe.physics["time"].tick == 6

    assert universe.spacetime.time_axis.tick == 6

    assert evolution.cosmology.state.physical_tick == 6

    assert automatic.last_tick == 5

    assert not automatic._in_progress

    assert session._g02_evolution_stage is None

    assert session.failure is not None

    with pytest.raises(RuntimeError):

        session.step()


@pytest.mark.parametrize(
    "fault",
    ("world_projection", "universe_attribute"),
)
def test_stale_electron_population_stops_before_clock(
    factory,
    monkeypatch,
    fault,
):

    bundle = factory(electrons=1000)

    session, universe, evolution, automatic, catalogue, isotopes = (
        bundle
    )

    advance(bundle, 6)

    population = automatic.electron_population

    foreign = replace(population)

    assert foreign is not population

    if fault == "world_projection":

        monkeypatch.setitem(
            universe.world,
            KEY,
            foreign,
        )

    else:

        monkeypatch.setattr(
            universe,
            KEY,
            foreign,
        )

    reference = session.reference_tick

    with pytest.raises(
        RuntimeError,
        match="Canonical electron population binding changed",
    ):

        session.step()

    assert session.reference_tick == reference

    assert universe.physics["time"].tick == 6

    assert automatic.last_tick == 6

    assert automatic.electron_population is population

    assert session.failure is not None


def test_orphan_electrons_rejected(factory, monkeypatch):

    bundle = factory(electrons=1000)

    session, universe, evolution, automatic, catalogue, isotopes = (
        bundle
    )

    monkeypatch.setitem(
        universe.world,
        KEY,
        object(),
    )

    reference = session.reference_tick

    with pytest.raises(
        RuntimeError,
        match="Unexpected electron population",
    ):

        session.step()

    assert session.reference_tick == reference

    assert universe.physics["time"].tick == 0

    assert automatic.electron_population is None

    assert automatic.initial_population is None

    assert session.failure is not None


def test_previous_mode_preserved(factory):

    bundle = factory()

    session, universe, evolution, automatic, catalogue, isotopes = (
        bundle
    )

    advance(bundle, 23)

    assert automatic.configured_electron_count is None

    assert_electrons_absent(bundle)

    assert automatic.initial_population is not None

    assert automatic.record is not None

    assert catalogue.record is not None

    assert isotopes.record is not None

    assert isotopes.record.population.total_isotopes == 135

    assert len(universe.world["cosmic_history"]) == 10

    assert "atoms" not in universe.world

    assert session.failure is None
