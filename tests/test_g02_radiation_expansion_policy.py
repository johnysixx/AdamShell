"""Deterministic normalized radiation expansion."""

import math
import os
import random

from contextlib import redirect_stdout

from dataclasses import (
    FrozenInstanceError,
    replace,
)

import pytest

import universe.energy_gate as gate_module

from universe.physical_origin_transaction import (
    PhysicalOriginReceipt,
)

from universe.primordial_cosmology_state import (
    PrimordialCosmologyState,
)

from genesis.day0_live_session import (
    create_day0_live_session,
)


def policy_type():

    from universe.radiation_expansion_policy import (
        RadiationExpansionPolicy,
    )

    return RadiationExpansionPolicy


@pytest.fixture
def initial():

    # Pure object-state fixture only.

    receipt = PhysicalOriginReceipt(
        universe_id="g02-radiation-fixture",
        energy_j=100.0,
        gate_balance_before_j=100.0,
        gate_balance_after_j=0.0,
        collection_count=1,
    )

    return PrimordialCosmologyState.initial(
        receipt
    )


def test_first_radiation_expansion_step(initial):

    policy = policy_type()(
        expansion_per_tick=3.0
    )

    first = policy.advance(initial)

    assert first.physical_tick == 1

    assert first.scale_factor == 2.0

    assert first.temperature_ratio == 0.5

    assert first.energy_density_ratio == 0.0625

    assert first.origin_receipt is (
        initial.origin_receipt
    )

    assert first.origin_energy_j == 100.0

    assert initial.physical_tick == 0

    assert initial.scale_factor == 1.0

    assert initial.temperature_ratio == 1.0

    assert initial.energy_density_ratio == 1.0


def test_expansion_remains_radiation_consistent(initial):

    k = 0.25

    policy = policy_type()(
        expansion_per_tick=k
    )

    state = initial

    for tick in range(1, 1001):

        previous = state

        state = policy.advance(previous)

        assert state.physical_tick == tick

        assert (
            state.scale_factor
            > previous.scale_factor
        )

        assert (
            state.temperature_ratio
            < previous.temperature_ratio
        )

        assert (
            state.energy_density_ratio
            < previous.energy_density_ratio
        )

        assert math.isclose(
            state.scale_factor ** 2,
            1.0 + k * tick,
            rel_tol=1e-12,
        )

        assert math.isclose(
            state.temperature_ratio
            * state.scale_factor,
            1.0,
            rel_tol=1e-12,
        )

        assert math.isclose(
            state.energy_density_ratio
            * state.scale_factor ** 4,
            1.0,
            rel_tol=1e-12,
        )

        assert math.isclose(
            state.energy_density_ratio,
            state.temperature_ratio ** 4,
            rel_tol=1e-12,
        )

        assert state.origin_receipt is (
            initial.origin_receipt
        )

    assert state.physical_tick == 1000


def test_repeated_calculation_is_deterministic(initial):

    policy = policy_type()(
        expansion_per_tick=0.5
    )

    first = policy.advance(initial)

    repeated = policy.advance(initial)

    assert first == repeated

    assert first is not repeated

    assert initial.physical_tick == 0

    assert policy.advance(first) == (
        policy.advance(repeated)
    )

    second_policy = policy_type()(
        expansion_per_tick=0.5
    )

    assert second_policy.advance(initial) == first


def test_invalid_expansion_parameters_are_rejected():

    policy_class = policy_type()

    for invalid in (
        0,
        -1,
        True,
        False,
        None,
        "0.5",
        float("nan"),
        float("inf"),
        float("-inf"),
        10 ** 400,
    ):

        with pytest.raises(
            (TypeError, ValueError)
        ):

            policy_class(
                expansion_per_tick=invalid
            )

    with pytest.raises(TypeError):

        policy_class()


def test_inconsistent_input_state_is_rejected(initial):

    policy = policy_type()(
        expansion_per_tick=3.0
    )

    first = policy.advance(initial)

    for invalid in (
        replace(
            first,
            scale_factor=2.1,
        ),
        replace(
            first,
            temperature_ratio=0.6,
        ),
        replace(
            first,
            energy_density_ratio=0.07,
        ),
        replace(
            first,
            physical_tick=2,
        ),
    ):

        with pytest.raises(ValueError):

            policy.advance(invalid)

    foreign_policy = policy_type()(
        expansion_per_tick=0.5
    )

    with pytest.raises(ValueError):

        foreign_policy.advance(first)

    for invalid in (None, {}, object()):

        with pytest.raises(TypeError):

            policy.advance(invalid)


def test_policy_and_previous_coordinates_are_immutable(
    initial,
):

    policy = policy_type()(
        expansion_per_tick=0.5
    )

    first = policy.advance(initial)

    with pytest.raises(FrozenInstanceError):

        policy.expansion_per_tick = 2.0

    with pytest.raises(FrozenInstanceError):

        first.physical_tick = 100

    assert initial.physical_tick == 0

    assert first.physical_tick == 1

    second = policy.advance(first)

    assert second.physical_tick == 2

    assert first.physical_tick == 1

    assert initial.physical_tick == 0


def test_unrepresentable_expansion_is_rejected(initial):

    # Too small to produce a representable
    # expansion step at normalized origin.

    tiny = policy_type()(
        expansion_per_tick=5e-324
    )

    with pytest.raises(ValueError):

        tiny.advance(initial)

    # Would underflow the radiation density.

    huge = policy_type()(
        expansion_per_tick=1e308
    )

    with pytest.raises(ValueError):

        huge.advance(initial)

    assert initial.physical_tick == 0

    assert initial.scale_factor == 1.0

    assert initial.energy_density_ratio == 1.0


def test_actual_origin_supports_pure_evolution(
    monkeypatch,
):

    previous_random = random.getstate()

    try:

        random.seed(100731)

        # Isolated integration fixture.
        # No production threshold modification.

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

                receipt = (
                    session.request_physical_origin(
                        world.meeting_place
                    )
                )

        assert isinstance(
            receipt,
            PhysicalOriginReceipt,
        )

        initial = (
            PrimordialCosmologyState.initial(
                receipt
            )
        )

        before_world = world.world.copy()

        before_history = tuple(
            world.world["cosmic_history"]
        )

        before_origin = tuple(
            world.big_bang.phases
        )

        before_bar = (
            world.meeting_place
            .energy_reservoir.energy_j
        )

        before_symbolic_energy = world.energy_pool

        policy = policy_type()(
            expansion_per_tick=0.5
        )

        state = initial

        for _ in range(10):

            state = policy.advance(state)

        assert state.physical_tick == 10

        assert state.origin_receipt is receipt

        assert state.universe_id == world.id

        assert state.origin_energy_j == (
            receipt.energy_j
        )

        assert state.scale_factor > 1.0

        assert state.temperature_ratio < 1.0

        assert state.energy_density_ratio < 1.0

        # Pure model evaluation must not advance
        # any actual runtime universe clocks.

        assert session.reference_tick == 0

        assert world.physics["time"].tick == 0

        assert world.spacetime.time_axis.tick == 0

        assert world.world == before_world

        assert world.physical_origin_receipt is receipt

        assert tuple(
            world.world["cosmic_history"]
        ) == before_history

        assert tuple(
            world.big_bang.phases
        ) == before_origin

        assert (
            world.meeting_place
            .energy_reservoir.energy_j
            == before_bar
        )

        assert world.energy_pool == (
            before_symbolic_energy
        )

    finally:

        random.setstate(previous_random)
