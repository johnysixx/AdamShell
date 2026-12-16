"""Atomic energy-backed physical origin contracts."""

import math
import random

from dataclasses import FrozenInstanceError

import pytest

from genesis.day0_live_session import (
    create_day0_live_session,
)

from universe.big_bang import BigBang

from universe.energy_gate import EnergyGate

from universe.pre_cosmic_rules import (
    ENTROPY_DRINK_UNITS,
)

from universe.physics_state import (
    UniverseTimeState,
    UniverseGravityState,
)


@pytest.fixture
def origin_source():

    random_before = random.getstate()

    try:

        random.seed(100401)

        session = create_day0_live_session()

        world = session.universe
        bar = world.meeting_place

        lilith = world.world["lilith"]

        rng = random.Random(100402)

        for _ in range(1000):

            if (
                bar.entropy_reservoir.entropy_units
                >= ENTROPY_DRINK_UNITS
            ):
                break

            bar.quantum_entropy_tick(rng)

        else:
            raise AssertionError(
                "Entropy generation exceeded bound."
            )

        assert bar.serve_entropy(lilith) is not None

        amount = bar.energy_reservoir.energy_j

        # Reduced threshold is a test fixture.
        # The production Planck constant is unchanged.

        gate = EnergyGate(
            world,
            threshold_j=amount / 2.0,
        )

        yield session, world, bar, gate, amount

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
        world.entropy,
        world.pressure,
        gate.idea_energy_j,
        gate.state,
        gate.gate_state.to_dict(),
        gate.result,
        gate.public_state,
        tuple(gate.events),
        bar.energy_reservoir.energy_j,
        tuple(bar.energy_reservoir.events),
        getattr(
            world,
            "physical_origin_receipt",
            None,
        ),
        getattr(
            gate,
            "_physical_origin_receipt",
            None,
        ),
        len(world.cronenbergs),
    )


def test_closed_gate_cannot_create_universe(
    origin_source,
):

    _, world, bar, gate, amount = origin_source

    gate.transfer_from_bar(
        bar,
        amount / 4.0,
    )

    before = capture(world, bar, gate)

    assert gate.activate_physical_origin() is None

    assert capture(world, bar, gate) == before

    assert not world.big_bang_started
    assert world.spacetime is None


def test_atomic_origin_at_exact_threshold(
    origin_source,
):

    session, world, bar, gate, amount = origin_source

    gate.transfer_from_bar(
        bar,
        amount / 2.0,
    )

    energy_before = gate.idea_energy_j

    root_energy = world.energy_pool
    root_tick = world.universe_tick
    reference_tick = session.reference_tick

    library = world.library
    god = world.god
    idea = world.idea_universe

    receipt = gate.activate_physical_origin()

    assert receipt is not None

    assert world.big_bang_started
    assert world.physical_universe_started
    assert world.universe_exists

    assert world.spacetime is not None

    assert world.spacetime.time_axis.tick == 0

    assert (
        world.world["spacetime"]
        is world.spacetime
    )

    assert isinstance(
        world.physics["time"],
        UniverseTimeState,
    )

    assert isinstance(
        world.physics["gravity"],
        UniverseGravityState,
    )

    assert world.physics["time"].tick == 0

    for law in ("light", "space", "energy"):
        assert world.physics[law] is True

    assert len(world.big_bang.result.phases) == 6

    assert len(world.world["cosmic_history"]) == 6

    assert receipt.energy_j == energy_before

    assert receipt.gate_balance_after_j == 0.0

    assert gate.idea_energy_j == 0.0

    assert gate.gate_state.big_bang_started

    assert (
        world.physical_origin_receipt
        is receipt
    )

    assert (
        world.world["physical_origin_receipt"]
        is receipt
    )

    with pytest.raises(FrozenInstanceError):
        receipt.energy_j = 0.0

    assert world.library is library
    assert world.god is god
    assert world.idea_universe is idea
    assert world.meeting_place is bar

    assert world.energy_pool == root_energy
    assert world.universe_tick == root_tick
    assert session.reference_tick == reference_tick

    spacetime = world.spacetime
    bang = world.big_bang

    assert gate.activate_physical_origin() is receipt
    assert gate.try_start_big_bang() is True

    assert world.big_bang is bang
    assert world.spacetime is spacetime

    assert len(world.world["cosmic_history"]) == 6

    with pytest.raises(RuntimeError):
        gate.collect_energy("late_credit", 1.0)

    with pytest.raises(RuntimeError):
        EnergyGate(world)

    print("PASS: Energy-backed physical origin.")
    print("PASS: Physical time begins at zero.")
    print("PASS: Original world identities preserved.")


def test_energy_surplus_is_preserved(
    origin_source,
):

    _, world, bar, gate, amount = origin_source

    gate.transfer_from_bar(bar, amount)

    before = gate.idea_energy_j

    receipt = gate.activate_physical_origin()

    assert receipt.energy_j == gate.threshold_j

    assert math.isclose(
        gate.idea_energy_j,
        amount / 2.0,
    )

    assert math.isclose(
        gate.idea_energy_j + receipt.energy_j,
        before,
    )

    assert bar.energy_reservoir.energy_j == 0.0


@pytest.mark.parametrize(
    "failure_point",
    [
        "plasma",
        "physics_boot",
        "gate_publication",
    ],
)
def test_failed_origin_restores_every_boundary(
    origin_source,
    monkeypatch,
    failure_point,
):

    _, world, bar, gate, amount = origin_source

    gate.transfer_from_bar(bar, amount)

    before = capture(world, bar, gate)

    world_identity = world.world
    physics_identity = world.physics
    gate_state_identity = gate.gate_state
    gate_events_identity = gate.events

    with monkeypatch.context() as patch:

        if failure_point == "plasma":

            original = BigBang.form_primordial_plasma

            def fail(self):

                original(self)

                raise RuntimeError(
                    "G01_ORIGIN_FAILURE"
                )

            patch.setattr(
                BigBang,
                "form_primordial_plasma",
                fail,
            )

        elif failure_point == "physics_boot":

            original = world.boot_physics

            def fail():

                original()

                raise RuntimeError(
                    "G01_ORIGIN_FAILURE"
                )

            patch.setattr(
                world,
                "boot_physics",
                fail,
            )

        else:

            original = gate.write_to_world

            def fail():

                original()

                raise RuntimeError(
                    "G01_ORIGIN_FAILURE"
                )

            patch.setattr(
                gate,
                "write_to_world",
                fail,
            )

        with pytest.raises(
            RuntimeError,
            match="G01_ORIGIN_FAILURE",
        ):

            gate.activate_physical_origin()

    assert capture(world, bar, gate) == before

    assert world.world is world_identity
    assert world.physics is physics_identity
    assert gate.gate_state is gate_state_identity
    assert gate.events is gate_events_identity

    assert world.spacetime is None
    assert world.big_bang is None

    assert "cosmic_history" not in world.world
    assert "physical_origin_receipt" not in world.world

    receipt = gate.activate_physical_origin()

    assert receipt is not None
    assert world.big_bang_started

    assert len(world.world["cosmic_history"]) == 6

    assert math.isclose(
        gate.idea_energy_j + receipt.energy_j,
        amount,
    )


def test_stale_gate_cannot_activate_origin(
    origin_source,
):

    _, world, bar, gate, amount = origin_source

    gate.transfer_from_bar(bar, amount)

    current = EnergyGate(world)

    before = capture(world, bar, gate)

    with pytest.raises(ValueError):

        gate.activate_physical_origin()

    assert capture(world, bar, gate) == before

    assert (
        world.world["energy_gate"]
        is current.public_state
    )


def test_preexisting_spacetime_is_rejected(
    origin_source,
):

    _, world, bar, gate, amount = origin_source

    gate.transfer_from_bar(bar, amount)

    world.boot_physics()

    before = capture(world, bar, gate)

    with pytest.raises(RuntimeError):

        gate.activate_physical_origin()

    assert capture(world, bar, gate) == before


def test_reentrant_origin_is_rejected(
    origin_source,
    monkeypatch,
):

    _, world, bar, gate, amount = origin_source

    gate.transfer_from_bar(bar, amount)

    before = capture(world, bar, gate)

    original = world.boot_physics

    def reenter():

        original()

        gate.activate_physical_origin()

    with monkeypatch.context() as patch:

        patch.setattr(
            world,
            "boot_physics",
            reenter,
        )

        with pytest.raises(
            RuntimeError,
            match="already in progress",
        ):

            gate.activate_physical_origin()

    assert capture(world, bar, gate) == before

    assert gate.activate_physical_origin() is not None
