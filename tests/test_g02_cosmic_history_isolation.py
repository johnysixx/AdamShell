"""The origin history must remain separate from cosmic evolution."""

import random

import pytest

import universe.energy_gate as gate_module

from universe.universe import Universe

from universe.particles import Particles

from universe.atomic_nuclei import AtomicNuclei

from universe.physical_record_state import (
    CosmicHistoryEvent,
)

from universe.physical_formation_result_state import (
    ParticleFormationResult,
    AtomicNucleiFormationResult,
)

from genesis.day0_live_session import (
    create_day0_live_session,
)


@pytest.fixture
def managed_origin(monkeypatch):

    previous_random = random.getstate()

    try:

        random.seed(100721)

        # Isolated fixture only.
        # The production Planck threshold remains
        # unchanged outside this test.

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

        assert world.spacetime.time_axis.tick == 0

        yield session, receipt

    finally:

        random.setstate(previous_random)


def test_origin_and_global_history_have_distinct_containers():

    world = Universe()

    result = world.start_big_bang()

    bang = world.big_bang

    history = world.world["cosmic_history"]

    assert len(history) == 6

    assert len(bang.phases) == 6

    assert history is not bang.phases, (
        "G02_ORIGIN_HISTORY_ALIAS"
    )

    assert isinstance(history, list)

    assert all(
        history[index] is phase
        for index, phase in enumerate(
            result.phases
        )
    )

    assert all(
        bang.phases[index] is phase
        for index, phase in enumerate(
            result.phases
        )
    )

    event = CosmicHistoryEvent(
        name="isolated_history_control",
        description="Regression control only.",
    )

    history.append(event)

    assert history[-1] is event

    assert len(history) == 7

    assert len(bang.phases) == 6

    assert len(result.phases) == 6

    history.pop()

    assert tuple(history) == result.phases


def test_later_physical_processes_preserve_origin_history(
    managed_origin,
):

    session, receipt = managed_origin

    world = session.universe

    bang = world.big_bang

    result = bang.result

    original_phases = tuple(bang.phases)

    original_public = bang.public_state

    history = world.world["cosmic_history"]

    assert session.step().ok

    # These are isolated explicit formation calls,
    # not a new cosmological scheduling policy.

    particles = Particles(world)

    particle_result = particles.form_particles()

    assert isinstance(
        particle_result,
        ParticleFormationResult,
    )

    nuclei = AtomicNuclei(world)

    nuclear_result = nuclei.form_light_nuclei()

    assert isinstance(
        nuclear_result,
        AtomicNucleiFormationResult,
    )

    assert len(history) == 8

    assert tuple(bang.phases) == original_phases, (
        "G02_LATER_PROCESS_CONTAMINATES_ORIGIN"
    )

    assert bang.result is result

    assert result.phases == original_phases

    assert bang.public_state is original_public

    assert len(original_public["phases"]) == 6

    assert world.world["cosmic_history"] is history

    assert all(
        history[index] is phase
        for index, phase in enumerate(
            original_phases
        )
    )

    assert history[-2].name == "particles_formed"

    assert history[-1].name == (
        "light_atomic_nuclei_formed"
    )

    assert world.physical_origin_receipt is receipt

    assert world.physics["time"].tick == 1

    assert world.spacetime.time_axis.tick == 1


def test_repeated_origin_preserves_later_cosmic_history(
    managed_origin,
):

    session, receipt = managed_origin

    world = session.universe

    bang = world.big_bang

    result = bang.result

    history = world.world["cosmic_history"]

    original_phases = tuple(bang.phases)

    assert session.step().ok

    particles = Particles(world)

    assert isinstance(
        particles.form_particles(),
        ParticleFormationResult,
    )

    later_history = tuple(history)

    assert len(later_history) == 7

    assert (
        session.request_physical_origin(
            world.meeting_place
        )
        is receipt
    )

    assert world.start_big_bang() is result

    assert bang.explode() is result

    assert tuple(bang.phases) == original_phases, (
        "G02_REPEATED_ORIGIN_PHASES_CONTAMINATED"
    )

    assert world.world["cosmic_history"] is history

    assert tuple(history) == later_history

    assert result.phases == original_phases

    assert world.physical_origin_receipt is receipt

    assert world.spacetime.time_axis.tick == 1
