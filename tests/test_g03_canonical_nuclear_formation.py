"""Canonical one-shot primordial nuclear allocation."""

import random

import pytest

from dataclasses import FrozenInstanceError

import universe.energy_gate as gate_module

from genesis.day0_live_session import (
    create_day0_live_session,
)

from universe.atomic_nuclei import AtomicNuclei

from universe.atoms import Atoms

from universe.primordial_cosmology_runtime import (
    PrimordialCosmologyRuntime,
)

from universe.primordial_particle_formation import (
    PrimordialParticleFormation,
)

from universe.radiation_expansion_policy import (
    RadiationExpansionPolicy,
)

from universe.primordial_nucleon_population import (
    PrimordialNucleonPopulation,
)

from universe.primordial_nuclear_population import (
    LightNucleusCounts,
)

from universe.primordial_nucleosynthesis_policy import (
    PrimordialNucleosynthesisPolicy,
)

from universe.physical_record_state import (
    CosmicHistoryEvent,
)


KEY = "primordial_nuclear_population"

OWNER = "primordial_nuclear_formation"

EVENT = "primordial_nuclear_population_allocated"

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


def formation_type():

    from universe.primordial_nuclear_formation import (
        PrimordialNuclearFormation,
    )

    return PrimordialNuclearFormation


@pytest.fixture
def factory(monkeypatch):

    old_random = random.getstate()

    monkeypatch.setattr(
        gate_module,
        "PLANCK_ENERGY_THRESHOLD_J",
        268961224.96362746 / 2.0,
    )

    def construct(mode="auto"):

        random.seed(100766)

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

        if mode == "auto":

            evolution = session.enable_primordial_evolution(
                expansion_per_tick=0.5,
                temperature_threshold=0.5,
            )

            runtime = evolution.cosmology

            particles = evolution.particles

        else:

            runtime = PrimordialCosmologyRuntime.attach(
                world,
                RadiationExpansionPolicy(
                    expansion_per_tick=0.5,
                ),
            )

            particles = PrimordialParticleFormation.attach(
                runtime,
                temperature_threshold=0.5,
            )

        for _ in range(6):

            assert session.step().ok

            if mode == "manual":

                runtime.synchronize()

                particles.form_if_ready()

        population = PrimordialNucleonPopulation.attach(
            particles,
            protons=1000,
            neutrons=150,
        )

        return (
            session,
            world,
            runtime,
            particles,
            population,
            mode,
        )

    try:

        yield construct

    finally:

        random.setstate(old_random)


def advance(bundle, target):

    session, world, runtime, particles, population, mode = bundle

    while runtime.state.physical_tick < target:

        assert session.step().ok

        if mode == "manual":

            runtime.synchronize()

            particles.form_if_ready()

    assert (
        runtime.state.physical_tick
        == world.physics["time"].tick
        == world.spacetime.time_axis.tick
        == target
    )


def attach(bundle, batch=BATCH, policy=POLICY):

    return formation_type().attach(
        bundle[3],
        policy=policy,
        batch=batch,
    )


def assert_unpublished(world, owner=None):

    assert KEY not in world.world

    assert not any(
        event.name == EVENT
        for event in world.world["cosmic_history"]
    )

    assert "atomic_nuclei" not in world.world

    assert "atoms" not in world.world

    if owner is not None:

        assert owner.record is None


def assert_formation(bundle, owner, record):

    session, world, runtime, particles, population, mode = bundle

    assert record is owner.record

    assert record.decision.population is population

    assert record.state.initial_population is population

    assert record.state.particle_record is particles.record

    assert record.origin_receipt is world.physical_origin_receipt

    assert record.state.bound == BATCH

    assert record.state.bound.total_nuclei == 135

    assert record.state.bound_nucleons == 235

    assert record.state.free_protons == 835

    assert record.state.free_neutrons == 80

    assert record.state.free_nucleons == 915

    assert record.state.total_protons == 1000

    assert record.state.total_neutrons == 150

    assert record.state.total_nucleons == 1150

    assert world.world[KEY] is record.state

    assert getattr(world, OWNER) is owner

    history = world.world["cosmic_history"]

    assert len(history) == 8

    assert sum(
        item.name == EVENT for item in history
    ) == 1

    assert sum(
        item is record.event for item in history
    ) == 1

    assert len(world.big_bang.phases) == 6

    assert "atomic_nuclei" not in world.world

    assert "atoms" not in world.world

    assert not owner._in_progress


def test_capability_exists():

    cls = formation_type()

    assert callable(cls.attach)

    assert callable(cls.form_if_ready)


@pytest.mark.parametrize("mode", ("auto", "manual"))
def test_window_and_single_publication(factory, mode):

    bundle = factory(mode)

    session, world, runtime, particles, population, _ = bundle

    owner = attach(bundle)

    assert attach(bundle) is owner

    with pytest.raises(ValueError):

        attach(
            bundle,
            batch=LightNucleusCounts(helium4=1),
        )

    original_events = tuple(
        world.world["cosmic_history"]
    )

    for tick in range(6, 11):

        advance(bundle, tick)

        assert owner.form_if_ready() is None

        assert_unpublished(world, owner)

    advance(bundle, 11)

    record = owner.form_if_ready()

    assert record.physical_tick == 11

    assert record.decision.conditions is runtime.state

    assert_formation(bundle, owner, record)

    with pytest.raises(FrozenInstanceError):

        record.state = None

    history = world.world["cosmic_history"]

    assert tuple(history[:-1]) == original_events

    for tick in range(12, 17):

        advance(bundle, tick)

        assert owner.form_if_ready() is record

        assert_formation(bundle, owner, record)

    assert attach(bundle) is owner

    for layer in (AtomicNuclei, Atoms):

        with pytest.raises(RuntimeError):

            layer(world)

    assert session.failure is None


def test_missed_window(factory):

    bundle = factory()

    owner = attach(bundle)

    advance(bundle, 15)

    assert owner.form_if_ready() is None

    assert_unpublished(bundle[1], owner)

    advance(bundle, 16)

    assert owner.form_if_ready() is None

    assert_unpublished(bundle[1], owner)


@pytest.mark.parametrize(
    "batch,error",
    (
        (LightNucleusCounts(), ValueError),
        (LightNucleusCounts(helium4=76), ValueError),
        ({"helium4": 1}, TypeError),
    ),
)
def test_invalid_batch(factory, batch, error):

    bundle = factory()

    world = bundle[1]

    with pytest.raises(error):

        attach(bundle, batch=batch)

    assert not hasattr(world, OWNER)

    assert_unpublished(world)

    assert attach(bundle).record is None


@pytest.mark.parametrize(
    "fault",
    (
        "population_projection",
        "particle_history",
        "owner",
    ),
)
def test_stale_source(factory, monkeypatch, fault):

    bundle = factory()

    world = bundle[1]

    owner = attach(bundle)

    advance(bundle, 11)

    with monkeypatch.context() as patch:

        if fault == "population_projection":

            patch.setitem(
                world.world,
                "primordial_nucleon_population",
                object(),
            )

        elif fault == "particle_history":

            event = bundle[3].record.event

            replacement = [
                item
                for item in world.world["cosmic_history"]
                if item is not event
            ]

            patch.setitem(
                world.world,
                "cosmic_history",
                replacement,
            )

        else:

            patch.setattr(
                world,
                OWNER,
                object(),
            )

        with pytest.raises(RuntimeError):

            owner.form_if_ready()

        assert_unpublished(world, owner)

    record = owner.form_if_ready()

    assert_formation(bundle, owner, record)


@pytest.mark.parametrize(
    "fault",
    ("publication", "history"),
)
def test_orphan_population(factory, monkeypatch, fault):

    bundle = factory()

    world = bundle[1]

    history = world.world["cosmic_history"]

    marker = object()

    with monkeypatch.context() as patch:

        if fault == "publication":

            patch.setitem(
                world.world,
                KEY,
                marker,
            )

        else:

            patch.setitem(
                world.world,
                "cosmic_history",
                list(history) + [
                    CosmicHistoryEvent(
                        name=EVENT,
                        description="Isolated orphan fixture.",
                    )
                ],
            )

        with pytest.raises(
            RuntimeError,
            match="cannot be adopted",
        ):

            attach(bundle)

        assert not hasattr(world, OWNER)

    assert_unpublished(world)

    assert attach(bundle).record is None


@pytest.mark.parametrize(
    "fault",
    ("before_store", "after_store"),
)
def test_publication_rollback(
    factory,
    monkeypatch,
    fault,
):

    bundle = factory()

    session, world, runtime, particles, population, mode = bundle

    owner = attach(bundle)

    advance(bundle, 11)

    cls = formation_type()

    original_publish = cls._publish

    before_world = world.world.copy()

    history = world.world["cosmic_history"]

    events = tuple(history)

    conditions = runtime.state

    marker = "G03_NUCLEAR_ALLOCATION_FAILURE"

    def fail(self, candidate):

        if fault == "after_store":

            original_publish(self, candidate)

            assert self.record is candidate

        raise RuntimeError(marker)

    with monkeypatch.context() as patch:

        patch.setattr(
            cls,
            "_publish",
            fail,
        )

        with pytest.raises(
            RuntimeError,
            match=marker,
        ):

            owner.form_if_ready()

    assert_unpublished(world, owner)

    assert world.world == before_world

    assert world.world["cosmic_history"] is history

    assert tuple(history) == events

    assert runtime.state is conditions

    assert session.failure is None

    assert not owner._in_progress

    record = owner.form_if_ready()

    assert_formation(bundle, owner, record)


def test_reentrant_publication(factory, monkeypatch):

    bundle = factory()

    owner = attach(bundle)

    advance(bundle, 11)

    def reenter(self, candidate):

        self.form_if_ready()

    with monkeypatch.context() as patch:

        patch.setattr(
            formation_type(),
            "_publish",
            reenter,
        )

        with pytest.raises(
            RuntimeError,
            match="already in progress",
        ):

            owner.form_if_ready()

    assert_unpublished(bundle[1], owner)

    assert not owner._in_progress

    record = owner.form_if_ready()

    assert_formation(bundle, owner, record)


def test_late_attach_is_rejected(factory):

    bundle = factory()

    advance(bundle, 7)

    with pytest.raises(
        RuntimeError,
        match="particle formation tick",
    ):

        attach(bundle)

    assert not hasattr(bundle[1], OWNER)

    assert_unpublished(bundle[1])


def test_failed_session_cannot_publish(factory, monkeypatch):

    bundle = factory()

    session, world, runtime, particles, population, mode = bundle

    owner = attach(bundle)

    advance(bundle, 10)

    def fail(self, state):

        raise RuntimeError(
            "G03_NUCLEAR_SESSION_FAILURE"
        )

    with monkeypatch.context() as patch:

        patch.setattr(
            PrimordialCosmologyRuntime,
            "_publish_state",
            fail,
        )

        with pytest.raises(RuntimeError):

            session.step()

    assert session.failure is not None

    with pytest.raises(RuntimeError):

        owner.form_if_ready()

    assert_unpublished(world, owner)
