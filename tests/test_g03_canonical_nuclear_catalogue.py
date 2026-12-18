"""Canonical catalogue and population publication."""

import random

import pytest

from dataclasses import FrozenInstanceError, replace

import universe.energy_gate as gate_module

from genesis.day0_live_session import (
    create_day0_live_session,
)

from genesis.automatic_nuclear_evolution import (
    AutomaticNuclearEvolution,
)

from universe.atomic_nuclei import AtomicNuclei
from universe.atoms import Atoms
from universe.isotopes import Isotopes
from universe.cosmic_clouds import CosmicClouds

from universe.nuclear_objects import AtomicNucleus

from universe.primordial_nuclear_population import (
    LightNucleusCounts,
)

from universe.primordial_nucleosynthesis_policy import (
    PrimordialNucleosynthesisPolicy,
)

from universe.physical_epoch_boundary import (
    require_clear_primordial_epoch,
    require_later_epoch_access,
)


KEY = "atomic_nuclei"
POPULATION = "primordial_nuclear_population"

EVENT = "light_atomic_nuclei_formed"
POPULATION_EVENT = "primordial_nuclear_population_allocated"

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

    def construct(batch=BATCH, enabled=True):

        random.seed(100768)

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
            batch=batch,
        )

        catalogue = (
            automatic.enable_catalogue()
            if enabled
            else None
        )

        return session, world, evolution, automatic, catalogue

    try:

        yield construct

    finally:

        random.setstate(old_random)


def advance(bundle, target):

    session, world, evolution, automatic, catalogue = bundle

    while evolution.cosmology.state.physical_tick < target:

        assert session.step().ok

    assert (
        world.physics["time"].tick
        == world.spacetime.time_axis.tick
        == evolution.cosmology.state.physical_tick
        == target
    )


def history_names(world):

    return [
        event.name
        for event in world.world["cosmic_history"]
    ]


def assert_absent(world, automatic, catalogue):

    assert automatic.record is None

    assert catalogue.record is None

    assert catalogue.process is None

    assert KEY not in world.world

    assert POPULATION not in world.world

    assert EVENT not in history_names(world)

    assert POPULATION_EVENT not in history_names(world)


def test_catalogue_entry_point_exists():

    assert callable(
        getattr(
            AutomaticNuclearEvolution,
            "enable_catalogue",
            None,
        )
    )


def test_complete_catalogue_timeline(factory):

    bundle = factory()

    session, world, evolution, automatic, catalogue = bundle

    assert automatic.enable_catalogue() is catalogue

    for tick in range(11):

        advance(bundle, tick)

        assert_absent(
            world,
            automatic,
            catalogue,
        )

    advance(bundle, 11)

    record = catalogue.record
    process = catalogue.process

    assert record is not None

    assert record.nuclear_record is automatic.record

    assert record.population is automatic.record.state

    assert record.origin_receipt is world.physical_origin_receipt

    assert record.physical_tick == 11

    assert record.result is process.result

    assert world.world[KEY] is process.public_state

    assert len(record.result.nuclei) == 4

    assert record.total_nuclei == 135

    expected = {
        "hydrogen_nucleus": 100,
        "deuterium_nucleus": 10,
        "helium_nucleus": 20,
        "trace_lithium_nucleus": 5,
    }

    for name, quantity in expected.items():

        definition = record.definition_for(name)

        assert isinstance(definition, AtomicNucleus)

        assert definition is process.nuclei[name]

        assert record.count_for(name) == quantity

    assert sum(
        record.count_for(name)
        * record.definition_for(name).protons
        for name in expected
    ) == 165

    assert sum(
        record.count_for(name)
        * record.definition_for(name).neutrons
        for name in expected
    ) == 70

    assert record.population.free_protons == 835

    assert record.population.free_neutrons == 80

    assert record.population.total_nucleons == 1150

    history = world.world["cosmic_history"]

    assert len(history) == 9

    assert history[-2] is automatic.record.event

    assert history[-1] is record.event

    events = tuple(history)

    with pytest.raises(FrozenInstanceError):

        record.event = None

    for tick in range(12, 21):

        advance(bundle, tick)

        assert catalogue.record is record

        assert catalogue.process is process

        assert catalogue.record.result is process.result

        assert tuple(history) == events

        assert world.world[KEY] is process.public_state

    require_clear_primordial_epoch(world)

    assert automatic.enable_catalogue() is catalogue

    assert len(world.big_bang.phases) == 6

    assert session.failure is None


def test_zero_abundance_is_not_extra_matter(factory):

    bundle = factory(
        batch=LightNucleusCounts(helium4=1)
    )

    advance(bundle, 11)

    record = bundle[4].record

    assert len(record.result.nuclei) == 4

    assert record.total_nuclei == 1

    assert record.count_for("helium_nucleus") == 1

    for name in (
        "hydrogen_nucleus",
        "deuterium_nucleus",
        "trace_lithium_nucleus",
    ):

        assert record.count_for(name) == 0

    assert record.population.bound_nucleons == 4

    assert record.population.total_nucleons == 1150

    with pytest.raises(KeyError):

        record.count_for("unknown")


@pytest.mark.parametrize(
    "fault",
    (
        "mid_formation",
        "after_catalogue_publication",
        "after_record_store",
    ),
)
def test_shared_transaction_rollback(
    factory,
    monkeypatch,
    fault,
):

    bundle = factory()

    session, world, evolution, automatic, catalogue = bundle

    advance(bundle, 10)

    history = world.world["cosmic_history"]

    events = tuple(history)

    initial = automatic.initial_population

    particles = evolution.particles.record

    marker = "G03_SHARED_CATALOGUE_FAILURE"

    with monkeypatch.context() as patch:

        if fault == "mid_formation":

            original = AtomicNuclei.add_nucleus

            def fail(self, *args, **kwargs):

                original(self, *args, **kwargs)

                if len(self.nuclei) == 2:

                    raise RuntimeError(marker)

            patch.setattr(
                AtomicNuclei,
                "add_nucleus",
                fail,
            )

        elif fault == "after_catalogue_publication":

            original = AtomicNuclei.write_to_world

            def fail(self):

                original(self)

                assert KEY in world.world

                raise RuntimeError(marker)

            patch.setattr(
                AtomicNuclei,
                "write_to_world",
                fail,
            )

        else:

            cls = type(catalogue)

            original = cls._store

            def fail(self, process, record):

                original(
                    self,
                    process,
                    record,
                )

                assert self.record is record

                raise RuntimeError(marker)

            patch.setattr(
                cls,
                "_store",
                fail,
            )

        with pytest.raises(
            RuntimeError,
            match=marker,
        ):

            session.step()

    assert_absent(
        world,
        automatic,
        catalogue,
    )

    assert automatic.initial_population is initial

    assert evolution.particles.record is particles

    assert world.world["cosmic_history"] is history

    assert tuple(history) == events

    assert len(history) == 7

    assert world.physics["time"].tick == 11

    assert world.spacetime.time_axis.tick == 11

    assert evolution.cosmology.state.physical_tick == 11

    assert automatic.last_tick == 10

    assert session.failure is not None

    assert catalogue._active_process is None

    assert not catalogue._in_progress

    assert not automatic._in_progress

    assert session._g02_evolution_stage is None

    with pytest.raises(RuntimeError):

        session.step()


def test_direct_catalogue_mutation_is_denied(factory):

    bundle = factory()

    session, world, evolution, automatic, catalogue = bundle

    advance(bundle, 10)

    with pytest.raises(RuntimeError):

        AtomicNuclei(world)

    with pytest.raises(RuntimeError):

        catalogue.form_with_population(
            automatic.formation
        )

    advance(bundle, 11)

    record = catalogue.record
    process = catalogue.process

    history = tuple(world.world["cosmic_history"])

    operations = (
        lambda: AtomicNuclei(world),
        process.form_light_nuclei,
        process._form_light_nuclei_atomic,
        process._form_light_nuclei_unprotected,
        process._refresh_public_state,
        process.record_history,
        process.write_to_world,
        lambda: process.add_nucleus(
            "foreign",
            1,
            1,
            "hydrogen",
        ),
    )

    for operation in operations:

        with pytest.raises(RuntimeError):

            operation()

    assert catalogue.record is record

    assert len(process.nuclei) == 4

    assert tuple(world.world["cosmic_history"]) == history

    assert session.failure is None


def test_late_catalogue_configuration_is_rejected(factory):

    bundle = factory(enabled=False)

    advance(bundle, 1)

    automatic = bundle[3]

    with pytest.raises(
        RuntimeError,
        match="physical zero",
    ):

        automatic.enable_catalogue()

    assert automatic.catalogue is None


def test_previous_b1_mode_remains_available(factory):

    bundle = factory(enabled=False)

    session, world, evolution, automatic, catalogue = bundle

    advance(bundle, 16)

    assert automatic.catalogue is None

    assert automatic.record is not None

    assert POPULATION in world.world

    assert KEY not in world.world

    assert len(world.world["cosmic_history"]) == 8

    with pytest.raises(RuntimeError):

        AtomicNuclei(world)


@pytest.mark.parametrize(
    "fault",
    (
        "projection",
        "event_identity",
    ),
)
def test_stale_catalogue_stops_before_clock(
    factory,
    monkeypatch,
    fault,
):

    bundle = factory()

    session, world, evolution, automatic, catalogue = bundle

    advance(bundle, 11)

    record = catalogue.record

    if fault == "projection":

        monkeypatch.setitem(
            world.world,
            KEY,
            object(),
        )

    else:

        history = world.world["cosmic_history"]

        copied = [
            replace(event)
            if event is record.event
            else event
            for event in history
        ]

        monkeypatch.setitem(
            world.world,
            "cosmic_history",
            copied,
        )

    reference = session.reference_tick

    with pytest.raises(RuntimeError):

        session.step()

    assert session.reference_tick == reference

    assert world.physics["time"].tick == 11

    assert catalogue.record is record

    assert session.failure is not None


def test_later_epochs_remain_locked(factory):

    bundle = factory()

    session, world, evolution, automatic, catalogue = bundle

    advance(bundle, 11)

    assert catalogue.record is not None

    for layer in (
        Atoms,
        Isotopes,
        CosmicClouds,
    ):

        with pytest.raises(RuntimeError):

            layer(world)

    for name in (
        "atoms",
        "isotopes",
        "atomic_time",
        "radioactive_decay",
        "cosmic_clouds",
        "stars",
        "molecules",
        "planets",
    ):

        assert name not in world.world

        with pytest.raises(RuntimeError):

            require_later_epoch_access(
                world,
                name,
            )

    require_clear_primordial_epoch(world)

    advance(bundle, 12)

    assert session.failure is None
