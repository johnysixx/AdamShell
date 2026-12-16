"""G01 explicit, conservative energy transfer contracts."""

import math
import random

from pathlib import Path

import pytest

import universe.energy_gate as gate_module

from genesis.day0_live_session import (
    create_day0_live_session,
)

from universe.energy_gate import EnergyGate

from universe.energy_gate_process_state import (
    EnergyGateProcessState,
)

from universe.energy_gate_result_state import (
    EnergyGateCollectionResult,
)

from meeting_place.reservoir_event_state import (
    BarEnergySpentEvent,
)

from universe.pre_cosmic_rules import (
    ENTROPY_DRINK_UNITS,
    ENTROPY_DRINK_BAR_ENERGY_GAIN_J,
)


@pytest.fixture
def live_source():

    random_before = random.getstate()

    try:

        random.seed(100306)

        assert (
            Path(gate_module.__file__).resolve()
            == (
                Path(__file__).resolve().parents[1]
                / "universe"
                / "energy_gate.py"
            )
        )

        session = create_day0_live_session()

        world = session.universe
        bar = world.meeting_place

        lilith = world.world["lilith"]

        rng = random.Random(100307)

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

        assert math.isclose(
            bar.energy_reservoir.energy_j,
            ENTROPY_DRINK_BAR_ENERGY_GAIN_J,
        )

        gate = EnergyGate(world)

        yield world, bar, gate

    finally:

        random.setstate(random_before)


def capture(world, bar, gate):

    reservoir = bar.energy_reservoir

    return (
        reservoir.energy_j,
        tuple(reservoir.events),
        gate.idea_energy_j,
        tuple(gate.events),
        gate.state,
        gate.gate_state.to_dict(),
        gate.result,
        gate.public_state,
        world.world["energy_gate"],
        world.world["meeting_place"]["energy_reservoir"],
        world.world["meeting_place"]["entropy_reservoir"],
        world.big_bang_started,
        world.physical_universe_started,
        world.spacetime,
        world.universe_tick,
        len(world.cronenbergs),
    )


def test_transfer_conserves_energy(live_source):

    world, bar, gate = live_source

    reservoir = bar.energy_reservoir

    amount = reservoir.energy_j

    total_before = (
        reservoir.energy_j
        + gate.idea_energy_j
    )

    result = gate.transfer_from_bar(
        bar,
        amount,
    )

    assert isinstance(
        result,
        EnergyGateCollectionResult,
    )

    assert reservoir.energy_j == 0.0

    assert math.isclose(
        gate.idea_energy_j,
        amount,
    )

    assert math.isclose(
        reservoir.energy_j + gate.idea_energy_j,
        total_before,
    )

    debit = reservoir.events[-1]
    credit = gate.events[-1]

    assert isinstance(
        debit,
        BarEnergySpentEvent,
    )

    assert (
        debit.purpose
        == "physical_origin_energy_gate"
    )

    assert (
        credit.source
        == "bar_energy_reservoir"
    )

    assert debit.amount_j == credit.amount_j

    assert result.events[-1] is credit

    assert (
        world.world["energy_gate"]
        is gate.public_state
    )

    assert (
        world.world["meeting_place"]["energy_reservoir"]
        == reservoir.public_state
    )

    assert (
        gate.state
        is EnergyGateProcessState.CLOSED
    )

    assert not world.big_bang_started
    assert not world.physical_universe_started
    assert world.spacetime is None

    print("PASS: Source energy debited.")
    print("PASS: Destination energy credited.")
    print("PASS: Energy conserved.")


def test_same_energy_cannot_be_transferred_twice(
    live_source,
):

    world, bar, gate = live_source

    amount = bar.energy_reservoir.energy_j

    gate.transfer_from_bar(
        bar,
        amount,
    )

    before = capture(
        world,
        bar,
        gate,
    )

    with pytest.raises(ValueError):

        gate.transfer_from_bar(
            bar,
            amount,
        )

    assert capture(
        world,
        bar,
        gate,
    ) == before


@pytest.mark.parametrize(
    "amount",
    [
        0.0,
        -1.0,
        float("nan"),
        float("inf"),
        float("-inf"),
        True,
    ],
)
def test_invalid_amount_is_rejected(
    live_source,
    amount,
):

    world, bar, gate = live_source

    before = capture(
        world,
        bar,
        gate,
    )

    with pytest.raises(
        (ValueError, TypeError)
    ):

        gate.transfer_from_bar(
            bar,
            amount,
        )

    assert capture(
        world,
        bar,
        gate,
    ) == before


def test_foreign_bar_is_rejected(
    live_source,
):

    world, bar, gate = live_source

    foreign_session = (
        create_day0_live_session()
    )

    foreign_bar = (
        foreign_session.universe.meeting_place
    )

    before = capture(
        world,
        bar,
        gate,
    )

    with pytest.raises(ValueError):

        gate.transfer_from_bar(
            foreign_bar,
            1.0,
        )

    assert capture(
        world,
        bar,
        gate,
    ) == before


@pytest.mark.parametrize(
    "failure_point",
    [
        "gate_publication",
        "bar_publication",
    ],
)
def test_transfer_failure_rolls_back(
    live_source,
    monkeypatch,
    failure_point,
):

    world, bar, gate = live_source

    reservoir = bar.energy_reservoir

    # Start with a previously successful transfer
    # to verify preservation of existing history.
    gate.transfer_from_bar(
        bar,
        reservoir.energy_j / 2.0,
    )

    amount = reservoir.energy_j

    before = capture(
        world,
        bar,
        gate,
    )

    state_identity = gate.gate_state
    result_identity = gate.result

    gate_events = gate.events
    bar_events = reservoir.events

    world_identity = world.world

    meeting_record = (
        world.world["meeting_place"]
    )

    with monkeypatch.context() as patch:

        if failure_point == "gate_publication":

            original = gate.write_to_world

            def fail():

                original()

                raise RuntimeError(
                    "G01_TRANSFER_FAILURE"
                )

            patch.setattr(
                gate,
                "write_to_world",
                fail,
            )

        else:

            original = (
                bar.sync_reservoirs_to_world
            )

            def fail():

                original()

                raise RuntimeError(
                    "G01_TRANSFER_FAILURE"
                )

            patch.setattr(
                bar,
                "sync_reservoirs_to_world",
                fail,
            )

        with pytest.raises(
            RuntimeError,
            match="G01_TRANSFER_FAILURE",
        ):

            gate.transfer_from_bar(
                bar,
                amount,
            )

    assert capture(
        world,
        bar,
        gate,
    ) == before

    assert gate.gate_state is state_identity
    assert gate.result is result_identity

    assert gate.events is gate_events
    assert reservoir.events is bar_events

    assert world.world is world_identity

    assert (
        world.world["meeting_place"]
        is meeting_record
    )

    # Retry must succeed without another debit
    # from the failed attempt.

    gate.transfer_from_bar(
        bar,
        amount,
    )

    assert reservoir.energy_j == 0.0

    assert math.isclose(
        gate.idea_energy_j,
        ENTROPY_DRINK_BAR_ENERGY_GAIN_J,
    )

    assert not world.big_bang_started


def test_reentrant_transfer_is_rejected(
    live_source,
    monkeypatch,
):

    world, bar, gate = live_source

    before = capture(
        world,
        bar,
        gate,
    )

    original = gate.write_to_world

    entered = False

    def reenter():

        nonlocal entered

        original()

        if not entered:

            entered = True

            gate.transfer_from_bar(
                bar,
                1.0,
            )

    with monkeypatch.context() as patch:

        patch.setattr(
            gate,
            "write_to_world",
            reenter,
        )

        with pytest.raises(
            RuntimeError,
            match="already in progress",
        ):

            gate.transfer_from_bar(
                bar,
                10.0,
            )

    assert capture(
        world,
        bar,
        gate,
    ) == before

    gate.transfer_from_bar(
        bar,
        10.0,
    )

    assert gate.idea_energy_j == 10.0


def test_transfer_does_not_trigger_origin(
    live_source,
):

    world, bar, _ = live_source

    amount = bar.energy_reservoir.energy_j

    # Reduced threshold is a boundary fixture,
    # not a change to the canonical Planck threshold.
    gate = EnergyGate(
        world,
        threshold_j=amount,
    )

    gate.transfer_from_bar(
        bar,
        amount,
    )

    assert (
        gate.state
        is EnergyGateProcessState.OPEN
    )

    assert gate.gate_state.big_bang_allowed

    assert not gate.gate_state.big_bang_started

    assert not world.big_bang_started
    assert not world.physical_universe_started

    assert world.big_bang is None
    assert world.spacetime is None
