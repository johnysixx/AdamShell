"""Continue existing worlds across physical Genesis."""

import os
import random

from contextlib import redirect_stdout

import pytest

import universe.energy_gate as gate_module

from universe.energy_gate import EnergyGate

from universe.physical_origin_transaction import (
    PhysicalOriginTransaction,
)

from universe.pre_cosmic_rules import (
    ENTROPY_DRINK_UNITS,
)

from genesis.day0_live_session import (
    create_day0_live_session,
)


@pytest.fixture
def live_session():

    before = random.getstate()

    try:

        random.seed(100501)

        yield create_day0_live_session()

    finally:

        random.setstate(before)


def prepare_energy(session, monkeypatch):

    world = session.universe
    bar = world.meeting_place

    rng = random.Random(100502)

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

    assert amount > 0.0

    # Test-only threshold substitution.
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

    return gate


def test_managed_origin_continues_existing_session(
    live_session,
    monkeypatch,
):

    session = live_session

    world = session.universe
    runtime = session.runtime
    scene = session.scene

    bar = world.meeting_place
    idea = world.idea_universe

    library = world.library
    god = world.god

    fire = world.idea_entities.eternal_fire

    die = scene.serpent_d20

    births = scene.canonical_cats

    garfield = births.garfield.cat
    cat_d20 = scene.cat_d20

    lilith = world.world["lilith"]
    serpent = world.world["serpent"]

    gate = prepare_energy(
        session,
        monkeypatch,
    )

    assert session.reference_tick == 0

    # Consume real scheduler steps.
    # Do not manipulate reference coordinates.
    with open(
        os.devnull,
        "w",
        encoding="utf-8",
    ) as sink:

        with redirect_stdout(sink):

            for _ in range(999):

                assert session.step().ok

    assert session.reference_tick == 999

    assert not world.physical_universe_started

    assert world.spacetime is None

    previous_history = runtime.history

    previous_root_tick = world.universe_tick
    previous_idea_tick = idea.tick_count
    previous_bar_tick = bar.tick_count
    previous_bar_clock = bar.bar_clock.tick_count

    receipt = gate.activate_physical_origin()

    assert receipt is not None

    assert session.reference_tick == 999

    assert world.universe_tick == previous_root_tick

    assert runtime.history == previous_history

    assert world.spacetime.time_axis.tick == 0

    assert idea.tick_count == previous_idea_tick
    assert bar.tick_count == previous_bar_tick

    spacetime = world.spacetime

    # Reference step 1000.
    # All four local domains are due.
    report = session.step()

    assert report.ok

    assert session.reference_tick == 1000

    assert world.universe_tick == (
        previous_root_tick + 1
    )

    assert spacetime.time_axis.tick == 1

    assert idea.tick_count == (
        previous_idea_tick + 1
    )

    assert bar.tick_count == (
        previous_bar_tick + 1
    )

    assert bar.bar_clock.tick_count == (
        previous_bar_clock + 1
    )

    phase_names = {
        phase.phase
        for phase in report.phases
        if phase.ok and not phase.skipped
    }

    assert {
        "spacetime",
        "idea_universe",
        "meeting_place",
        "quantum",
    }.issubset(phase_names)

    assert runtime.history[:-1] == (
        previous_history
    )

    latest = runtime.history[-1]

    assert latest.reference_tick == 1000
    assert latest.idea_advanced
    assert latest.bar_advanced

    # Two more physical steps.
    assert session.step().ok
    assert session.step().ok

    assert session.reference_tick == 1002

    assert spacetime.time_axis.tick == 3

    assert session.failure is None

    assert runtime.failed_reference_tick is None

    assert session.runtime is runtime
    assert session.scene is scene

    assert world._day0_concurrent_run is runtime

    assert world.library is library
    assert world.god is god

    assert world.meeting_place is bar
    assert world.idea_universe is idea

    assert world.idea_entities.eternal_fire is fire

    assert scene.serpent_d20 is die
    assert scene.canonical_cats is births

    assert births.garfield.cat is garfield
    assert scene.cat_d20 is cat_d20

    assert world.world["lilith"] is lilith
    assert world.world["serpent"] is serpent

    assert world.spacetime is spacetime

    assert world.physical_origin_receipt is receipt

    assert gate.activate_physical_origin() is receipt

    assert len(world.world["cosmic_history"]) == 6

    assert len(runtime.history) == 1002

    births.check_healthy()


def test_closed_gate_preserves_prefysical_session(
    live_session,
):

    session = live_session
    world = session.universe

    gate = EnergyGate(
        world,
        managed_origin=True,
    )

    assert gate.activate_physical_origin() is None

    assert session.step().ok

    assert session.reference_tick == 1

    assert not world.physical_universe_started
    assert world.spacetime is None

    assert session.failure is None


def test_unmanaged_origin_remains_rejected(
    live_session,
):

    session = live_session
    world = session.universe

    world.start_big_bang()
    world.boot_physics()

    previous = session.reference_tick

    with pytest.raises(RuntimeError):

        session.step()

    assert session.reference_tick == previous

    assert session.failure is not None


def test_origin_cannot_start_inside_reference_tick(
    live_session,
    monkeypatch,
):

    session = live_session
    world = session.universe

    gate = prepare_energy(
        session,
        monkeypatch,
    )

    before = gate.idea_energy_j

    with monkeypatch.context() as patch:

        patch.setattr(
            world,
            "_reference_tick_in_progress",
            True,
        )

        with pytest.raises(
            RuntimeError,
            match="reference tick",
        ):

            PhysicalOriginTransaction.execute(gate)

    assert gate.idea_energy_j == before

    assert not world.big_bang_started
    assert world.spacetime is None

    assert session.reference_tick == 0

    assert gate.activate_physical_origin() is not None


def test_direct_transaction_checks_energy_provenance(
    live_session,
):

    session = live_session
    world = session.universe

    gate = EnergyGate(
        world,
        managed_origin=True,
    )

    # Adversarial fixture: no source debit.
    gate.idea_energy_j = gate.threshold_j

    before = gate.idea_energy_j

    with pytest.raises(ValueError):

        PhysicalOriginTransaction.execute(gate)

    assert gate.idea_energy_j == before

    assert not world.big_bang_started
    assert world.spacetime is None

    assert not gate.events
