"""Canonical cosmological ownership and clock synchronization."""

import os
import random

from contextlib import redirect_stdout

from dataclasses import replace

import pytest

import universe.energy_gate as gate_module

from universe.universe import Universe

from universe.primordial_cosmology_state import (
    PrimordialCosmologyState,
)

from universe.radiation_expansion_policy import (
    RadiationExpansionPolicy,
)

from genesis.day0_live_session import (
    create_day0_live_session,
)


def runtime_type():

    from universe.primordial_cosmology_runtime import (
        PrimordialCosmologyRuntime,
    )

    return PrimordialCosmologyRuntime


@pytest.fixture
def live_origin(monkeypatch):

    previous_random = random.getstate()

    try:

        random.seed(100732)

        # Isolated fixture only.
        # Full Planck origin remains covered
        # by the original published G01 contracts.

        monkeypatch.setattr(
            gate_module,
            "PLANCK_ENERGY_THRESHOLD_J",
            268961224.96362746 / 2.0,
        )

        with open(
            os.devnull,
            "w",
            encoding="utf-8",
        ) as sink:

            with redirect_stdout(sink):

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


@pytest.fixture
def policy():

    return RadiationExpansionPolicy(
        expansion_per_tick=0.5
    )


def attach(world, policy):

    return runtime_type().attach(
        world,
        policy,
    )


def test_attach_canonical_origin_once(
    live_origin,
    policy,
):

    session, receipt = live_origin

    world = session.universe

    before_history = tuple(
        world.world["cosmic_history"]
    )

    before_symbolic_energy = world.energy_pool

    before_bar_energy = (
        world.meeting_place.energy_reservoir.energy_j
    )

    runtime = attach(world, policy)

    state = runtime.state

    assert isinstance(
        state,
        PrimordialCosmologyState,
    )

    assert runtime.policy is policy

    assert state.origin_receipt is receipt

    assert world.primordial_cosmology is runtime

    assert (
        world.world["primordial_cosmology"]
        is state
    )

    assert state.physical_tick == 0

    assert state.scale_factor == 1.0

    assert state.temperature_ratio == 1.0

    assert state.energy_density_ratio == 1.0

    assert attach(world, policy) is runtime

    assert attach(
        world,
        RadiationExpansionPolicy(
            expansion_per_tick=0.5
        ),
    ) is runtime

    with pytest.raises(ValueError):

        attach(
            world,
            RadiationExpansionPolicy(
                expansion_per_tick=1.0
            ),
        )

    with pytest.raises(AttributeError):

        runtime.state = state

    with pytest.raises(AttributeError):

        runtime.policy = policy

    assert runtime.state is state

    assert session.reference_tick == 0

    assert world.physics["time"].tick == 0

    assert world.spacetime.time_axis.tick == 0

    assert tuple(
        world.world["cosmic_history"]
    ) == before_history

    assert world.energy_pool == before_symbolic_energy

    assert (
        world.meeting_place.energy_reservoir.energy_j
        == before_bar_energy
    )


def test_prefysical_and_unmanaged_worlds_are_rejected(
    policy,
):

    world = Universe()

    before = world.world.copy()

    with pytest.raises(RuntimeError):

        attach(world, policy)

    assert world.world == before

    assert not hasattr(
        world,
        "primordial_cosmology",
    )

    world.start_big_bang()
    world.boot_physics()

    before = world.world.copy()

    # Legacy origin has no managed receipt.

    with pytest.raises(RuntimeError):

        attach(world, policy)

    assert world.world == before

    assert not hasattr(
        world,
        "primordial_cosmology",
    )


def test_late_attachment_and_invalid_policy_are_rejected(
    live_origin,
    policy,
):

    session, receipt = live_origin

    world = session.universe

    with pytest.raises(TypeError):

        attach(world, None)

    assert not hasattr(
        world,
        "primordial_cosmology",
    )

    assert session.step().ok

    assert world.spacetime.time_axis.tick == 1

    with pytest.raises(
        RuntimeError,
        match="physical zero",
    ):

        attach(world, policy)

    assert not hasattr(
        world,
        "primordial_cosmology",
    )

    assert "primordial_cosmology" not in world.world

    assert world.physical_origin_receipt is receipt


def test_explicit_sync_follows_real_physical_ticks(
    live_origin,
    policy,
):

    session, receipt = live_origin

    world = session.universe

    runtime = attach(world, policy)

    initial = runtime.state

    previous_states = [initial]

    assert runtime.synchronize() is initial

    for tick in range(1, 7):

        previous = runtime.state

        assert session.step().ok

        # No automatic scheduler integration yet.

        assert runtime.state is previous

        assert world.physics["time"].tick == tick

        assert world.spacetime.time_axis.tick == tick

        state = runtime.synchronize()

        assert state == policy.advance(previous)

        assert state is not previous

        assert state.physical_tick == tick

        assert state.origin_receipt is receipt

        assert state.scale_factor > previous.scale_factor

        assert (
            state.temperature_ratio
            < previous.temperature_ratio
        )

        assert (
            state.energy_density_ratio
            < previous.energy_density_ratio
        )

        assert (
            world.world["primordial_cosmology"]
            is state
        )

        # A repeated synchronization is a no-op.

        assert runtime.synchronize() is state

        assert session.reference_tick == tick

        previous_states.append(state)

    assert [
        state.physical_tick
        for state in previous_states
    ] == list(range(7))

    assert initial.scale_factor == 1.0

    assert len(world.big_bang.phases) == 6

    assert len(world.world["cosmic_history"]) == 6

    assert world.physical_origin_receipt is receipt


def test_clock_divergence_and_skipped_ticks_are_rejected(
    live_origin,
    policy,
    monkeypatch,
):

    session, receipt = live_origin

    world = session.universe

    runtime = attach(world, policy)

    initial = runtime.state

    with monkeypatch.context() as patch:

        patch.setattr(
            world.physics["time"],
            "tick",
            1,
        )

        with pytest.raises(
            RuntimeError,
            match="clocks disagree",
        ):

            runtime.synchronize()

    assert runtime.state is initial

    assert runtime.synchronize() is initial

    assert session.step().ok

    assert session.step().ok

    with pytest.raises(
        RuntimeError,
        match="exactly one",
    ):

        runtime.synchronize()

    assert runtime.state is initial

    assert world.world["primordial_cosmology"] is initial

    assert world.spacetime.time_axis.tick == 2

    assert world.physical_origin_receipt is receipt


def test_ownership_and_publication_are_verified(
    live_origin,
    policy,
    monkeypatch,
):

    session, receipt = live_origin

    world = session.universe

    runtime = attach(world, policy)

    initial = runtime.state

    forged = replace(receipt)

    assert forged == receipt

    assert forged is not receipt

    with monkeypatch.context() as patch:

        patch.setattr(
            world,
            "physical_origin_receipt",
            forged,
        )

        patch.setitem(
            world.world,
            "physical_origin_receipt",
            forged,
        )

        with pytest.raises(RuntimeError):

            runtime.synchronize()

    with monkeypatch.context() as patch:

        patch.setitem(
            world.world,
            "primordial_cosmology",
            replace(initial),
        )

        with pytest.raises(RuntimeError):

            runtime.synchronize()

    with monkeypatch.context() as patch:

        patch.setattr(
            world,
            "primordial_cosmology",
            object(),
        )

        with pytest.raises(RuntimeError):

            runtime.synchronize()

    with monkeypatch.context() as patch:

        patch.setattr(
            world,
            "_reference_tick_in_progress",
            True,
        )

        with pytest.raises(
            RuntimeError,
            match="reference boundary",
        ):

            runtime.synchronize()

    assert runtime.state is initial

    assert runtime.synchronize() is initial

    assert world.physical_origin_receipt is receipt


def test_failed_sync_publication_rolls_back(
    live_origin,
    policy,
    monkeypatch,
):

    session, receipt = live_origin

    world = session.universe

    runtime = attach(world, policy)

    initial = runtime.state

    assert session.step().ok

    before_world = world.world.copy()

    original_publish = (
        type(runtime)._publish_state
    )

    def fail(owner, state):

        original_publish(owner, state)

        raise RuntimeError(
            "G02_COSMOLOGY_PUBLICATION_FAILURE"
        )

    with monkeypatch.context() as patch:

        patch.setattr(
            type(runtime),
            "_publish_state",
            fail,
        )

        with pytest.raises(
            RuntimeError,
            match="G02_COSMOLOGY_PUBLICATION_FAILURE",
        ):

            runtime.synchronize()

    assert runtime.state is initial

    assert world.world == before_world

    assert (
        world.world["primordial_cosmology"]
        is initial
    )

    # The already completed physical step
    # is intentionally not rolled back.

    assert world.spacetime.time_axis.tick == 1

    assert session.reference_tick == 1

    state = runtime.synchronize()

    assert state.physical_tick == 1

    assert state == policy.advance(initial)

    assert state.origin_receipt is receipt

    assert runtime.synchronize() is state


def test_failed_attachment_rolls_back(
    live_origin,
    policy,
    monkeypatch,
):

    session, receipt = live_origin

    world = session.universe

    runtime_class = runtime_type()

    before_world = world.world.copy()

    original_publish = (
        runtime_class._publish_state
    )

    def fail(owner, state):

        original_publish(owner, state)

        raise RuntimeError(
            "G02_COSMOLOGY_ATTACHMENT_FAILURE"
        )

    with monkeypatch.context() as patch:

        patch.setattr(
            runtime_class,
            "_publish_state",
            fail,
        )

        with pytest.raises(
            RuntimeError,
            match="G02_COSMOLOGY_ATTACHMENT_FAILURE",
        ):

            attach(world, policy)

    assert not hasattr(
        world,
        "primordial_cosmology",
    )

    assert world.world == before_world

    assert world.physical_origin_receipt is receipt

    runtime = attach(world, policy)

    assert runtime.state.physical_tick == 0

    assert world.primordial_cosmology is runtime

    assert session.reference_tick == 0
