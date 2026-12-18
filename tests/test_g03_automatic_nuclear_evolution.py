"""Automatic causal nuclear evolution of the live session."""

import random

import pytest

import universe.energy_gate as gate_module

from genesis.day0_live_session import (
    Day0LiveSession,
    create_day0_live_session,
)

from universe.atomic_nuclei import AtomicNuclei
from universe.atoms import Atoms

from universe.primordial_nucleon_population import (
    PrimordialNucleonPopulation,
)

from universe.primordial_nuclear_population import (
    LightNucleusCounts,
)

from universe.primordial_nuclear_formation import (
    PrimordialNuclearFormation,
)

from universe.primordial_nucleosynthesis_policy import (
    PrimordialNucleosynthesisPolicy,
)


KEY = "primordial_nuclear_population"

INITIAL = "primordial_nucleon_population"

OWNER = "primordial_nuclear_formation"

EVENT = "primordial_nuclear_population_allocated"

AUTHORITY = "_g03_automatic_nuclear_evolution"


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

    def construct():

        random.seed(100767)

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

        return session, world, evolution, receipt

    try:

        yield construct

    finally:

        random.setstate(old_random)


def enable(session, **overrides):

    config = {
        "protons": 1000,
        "neutrons": 150,
        "policy": POLICY,
        "batch": BATCH,
    }

    config.update(overrides)

    return session.enable_automatic_nuclear_evolution(
        **config
    )


def advance(bundle, target):

    session, world, evolution, receipt = bundle

    while evolution.cosmology.state.physical_tick < target:

        assert session.step().ok

    assert (
        evolution.cosmology.state.physical_tick
        == world.physics["time"].tick
        == world.spacetime.time_axis.tick
        == target
    )


def assert_no_initial(world):

    assert not hasattr(world, INITIAL)

    assert not hasattr(world, OWNER)

    assert INITIAL not in world.world


def assert_no_nuclei(world):

    assert KEY not in world.world

    assert not any(
        item.name == EVENT
        for item in world.world["cosmic_history"]
    )

    assert "atomic_nuclei" not in world.world

    assert "atoms" not in world.world


def test_automatic_entry_point_exists():

    assert hasattr(
        Day0LiveSession,
        "enable_automatic_nuclear_evolution",
    )


def test_automatic_complete_timeline(factory):

    bundle = factory()

    session, world, evolution, receipt = bundle

    automatic = enable(session)

    assert automatic is enable(session)

    assert automatic.last_tick == 0

    assert automatic.initial_population is None

    assert automatic.record is None

    assert_no_initial(world)

    assert_no_nuclei(world)

    for tick in range(1, 6):

        advance(bundle, tick)

        assert automatic.last_tick == tick

        assert evolution.particles.record is None

        assert_no_initial(world)

        assert_no_nuclei(world)

    advance(bundle, 6)

    population = automatic.initial_population

    formation = automatic.formation

    assert population is world.world[INITIAL]

    assert population is getattr(world, INITIAL)

    assert formation is getattr(world, OWNER)

    assert population.particle_record is evolution.particles.record

    assert population.physical_tick == 6

    assert population.total_nucleons == 1150

    assert automatic.record is None

    assert len(world.world["cosmic_history"]) == 7

    for tick in range(7, 11):

        advance(bundle, tick)

        assert automatic.initial_population is population

        assert automatic.formation is formation

        assert automatic.record is None

        assert_no_nuclei(world)

    advance(bundle, 11)

    record = automatic.record

    assert record is formation.record

    assert record.physical_tick == 11

    assert record.origin_receipt is receipt

    assert record.decision.conditions is evolution.cosmology.state

    assert record.state.initial_population is population

    assert record.state.bound == BATCH

    assert record.state.bound.total_nuclei == 135

    assert record.state.free_protons == 835

    assert record.state.free_neutrons == 80

    assert record.state.bound_nucleons == 235

    assert record.state.total_nucleons == 1150

    assert record.state.total_protons == 1000

    assert record.state.total_neutrons == 150

    assert world.world[KEY] is record.state

    history = world.world["cosmic_history"]

    events = tuple(history)

    assert len(history) == 8

    assert history[-1] is record.event

    for tick in range(12, 17):

        advance(bundle, tick)

        assert automatic.last_tick == tick

        assert automatic.record is record

        assert world.world[KEY] is record.state

        assert tuple(history) == events

    assert enable(session) is automatic

    assert len(world.big_bang.phases) == 6

    assert session.failure is None

    for layer in (AtomicNuclei, Atoms):

        with pytest.raises(RuntimeError):

            layer(world)

    assert not automatic._in_progress

    assert session._g02_evolution_stage is None


def test_direct_mutation_is_denied(factory):

    bundle = factory()

    session, world, evolution, receipt = bundle

    automatic = enable(session)

    advance(bundle, 6)

    population = automatic.initial_population

    formation = automatic.formation

    with pytest.raises(RuntimeError):

        PrimordialNucleonPopulation.attach(
            evolution.particles,
            protons=1000,
            neutrons=150,
        )

    with pytest.raises(RuntimeError):

        PrimordialNuclearFormation.attach(
            evolution.particles,
            policy=POLICY,
            batch=BATCH,
        )

    with pytest.raises(RuntimeError):

        formation.form_if_ready()

    with pytest.raises(RuntimeError):

        automatic.after_step()

    assert automatic.initial_population is population

    assert automatic.record is None

    assert_no_nuclei(world)

    assert session.failure is None

    advance(bundle, 11)

    record = automatic.record

    assert record is not None

    with pytest.raises(RuntimeError):

        formation.form_if_ready()

    assert automatic.record is record


def test_initialization_failure_rolls_back(
    factory,
    monkeypatch,
):

    bundle = factory()

    session, world, evolution, receipt = bundle

    automatic = enable(session)

    advance(bundle, 5)

    history = world.world["cosmic_history"]

    events = tuple(history)

    original_attach = PrimordialNuclearFormation.attach

    def fail(cls, particles, **kwargs):

        original_attach(
            particles,
            **kwargs,
        )

        assert hasattr(world, INITIAL)

        assert hasattr(world, OWNER)

        raise RuntimeError(
            "G03_AUTOMATIC_INITIALIZATION_FAILURE"
        )

    with monkeypatch.context() as patch:

        patch.setattr(
            PrimordialNuclearFormation,
            "attach",
            classmethod(fail),
        )

        with pytest.raises(
            RuntimeError,
            match="G03_AUTOMATIC_INITIALIZATION_FAILURE",
        ):

            session.step()

    assert evolution.particles.record is not None

    assert evolution.particles.record.physical_tick == 6

    assert "particles" in world.world

    assert automatic.initial_population is None

    assert automatic.formation is None

    assert automatic.record is None

    assert automatic.last_tick == 5

    assert_no_initial(world)

    assert_no_nuclei(world)

    assert world.world["cosmic_history"] is history

    assert tuple(history[:-1]) == events

    assert history[-1] is evolution.particles.record.event

    assert len(history) == 7

    assert world.physics["time"].tick == 6

    assert world.spacetime.time_axis.tick == 6

    assert evolution.cosmology.state.physical_tick == 6

    assert session.failure is not None

    assert not automatic._in_progress

    assert session._g02_evolution_stage is None

    with pytest.raises(RuntimeError):

        session.step()


def test_publication_failure_rolls_back(
    factory,
    monkeypatch,
):

    bundle = factory()

    session, world, evolution, receipt = bundle

    automatic = enable(session)

    advance(bundle, 10)

    population = automatic.initial_population

    formation = automatic.formation

    history = world.world["cosmic_history"]

    events = tuple(history)

    original_publish = PrimordialNuclearFormation._publish

    def fail(self, candidate):

        original_publish(
            self,
            candidate,
        )

        assert self.record is candidate

        raise RuntimeError(
            "G03_AUTOMATIC_PUBLICATION_FAILURE"
        )

    with monkeypatch.context() as patch:

        patch.setattr(
            PrimordialNuclearFormation,
            "_publish",
            fail,
        )

        with pytest.raises(
            RuntimeError,
            match="G03_AUTOMATIC_PUBLICATION_FAILURE",
        ):

            session.step()

    assert automatic.initial_population is population

    assert automatic.formation is formation

    assert automatic.record is None

    assert automatic.last_tick == 10

    assert_no_nuclei(world)

    assert tuple(history) == events

    assert world.world["cosmic_history"] is history

    assert world.physics["time"].tick == 11

    assert world.spacetime.time_axis.tick == 11

    assert evolution.cosmology.state.physical_tick == 11

    assert session.failure is not None

    assert not automatic._in_progress

    assert session._g02_evolution_stage is None

    with pytest.raises(RuntimeError):

        session.step()

    with pytest.raises(RuntimeError):

        formation.form_if_ready()


@pytest.mark.parametrize(
    "overrides,error",
    (
        ({"protons": True}, TypeError),
        ({"protons": 0, "neutrons": 0}, ValueError),
        ({"batch": LightNucleusCounts(helium4=76)}, ValueError),
        ({"policy": object()}, TypeError),
    ),
)
def test_invalid_configuration(
    factory,
    overrides,
    error,
):

    bundle = factory()

    session, world, evolution, receipt = bundle

    with pytest.raises(error):

        enable(session, **overrides)

    assert session.automatic_nuclear_evolution is None

    assert not hasattr(world, AUTHORITY)

    assert_no_initial(world)

    assert_no_nuclei(world)

    assert enable(session).last_tick == 0


def test_configuration_cannot_be_replaced(factory):

    bundle = factory()

    session, world, evolution, receipt = bundle

    automatic = enable(session)

    with pytest.raises(ValueError):

        enable(session, protons=2000)

    assert session.automatic_nuclear_evolution is automatic

    assert automatic.configuration.protons == 1000

    assert automatic.configuration.neutrons == 150

    advance(bundle, 11)

    assert automatic.record.state.total_nucleons == 1150


def test_late_configuration_is_rejected(factory):

    bundle = factory()

    session, world, evolution, receipt = bundle

    advance(bundle, 1)

    with pytest.raises(
        RuntimeError,
        match="physical zero",
    ):

        enable(session)

    assert session.automatic_nuclear_evolution is None

    assert_no_initial(world)

    assert_no_nuclei(world)


def test_owner_loss_stops_before_clock_advance(
    factory,
    monkeypatch,
):

    bundle = factory()

    session, world, evolution, receipt = bundle

    automatic = enable(session)

    advance(bundle, 6)

    reference = session.reference_tick

    monkeypatch.setattr(
        world,
        AUTHORITY,
        object(),
    )

    with pytest.raises(RuntimeError):

        session.step()

    assert session.reference_tick == reference

    assert world.physics["time"].tick == 6

    assert automatic.last_tick == 6

    assert session.failure is not None

    assert_no_nuclei(world)


def test_opt_in_is_required(factory):

    bundle = factory()

    session, world, evolution, receipt = bundle

    advance(bundle, 16)

    assert session.automatic_nuclear_evolution is None

    assert evolution.particles.record is not None

    assert_no_initial(world)

    assert_no_nuclei(world)

    assert len(world.world["cosmic_history"]) == 7


def test_unreachable_window_does_not_create_nuclei(factory):

    bundle = factory()

    session, world, evolution, receipt = bundle

    policy = PrimordialNucleosynthesisPolicy(
        min_ticks_after_particles=20,
        maximum_temperature_ratio=0.4,
        minimum_energy_density_ratio=0.015,
    )

    automatic = enable(
        session,
        policy=policy,
    )

    advance(bundle, 30)

    assert automatic.initial_population.total_nucleons == 1150

    assert automatic.record is None

    assert automatic.last_tick == 30

    assert_no_nuclei(world)

    assert session.failure is None
