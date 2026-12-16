"""Explicit bar origin requests and mixed energy funding."""

import math
import os
import random

from contextlib import redirect_stdout

import pytest

import universe.energy_gate as gate_module

from genesis.day0_live_session import (
    create_day0_live_session,
)

from universe.pre_cosmic_rules import (
    ENTROPY_DRINK_UNITS,
    ENTROPY_DRINK_BAR_ENERGY_GAIN_J,
)

from universe.quantum_tick_result_state import (
    UniverseQuantumTickResult,
)


BIRTH_ENERGY_J = 268961224.96362746


@pytest.fixture(autouse=True)
def deterministic_world():

    before = random.getstate()

    try:

        random.seed(100640)

        yield

    finally:

        random.setstate(before)


def managed_session():

    return create_day0_live_session(
        capture_birth_energy=True,
        capture_quantum_entropy=True,
        managed_physical_origin=True,
    )


def snapshot(session):

    world = session.universe

    bar = world.meeting_place

    gate = world._g01_managed_origin_gate

    return (
        bar.energy_reservoir.energy_j,
        tuple(bar.energy_reservoir.events),
        gate.idea_energy_j,
        tuple(gate.events),
        session.reference_tick,
        world.physical_universe_started,
    )


def test_insufficient_energy_leaves_world_unchanged():

    session = managed_session()

    world = session.universe
    bar = world.meeting_place

    gate = world._g01_managed_origin_gate

    assert gate.idea_energy_j == 0.0

    assert math.isclose(
        bar.energy_reservoir.energy_j,
        BIRTH_ENERGY_J,
        rel_tol=1e-12,
    )

    before = snapshot(session)

    assert session.request_physical_origin(bar) is None

    assert snapshot(session) == before

    for _ in range(6):

        assert session.step().ok

    assert world.pre_cosmic_quantum_entropy.records

    assert gate.idea_energy_j == 0.0

    assert not world.physical_universe_started

    assert world.spacetime is None

    before = snapshot(session)

    assert session.request_physical_origin(bar) is None

    assert snapshot(session) == before


def test_foreign_bar_and_active_step_are_rejected(
    monkeypatch,
):

    session = managed_session()

    world = session.universe
    bar = world.meeting_place

    foreign = create_day0_live_session()

    before = snapshot(session)

    with pytest.raises(ValueError):

        session.request_physical_origin(
            foreign.universe.meeting_place
        )

    assert snapshot(session) == before

    with monkeypatch.context() as patch:

        patch.setattr(
            session,
            "_stepping",
            True,
        )

        with pytest.raises(
            RuntimeError,
            match="reference boundary",
        ):

            session.request_physical_origin(bar)

    assert snapshot(session) == before


def test_explicit_origin_uses_only_required_energy(
    monkeypatch,
):

    # Test-only threshold: all production constants
    # remain unchanged outside this fixture.

    threshold = (
        BIRTH_ENERGY_J
        + ENTROPY_DRINK_BAR_ENERGY_GAIN_J / 2.0
    )

    monkeypatch.setattr(
        gate_module,
        "PLANCK_ENERGY_THRESHOLD_J",
        threshold,
    )

    session = managed_session()

    world = session.universe
    bar = world.meeting_place

    gate = world._g01_managed_origin_gate

    collector = world.pre_cosmic_quantum_entropy

    lilith = world.world["lilith"]

    library = world.library

    idea = world.idea_universe

    assert session.request_physical_origin(bar) is None

    for _ in range(2):

        assert session.step().ok

    # Collect actual completed quantum clock events.
    # This bounded fixture is not a production scheduler.

    for _ in range(1000):

        if (
            bar.entropy_reservoir.entropy_units
            >= ENTROPY_DRINK_UNITS
        ):

            break

        result = world.tick_quantum()

        assert isinstance(
            result,
            UniverseQuantumTickResult,
        )

        collector.collect()

    assert (
        bar.entropy_reservoir.entropy_units
        >= ENTROPY_DRINK_UNITS
    )

    assert bar.serve_entropy(lilith) is not None

    balance = bar.energy_reservoir.energy_j

    assert balance >= threshold

    assert not world.physical_universe_started

    assert gate.idea_energy_j == 0.0

    reference = session.reference_tick

    receipt = session.request_physical_origin(bar)

    assert receipt is not None

    assert receipt.energy_j == threshold

    assert gate.idea_energy_j == 0.0

    assert bar.energy_reservoir.energy_j == (
        balance - threshold
    )

    assert session.reference_tick == reference

    assert world.physics["time"].tick == 0

    assert world.spacetime.time_axis.tick == 0

    assert world.library is library

    assert world.idea_universe is idea

    assert world.meeting_place is bar

    before = snapshot(session)

    assert (
        session.request_physical_origin(bar)
        is receipt
    )

    assert snapshot(session) == before

    assert session.step().ok

    assert session.reference_tick == reference + 1

    assert world.physics["time"].tick == 1

    assert world.spacetime.time_axis.tick == 1

    assert len(world.world["cosmic_history"]) == 6


def test_failed_origin_keeps_funding_for_retry(
    monkeypatch,
):

    threshold = BIRTH_ENERGY_J / 2.0

    monkeypatch.setattr(
        gate_module,
        "PLANCK_ENERGY_THRESHOLD_J",
        threshold,
    )

    session = managed_session()

    world = session.universe
    bar = world.meeting_place

    gate = world._g01_managed_origin_gate

    balance = bar.energy_reservoir.energy_j

    original_boot = world.boot_physics

    def fail():

        original_boot()

        raise RuntimeError(
            "G01_BAR_ORIGIN_BOOT_FAILURE"
        )

    with monkeypatch.context() as patch:

        patch.setattr(
            world,
            "boot_physics",
            fail,
        )

        with pytest.raises(
            RuntimeError,
            match="G01_BAR_ORIGIN_BOOT_FAILURE",
        ):

            session.request_physical_origin(bar)

    # The transfer and origin are distinct atomic
    # operations. Funding remains safely in the gate.

    assert gate.idea_energy_j == threshold

    assert bar.energy_reservoir.energy_j == (
        balance - threshold
    )

    assert len(gate.events) == 1

    assert not world.physical_universe_started

    assert world.big_bang is None

    assert world.spacetime is None

    assert session.reference_tick == 0

    assert session.failure is None

    funded_balance = bar.energy_reservoir.energy_j

    source_events = tuple(
        bar.energy_reservoir.events
    )

    receipt = session.request_physical_origin(bar)

    assert receipt is not None

    assert receipt.energy_j == threshold

    assert len(gate.events) == 1

    assert gate.idea_energy_j == 0.0

    assert (
        bar.energy_reservoir.energy_j
        == funded_balance
    )

    assert tuple(
        bar.energy_reservoir.events
    ) == source_events


def test_legacy_and_invalid_managed_startup():

    legacy = create_day0_live_session()

    world = legacy.universe

    assert getattr(
        world,
        "_g01_managed_origin_gate",
        None,
    ) is None

    with pytest.raises(RuntimeError):

        legacy.request_physical_origin(
            world.meeting_place
        )

    with pytest.raises(ValueError):

        create_day0_live_session(
            managed_physical_origin=True,
        )

    with pytest.raises(TypeError):

        create_day0_live_session(
            managed_physical_origin=1,
        )

    assert not world.physical_universe_started


def test_full_planck_origin_with_mixed_energy(
    monkeypatch,
):

    # Full production threshold, no substitution.

    threshold = gate_module.PLANCK_ENERGY_THRESHOLD_J

    assert math.isclose(
        threshold,
        1956081636.0991087,
        rel_tol=1e-12,
    )

    with open(
        os.devnull,
        "w",
        encoding="utf-8",
    ) as sink:

        with redirect_stdout(sink):

            session = managed_session()

        world = session.universe
        bar = world.meeting_place

        gate = world._g01_managed_origin_gate

        ledger = world.pre_cosmic_birth_energy

        energy = bar.energy_reservoir
        entropy = bar.entropy_reservoir

        lilith = world.world["lilith"]

        god = world.god

        library = world.library

        idea = world.idea_universe

        birth_credits = ledger.settlement

        assert len(birth_credits) == 4

        initial = energy.energy_j

        god_before = god.energy_j

        rng = random.Random(100602)

        drinks = 0

        quantum_ticks = 0

        # Technical stress fixture only.
        # The existing entropy operation and real
        # service remain unchanged. Defer expensive
        # history projections until funding.

        with monkeypatch.context() as patch:

            patch.setattr(
                bar,
                "sync_reservoirs_to_world",
                lambda: None,
            )

            with redirect_stdout(sink):

                while energy.energy_j < threshold:

                    assert drinks < 25001

                    while (
                        entropy.entropy_units
                        < ENTROPY_DRINK_UNITS
                    ):

                        assert quantum_ticks < 1200000

                        entropy.quantum_tick(rng)

                        quantum_ticks += 1

                    assert bar.serve_entropy(
                        lilith
                    ) is not None

                    drinks += 1

        assert drinks == math.ceil(
            (threshold - initial)
            / ENTROPY_DRINK_BAR_ENERGY_GAIN_J
        )

        assert math.isclose(
            energy.energy_j - initial,
            drinks * ENTROPY_DRINK_BAR_ENERGY_GAIN_J,
            rel_tol=1e-10,
        )

        assert gate.idea_energy_j == 0.0

        assert not world.physical_universe_started

        assert world.spacetime is None

        before = energy.energy_j

        assert before >= threshold

        # Explicit request through the new session API.

        with redirect_stdout(sink):

            receipt = (
                session.request_physical_origin(bar)
            )

        assert receipt is not None

        assert receipt.energy_j == threshold

        assert gate.idea_energy_j == 0.0

        assert energy.energy_j == before - threshold

        assert math.isclose(
            receipt.energy_j + energy.energy_j,
            before,
            rel_tol=1e-12,
        )

        assert all(
            energy.events[index] is credit
            for index, credit in enumerate(
                birth_credits
            )
        )

        assert ledger.settlement is birth_credits

        assert len(gate.events) == 1

        assert world.physical_universe_started

        assert world.physics["time"].tick == 0

        assert world.spacetime.time_axis.tick == 0

        assert len(world.world["cosmic_history"]) == 6

        assert world.god is god

        assert world.library is library

        assert world.idea_universe is idea

        assert world.meeting_place is bar

        assert god.energy_j == god_before

        assert session.reference_tick == 0

        assert (
            session.request_physical_origin(bar)
            is receipt
        )

        print("\n=== MIXED FULL PLANCK REGISTER ===")

        print("Birth energy J:", initial)
        print("Entropy drinks:", drinks)
        print("Entropy ticks:", quantum_ticks)
        print("Bar energy before origin J:", before)
        print("Physical origin allocation J:", receipt.energy_j)
        print("Remaining bar energy J:", energy.energy_j)
        print("Remaining gate energy J:", gate.idea_energy_j)

        print("PASS: Full production threshold.")
        print("PASS: Mixed energy sources preserved.")
        print("PASS: Explicit bar request.")
        print("PASS: Only required energy allocated.")
