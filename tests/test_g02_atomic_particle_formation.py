"""Single-process particle formation atomicity."""

import random

import pytest

from universe.universe import Universe

from universe.particles import Particles

from universe.particles_process_state import (
    ParticlesProcessState,
)

from universe.physical_formation_result_state import (
    ParticleFormationResult,
)


REGISTRIES = (
    "elementary_particles",
    "composite_particles",
    "fields",
    "interactions",
)


@pytest.fixture(autouse=True)
def deterministic_random():

    before = random.getstate()

    try:

        random.seed(100741)

        yield

    finally:

        random.setstate(before)


@pytest.fixture
def process():

    world = Universe()

    world.start_big_bang()

    return Particles(world)


def capture(process):

    world = process.universe

    return (
        process.state,
        process.particle_state,
        process.particle_state.to_dict(),
        process.public_state,
        process.result,
        tuple(
            (
                name,
                getattr(process, name),
                dict(getattr(process, name)),
            )
            for name in REGISTRIES
        ),
        world.world.get("cosmic_history"),
        tuple(
            world.world.get("cosmic_history", ())
        ),
        "cosmic_history" in world.world,
        world.world.get("particles"),
        "particles" in world.world,
    )


def assert_restored(process, before):

    (
        state,
        formation_state,
        formation_values,
        public,
        result,
        registries,
        history,
        history_events,
        had_history,
        published,
        had_publication,
    ) = before

    world = process.universe

    assert process.state is state, (
        "G02_PARTICLE_ROLLBACK_STATE"
    )

    assert process.particle_state is formation_state

    assert (
        formation_state.to_dict()
        == formation_values
    )

    assert process.public_state is public

    assert process.result is result

    for name, registry, contents in registries:

        assert getattr(process, name) is registry

        assert registry == contents

    assert (
        "cosmic_history" in world.world
    ) is had_history

    if had_history:

        assert (
            world.world["cosmic_history"]
            is history
        )

        assert tuple(history) == history_events

        assert all(
            current is previous
            for current, previous in zip(
                history,
                history_events,
            )
        )

    assert (
        "particles" in world.world
    ) is had_publication

    if had_publication:

        assert (
            world.world["particles"]
            is published
        )


def test_repeated_formation_preserves_identity(process):

    world = process.universe

    first = process.form_particles()

    assert isinstance(
        first,
        ParticleFormationResult,
    )

    proton = first.composite_particles["proton"]

    neutron = first.composite_particles["neutron"]

    history = world.world["cosmic_history"]

    events = tuple(history)

    published = process.public_state

    second = process.form_particles()

    assert second is first, (
        "G02_PARTICLE_RESULT_RECREATED"
    )

    assert process.result is first

    assert (
        process.composite_particles["proton"]
        is proton
    )

    assert (
        process.composite_particles["neutron"]
        is neutron
    )

    assert process.public_state is published

    assert world.world["particles"] is published

    assert world.world["cosmic_history"] is history

    assert tuple(history) == events

    assert len(history) == 7

    assert len(world.big_bang.phases) == 6


def test_failed_publication_rolls_back_and_retries(
    process,
    monkeypatch,
):

    world = process.universe

    before = capture(process)

    original_write = process.write_to_world

    def fail():

        original_write()

        raise RuntimeError(
            "G02_PARTICLE_PUBLICATION_FAILURE"
        )

    with monkeypatch.context() as patch:

        patch.setattr(
            process,
            "write_to_world",
            fail,
        )

        failure = process.form_particles()

    assert failure.type == "quantum_error"

    assert failure.cronenberg in world.cronenbergs

    assert_restored(process, before)

    assert len(world.big_bang.phases) == 6

    assert process.state is ParticlesProcessState.READY

    retry = process.form_particles()

    assert isinstance(
        retry,
        ParticleFormationResult,
    )

    assert process.form_particles() is retry

    assert len(
        world.world["cosmic_history"]
    ) == 7

    assert len(retry.elementary_particles) == 18

    assert set(retry.composite_particles) == {
        "proton",
        "neutron",
    }


def test_midformation_failure_restores_objects(
    process,
    monkeypatch,
):

    before = capture(process)

    original_nucleons = process.form_nucleons

    def fail():

        original_nucleons()

        raise RuntimeError(
            "G02_PARTICLE_NUCLEON_FAILURE"
        )

    with monkeypatch.context() as patch:

        patch.setattr(
            process,
            "form_nucleons",
            fail,
        )

        failure = process.form_particles()

    assert failure.type == "quantum_error"

    assert_restored(process, before)

    assert not process.elementary_particles

    assert not process.composite_particles

    assert not process.fields

    assert not process.interactions

    assert isinstance(
        process.form_particles(),
        ParticleFormationResult,
    )


def test_failure_without_history_removes_publication(
    monkeypatch,
):

    # Legacy reference-definition behavior remains
    # supported before a physical origin.

    world = Universe()

    process = Particles(world)

    before = capture(process)

    assert "cosmic_history" not in world.world

    assert "particles" not in world.world

    original_write = process.write_to_world

    def fail():

        original_write()

        raise RuntimeError(
            "G02_PARTICLE_NEW_HISTORY_FAILURE"
        )

    with monkeypatch.context() as patch:

        patch.setattr(
            process,
            "write_to_world",
            fail,
        )

        failure = process.form_particles()

    assert failure.type == "quantum_error"

    assert_restored(process, before)

    assert not world.physical_universe_started

    result = process.form_particles()

    assert isinstance(
        result,
        ParticleFormationResult,
    )

    assert len(
        world.world["cosmic_history"]
    ) == 1

    assert not world.physical_universe_started


def test_reentrant_formation_is_rejected(
    process,
    monkeypatch,
):

    before = capture(process)

    with monkeypatch.context() as patch:

        patch.setattr(
            process,
            "form_quarks",
            process.form_particles,
        )

        failure = process.form_particles()

    assert failure.type == "quantum_error"

    assert "already in progress" in (
        failure.cronenberg.origin.error_message
    )

    assert_restored(process, before)

    result = process.form_particles()

    assert isinstance(
        result,
        ParticleFormationResult,
    )

    assert process.form_particles() is result


def test_stale_completed_publication_is_rejected(
    process,
    monkeypatch,
):

    world = process.universe

    first = process.form_particles()

    history = tuple(
        world.world["cosmic_history"]
    )

    with monkeypatch.context() as patch:

        patch.setitem(
            world.world,
            "particles",
            dict(process.public_state),
        )

        with pytest.raises(
            RuntimeError,
            match="publication",
        ):

            process.form_particles()

    assert process.form_particles() is first

    assert tuple(
        world.world["cosmic_history"]
    ) == history
