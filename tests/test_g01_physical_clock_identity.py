"""G01 physical clock identity contracts."""

from pathlib import Path

import universe.universe as universe_module

from universe.universe import Universe

from universe.physics_state import (
    UniverseTimeState,
    UniverseGravityState,
)


def make_world(label):
    assert (
        Path(universe_module.__file__).resolve()
        == (
            Path(__file__).resolve().parents[1]
            / "universe"
            / "universe.py"
        )
    )

    return Universe(
        universe_id="g01_clock_" + label
    )


def test_repeated_boot_preserves_live_physics():
    world = make_world("boot")

    origin = world.start_big_bang()

    world.boot_physics()

    spacetime = world.spacetime
    time_axis = spacetime.time_axis
    space_axis = spacetime.space_axis

    time = world.physics["time"]
    gravity = world.physics["gravity"]

    assert isinstance(
        time,
        UniverseTimeState,
    )

    assert isinstance(
        gravity,
        UniverseGravityState,
    )

    gravity.strength = 2.5
    time.flow = 1.5

    world.tick_time()

    for _ in range(3):
        report = world.tick_reference()
        assert report.ok

    assert time_axis.tick == 3

    history = world.world["cosmic_history"]

    before = (
        time.tick,
        time.pressure,
        time.flow,
        gravity.strength,
        spacetime.curvature,
        time_axis.tick,
        world.universe_tick,
        world.energy_pool,
        world.entropy,
        world.pressure,
        world.life_cycle_system.day,
    )

    world.boot_physics()
    world.boot_physics()

    assert world.spacetime is spacetime

    assert (
        world.world["spacetime"]
        is spacetime
    )

    assert spacetime.time_axis is time_axis
    assert spacetime.space_axis is space_axis

    assert world.physics["time"] is time
    assert world.physics["gravity"] is gravity

    after = (
        time.tick,
        time.pressure,
        time.flow,
        gravity.strength,
        spacetime.curvature,
        time_axis.tick,
        world.universe_tick,
        world.energy_pool,
        world.entropy,
        world.pressure,
        world.life_cycle_system.day,
    )

    assert after == before

    assert (
        world.world["cosmic_history"]
        is history
    )

    assert world.big_bang.result is origin

    assert world.tick_reference().ok

    assert time_axis.tick == 4


def test_rebinding_preserves_physical_spacetime():
    world = make_world("rebind")

    world.start_big_bang()
    world.boot_physics()

    spacetime = world.spacetime

    time_axis = spacetime.time_axis
    space_axis = spacetime.space_axis

    assert world.tick_reference().ok
    assert world.tick_reference().ok

    curvature = spacetime.curvature

    world.bind_spacetime()
    world.bind_spacetime()

    assert world.spacetime is spacetime

    assert (
        world.world["spacetime"]
        is spacetime
    )

    assert spacetime.time_axis is time_axis
    assert spacetime.space_axis is space_axis

    assert time_axis.tick == 2

    assert spacetime.curvature == curvature

    assert world.tick_reference().ok

    assert time_axis.tick == 3


def test_partial_boot_preserves_existing_states():
    world = make_world("partial")

    world.start_big_bang()

    world.enable_physics("time")
    world.enable_physics("gravity")

    time = world.physics["time"]
    gravity = world.physics["gravity"]

    time.flow = 2.0
    gravity.strength = 3.0

    world.tick_time()

    before = (
        time.tick,
        time.flow,
        time.pressure,
        gravity.strength,
    )

    world.boot_physics()

    assert world.physics["time"] is time
    assert world.physics["gravity"] is gravity

    assert (
        time.tick,
        time.flow,
        time.pressure,
        gravity.strength,
    ) == before

    assert world.spacetime is not None

    assert world.physics["light"] is True
    assert world.physics["space"] is True
    assert world.physics["energy"] is True

    assert (
        world.world["spacetime"]
        is world.spacetime
    )


def test_prephysical_legacy_rebinding_is_preserved():
    world = make_world("legacy")

    assert not world.big_bang_started

    world.bind_spacetime()

    first = world.spacetime

    first.advance(0.5)

    world.bind_spacetime()

    second = world.spacetime

    assert second is not first

    assert first.time_axis.tick == 1
    assert second.time_axis.tick == 0

    assert first.curvature == 0.5
    assert second.curvature == 0.0

    assert (
        world.world["spacetime"]
        is second
    )
