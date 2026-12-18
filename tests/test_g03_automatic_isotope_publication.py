"""Automatic isotope publication shares nuclear atomicity."""

import random

import pytest

from dataclasses import FrozenInstanceError, replace

import universe.energy_gate as gate_module

from genesis.day0_live_session import (
    create_day0_live_session,
)

from genesis.nuclear_catalogue import (
    CanonicalNuclearCatalogue,
)

from universe.isotopes import Isotopes
from universe.atoms import Atoms
from universe.atomic_time import AtomicTime
from universe.radioactive_decay import RadioactiveDecay

from universe.physical_record_state import CosmicHistoryEvent

from universe.physical_epoch_boundary import (
    require_clear_primordial_epoch,
    require_later_epoch_access,
)

from universe.primordial_nuclear_population import (
    LightNucleusCounts,
)

from universe.primordial_nucleosynthesis_policy import (
    PrimordialNucleosynthesisPolicy,
)


KEY = "isotopes"
EVENT = "primordial_isotopes_classified"

NUCLEAR_EVENT = "primordial_nuclear_population_allocated"
CATALOGUE_EVENT = "light_atomic_nuclei_formed"

POLICY = PrimordialNucleosynthesisPolicy(
    min_ticks_after_particles=2,
    maximum_temperature_ratio=0.4,
    minimum_energy_density_ratio=0.015,
)

BATCH = LightNucleusCounts(
    hydrogen1=100,
    deuterium=10,
    helium4=20,
    lithium7=5,
)


@pytest.fixture
def factory(monkeypatch):

    old_random = random.getstate()

    monkeypatch.setattr(
        gate_module,
        "PLANCK_ENERGY_THRESHOLD_J",
        268961224.96362746 / 2.0,
    )

    def construct(enabled=True, sparse=False):

        random.seed(100772)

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

        automatic = session.enable_automatic_nuclear_evolution(
            protons=1000,
            neutrons=150,
            policy=POLICY,
            batch=(
                LightNucleusCounts(helium4=1)
                if sparse else BATCH
            ),
        )

        catalogue = automatic.enable_catalogue()

        isotopes = (
            catalogue.enable_isotopes()
            if enabled else None
        )

        return (
            session,
            world,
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

    session, world, evolution, automatic, catalogue, isotopes = (
        bundle
    )

    while evolution.cosmology.state.physical_tick < target:

        assert session.step().ok

    assert (
        world.physics["time"].tick
        == world.spacetime.time_axis.tick
        == evolution.cosmology.state.physical_tick
        == target
    )


def assert_absent(bundle):

    session, world, evolution, automatic, catalogue, isotopes = (
        bundle
    )

    assert automatic.record is None

    assert catalogue.record is None

    assert catalogue.process is None

    assert isotopes.record is None

    for key in (
        "primordial_nuclear_population",
        "atomic_nuclei",
        "isotopes",
        "atoms",
    ):

        assert key not in world.world

    assert not any(
        item.name in (
            EVENT,
            NUCLEAR_EVENT,
            CATALOGUE_EVENT,
        )
        for item in world.world["cosmic_history"]
    )


def test_capability_exists():

    assert callable(
        getattr(
            CanonicalNuclearCatalogue,
            "enable_isotopes",
            None,
        )
    )


@pytest.mark.parametrize("sparse", (False, True))
def test_automatic_isotope_timeline(factory, sparse):

    bundle = factory(sparse=sparse)

    session, world, evolution, automatic, catalogue, isotopes = (
        bundle
    )

    assert catalogue.enable_isotopes() is isotopes

    for tick in range(11):

        advance(bundle, tick)

        assert_absent(bundle)

    advance(bundle, 11)

    record = isotopes.record

    population = record.population

    assert record.nuclear_catalogue is catalogue.record

    assert population.nuclear_catalogue is catalogue.record

    assert population.nuclear_population is automatic.record.state

    assert record.origin_receipt is world.physical_origin_receipt

    assert record.physical_tick == 11

    assert world.world[KEY] is population

    assert population.definition_count == 4

    assert population.total_nucleons == 1150

    expected_counts = (
        (0, 0, 1, 0)
        if sparse else
        (100, 10, 20, 5)
    )

    for name, count in zip(
        (
            "hydrogen_1",
            "hydrogen_2",
            "helium_4",
            "lithium_7",
        ),
        expected_counts,
    ):

        assert population.count_for(name) == count

    assert population.total_isotopes == sum(expected_counts)

    assert population.stable_isotopes == sum(expected_counts)

    assert population.radioactive_isotopes == 0

    assert population.total_protons == 1000

    assert population.total_neutrons == 150

    assert population.neutralization_electrons_required == (
        2 if sparse else 165
    )

    assert population.verify_conservation() is None

    history = world.world["cosmic_history"]

    assert len(history) == 10

    assert history[-3] is automatic.record.event

    assert history[-2] is catalogue.record.event

    assert history[-1] is record.event

    assert history[-1].name == EVENT

    events = tuple(history)

    with pytest.raises(FrozenInstanceError):

        record.population = None

    for tick in range(12, 17):

        advance(bundle, tick)

        assert isotopes.record is record

        assert world.world[KEY] is population

        assert len(history) == len(events)

        assert all(
            item is original
            for item, original in zip(history, events)
        )

    assert catalogue.enable_isotopes() is isotopes

    require_clear_primordial_epoch(world)

    for layer in (
        Isotopes,
        Atoms,
        RadioactiveDecay,
        AtomicTime,
    ):

        with pytest.raises(RuntimeError):

            layer(world)

    for key in (
        "atoms",
        "radioactive_decay",
        "atomic_time",
        "molecules",
        "stars",
    ):

        assert key not in world.world

        with pytest.raises(RuntimeError):

            require_later_epoch_access(world, key)

    assert session.failure is None

    assert len(world.big_bang.phases) == 6


def test_previous_catalogue_mode_preserved(factory):

    bundle = factory(enabled=False)

    advance(bundle, 16)

    session, world, evolution, automatic, catalogue, isotopes = (
        bundle
    )

    assert catalogue.isotopes is None

    assert catalogue.record is not None

    assert KEY not in world.world

    assert len(world.world["cosmic_history"]) == 9

    require_clear_primordial_epoch(world)

    assert session.failure is None


def test_late_configuration_rejected(factory):

    bundle = factory(enabled=False)

    advance(bundle, 1)

    catalogue = bundle[4]

    with pytest.raises(
        RuntimeError,
        match="physical zero",
    ):

        catalogue.enable_isotopes()

    assert catalogue.isotopes is None


def test_direct_publication_denied(factory):

    bundle = factory()

    session, world, evolution, automatic, catalogue, isotopes = (
        bundle
    )

    advance(bundle, 10)

    with pytest.raises(RuntimeError):

        isotopes._publish_for_catalogue(None)

    assert_absent(bundle)

    advance(bundle, 11)

    record = isotopes.record

    with pytest.raises(RuntimeError):

        isotopes._publish_for_catalogue(catalogue.record)

    with pytest.raises(RuntimeError):

        isotopes._store(record)

    assert isotopes.record is record

    assert len(world.world["cosmic_history"]) == 10

    assert session.failure is None


@pytest.mark.parametrize(
    "fault",
    ("before_store", "after_store"),
)
def test_shared_isotope_rollback(
    factory,
    monkeypatch,
    fault,
):

    bundle = factory()

    session, world, evolution, automatic, catalogue, isotopes = (
        bundle
    )

    advance(bundle, 10)

    history = world.world["cosmic_history"]

    events = tuple(history)

    particles = evolution.particles.record

    initial = automatic.initial_population

    cls = type(isotopes)

    original = cls._store

    marker = "G03_SHARED_ISOTOPE_FAILURE"

    def fail(self, candidate):

        assert automatic.record is not None

        assert catalogue.record is not None

        if fault == "after_store":

            original(self, candidate)

            assert self.record is candidate

            assert KEY in world.world

        raise RuntimeError(marker)

    with monkeypatch.context() as patch:

        patch.setattr(cls, "_store", fail)

        with pytest.raises(
            RuntimeError,
            match=marker,
        ):

            session.step()

    assert_absent(bundle)

    assert automatic.initial_population is initial

    assert evolution.particles.record is particles

    assert world.world["cosmic_history"] is history

    assert len(history) == len(events) == 7

    assert all(
        item is original
        for item, original in zip(history, events)
    )

    assert automatic.last_tick == 10

    assert world.physics["time"].tick == 11

    assert world.spacetime.time_axis.tick == 11

    assert evolution.cosmology.state.physical_tick == 11

    assert not catalogue._in_progress

    assert catalogue._active_process is None

    assert not automatic._in_progress

    assert session._g02_evolution_stage is None

    assert session.failure is not None

    with pytest.raises(RuntimeError):

        session.step()


@pytest.mark.parametrize(
    "fault",
    ("projection", "event"),
)
def test_stale_isotope_stops_before_clock(
    factory,
    monkeypatch,
    fault,
):

    bundle = factory()

    session, world, evolution, automatic, catalogue, isotopes = (
        bundle
    )

    advance(bundle, 11)

    record = isotopes.record

    if fault == "projection":

        monkeypatch.setitem(
            world.world,
            KEY,
            object(),
        )

    else:

        monkeypatch.setitem(
            world.world,
            "cosmic_history",
            [
                replace(event)
                if event is record.event
                else event
                for event in world.world["cosmic_history"]
            ],
        )

    previous_tick = session.reference_tick

    with pytest.raises(RuntimeError):

        session.step()

    assert session.reference_tick == previous_tick

    assert world.physics["time"].tick == 11

    assert isotopes.record is record

    assert session.failure is not None


@pytest.mark.parametrize(
    "fault",
    ("projection", "history"),
)
def test_orphan_isotope_rejected(
    factory,
    monkeypatch,
    fault,
):

    bundle = factory()

    session, world, evolution, automatic, catalogue, isotopes = (
        bundle
    )

    if fault == "projection":

        monkeypatch.setitem(
            world.world,
            KEY,
            object(),
        )

    else:

        monkeypatch.setitem(
            world.world,
            "cosmic_history",
            list(world.world["cosmic_history"]) + [
                CosmicHistoryEvent(
                    name=EVENT,
                    description="Isolated orphan diagnostic.",
                )
            ],
        )

    previous_tick = session.reference_tick

    with pytest.raises(RuntimeError):

        session.step()

    assert session.reference_tick == previous_tick

    assert world.physics["time"].tick == 0

    assert isotopes.record is None

    assert catalogue.record is None

    assert automatic.record is None

    assert session.failure is not None
