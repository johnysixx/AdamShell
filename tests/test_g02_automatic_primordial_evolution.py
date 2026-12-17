"""Automatic primordial evolution of an existing live world."""

import random

from types import SimpleNamespace

import pytest

import universe.energy_gate as gate_module

from genesis.day0_live_session import (
    create_day0_live_session,
)

from universe.primordial_cosmology_runtime import (
    PrimordialCosmologyRuntime,
)

from universe.primordial_particle_formation import (
    PrimordialParticleFormation,
)

from universe.radiation_expansion_policy import (
    RadiationExpansionPolicy,
)


@pytest.fixture
def prefysical(monkeypatch):

    previous_random = random.getstate()

    try:

        random.seed(100751)

        # Isolated fixture only.
        # No production Planck threshold modification.

        monkeypatch.setattr(
            gate_module,
            "PLANCK_ENERGY_THRESHOLD_J",
            268961224.96362746 / 2.0,
        )

        yield create_day0_live_session(
            capture_birth_energy=True,
            capture_quantum_entropy=True,
            managed_physical_origin=True,
        )

    finally:

        random.setstate(previous_random)


def originate(session):

    receipt = session.request_physical_origin(
        session.universe.meeting_place
    )

    assert receipt is not None

    return receipt


@pytest.fixture
def live(prefysical):

    receipt = originate(prefysical)

    return prefysical, receipt


def enable(session, k=0.5, threshold=0.5):

    return session.enable_primordial_evolution(
        expansion_per_tick=k,
        temperature_threshold=threshold,
    )


def test_automatic_evolution_without_manual_calls(live):

    session, receipt = live

    world = session.universe

    evolution = enable(session)

    cosmology = evolution.cosmology

    particles = evolution.particles

    initial = cosmology.state

    original_history = tuple(
        world.world["cosmic_history"]
    )

    identities = (
        world.library,
        world.meeting_place,
        world.idea_universe,
        world.spacetime,
        world.physics["time"],
        session.runtime,
        session.scene,
    )

    first_record = None
    first_result = None

    for tick in range(1, 13):

        # This is the only evolution call.

        report = session.step()

        assert report.ok

        state = cosmology.state

        assert (
            state.physical_tick
            == world.physics["time"].tick
            == world.spacetime.time_axis.tick
            == tick
        )

        assert state.origin_receipt is receipt

        assert (
            world.world["primordial_cosmology"]
            is state
        )

        if tick < 6:

            assert particles.record is None

            assert "particles" not in world.world

        else:

            if first_record is None:

                first_record = particles.record

                first_result = particles.process.result

            assert particles.record is first_record

            assert (
                particles.process.result
                is first_result
            )

            assert first_record.physical_tick == 6

            assert (
                first_record.conditions.temperature_ratio
                == 0.5
            )

    assert session.failure is None

    assert initial.physical_tick == 0

    assert len(first_result.elementary_particles) == 18

    assert len(first_result.composite_particles) == 2

    assert len(world.big_bang.phases) == 6

    assert len(world.world["cosmic_history"]) == 7

    assert tuple(
        world.world["cosmic_history"][:6]
    ) == original_history

    assert all(
        current is original
        for current, original in zip(
            (
                world.library,
                world.meeting_place,
                world.idea_universe,
                world.spacetime,
                world.physics["time"],
                session.runtime,
                session.scene,
            ),
            identities,
        )
    )


def test_activation_requires_physical_zero_and_valid_policy(
    prefysical,
):

    session = prefysical

    world = session.universe

    with pytest.raises(RuntimeError):

        enable(session)

    assert session.primordial_evolution is None

    receipt = originate(session)

    for k, threshold in (
        (0.0, 0.5),
        (True, 0.5),
        (0.5, 0.0),
        (0.5, 1.0),
        (0.5, True),
    ):

        with pytest.raises((TypeError, ValueError)):

            enable(session, k, threshold)

        assert session.primordial_evolution is None

        assert not hasattr(
            world,
            "primordial_cosmology",
        )

        assert not hasattr(
            world,
            "primordial_particle_formation",
        )

        assert "primordial_cosmology" not in world.world

    assert session.step().ok

    with pytest.raises(RuntimeError):

        enable(session)

    assert session.primordial_evolution is None

    assert world.physical_origin_receipt is receipt


def test_delayed_origin_uses_physical_not_reference_time(
    prefysical,
):

    session = prefysical

    assert session.step().ok

    assert session.step().ok

    assert session.reference_tick == 2

    assert session.primordial_evolution is None

    receipt = originate(session)

    evolution = enable(session)

    assert evolution.cosmology.state.physical_tick == 0

    assert enable(session) is evolution

    with pytest.raises(ValueError):

        enable(session, k=1.0)

    with pytest.raises(ValueError):

        enable(session, threshold=0.25)

    for tick in range(1, 7):

        assert session.step().ok

        assert session.reference_tick == tick + 2

        assert evolution.cosmology.state.physical_tick == tick

    record = evolution.particles.record

    assert record.physical_tick == 6

    assert record.conditions.origin_receipt is receipt

    assert session.reference_tick == 8

    assert session.failure is None


def test_activation_failure_rolls_back_both_owners(
    live,
    monkeypatch,
):

    session, receipt = live

    world = session.universe

    before = world.world.copy()

    original_attach = (
        PrimordialParticleFormation.attach
    )

    def fail(cls, runtime, **kwargs):

        original_attach(runtime, **kwargs)

        raise RuntimeError(
            "G02_EVOLUTION_ATTACHMENT_FAILURE"
        )

    with monkeypatch.context() as patch:

        patch.setattr(
            PrimordialParticleFormation,
            "attach",
            classmethod(fail),
        )

        with pytest.raises(
            RuntimeError,
            match="G02_EVOLUTION_ATTACHMENT_FAILURE",
        ):

            enable(session)

    assert session.primordial_evolution is None

    assert not hasattr(
        world,
        "primordial_cosmology",
    )

    assert not hasattr(
        world,
        "primordial_particle_formation",
    )

    assert world.world == before

    assert world.physical_origin_receipt is receipt

    assert session.failure is None

    evolution = enable(session)

    assert evolution.cosmology.state.physical_tick == 0

    assert session.step().ok


def test_failed_particle_formation_stops_live_session(
    live,
    monkeypatch,
):

    session, receipt = live

    world = session.universe

    evolution = enable(session)

    for _ in range(5):

        assert session.step().ok

    assert evolution.particles.record is None

    process = evolution.particles.process

    previous_history = tuple(
        world.world["cosmic_history"]
    )

    original_write = process.write_to_world

    def fail():

        original_write()

        raise RuntimeError(
            "G02_AUTOMATIC_PARTICLE_FAILURE"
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

    assert session.reference_tick == 6

    assert world.physics["time"].tick == 6

    assert world.spacetime.time_axis.tick == 6

    assert evolution.cosmology.state.physical_tick == 6

    assert evolution.particles.record is None

    assert process.result is None

    assert not process.elementary_particles

    assert not process.composite_particles

    assert "particles" not in world.world

    assert tuple(
        world.world["cosmic_history"]
    ) == previous_history

    assert world.physical_origin_receipt is receipt

    assert len(world.big_bang.phases) == 6

    with pytest.raises(
        RuntimeError,
        match="stopped after failure",
    ):

        session.step()

    assert session.reference_tick == 6


def test_failed_cosmology_publication_stops_live_session(
    live,
    monkeypatch,
):

    session, receipt = live

    world = session.universe

    evolution = enable(session)

    cosmology = evolution.cosmology

    initial = cosmology.state

    original_publish = (
        PrimordialCosmologyRuntime._publish_state
    )

    def fail(owner, state):

        original_publish(owner, state)

        raise RuntimeError(
            "G02_AUTOMATIC_COSMOLOGY_FAILURE"
        )

    with monkeypatch.context() as patch:

        patch.setattr(
            PrimordialCosmologyRuntime,
            "_publish_state",
            fail,
        )

        with pytest.raises(
            RuntimeError,
            match="G02_AUTOMATIC_COSMOLOGY_FAILURE",
        ):

            session.step()

    assert cosmology.state is initial

    assert world.world["primordial_cosmology"] is initial

    assert session.reference_tick == 1

    assert world.spacetime.time_axis.tick == 1

    assert evolution.particles.record is None

    assert session.failure is not None

    assert world.physical_origin_receipt is receipt

    with pytest.raises(RuntimeError):

        session.step()

    assert session.reference_tick == 1


def test_failed_reference_report_does_not_run_evolution(
    live,
    monkeypatch,
):

    session, receipt = live

    world = session.universe

    evolution = enable(session)

    initial = evolution.cosmology.state

    with monkeypatch.context() as patch:

        patch.setattr(
            world,
            "tick",
            lambda: SimpleNamespace(ok=False),
        )

        with pytest.raises(
            RuntimeError,
            match="Reference tick reported a failure",
        ):

            session.step()

    assert evolution.cosmology.state is initial

    assert evolution.particles.record is None

    assert world.world["primordial_cosmology"] is initial

    assert session.failure is not None

    assert session.reference_tick == 0


def test_manual_mode_remains_separate_and_stale_auto_rejected(
    live,
):

    session, receipt = live

    world = session.universe

    manual = PrimordialCosmologyRuntime.attach(
        world,
        RadiationExpansionPolicy(
            expansion_per_tick=0.5,
        ),
    )

    # Do not silently adopt manually installed owners.

    with pytest.raises(RuntimeError):

        enable(session)

    assert session.primordial_evolution is None

    assert world.primordial_cosmology is manual

    assert session.step().ok

    assert manual.state.physical_tick == 0

    assert manual.synchronize().physical_tick == 1

    # A separate automatic world must reject
    # an unauthorized reference tick before mutation.

    other = create_day0_live_session(
        capture_birth_energy=True,
        capture_quantum_entropy=True,
        managed_physical_origin=True,
    )

    originate(other)

    evolution = enable(other)

    before = other.reference_tick

    assert before == 0

    with pytest.raises(RuntimeError):

        other.universe.tick()

    assert other.reference_tick == before

    assert evolution.cosmology.state.physical_tick == 0

    assert other.failure is None

    assert other.step().ok

    assert other.reference_tick == 1

    assert evolution.cosmology.state.physical_tick == 1
