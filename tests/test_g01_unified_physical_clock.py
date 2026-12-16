"""Managed physical clock agreement contracts."""

import math
import random

import pytest

import universe.energy_gate as gate_module

from universe.universe import Universe
from universe.energy_gate import EnergyGate

from universe.physics_state import (
    UniverseTimeState,
)

from universe.spacetime import (
    UniverseSpacetimeState,
)

from genesis.day0_live_session import (
    create_day0_live_session,
)

from universe.pre_cosmic_rules import (
    ENTROPY_DRINK_UNITS,
)


@pytest.fixture
def physical_session(monkeypatch):

    random_before = random.getstate()

    try:

        random.seed(100510)

        session = create_day0_live_session()

        world = session.universe
        bar = world.meeting_place

        rng = random.Random(100511)

        for _ in range(1000):

            if (
                bar.entropy_reservoir.entropy_units
                >= ENTROPY_DRINK_UNITS
            ):
                break

            bar.quantum_entropy_tick(rng)

        assert (
            bar.entropy_reservoir.entropy_units
            >= ENTROPY_DRINK_UNITS
        )

        assert bar.serve_entropy(
            world.world["lilith"]
        ) is not None

        amount = bar.energy_reservoir.energy_j

        # Test-only threshold substitution.
        # The production Planck constant is unchanged.

        monkeypatch.setattr(
            gate_module,
            "PLANCK_ENERGY_THRESHOLD_J",
            amount / 2.0,
        )

        gate = EnergyGate(
            world,
            managed_origin=True,
        )

        gate.transfer_from_bar(bar, amount)

        for _ in range(2):

            assert session.step().ok

        receipt = gate.activate_physical_origin()

        assert receipt is not None

        assert world.physics["time"].tick == 0

        assert world.spacetime.time_axis.tick == 0

        yield session, world, receipt

    finally:

        random.setstate(random_before)


def capture(world):

    time = world.physics["time"]
    spacetime = world.spacetime

    return (
        time.tick,
        time.pressure,
        time.flow,
        spacetime.time_axis.tick,
        spacetime.curvature,
        world.energy_pool,
        world.universe_tick,
        world.life_cycle_system.day,
    )


def test_reference_scheduler_advances_both_clocks(
    physical_session,
):

    session, world, receipt = physical_session

    origin_reference = session.reference_tick

    time = world.physics["time"]
    spacetime = world.spacetime
    axis = spacetime.time_axis

    history = world.world["cosmic_history"]

    for elapsed in range(1, 7):

        assert session.step().ok

        assert session.reference_tick == (
            origin_reference + elapsed
        )

        assert time.tick == elapsed
        assert axis.tick == elapsed

        assert world.life_cycle_system.day == elapsed

        assert world.physics["time"] is time
        assert world.spacetime is spacetime
        assert spacetime.time_axis is axis

        assert math.isclose(
            time.pressure,
            elapsed * 0.1,
        )

    assert world.physical_origin_receipt is receipt

    assert world.world["cosmic_history"] is history

    assert len(history) == 6


def test_legacy_time_call_does_not_double_advance(
    physical_session,
):

    _, world, _ = physical_session

    before = capture(world)

    world.tick_time()
    world.tick_time()

    assert capture(world) == before

    world.tick_spacetime()

    assert world.physics["time"].tick == 1

    assert world.spacetime.time_axis.tick == 1

    after = capture(world)

    world.tick_time()

    assert capture(world) == after


def test_clock_update_adds_no_symbolic_energy_charge(
    physical_session,
):

    _, world, receipt = physical_session

    time = world.physics["time"]
    spacetime = world.spacetime

    time.flow = 2.0

    world.physics["gravity"].enabled = False

    before_energy = world.energy_pool

    before_curvature = spacetime.curvature

    world.tick_spacetime()

    assert time.tick == 1

    assert spacetime.time_axis.tick == 1

    assert math.isclose(time.pressure, 0.2)

    assert spacetime.curvature == before_curvature

    assert world.energy_pool == before_energy

    assert world.physical_origin_receipt is receipt


def test_divergent_clock_is_rejected_without_mutation(
    physical_session,
):

    _, world, _ = physical_session

    # Adversarial fixture only.
    world.physics["time"].tick = 1

    before = capture(world)

    with pytest.raises(
        RuntimeError,
        match="Physical clock divergence",
    ):

        world.tick_spacetime()

    assert capture(world) == before


def test_failed_spacetime_advance_rolls_back(
    physical_session,
    monkeypatch,
):

    _, world, _ = physical_session

    before = capture(world)

    time = world.physics["time"]
    spacetime = world.spacetime
    axis = spacetime.time_axis

    original = UniverseSpacetimeState.advance

    def fail(self, curvature_delta=0.0):

        original(self, curvature_delta)

        raise RuntimeError(
            "G01_SPACETIME_FAILURE"
        )

    with monkeypatch.context() as patch:

        patch.setattr(
            UniverseSpacetimeState,
            "advance",
            fail,
        )

        with pytest.raises(
            RuntimeError,
            match="G01_SPACETIME_FAILURE",
        ):

            world.tick_spacetime()

    assert capture(world) == before

    assert world.physics["time"] is time
    assert world.spacetime is spacetime
    assert spacetime.time_axis is axis

    world.tick_spacetime()

    assert time.tick == axis.tick == 1


def test_failed_time_advance_rolls_back(
    physical_session,
    monkeypatch,
):

    _, world, _ = physical_session

    before = capture(world)

    original = UniverseTimeState.advance

    def fail(self):

        original(self)

        raise RuntimeError(
            "G01_TIME_FAILURE"
        )

    with monkeypatch.context() as patch:

        patch.setattr(
            UniverseTimeState,
            "advance",
            fail,
        )

        with pytest.raises(
            RuntimeError,
            match="G01_TIME_FAILURE",
        ):

            world.tick_spacetime()

    assert capture(world) == before

    world.tick_spacetime()

    assert world.physics["time"].tick == 1

    assert world.spacetime.time_axis.tick == 1


def test_legacy_independent_clock_remains_available():

    world = Universe(
        universe_id="g01_legacy_clock_control"
    )

    world.boot_physics()

    time = world.physics["time"]
    spacetime = world.spacetime

    before_energy = world.energy_pool

    world.tick_time()

    assert time.tick == 1

    assert spacetime.time_axis.tick == 0

    assert world.energy_pool < before_energy

    world.tick_spacetime()

    assert time.tick == 1

    assert spacetime.time_axis.tick == 1
