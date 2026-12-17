"""Immutable normalized cosmological coordinates."""

import os
import random

from contextlib import redirect_stdout
from dataclasses import FrozenInstanceError, replace

import pytest

import universe.energy_gate as gate_module

from universe.universe import Universe

from universe.physical_origin_transaction import (
    PhysicalOriginReceipt,
)

from genesis.day0_live_session import (
    create_day0_live_session,
)


def state_type():

    from universe.primordial_cosmology_state import (
        PrimordialCosmologyState,
    )

    return PrimordialCosmologyState


@pytest.fixture
def receipt():

    # Pure object-state fixture only.
    # This is not a production energy receipt.

    return PhysicalOriginReceipt(
        universe_id="g02-test-universe",
        energy_j=100.0,
        gate_balance_before_j=100.0,
        gate_balance_after_j=0.0,
        collection_count=1,
    )


def test_actual_origin_provides_initial_conditions(
    monkeypatch,
):

    state_class = state_type()

    previous_random = random.getstate()

    try:

        random.seed(100722)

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

                origin = session.request_physical_origin(
                    world.meeting_place
                )

        assert isinstance(
            origin,
            PhysicalOriginReceipt,
        )

        before_world = world.world.copy()

        before_history = tuple(
            world.world["cosmic_history"]
        )

        before_bar_energy = (
            world.meeting_place
            .energy_reservoir.energy_j
        )

        before_symbolic_energy = world.energy_pool

        state = state_class.initial(origin)

        assert state.origin_receipt is origin

        assert state.universe_id == world.id

        assert state.physical_tick == 0

        assert state.origin_energy_j == origin.energy_j

        assert state.scale_factor == 1.0

        assert state.temperature_ratio == 1.0

        assert state.energy_density_ratio == 1.0

        assert world.world == before_world

        assert world.physical_origin_receipt is origin

        assert world.energy_pool == before_symbolic_energy

        assert (
            world.meeting_place.energy_reservoir.energy_j
            == before_bar_energy
        )

        assert tuple(
            world.world["cosmic_history"]
        ) == before_history

        assert len(world.big_bang.phases) == 6

        assert session.reference_tick == 0

        assert world.physics["time"].tick == 0

        assert world.spacetime.time_axis.tick == 0

    finally:

        random.setstate(previous_random)


def test_cosmological_state_is_immutable(receipt):

    state = state_type().initial(receipt)

    for name, value in (
        ("physical_tick", 99),
        ("scale_factor", 10.0),
        ("temperature_ratio", 0.1),
        ("energy_density_ratio", 0.01),
        ("origin_receipt", None),
    ):

        with pytest.raises(FrozenInstanceError):

            setattr(state, name, value)

    assert not hasattr(state, "__dict__")

    assert state.origin_receipt is receipt

    assert state.physical_tick == 0


def test_invalid_origin_receipts_are_rejected(receipt):

    state_class = state_type()

    for invalid in (
        None,
        {},
        object(),
        receipt.energy_j,
    ):

        with pytest.raises(TypeError):

            state_class.initial(invalid)

    for invalid in (
        replace(receipt, energy_j=0.0),
        replace(receipt, energy_j=-1.0),
        replace(receipt, energy_j=float("nan")),
        replace(receipt, energy_j=float("inf")),
        replace(receipt, energy_j=True),
        replace(receipt, universe_id=""),
        replace(receipt, physical_tick=1),
        replace(receipt, physical_tick=False),
    ):

        with pytest.raises((TypeError, ValueError)):

            state_class.initial(invalid)


def test_invalid_physical_coordinates_are_rejected(
    receipt,
):

    initial = state_type().initial(receipt)

    for invalid in (
        -1,
        0.5,
        True,
        False,
        "1",
        None,
    ):

        with pytest.raises((TypeError, ValueError)):

            replace(
                initial,
                physical_tick=invalid,
            )


def test_cosmological_ratios_require_valid_values(
    receipt,
):

    initial = state_type().initial(receipt)

    for field in (
        "scale_factor",
        "temperature_ratio",
        "energy_density_ratio",
    ):

        for invalid in (
            0.0,
            -1.0,
            float("nan"),
            float("inf"),
            float("-inf"),
            True,
            "1.0",
            None,
        ):

            with pytest.raises(
                (TypeError, ValueError)
            ):

                replace(
                    initial,
                    physical_tick=1,
                    **{field: invalid},
                )

        # At physical zero all coordinates must
        # match the normalized origin.

        with pytest.raises(ValueError):

            replace(
                initial,
                **{field: 2.0},
            )


def test_next_conditions_preserve_previous_state(
    receipt,
):

    initial = state_type().initial(receipt)

    # Explicit fixture coordinates, not physical laws.

    first = initial.next_conditions(
        scale_factor=2.0,
        temperature_ratio=0.5,
        energy_density_ratio=0.0625,
    )

    second = first.next_conditions(
        scale_factor=3.0,
        temperature_ratio=0.25,
        energy_density_ratio=0.01,
    )

    assert initial.physical_tick == 0

    assert first.physical_tick == 1

    assert second.physical_tick == 2

    assert initial.scale_factor == 1.0

    assert first.scale_factor == 2.0

    assert second.scale_factor == 3.0

    assert first.temperature_ratio == 0.5

    assert second.temperature_ratio == 0.25

    assert first.energy_density_ratio == 0.0625

    assert second.energy_density_ratio == 0.01

    assert initial is not first

    assert first is not second

    for state in (initial, first, second):

        assert state.origin_receipt is receipt

        assert state.universe_id == receipt.universe_id

        assert state.origin_energy_j == 100.0

    with pytest.raises(ValueError):

        second.next_conditions(
            scale_factor=0.0,
            temperature_ratio=0.25,
            energy_density_ratio=0.01,
        )

    assert second.physical_tick == 2


def test_prefysical_world_has_no_cosmological_state():

    state_class = state_type()

    world = Universe()

    assert not world.physical_universe_started

    assert world.spacetime is None

    assert not hasattr(
        world,
        "primordial_cosmology",
    )

    before = world.world.copy()

    with pytest.raises(TypeError):

        state_class.initial(
            getattr(
                world,
                "physical_origin_receipt",
                None,
            )
        )

    assert world.world == before

    assert not world.physical_universe_started

    assert world.spacetime is None
