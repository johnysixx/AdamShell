"""Causal ownership of the primordial particle catalogue."""

import random

from dataclasses import FrozenInstanceError, replace

import pytest

import universe.energy_gate as gate_module

from universe.particles import Particles

from universe.physical_formation_result_state import (
    ParticleFormationResult,
)

from universe.primordial_cosmology_runtime import (
    PrimordialCosmologyRuntime,
)

from universe.radiation_expansion_policy import (
    RadiationExpansionPolicy,
)

from genesis.day0_live_session import (
    create_day0_live_session,
)


def owner_type():

    from universe.primordial_particle_formation import (
        PrimordialParticleFormation,
    )

    return PrimordialParticleFormation


@pytest.fixture
def origin(monkeypatch):

    previous_random = random.getstate()

    try:

        random.seed(100742)

        # Isolated fixture only.
        # Full Planck origin is covered separately.

        monkeypatch.setattr(
            gate_module,
            "PLANCK_ENERGY_THRESHOLD_J",
            268961224.96362746 / 2.0,
        )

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

        yield session, receipt

    finally:

        random.setstate(previous_random)


@pytest.fixture
def live(origin):

    session, receipt = origin

    runtime = PrimordialCosmologyRuntime.attach(
        session.universe,
        RadiationExpansionPolicy(
            expansion_per_tick=0.5
        ),
    )

    return session, receipt, runtime


def attach(runtime, threshold=0.5):

    return owner_type().attach(
        runtime,
        temperature_threshold=threshold,
    )


def advance(session, runtime, count):

    for _ in range(count):

        assert session.step().ok

        runtime.synchronize()


def test_direct_particle_formation_cannot_bypass_cosmology(
    live,
):

    session, receipt, runtime = live

    world = session.universe

    history = tuple(
        world.world["cosmic_history"]
    )

    foreign = Particles(world)

    with pytest.raises(RuntimeError):

        foreign.form_particles()

    assert foreign.result is None

    assert not foreign.elementary_particles

    assert "particles" not in world.world

    owner = attach(runtime)

    for operation in (
        foreign.form_particles,
        foreign._form_particles_atomic,
        foreign._form_particles_unprotected,
        foreign.form_quarks,
        foreign.form_nucleons,
        foreign.record_history,
        foreign.write_to_world,
        owner.process.form_particles,
        owner.process.write_to_world,
    ):

        with pytest.raises(RuntimeError):

            operation()

    assert owner.record is None

    assert "particles" not in world.world

    assert tuple(
        world.world["cosmic_history"]
    ) == history

    assert world.physical_origin_receipt is receipt


def test_particle_formation_requires_temperature_threshold(
    live,
):

    session, receipt, runtime = live

    world = session.universe

    owner = attach(runtime)

    history = world.world["cosmic_history"]

    initial_history = tuple(history)

    assert owner.form_if_ready() is None

    for tick in range(1, 6):

        advance(session, runtime, 1)

        assert runtime.state.physical_tick == tick

        assert runtime.state.temperature_ratio > 0.5

        assert owner.form_if_ready() is None

        assert owner.record is None

        assert "particles" not in world.world

        assert tuple(history) == initial_history

    advance(session, runtime, 1)

    conditions = runtime.state

    assert conditions.physical_tick == 6

    assert conditions.temperature_ratio == 0.5

    result = owner.form_if_ready()

    assert isinstance(
        result,
        ParticleFormationResult,
    )

    record = owner.record

    assert record.conditions is conditions

    assert record.result is result

    assert record.physical_tick == 6

    assert record.conditions.origin_receipt is receipt

    assert record.event is history[-1]

    assert record.event.name == "particles_formed"

    assert len(history) == 7

    assert tuple(history[:6]) == initial_history

    assert len(world.big_bang.phases) == 6

    assert len(result.elementary_particles) == 18

    assert len(result.composite_particles) == 2

    assert world.spacetime.time_axis.tick == 6

    assert world.physics["time"].tick == 6

    with pytest.raises(FrozenInstanceError):

        record.conditions = runtime.state


def test_canonical_owner_and_particle_identity_are_stable(
    live,
):

    session, receipt, runtime = live

    world = session.universe

    owner = attach(runtime)

    assert attach(runtime) is owner

    with pytest.raises(ValueError):

        attach(runtime, 0.25)

    advance(session, runtime, 6)

    first = owner.form_if_ready()

    record = owner.record

    proton = first.composite_particles["proton"]

    public = world.world["particles"]

    history = tuple(
        world.world["cosmic_history"]
    )

    advance(session, runtime, 2)

    assert runtime.state.physical_tick == 8

    for _ in range(10):

        assert owner.form_if_ready() is first

        assert owner.record is record

        assert owner.record.physical_tick == 6

        assert (
            owner.process.composite_particles["proton"]
            is proton
        )

    assert attach(runtime) is owner

    assert world.world["particles"] is public

    assert tuple(
        world.world["cosmic_history"]
    ) == history

    with pytest.raises(RuntimeError):

        Particles(world).form_particles()


def test_failed_causal_formation_can_retry(
    live,
    monkeypatch,
):

    session, receipt, runtime = live

    world = session.universe

    owner = attach(runtime)

    advance(session, runtime, 6)

    conditions = runtime.state

    history = world.world["cosmic_history"]

    previous = tuple(history)

    original_write = owner.process.write_to_world

    def fail():

        original_write()

        raise RuntimeError(
            "G02_CAUSAL_PARTICLE_PUBLICATION_FAILURE"
        )

    with monkeypatch.context() as patch:

        patch.setattr(
            owner.process,
            "write_to_world",
            fail,
        )

        failure = owner.form_if_ready()

    assert failure.type == "quantum_error"

    assert failure.cronenberg in world.cronenbergs

    assert owner.record is None

    assert owner.process.result is None

    assert not owner.process.elementary_particles

    assert not owner.process.composite_particles

    assert "particles" not in world.world

    assert tuple(history) == previous

    assert runtime.state is conditions

    assert world.spacetime.time_axis.tick == 6

    result = owner.form_if_ready()

    assert isinstance(
        result,
        ParticleFormationResult,
    )

    assert owner.record.conditions is conditions

    assert owner.record.result is result

    assert len(history) == 7

    assert owner.form_if_ready() is result


def test_unsynchronized_or_stale_cosmology_is_rejected(
    live,
    monkeypatch,
):

    session, receipt, runtime = live

    world = session.universe

    owner = attach(runtime)

    assert session.step().ok

    with pytest.raises(RuntimeError):

        owner.form_if_ready()

    runtime.synchronize()

    with monkeypatch.context() as patch:

        patch.setitem(
            world.world,
            "primordial_cosmology",
            replace(runtime.state),
        )

        with pytest.raises(RuntimeError):

            owner.form_if_ready()

    with monkeypatch.context() as patch:

        patch.setattr(
            world,
            "primordial_particle_formation",
            object(),
        )

        with pytest.raises(RuntimeError):

            owner.form_if_ready()

    assert owner.form_if_ready() is None

    assert owner.record is None

    assert "particles" not in world.world


def test_invalid_threshold_and_late_attachment_are_rejected(
    live,
):

    session, receipt, runtime = live

    world = session.universe

    for invalid in (
        0,
        1,
        -0.5,
        1.5,
        True,
        None,
        "0.5",
        float("nan"),
        float("inf"),
        10 ** 400,
    ):

        with pytest.raises((TypeError, ValueError)):

            attach(runtime, invalid)

    assert not hasattr(
        world,
        "primordial_particle_formation",
    )

    advance(session, runtime, 1)

    with pytest.raises(RuntimeError):

        attach(runtime)

    assert not hasattr(
        world,
        "primordial_particle_formation",
    )

    assert "particles" not in world.world


def test_existing_reference_publication_cannot_be_adopted(
    origin,
):

    session, receipt = origin

    world = session.universe

    # Legacy reference behaviour remains supported
    # until the cosmology runtime is explicitly attached.

    legacy = Particles(world)

    result = legacy.form_particles()

    assert isinstance(
        result,
        ParticleFormationResult,
    )

    public = world.world["particles"]

    history = tuple(
        world.world["cosmic_history"]
    )

    runtime = PrimordialCosmologyRuntime.attach(
        world,
        RadiationExpansionPolicy(
            expansion_per_tick=0.5
        ),
    )

    with pytest.raises(RuntimeError):

        attach(runtime)

    assert world.world["particles"] is public

    assert tuple(
        world.world["cosmic_history"]
    ) == history

    assert not hasattr(
        world,
        "primordial_particle_formation",
    )
