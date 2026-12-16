"""Opt-in collection of completed quantum clock events."""

import math
import random

import pytest

from genesis.day0_live_session import (
    create_day0_live_session,
)

from universe.pre_cosmic_rules import (
    ENTROPY_DRINK_UNITS,
    ENTROPY_DRINK_BAR_ENERGY_GAIN_J,
    ENTROPY_DRINK_ENTITY_ENERGY_GAIN_J,
    QUANTUM_ENTROPY_TICK_MAX_UNITS,
)

from meeting_place.reservoir_event_state import (
    QuantumEntropyTickEvent,
)

from universe.quantum_tick_result_state import (
    UniverseQuantumTickResult,
)


@pytest.fixture
def session():

    previous_random = random.getstate()

    try:

        random.seed(100630)

        yield create_day0_live_session(
            capture_birth_energy=True,
            capture_quantum_entropy=True,
        )

    finally:

        random.setstate(previous_random)


def completed_quantum_tick(world):

    before = len(world.quantum_clock_events)

    result = world.tick_quantum()

    assert isinstance(
        result,
        UniverseQuantumTickResult,
    )

    assert len(
        world.quantum_clock_events
    ) == before + 1

    return world.quantum_clock_events[-1]


def test_live_steps_collect_completed_quantum_ticks():

    previous_random = random.getstate()

    try:

        random.seed(100630)

        session = create_day0_live_session(
            capture_birth_energy=True,
            capture_quantum_entropy=True,
        )

        world = session.universe

        collector = world.pre_cosmic_quantum_entropy

        bar = world.meeting_place

        reservoir = bar.entropy_reservoir

        clock = world.quantum_clock_events

        start = len(clock)

        before_energy = bar.energy_reservoir.energy_j

        expected_rng = random.Random(7)

        assert collector.records == ()

        assert reservoir.entropy_units == 0.0

        for _ in range(6):

            assert session.step().ok

        events = tuple(clock[start:])

        assert events

        assert len(collector.records) == len(events)

        assert len(reservoir.events) == len(events)

        balance = 0.0

        for index, record in enumerate(
            collector.records
        ):

            assert record.clock_event is events[index]

            assert (
                record.entropy_event
                is reservoir.events[index]
            )

            expected_amount = expected_rng.uniform(
                0.0,
                QUANTUM_ENTROPY_TICK_MAX_UNITS,
            )

            assert (
                record.entropy_event.amount_units
                == expected_amount
            )

            balance += expected_amount

            assert (
                record.entropy_event.total_entropy_units
                == balance
            )

        assert reservoir.entropy_units == balance

        assert (
            bar.energy_reservoir.energy_j
            == before_energy
        )

        assert session.reference_tick == 6

        assert not world.physical_universe_started

        assert world.spacetime is None

        print(
            "Live entropy generated:",
            reservoir.entropy_units,
        )

    finally:

        random.setstate(previous_random)


def test_completed_events_are_collected_only_once(
    session,
):

    world = session.universe

    collector = world.pre_cosmic_quantum_entropy

    bar = world.meeting_place

    clock_event = completed_quantum_tick(world)

    records = collector.collect()

    assert len(records) == 1

    assert records[0].clock_event is clock_event

    assert isinstance(
        records[0].entropy_event,
        QuantumEntropyTickEvent,
    )

    before = bar.entropy_reservoir.entropy_units

    history = collector.records

    assert collector.collect() == ()

    assert collector.records is history

    assert (
        bar.entropy_reservoir.entropy_units
        == before
    )

    assert session.reference_tick == 0

    assert not world.physical_universe_started


def test_failed_publication_restores_entropy_and_rng(
    session,
    monkeypatch,
):

    world = session.universe

    collector = world.pre_cosmic_quantum_entropy

    bar = world.meeting_place

    reservoir = bar.entropy_reservoir

    clock_event = completed_quantum_tick(world)

    before_records = collector.records

    before_events = tuple(reservoir.events)

    events_identity = reservoir.events

    before_balance = reservoir.entropy_units

    before_world = world.world.copy()

    meeting = world.world["meeting_place"]

    before_meeting = meeting.copy()

    original_sync = bar.sync_reservoirs_to_world

    def fail():

        original_sync()

        raise RuntimeError(
            "G01_ENTROPY_PUBLICATION_FAILURE"
        )

    with monkeypatch.context() as patch:

        patch.setattr(
            bar,
            "sync_reservoirs_to_world",
            fail,
        )

        with pytest.raises(
            RuntimeError,
            match="G01_ENTROPY_PUBLICATION_FAILURE",
        ):

            collector.collect()

    assert collector.records is before_records

    assert reservoir.events is events_identity

    assert tuple(reservoir.events) == before_events

    assert reservoir.entropy_units == before_balance

    assert world.world == before_world

    assert world.world["meeting_place"] is meeting

    assert meeting == before_meeting

    # The successful quantum source remains.
    # Retry must consume it exactly once.

    assert world.quantum_clock_events[-1] is clock_event

    records = collector.collect()

    assert len(records) == 1

    assert records[0].clock_event is clock_event

    expected = random.Random(7).uniform(
        0.0,
        QUANTUM_ENTROPY_TICK_MAX_UNITS,
    )

    assert records[0].entropy_event.amount_units == expected

    assert reservoir.entropy_units == (
        before_balance + expected
    )


def test_legacy_session_does_not_collect_automatically():

    previous_random = random.getstate()

    try:

        random.seed(100630)

        session = create_day0_live_session()

        world = session.universe

        bar = world.meeting_place

        assert not hasattr(
            world,
            "pre_cosmic_quantum_entropy",
        )

        for _ in range(4):

            assert session.step().ok

        assert bar.entropy_reservoir.entropy_units == 0.0

        assert not bar.entropy_reservoir.events

        assert not world.physical_universe_started

    finally:

        random.setstate(previous_random)


def test_collected_entropy_can_supply_existing_service(
    session,
):

    world = session.universe

    collector = world.pre_cosmic_quantum_entropy

    bar = world.meeting_place

    reservoir = bar.entropy_reservoir

    lilith = world.world["lilith"]

    before_energy = bar.energy_reservoir.energy_j

    before_actor = lilith.energy_j

    before_served = bar.total_entropy_served_ever

    # Isolated integration control.
    # Every increment has a real completed quantum tick.
    # This loop is not production scheduling.

    for _ in range(1000):

        if reservoir.entropy_units >= ENTROPY_DRINK_UNITS:
            break

        completed_quantum_tick(world)

        collector.collect()

    assert reservoir.entropy_units >= ENTROPY_DRINK_UNITS

    assert bar.total_entropy_served_ever == before_served

    assert bar.energy_reservoir.energy_j == before_energy

    before_entropy = reservoir.entropy_units

    result = bar.serve_entropy(lilith)

    assert result is not None

    assert reservoir.entropy_units == (
        before_entropy - ENTROPY_DRINK_UNITS
    )

    assert math.isclose(
        bar.energy_reservoir.energy_j - before_energy,
        ENTROPY_DRINK_BAR_ENERGY_GAIN_J,
        rel_tol=1e-10,
    )

    assert math.isclose(
        lilith.energy_j - before_actor,
        ENTROPY_DRINK_ENTITY_ENERGY_GAIN_J,
        rel_tol=1e-10,
    )

    assert bar.total_entropy_served_ever == (
        before_served + 1
    )

    assert not world.physical_universe_started

    assert collector.collect() == ()

    print(
        "Quantum events required for one drink:",
        len(collector.records),
    )
