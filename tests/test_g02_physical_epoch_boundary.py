"""Prevent later physical layers from entering the G02 epoch."""

import random

import pytest

import universe.energy_gate as gate_module

from genesis.day0_live_session import (
    create_day0_live_session,
)

from universe.atomic_nuclei import AtomicNuclei
from universe.atoms import Atoms
from universe.cosmic_clouds import CosmicClouds
from universe.universe import Universe

from universe.primordial_cosmology_runtime import (
    PrimordialCosmologyRuntime,
)

from universe.radiation_expansion_policy import (
    RadiationExpansionPolicy,
)

from universe.physical_record_state import (
    CosmicHistoryEvent,
)

from universe.physical_formation_result_state import (
    AtomicNucleiFormationResult,
    AtomFormationResult,
)

from universe.stellar_formation_result_state import (
    CosmicCloudFormationResult,
)


LAYERS = (
    (
        AtomicNuclei,
        "atomic_nuclei",
        "form_light_nuclei",
        "_form_light_nuclei_unprotected",
        "nuclei",
        AtomicNucleiFormationResult,
    ),
    (
        Atoms,
        "atoms",
        "form_reference_atoms",
        "_form_reference_atoms_unprotected",
        "atoms",
        AtomFormationResult,
    ),
    (
        CosmicClouds,
        "cosmic_clouds",
        "form_germinal_clouds",
        "_form_germinal_clouds_unprotected",
        "clouds",
        CosmicCloudFormationResult,
    ),
)


@pytest.fixture
def origin(monkeypatch):

    previous_random = random.getstate()

    try:

        random.seed(100754)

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

        yield session, world, receipt

    finally:

        random.setstate(previous_random)


def enable(session):

    return session.enable_primordial_evolution(
        expansion_per_tick=0.5,
        temperature_threshold=0.5,
    )


def capture(world, evolution):

    return (
        world.world.copy(),
        tuple(world.world["cosmic_history"]),
        tuple(world.big_bang.phases),
        world.physical_origin_receipt,
        world.physics["time"].tick,
        world.spacetime.time_axis.tick,
        evolution.cosmology.state,
        evolution.particles.record,
        getattr(world, "cosmic_clouds_layer", None),
        tuple(world.cronenbergs),
    )


@pytest.mark.parametrize("layer", LAYERS)
def test_later_layer_constructor_is_blocked(
    origin,
    layer,
):

    session, world, receipt = origin

    cls, key, _, _, _, _ = layer

    evolution = enable(session)

    before = capture(world, evolution)

    with pytest.raises(RuntimeError):

        cls(world)

    assert capture(world, evolution) == before

    assert key not in world.world

    assert session.failure is None

    assert session.step().ok

    assert evolution.cosmology.state.physical_tick == 1


@pytest.mark.parametrize("layer", LAYERS)
def test_preexisting_empty_process_cannot_form_or_publish(
    origin,
    layer,
):

    session, world, receipt = origin

    cls, key, entry, internal, registry, _ = layer

    # Empty compatibility objects may already exist.
    # They must not acquire authority to form matter.

    process = cls(world)

    original_public = process.public_state

    original_state = process.state

    original_registry = getattr(process, registry)

    evolution = enable(session)

    operations = [
        getattr(process, entry),
        getattr(process, internal),
        process.record_history,
        process.write_to_world,
        process._refresh_public_state,
    ]

    if cls is AtomicNuclei:

        operations.append(
            lambda: process.add_nucleus(
                name="unauthorized_nucleus",
                protons=1,
                neutrons=0,
                element_name="hydrogen",
            )
        )

    elif cls is Atoms:

        operations.extend([
            process.ensure_periodic_table,
            lambda: process.create_neutral_atom(1),
        ])

    # Check before and after the canonical particle
    # catalogue becomes available.

    for physical_tick in (0, 6, 12):

        while (
            evolution.cosmology.state.physical_tick
            < physical_tick
        ):

            assert session.step().ok

        before = capture(world, evolution)

        for operation in operations:

            with pytest.raises(RuntimeError):

                operation()

            assert capture(world, evolution) == before

            assert process.result is None

            assert process.state is original_state

            assert process.public_state is original_public

            assert (
                getattr(process, registry)
                is original_registry
            )

            assert not original_registry

            assert key not in world.world

        assert session.failure is None

    assert evolution.particles.record.physical_tick == 6

    assert len(world.world["cosmic_history"]) == 7

    assert len(world.big_bang.phases) == 6

    assert world.physical_origin_receipt is receipt


@pytest.mark.parametrize("layer", LAYERS)
def test_existing_later_publication_cannot_be_adopted(
    origin,
    layer,
):

    session, world, receipt = origin

    cls, key, entry, _, _, result_type = layer

    process = cls(world)

    result = getattr(process, entry)()

    assert isinstance(result, result_type)

    published = world.world[key]

    history = world.world["cosmic_history"]

    events = tuple(history)

    before_world = world.world.copy()

    with pytest.raises(
        RuntimeError,
        match="later physical",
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

    assert not hasattr(
        world,
        "_g02_automatic_evolution",
    )

    assert world.world == before_world

    assert world.world[key] is published

    assert world.world["cosmic_history"] is history

    assert tuple(history) == events

    assert session.failure is None

    assert world.physical_origin_receipt is receipt


def test_later_history_without_publication_is_rejected(
    origin,
):

    session, world, receipt = origin

    history = world.world["cosmic_history"]

    event = CosmicHistoryEvent(
        name="light_atomic_nuclei_formed",
        description="Isolated epoch boundary test.",
    )

    history.append(event)

    before = world.world.copy()

    with pytest.raises(
        RuntimeError,
        match="later physical",
    ):

        enable(session)

    assert world.world == before

    assert history[-1] is event

    assert session.primordial_evolution is None

    assert "atomic_nuclei" not in world.world

    assert not hasattr(
        world,
        "primordial_cosmology",
    )

    assert world.physical_origin_receipt is receipt


def test_manual_cosmology_has_same_epoch_boundary(
    origin,
):

    session, world, receipt = origin

    runtime = PrimordialCosmologyRuntime.attach(
        world,
        RadiationExpansionPolicy(
            expansion_per_tick=0.5,
        ),
    )

    initial = runtime.state

    for cls, key, _, _, _, _ in LAYERS:

        with pytest.raises(RuntimeError):

            cls(world)

        assert key not in world.world

    assert session.primordial_evolution is None

    assert session.step().ok

    assert runtime.state is initial

    assert runtime.synchronize().physical_tick == 1


@pytest.mark.parametrize("layer", LAYERS)
def test_legacy_reference_formation_remains_available(
    layer,
):

    cls, key, entry, _, registry, result_type = layer

    world = Universe()

    world.start_big_bang()

    process = cls(world)

    result = getattr(process, entry)()

    assert isinstance(
        result,
        result_type,
    )

    assert getattr(process, registry)

    assert world.world[key] is process.public_state

    assert len(world.big_bang.phases) == 6

    assert len(world.world["cosmic_history"]) == 7


def test_failed_auto_session_cannot_create_later_layers(
    origin,
    monkeypatch,
):

    session, world, receipt = origin

    evolution = enable(session)

    def fail(owner, state):

        raise RuntimeError(
            "G02_EPOCH_FAIL_STOP_CONTROL"
        )

    with monkeypatch.context() as patch:

        patch.setattr(
            PrimordialCosmologyRuntime,
            "_publish_state",
            fail,
        )

        with pytest.raises(
            RuntimeError,
            match="G02_EPOCH_FAIL_STOP_CONTROL",
        ):

            session.step()

    assert session.failure is not None

    before = capture(world, evolution)

    for cls, key, _, _, _, _ in LAYERS:

        with pytest.raises(RuntimeError):

            cls(world)

        assert key not in world.world

        assert capture(world, evolution) == before

    assert world.physical_origin_receipt is receipt
