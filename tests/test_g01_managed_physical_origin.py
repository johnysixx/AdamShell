"""Managed physical origin and energy provenance contracts."""

import random

import pytest

import universe.energy_gate as gate_module

from universe.energy_gate import EnergyGate
from universe.big_bang import BigBang

from genesis.day0_live_session import (
    create_day0_live_session,
)

from universe.pre_cosmic_rules import (
    ENTROPY_DRINK_UNITS,
)


@pytest.fixture
def live_source():

    random_before = random.getstate()

    try:

        random.seed(100410)

        session = create_day0_live_session()

        world = session.universe
        bar = world.meeting_place

        lilith = world.world["lilith"]

        rng = random.Random(100411)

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

        assert bar.serve_entropy(lilith) is not None

        yield world, bar

    finally:

        random.setstate(random_before)


def capture(world, bar, gate):

    return (
        world.big_bang,
        world.big_bang_started,
        world.physical_universe_started,
        world.universe_exists,
        world.state,
        world.spacetime,
        dict(world.physics),
        dict(world.world),
        world.universe_tick,
        world.energy_pool,
        gate.idea_energy_j,
        gate.state,
        gate.gate_state.to_dict(),
        gate.result,
        tuple(gate.events),
        bar.energy_reservoir.energy_j,
        tuple(bar.energy_reservoir.events),
        len(world.cronenbergs),
    )


def test_managed_origin_rejects_direct_bypasses(
    live_source,
):

    world, bar = live_source

    gate = EnergyGate(
        world,
        managed_origin=True,
    )

    candidate = BigBang(world)

    before = capture(world, bar, gate)

    operations = (
        world.start_big_bang,
        world.boot_physics,
        world.bind_spacetime,
        lambda: world.enable_physics("time"),
        lambda: world.enable_physics("gravity"),
        lambda: world.enable_physics("space"),
        lambda: world.enable_physics("light"),
        lambda: world.enable_physics("energy"),
        candidate.explode,
        candidate.run_process,
        candidate.write_to_world,
        lambda: gate.collect_energy(
            "unbacked",
            gate.threshold_j,
        ),
    )

    for operation in operations:

        with pytest.raises(RuntimeError):

            operation()

        assert capture(world, bar, gate) == before

    assert gate.try_start_big_bang() is False

    assert gate.activate_physical_origin() is None

    assert capture(world, bar, gate) == before


def test_managed_gate_cannot_be_replaced(
    live_source,
):

    world, bar = live_source

    gate = EnergyGate(
        world,
        managed_origin=True,
    )

    gate.transfer_from_bar(
        bar,
        bar.energy_reservoir.energy_j,
    )

    before = capture(world, bar, gate)

    with pytest.raises(RuntimeError):

        EnergyGate(world)

    with pytest.raises(RuntimeError):

        EnergyGate(
            world,
            managed_origin=True,
        )

    assert capture(world, bar, gate) == before


def test_managed_gate_rejects_threshold_override(
    live_source,
):

    world, bar = live_source

    before = dict(world.world)

    with pytest.raises(ValueError):

        EnergyGate(
            world,
            threshold_j=1.0,
            managed_origin=True,
        )

    assert world.world == before

    assert not hasattr(
        world,
        "_g01_managed_origin_gate",
    )


def test_managed_gate_cannot_discard_legacy_gate(
    live_source,
):

    world, bar = live_source

    legacy = EnergyGate(world)

    legacy.transfer_from_bar(
        bar,
        bar.energy_reservoir.energy_j,
    )

    before = capture(world, bar, legacy)

    with pytest.raises(RuntimeError):

        EnergyGate(
            world,
            managed_origin=True,
        )

    assert capture(world, bar, legacy) == before


def test_managed_gate_rejects_unbacked_balance(
    live_source,
):

    world, bar = live_source

    gate = EnergyGate(
        world,
        managed_origin=True,
    )

    # Adversarial fixture only.
    # An unbacked balance must not authorize origin.
    gate.idea_energy_j = gate.threshold_j

    before = capture(world, bar, gate)

    with pytest.raises(ValueError):

        gate.activate_physical_origin()

    assert capture(world, bar, gate) == before

    assert not world.big_bang_started


def test_managed_gate_rejects_missing_debit(
    live_source,
):

    world, bar = live_source

    gate = EnergyGate(
        world,
        managed_origin=True,
    )

    gate.transfer_from_bar(
        bar,
        bar.energy_reservoir.energy_j,
    )

    # Adversarial loss of the source-side history.
    bar.energy_reservoir.events.pop()

    before = capture(world, bar, gate)

    with pytest.raises(ValueError):

        gate.activate_physical_origin()

    assert capture(world, bar, gate) == before


def test_managed_origin_preserves_live_clock(
    live_source,
    monkeypatch,
):

    world, bar = live_source

    amount = bar.energy_reservoir.energy_j

    # Test-only threshold substitution.
    # The production constant is never edited.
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

    assert gate.try_start_big_bang() is True

    receipt = world.physical_origin_receipt

    assert receipt.energy_j == amount / 2.0

    assert (
        gate.idea_energy_j + receipt.energy_j
        == amount
    )

    assert world.spacetime.time_axis.tick == 0

    spacetime = world.spacetime
    time = world.physics["time"]
    gravity = world.physics["gravity"]
    bang = world.big_bang

    world.tick_time()
    world.tick_spacetime()

    tick_before = time.tick
    physical_tick_before = spacetime.time_axis.tick

    assert tick_before > 0
    assert physical_tick_before > 0

    world.enable_physics("time")
    world.enable_physics("gravity")

    world.boot_physics()
    world.bind_spacetime()

    assert world.physics["time"] is time
    assert world.physics["gravity"] is gravity
    assert world.spacetime is spacetime

    assert time.tick == tick_before

    assert (
        spacetime.time_axis.tick
        == physical_tick_before
    )

    assert gate.activate_physical_origin() is receipt

    assert world.start_big_bang() is bang.result

    assert bang.explode() is bang.result

    with pytest.raises(RuntimeError):

        BigBang(world).explode()

    assert len(world.world["cosmic_history"]) == 6
