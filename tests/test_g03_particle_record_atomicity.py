"""Particle publication and its record form one transaction."""

import random

from dataclasses import fields

import pytest

import universe.energy_gate as gate_module

import universe.primordial_particle_formation as owner_module

from genesis.day0_live_session import (
    create_day0_live_session,
)

from universe.universe import Universe
from universe.particles import Particles

from universe.particles_process_state import (
    ParticlesProcessState,
)

from universe.primordial_cosmology_runtime import (
    PrimordialCosmologyRuntime,
)

from universe.radiation_expansion_policy import (
    RadiationExpansionPolicy,
)

from universe.primordial_particle_formation import (
    PrimordialParticleFormation,
    PrimordialParticleFormationRecord,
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


@pytest.fixture
def factory(monkeypatch):

    previous_random = random.getstate()

    monkeypatch.setattr(
        gate_module,
        "PLANCK_ENERGY_THRESHOLD_J",
        268961224.96362746 / 2.0,
    )

    def construct(mode):

        random.seed(100762)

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
            owner = evolution.particles

        else:

            runtime = PrimordialCosmologyRuntime.attach(
                world,
                RadiationExpansionPolicy(
                    expansion_per_tick=0.5,
                ),
            )

            owner = PrimordialParticleFormation.attach(
                runtime,
                temperature_threshold=0.5,
            )

        return session, world, runtime, owner, receipt

    try:

        yield construct

    finally:

        random.setstate(previous_random)


def advance(session, runtime, owner, mode):

    assert session.step().ok

    if mode == "manual":

        runtime.synchronize()

        return owner.form_if_ready()

    return owner.process.result


def capture_process(process):

    return (
        process.state,
        process.result,
        process.public_state,
        process.particle_state,
        tuple(
            (field.name, getattr(
                process.particle_state, field.name
            ))
            for field in fields(process.particle_state)
        ),
        tuple(
            (
                name,
                getattr(process, name),
                dict(getattr(process, name)),
            )
            for name in REGISTRIES
        ),
    )


def assert_process_restored(process, before):

    (
        state,
        result,
        public,
        formation,
        flags,
        registries,
    ) = before

    assert process.state is state

    assert process.result is result

    assert process.public_state is public

    assert process.particle_state is formation

    for name, value in flags:

        assert getattr(formation, name) is value

    for name, registry, contents in registries:

        assert getattr(process, name) is registry

        assert registry == contents

    assert not process._formation_in_progress


def assert_complete(world, runtime, owner, receipt):

    process = owner.process
    record = owner.record

    assert isinstance(
        record,
        PrimordialParticleFormationRecord,
    )

    assert isinstance(
        record.result,
        ParticleFormationResult,
    )

    assert record.result is process.result

    assert record.conditions.origin_receipt is receipt

    assert record.physical_tick == 6

    assert record.conditions.temperature_ratio == 0.5

    assert process.state is ParticlesProcessState.FORMED

    assert len(process.elementary_particles) == 18

    assert set(process.composite_particles) == {
        "proton", "neutron"
    }

    for name in REGISTRIES:

        registry = getattr(process, name)
        recorded = getattr(record.result, name)

        assert set(registry) == set(recorded)

        for key in registry:

            assert registry[key] is recorded[key]

    assert world.world["particles"] is process.public_state

    history = world.world["cosmic_history"]

    assert sum(
        event.name == "particles_formed"
        for event in history
    ) == 1

    assert sum(
        event is record.event
        for event in history
    ) == 1

    assert len(world.big_bang.phases) == 6

    assert world.physical_origin_receipt is receipt

    assert owner._active_conditions is None

    assert not process._formation_in_progress

    return record


@pytest.mark.parametrize("mode", ("auto", "manual"))
@pytest.mark.parametrize("fault", ("constructor", "after_store"))
def test_record_failure_rolls_back(
    factory,
    monkeypatch,
    mode,
    fault,
):

    session, world, runtime, owner, receipt = factory(mode)

    for _ in range(5):

        assert advance(
            session, runtime, owner, mode
        ) is None

    process = owner.process

    before = capture_process(process)

    history = world.world["cosmic_history"]

    events = tuple(history)

    world_mapping = world.world

    assert owner.record is None

    assert "particles" not in world_mapping

    marker = "G03_PARTICLE_RECORD_FAILURE_" + fault

    def fail_constructor(*args, **kwargs):

        raise RuntimeError(marker)

    with monkeypatch.context() as patch:

        if fault == "constructor":

            patch.setattr(
                owner_module,
                "PrimordialParticleFormationRecord",
                fail_constructor,
            )

        else:

            original_publish = (
                PrimordialParticleFormation
                ._publish_formation_record
            )

            def fail_after_store(
                self,
                process,
                result,
                event,
            ):

                original_publish(
                    self,
                    process,
                    result,
                    event,
                )

                assert self.record is not None

                raise RuntimeError(marker)

            patch.setattr(
                PrimordialParticleFormation,
                "_publish_formation_record",
                fail_after_store,
            )

        if mode == "auto":

            with pytest.raises(RuntimeError):

                session.step()

            error = None

        else:

            assert session.step().ok

            runtime.synchronize()

            try:

                error = owner.form_if_ready()

            except RuntimeError as caught:

                # The original implementation raises here,
                # leaving the already published catalogue.

                assert marker in str(caught)

                error = None

    assert owner.record is None

    assert process.result is None

    assert "particles" not in world_mapping

    assert_process_restored(process, before)

    assert world.world is world_mapping

    assert world.world["cosmic_history"] is history

    assert tuple(history) == events

    assert len(history) == 6

    assert owner._active_conditions is None

    assert world.physical_origin_receipt is receipt

    assert session.reference_tick == 6

    assert world.physics["time"].tick == 6

    assert world.spacetime.time_axis.tick == 6

    assert runtime.state.physical_tick == 6

    assert runtime.state.temperature_ratio == 0.5

    assert any(
        item.origin.error_message == marker
        for item in world.cronenbergs
    )

    if mode == "auto":

        assert session.failure is not None

        assert "Particle evolution failed" in session.failure

        for operation in (
            session.step,
            owner.form_if_ready,
            process.form_particles,
            world.tick,
        ):

            with pytest.raises(RuntimeError):

                operation()

        assert owner.record is None

        assert process.result is None

        assert "particles" not in world_mapping

        assert tuple(history) == events

    else:

        assert error is not None

        assert error.type == "quantum_error"

        assert error.cronenberg in world.cronenbergs

        assert error.cronenberg.origin.error_message == marker

        assert session.failure is None

        result = owner.form_if_ready()

        record = assert_complete(
            world, runtime, owner, receipt
        )

        assert result is record.result

        assert owner.form_if_ready() is result


@pytest.mark.parametrize("mode", ("auto", "manual"))
def test_successful_record_is_published_once(factory, mode):

    session, world, runtime, owner, receipt = factory(mode)

    for _ in range(5):

        assert advance(
            session, runtime, owner, mode
        ) is None

    result = advance(
        session, runtime, owner, mode
    )

    record = assert_complete(
        world, runtime, owner, receipt
    )

    assert result is record.result

    assert record.conditions is runtime.state

    public = owner.process.public_state

    proton = result.composite_particles["proton"]

    neutron = result.composite_particles["neutron"]

    for _ in range(6):

        assert advance(
            session, runtime, owner, mode
        ) is result

        assert owner.record is record

        assert owner.process.public_state is public

        assert (
            owner.process.composite_particles["proton"]
            is proton
        )

        assert (
            owner.process.composite_particles["neutron"]
            is neutron
        )

    assert runtime.state.physical_tick == 12

    assert len(world.world["cosmic_history"]) == 7

    assert "atomic_nuclei" not in world.world


def test_record_publication_requires_active_transaction(factory):

    session, world, runtime, owner, receipt = factory(
        "manual"
    )

    for _ in range(6):

        assert session.step().ok

        runtime.synchronize()

    process = owner.process

    before = capture_process(process)

    history = tuple(world.world["cosmic_history"])

    with pytest.raises(RuntimeError):

        owner._publish_formation_record(
            process,
            None,
            None,
        )

    assert owner.record is None

    assert_process_restored(process, before)

    assert tuple(world.world["cosmic_history"]) == history

    assert "particles" not in world.world

    result = owner.form_if_ready()

    record = assert_complete(
        world, runtime, owner, receipt
    )

    with pytest.raises(RuntimeError):

        owner._publish_formation_record(
            process,
            result,
            record.event,
        )

    assert owner.record is record


def test_legacy_particles_do_not_require_cosmology_owner():

    world = Universe()

    world.start_big_bang()

    process = Particles(world)

    result = process.form_particles()

    assert isinstance(
        result,
        ParticleFormationResult,
    )

    assert process.form_particles() is result

    assert "particles" in world.world

    assert len(world.world["cosmic_history"]) == 7

    assert not hasattr(
        world, "primordial_particle_formation"
    )
