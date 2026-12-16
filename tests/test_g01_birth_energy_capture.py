"""Prefysical birth energy capture and settlement."""

import math
import random

from dataclasses import FrozenInstanceError

import pytest

from genesis.day0_live_session import (
    create_day0_live_session,
)

from universe.energy_gate import EnergyGate

from universe.pre_cosmic_rules import (
    IDEA_UNIVERSE_BIRTH_ENERGY_J,
    PRINCIPLE_BIRTH_ENERGY_J,
    GOD_EMERGENCE_ENERGY_J,
    captured_by_bar,
)

from meeting_place.reservoir_event_state import (
    BarEnergyAddedEvent,
)


@pytest.fixture(autouse=True)
def deterministic_world():

    before = random.getstate()

    try:

        random.seed(100620)

        yield

    finally:

        random.setstate(before)


def expected_allocations():

    return (
        (
            "god_emergence",
            GOD_EMERGENCE_ENERGY_J,
        ),
        (
            "idea_universe_birth",
            IDEA_UNIVERSE_BIRTH_ENERGY_J,
        ),
        (
            "lilith_birth",
            PRINCIPLE_BIRTH_ENERGY_J,
        ),
        (
            "pazuzu_masculine_principle_birth",
            PRINCIPLE_BIRTH_ENERGY_J,
        ),
    )


def test_birth_capture_populates_canonical_bar():

    session = create_day0_live_session(
        capture_birth_energy=True,
    )

    world = session.universe
    bar = world.meeting_place

    ledger = world.pre_cosmic_birth_energy

    allocations = expected_allocations()

    assert len(ledger.records) == 4

    assert len(ledger.settlement) == 4

    total = 0.0

    for index, (source, generated) in enumerate(
        allocations
    ):

        record = ledger.records[index]

        credit = ledger.settlement[index]

        assert record.source == source

        assert record.generated_energy_j == generated

        assert record.captured_energy_j == (
            captured_by_bar(generated)
        )

        assert record.sequence == index + 1

        assert record.universe_id == world.id

        assert isinstance(
            credit,
            BarEnergyAddedEvent,
        )

        assert credit.source == source

        assert credit.amount_j == (
            record.captured_energy_j
        )

        assert (
            bar.energy_reservoir.events[index]
            is credit
        )

        total += credit.amount_j

        assert credit.total_energy_j == total

    assert len(
        bar.energy_reservoir.events
    ) == 4

    assert bar.energy_reservoir.energy_j == total

    assert math.isclose(
        total,
        268961224.96362746,
        rel_tol=1e-12,
    )

    assert (
        world.world["pre_cosmic_birth_energy"]
        is ledger.records
    )

    assert (
        world.world["meeting_place"]
        ["energy_reservoir"]
        == bar.energy_reservoir.public_state
    )

    assert session.reference_tick == 0

    assert not world.physical_universe_started

    assert world.spacetime is None

    print("Birth energy captured J:", total)


def test_birth_records_are_immutable():

    session = create_day0_live_session(
        capture_birth_energy=True,
    )

    ledger = (
        session.universe.pre_cosmic_birth_energy
    )

    assert isinstance(
        ledger.records,
        tuple,
    )

    assert isinstance(
        ledger.settlement,
        tuple,
    )

    with pytest.raises(FrozenInstanceError):

        ledger.records[0].captured_energy_j = 0.0

    with pytest.raises(AttributeError):

        ledger.records = ()


def test_birth_energy_cannot_be_credited_twice():

    session = create_day0_live_session(
        capture_birth_energy=True,
    )

    world = session.universe
    bar = world.meeting_place

    ledger = world.pre_cosmic_birth_energy

    receipt = ledger.settlement

    balance = bar.energy_reservoir.energy_j

    events = tuple(
        bar.energy_reservoir.events
    )

    assert ledger.settle(bar) is receipt

    assert ledger.settle(bar) is receipt

    assert bar.energy_reservoir.energy_j == balance

    assert tuple(
        bar.energy_reservoir.events
    ) == events

    with pytest.raises(RuntimeError):

        ledger.record("god_emergence")

    assert bar.energy_reservoir.energy_j == balance


def test_birth_capture_preserves_original_actor_energy():

    legacy = create_day0_live_session()

    captured = create_day0_live_session(
        capture_birth_energy=True,
    )

    legacy_world = legacy.universe
    captured_world = captured.universe

    assert not hasattr(
        legacy_world,
        "pre_cosmic_birth_energy",
    )

    assert (
        legacy_world.meeting_place
        .energy_reservoir.energy_j
        == 0.0
    )

    for key in (
        "god",
        "serpent",
        "lilith",
        "pazuzu_masculine_principle",
    ):

        assert (
            legacy_world.world[key].energy_j
            == captured_world.world[key].energy_j
        )

    assert (
        legacy_world.energy_pool
        == captured_world.energy_pool
    )

    assert not captured_world.physical_universe_started


def test_failed_settlement_restores_and_retries(
    monkeypatch,
):

    from genesis.pre_cosmic_birth_energy import (
        PreCosmicBirthEnergyLedger,
    )

    # Fixture only: retain actual birth records
    # but defer settlement until fault injection.

    with monkeypatch.context() as patch:

        patch.setattr(
            PreCosmicBirthEnergyLedger,
            "settle",
            lambda self, bar: None,
        )

        session = create_day0_live_session(
            capture_birth_energy=True,
        )

    world = session.universe
    bar = world.meeting_place

    ledger = world.pre_cosmic_birth_energy

    reservoir = bar.energy_reservoir

    records = ledger.records

    assert len(records) == 4

    assert ledger.settlement is None

    assert reservoir.energy_j == 0.0

    before_events = tuple(reservoir.events)

    events_identity = reservoir.events

    meeting = world.world["meeting_place"]

    before_meeting = meeting.copy()

    before_world = world.world.copy()

    original = reservoir.add_energy

    calls = 0

    def fail(source, amount_j):

        nonlocal calls

        calls += 1

        event = original(source, amount_j)

        if calls == 2:

            raise RuntimeError(
                "G01_BIRTH_SETTLEMENT_FAILURE"
            )

        return event

    with monkeypatch.context() as patch:

        patch.setattr(
            reservoir,
            "add_energy",
            fail,
        )

        with pytest.raises(
            RuntimeError,
            match="G01_BIRTH_SETTLEMENT_FAILURE",
        ):

            ledger.settle(bar)

    assert reservoir.energy_j == 0.0

    assert reservoir.events is events_identity

    assert tuple(
        reservoir.events
    ) == before_events

    assert ledger.records is records

    assert ledger.settlement is None

    assert world.world == before_world

    assert (
        world.world["meeting_place"]
        is meeting
    )

    assert meeting == before_meeting

    receipt = ledger.settle(bar)

    assert len(receipt) == 4

    assert len(reservoir.events) == 4

    assert math.isclose(
        reservoir.energy_j,
        268961224.96362746,
        rel_tol=1e-12,
    )


def test_birth_capture_can_fund_managed_gate():

    session = create_day0_live_session(
        capture_birth_energy=True,
    )

    world = session.universe

    bar = world.meeting_place

    ledger = world.pre_cosmic_birth_energy

    foreign = create_day0_live_session()

    foreign_bar = foreign.universe.meeting_place

    with pytest.raises(ValueError):

        ledger.settle(foreign_bar)

    assert foreign_bar.energy_reservoir.energy_j == 0.0

    gate = EnergyGate(
        world,
        managed_origin=True,
    )

    amount = bar.energy_reservoir.energy_j

    gate.transfer_from_bar(
        bar,
        amount,
    )

    assert bar.energy_reservoir.energy_j == 0.0

    assert gate.idea_energy_j == amount

    gate._verify_managed_energy_provenance()

    assert math.isclose(
        gate.idea_energy_j / gate.threshold_j,
        0.1375,
        rel_tol=1e-12,
    )

    assert gate.activate_physical_origin() is None

    assert not world.physical_universe_started

    assert ledger.settle(bar) is ledger.settlement

    assert bar.energy_reservoir.energy_j == 0.0

    print("Managed threshold coverage: 13.75 percent")
