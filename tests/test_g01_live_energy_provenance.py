"""G01 live prefysical energy provenance contracts."""

import math
import random

from pathlib import Path

import pytest

import universe.universe as universe_module

from genesis.day0_live_session import (
    create_day0_live_session,
)

from meeting_place.reservoir_event_state import (
    BarEnergyAddedEvent,
    BarEnergySpentEvent,
    EntropyServedEvent,
    QuantumEntropyTickEvent,
)

from universe.pre_cosmic_rules import (
    ENTROPY_DRINK_UNITS,
    ENTROPY_DRINK_BAR_ENERGY_GAIN_J,
    ENTROPY_DRINK_ENTITY_ENERGY_GAIN_J,
    QUANTUM_ENTROPY_TICK_MAX_UNITS,
)


@pytest.fixture
def live_world():
    previous_random = random.getstate()

    try:
        random.seed(100303)

        assert (
            Path(universe_module.__file__).resolve()
            == (
                Path(__file__).resolve().parents[1]
                / "universe"
                / "universe.py"
            )
        )

        session = create_day0_live_session()

        world = session.universe
        bar = world.meeting_place

        lilith = world.world["lilith"]

        assert lilith.current_layer == "meeting_place"

        assert any(
            entity is lilith
            for entity in bar.entities
        )

        assert not world.big_bang_started
        assert not world.physical_universe_started

        yield session, world, bar, lilith

    finally:
        random.setstate(previous_random)


def generate_entropy(bar, rng):
    entropy = bar.entropy_reservoir

    events = []

    for _ in range(1000):

        if entropy.entropy_units >= ENTROPY_DRINK_UNITS:
            break

        before = entropy.entropy_units

        event = bar.quantum_entropy_tick(rng)

        assert isinstance(
            event,
            QuantumEntropyTickEvent,
        )

        assert event is entropy.events[-1]

        assert (
            0.0
            <= event.amount_units
            <= QUANTUM_ENTROPY_TICK_MAX_UNITS
        )

        assert math.isclose(
            entropy.entropy_units,
            before + event.amount_units,
        )

        events.append(event)

    else:
        raise AssertionError(
            "Entropy generation exceeded bound."
        )

    assert (
        entropy.entropy_units
        >= ENTROPY_DRINK_UNITS
    )

    return tuple(events)


def assert_energy_ledger(reservoir):
    total = 0.0

    for event in reservoir.events:

        if isinstance(event, BarEnergyAddedEvent):
            total += event.amount_j

        elif isinstance(event, BarEnergySpentEvent):
            total -= event.amount_j

        else:
            raise AssertionError(
                f"Unexpected event: {event!r}"
            )

        assert total >= 0.0

        assert math.isclose(
            event.total_energy_j,
            total,
            rel_tol=1e-12,
            abs_tol=1e-9,
        )

    assert math.isclose(
        reservoir.energy_j,
        total,
        rel_tol=1e-12,
        abs_tol=1e-9,
    )


def assert_prefysical(session, world, reference_before):
    assert not world.big_bang_started
    assert not world.physical_universe_started

    assert world.big_bang is None
    assert world.spacetime is None

    assert session.reference_tick == reference_before

    assert "cosmic_history" not in world.world


def test_live_entropy_conversion_has_provenance(
    live_world,
):
    session, world, bar, lilith = live_world

    energy = bar.energy_reservoir
    entropy = bar.entropy_reservoir

    reference_before = session.reference_tick

    energy_before = energy.energy_j
    actor_before = lilith.energy_j

    energy_count_before = len(energy.events)
    entropy_count_before = len(entropy.events)

    served_before = bar.total_entropy_served_ever

    ticks = generate_entropy(
        bar,
        random.Random(100304),
    )

    entropy_before = entropy.entropy_units

    assert energy.energy_j == energy_before

    result = bar.serve_entropy(lilith)

    assert result is not None

    conversion = result.reservoir_event

    assert isinstance(
        conversion,
        EntropyServedEvent,
    )

    assert conversion is entropy.events[-1]

    assert conversion.drinker == lilith.name

    assert math.isclose(
        conversion.entropy_units_spent,
        ENTROPY_DRINK_UNITS,
    )

    assert math.isclose(
        entropy.entropy_units,
        entropy_before - ENTROPY_DRINK_UNITS,
    )

    assert math.isclose(
        energy.energy_j - energy_before,
        ENTROPY_DRINK_BAR_ENERGY_GAIN_J,
    )

    assert math.isclose(
        lilith.energy_j - actor_before,
        ENTROPY_DRINK_ENTITY_ENERGY_GAIN_J,
    )

    assert math.isclose(
        conversion.bar_energy_gain_j,
        ENTROPY_DRINK_BAR_ENERGY_GAIN_J,
    )

    assert math.isclose(
        conversion.entity_energy_gain_j,
        ENTROPY_DRINK_ENTITY_ENERGY_GAIN_J,
    )

    assert len(energy.events) == energy_count_before + 1

    assert len(entropy.events) == (
        entropy_count_before
        + len(ticks)
        + 1
    )

    credit = energy.events[-1]

    assert isinstance(
        credit,
        BarEnergyAddedEvent,
    )

    assert credit.source == (
        f"{lilith.name}_entropy_drink"
    )

    assert math.isclose(
        credit.amount_j,
        conversion.bar_energy_gain_j,
    )

    assert (
        bar.total_entropy_served_ever
        == served_before + 1
    )

    assert bar.energy_reservoir is energy
    assert bar.entropy_reservoir is entropy

    assert (
        world.world["meeting_place"]["energy_reservoir"]
        == energy.public_state
    )

    assert (
        world.world["meeting_place"]["entropy_reservoir"]
        == entropy.public_state
    )

    assert_energy_ledger(energy)

    assert_prefysical(
        session,
        world,
        reference_before,
    )

    print("\n=== FIRST LIVE ENERGY CYCLE ===")

    print("Quantum entropy ticks:", len(ticks))
    print("Entropy spent:", conversion.entropy_units_spent)
    print("Bar energy before:", energy_before)
    print("Bar energy after:", energy.energy_j)
    print("Lilith energy before:", actor_before)
    print("Lilith energy after:", lilith.energy_j)
    print("Credit event:", repr(credit))
    print("Conversion event:", repr(conversion))

    print("PASS: Real live entity credited.")
    print("PASS: Real bar reservoir credited.")
    print("PASS: Source event traceable.")


def test_empty_entropy_cannot_generate_energy(
    live_world,
):
    session, world, bar, lilith = live_world

    energy = bar.energy_reservoir
    entropy = bar.entropy_reservoir

    assert entropy.entropy_units < ENTROPY_DRINK_UNITS

    reference_before = session.reference_tick

    before = (
        energy.energy_j,
        entropy.entropy_units,
        lilith.energy_j,
        tuple(energy.events),
        tuple(entropy.events),
        bar.total_entropy_served_ever,
    )

    assert bar.serve_entropy(lilith) is None

    after = (
        energy.energy_j,
        entropy.entropy_units,
        lilith.energy_j,
        tuple(energy.events),
        tuple(entropy.events),
        bar.total_entropy_served_ever,
    )

    assert after == before

    assert_prefysical(
        session,
        world,
        reference_before,
    )

    print("\nPASS: Empty entropy cannot mint energy.")


def test_entropy_cannot_be_spent_twice(
    live_world,
):
    session, world, bar, lilith = live_world

    energy = bar.energy_reservoir
    entropy = bar.entropy_reservoir

    reference_before = session.reference_tick

    initial_energy = energy.energy_j
    initial_actor_energy = lilith.energy_j

    rng = random.Random(100305)

    conversions = []

    for index in range(1, 4):

        generate_entropy(bar, rng)

        result = bar.serve_entropy(lilith)

        assert result is not None

        conversion = result.reservoir_event

        conversions.append(conversion)

        assert entropy.entropy_units < ENTROPY_DRINK_UNITS

        before = (
            energy.energy_j,
            entropy.entropy_units,
            lilith.energy_j,
            tuple(energy.events),
            tuple(entropy.events),
            bar.total_entropy_served_ever,
        )

        # A second drink cannot reuse already
        # consumed entropy.
        assert bar.serve_entropy(lilith) is None

        after = (
            energy.energy_j,
            entropy.entropy_units,
            lilith.energy_j,
            tuple(energy.events),
            tuple(entropy.events),
            bar.total_entropy_served_ever,
        )

        assert after == before

        assert_energy_ledger(energy)

        print(
            "Completed energy cycle:",
            index,
            "bar energy:",
            energy.energy_j,
        )

    assert len(conversions) == 3

    assert len({
        id(event)
        for event in conversions
    }) == 3

    assert math.isclose(
        energy.energy_j - initial_energy,
        3 * ENTROPY_DRINK_BAR_ENERGY_GAIN_J,
    )

    assert math.isclose(
        lilith.energy_j - initial_actor_energy,
        3 * ENTROPY_DRINK_ENTITY_ENERGY_GAIN_J,
    )

    assert_prefysical(
        session,
        world,
        reference_before,
    )

    print("PASS: Three independent energy conversions.")
    print("PASS: Consumed entropy cannot be reused.")
    print("PASS: No physical universe created.")
