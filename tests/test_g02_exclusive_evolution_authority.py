"""Exclusive automatic evolution and fail-stop boundaries."""

import random

import pytest

import universe.energy_gate as gate_module

from genesis.day0_live_session import (
    create_day0_live_session,
)

from universe.primordial_cosmology_runtime import (
    PrimordialCosmologyRuntime,
)

from universe.reference_time_dispatch import (
    advance_reference_tick,
)


@pytest.fixture
def live(monkeypatch):

    previous_random = random.getstate()

    try:

        random.seed(100753)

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

        assert session.step().ok
        assert session.step().ok

        world = session.universe

        receipt = session.request_physical_origin(
            world.meeting_place
        )

        assert receipt is not None

        evolution = session.enable_primordial_evolution(
            expansion_per_tick=0.5,
            temperature_threshold=0.5,
        )

        yield session, world, evolution, receipt

    finally:

        random.setstate(previous_random)


def coordinates(session, world, evolution):

    return (
        session.reference_tick,
        world.physics["time"].tick,
        world.spacetime.time_axis.tick,
        evolution.cosmology.state,
        evolution.particles.record,
        tuple(world.world["cosmic_history"]),
    )


def test_direct_reference_entry_points_are_rejected(live):

    session, world, evolution, receipt = live

    before = coordinates(
        session, world, evolution
    )

    for operation in (
        world.tick,
        world.tick_universe,
        world.tick_reference,
        lambda: advance_reference_tick(world),
    ):

        with pytest.raises(RuntimeError):

            operation()

        assert coordinates(
            session, world, evolution
        ) == before

    assert session.failure is None

    assert session.step().ok

    assert session.reference_tick == 3

    assert world.spacetime.time_axis.tick == 1

    assert evolution.cosmology.state.physical_tick == 1


def test_direct_physical_clock_is_rejected(live):

    session, world, evolution, receipt = live

    before = coordinates(
        session, world, evolution
    )

    with pytest.raises(RuntimeError):

        world.tick_spacetime()

    with pytest.raises(RuntimeError):

        world._advance_managed_physical_clock(
            world.spacetime,
            world.physics["gravity"],
            0.01,
        )

    assert coordinates(
        session, world, evolution
    ) == before

    assert session.failure is None

    assert session.step().ok

    assert world.spacetime.time_axis.tick == 1


def test_manual_evolution_is_rejected_in_auto_mode(live):

    session, world, evolution, receipt = live

    before = coordinates(
        session, world, evolution
    )

    for operation in (
        evolution.cosmology.synchronize,
        evolution.particles.form_if_ready,
        lambda: evolution.after_step(
            evolution.cosmology.state
        ),
    ):

        with pytest.raises(RuntimeError):

            operation()

    assert coordinates(
        session, world, evolution
    ) == before

    assert session.failure is None

    assert session.step().ok


def test_failed_cosmology_cannot_resume_indirectly(
    live,
    monkeypatch,
):

    session, world, evolution, receipt = live

    initial = evolution.cosmology.state

    original_publish = (
        PrimordialCosmologyRuntime._publish_state
    )

    def fail(owner, state):

        original_publish(owner, state)

        raise RuntimeError(
            "G02_EXCLUSIVE_COSMOLOGY_FAILURE"
        )

    with monkeypatch.context() as patch:

        patch.setattr(
            PrimordialCosmologyRuntime,
            "_publish_state",
            fail,
        )

        with pytest.raises(
            RuntimeError,
            match="G02_EXCLUSIVE_COSMOLOGY_FAILURE",
        ):

            session.step()

    assert session.failure is not None

    assert evolution.cosmology.state is initial

    assert world.spacetime.time_axis.tick == 1

    assert session.reference_tick == 3

    before = coordinates(
        session, world, evolution
    )

    for operation in (
        session.step,
        evolution.cosmology.synchronize,
        evolution.particles.form_if_ready,
        world.tick,
        world.tick_reference,
        world.tick_spacetime,
    ):

        with pytest.raises(RuntimeError):

            operation()

        assert coordinates(
            session, world, evolution
        ) == before

    assert world.physical_origin_receipt is receipt


def test_failed_particles_cannot_resume_indirectly(
    live,
    monkeypatch,
):

    session, world, evolution, receipt = live

    for _ in range(5):

        assert session.step().ok

    process = evolution.particles.process

    original_write = process.write_to_world

    def fail():

        original_write()

        raise RuntimeError(
            "G02_EXCLUSIVE_PARTICLE_FAILURE"
        )

    with monkeypatch.context() as patch:

        patch.setattr(
            process,
            "write_to_world",
            fail,
        )

        with pytest.raises(
            RuntimeError,
            match="Particle evolution failed",
        ):

            session.step()

    assert session.failure is not None

    assert evolution.particles.record is None

    assert process.result is None

    assert "particles" not in world.world

    assert world.spacetime.time_axis.tick == 6

    assert evolution.cosmology.state.physical_tick == 6

    before = coordinates(
        session, world, evolution
    )

    for operation in (
        evolution.particles.form_if_ready,
        evolution.cosmology.synchronize,
        process.form_particles,
        world.tick,
        session.step,
    ):

        with pytest.raises(RuntimeError):

            operation()

        assert coordinates(
            session, world, evolution
        ) == before

    assert len(world.world["cosmic_history"]) == 6

    assert world.physical_origin_receipt is receipt


def test_reference_origin_offset_is_preserved(live):

    session, world, evolution, receipt = live

    history = world.world["cosmic_history"]

    initial = evolution.cosmology.state

    for tick in range(1, 13):

        assert session.step().ok

        assert (
            session.reference_tick
            == 2 + tick
        )

        assert (
            world.physics["time"].tick
            == world.spacetime.time_axis.tick
            == evolution.cosmology.state.physical_tick
            == tick
        )

    assert evolution.origin_reference_tick == 2

    assert initial.physical_tick == 0

    assert evolution.particles.record.physical_tick == 6

    assert len(history) == 7

    assert len(world.big_bang.phases) == 6

    assert world.physical_origin_receipt is receipt


def test_forged_reference_offset_fails_before_advance(
    live,
    monkeypatch,
):

    session, world, evolution, receipt = live

    from universe.local_time_schedule import (
        LocalTimeSchedule,
    )

    monkeypatch.setattr(
        world,
        "_local_time_schedule",
        LocalTimeSchedule(3),
    )

    before = coordinates(
        session, world, evolution
    )

    with pytest.raises(
        RuntimeError,
        match="reference offset",
    ):

        session.step()

    assert coordinates(
        session, world, evolution
    ) == before

    assert session.failure is not None
