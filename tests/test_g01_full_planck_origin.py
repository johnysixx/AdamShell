"""Full production threshold origin stress contract.

This is an isolated technical experiment, not a
canonical narrative or an automatic energy scheduler.
"""

import math
import os
import random

from contextlib import redirect_stdout
from pathlib import Path

import universe.universe as universe_module
import universe.energy_gate as gate_module

from universe.energy_gate import EnergyGate

from universe.energy_gate_process_state import (
    EnergyGateProcessState,
)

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
    BarEnergyAddedEvent,
    BarEnergySpentEvent,
    QuantumEntropyTickEvent,
    EntropyServedEvent,
)


def test_full_planck_origin_from_replayed_entropy(
    monkeypatch,
):

    root = Path(__file__).resolve().parents[1]

    assert (
        Path(universe_module.__file__).resolve()
        == root / "universe/universe.py"
    )

    assert (
        Path(gate_module.__file__).resolve()
        == root / "universe/energy_gate.py"
    )

    threshold = gate_module.PLANCK_ENERGY_THRESHOLD_J

    assert math.isclose(
        threshold,
        1956081636.0991087,
        rel_tol=1e-12,
        abs_tol=0.0,
    )

    random_before = random.getstate()

    try:

        random.seed(100601)

        with open(
            os.devnull,
            "w",
            encoding="utf-8",
        ) as sink:

            with redirect_stdout(sink):

                session = create_day0_live_session()

                world = session.universe
                bar = world.meeting_place

                gate = EnergyGate(
                    world,
                    managed_origin=True,
                )

            energy = bar.energy_reservoir
            entropy = bar.entropy_reservoir

            actor = world.world["lilith"]

            god = world.god
            library = world.library
            idea = world.idea_universe

            runtime = session.runtime
            scene = session.scene

            rng = random.Random(100602)

            actor_before = actor.energy_j
            god_before = god.energy_j
            root_energy_before = world.energy_pool

            reference_before = session.reference_tick
            root_tick_before = world.universe_tick

            served_before = bar.total_entropy_served_ever

            assert gate.threshold_j == threshold

            assert energy.energy_j == 0.0
            assert not energy.events

            assert entropy.entropy_units == 0.0
            assert not entropy.events

            assert bar._defer_dice_vial is True

            assert gate.activate_physical_origin() is None

            quantum_ticks = 0
            drinks = 0

            original_sync = bar.sync_reservoirs_to_world

            # Same isolated publication optimization
            # as the successful G01.6A experiment.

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

                            event = entropy.quantum_tick(rng)

                            assert isinstance(
                                event,
                                QuantumEntropyTickEvent,
                            )

                            assert (
                                0.0
                                <= event.amount_units
                                <= QUANTUM_ENTROPY_TICK_MAX_UNITS
                            )

                            quantum_ticks += 1

                        result = bar.serve_entropy(actor)

                        assert result is not None

                        conversion = result.reservoir_event

                        assert isinstance(
                            conversion,
                            EntropyServedEvent,
                        )

                        assert (
                            conversion.bar_energy_gain_j
                            == ENTROPY_DRINK_BAR_ENERGY_GAIN_J
                        )

                        assert (
                            conversion.entity_energy_gain_j
                            == ENTROPY_DRINK_ENTITY_ENERGY_GAIN_J
                        )

                        drinks += 1

            assert (
                bar.sync_reservoirs_to_world
                == original_sync
            )

            assert energy.energy_j >= threshold

            assert gate.idea_energy_j == 0.0

            assert not world.physical_universe_started
            assert world.big_bang is None
            assert world.spacetime is None

            assert session.reference_tick == reference_before
            assert world.universe_tick == root_tick_before

            assert (
                bar.total_entropy_served_ever
                == served_before + drinks
            )

            # Replay every source-side entropy event.

            replay_entropy = 0.0

            tick_count = 0
            conversion_count = 0

            for event in entropy.events:

                if isinstance(
                    event,
                    QuantumEntropyTickEvent,
                ):

                    replay_entropy += event.amount_units
                    tick_count += 1

                elif isinstance(
                    event,
                    EntropyServedEvent,
                ):

                    assert (
                        replay_entropy
                        >= event.entropy_units_spent
                    )

                    assert (
                        event.entropy_units_spent
                        == ENTROPY_DRINK_UNITS
                    )

                    replay_entropy -= (
                        event.entropy_units_spent
                    )

                    conversion_count += 1

                else:

                    raise AssertionError(
                        "Unexpected entropy event."
                    )

                assert (
                    replay_entropy
                    == event.total_entropy_units
                )

            assert tick_count == quantum_ticks

            assert conversion_count == drinks

            assert (
                len(entropy.events)
                == quantum_ticks + drinks
            )

            assert replay_entropy == entropy.entropy_units

            # Replay every bar energy credit.

            replay_energy = 0.0

            for event in energy.events:

                assert isinstance(
                    event,
                    BarEnergyAddedEvent,
                )

                assert (
                    event.source
                    == f"{actor.name}_entropy_drink"
                )

                assert (
                    event.amount_j
                    == ENTROPY_DRINK_BAR_ENERGY_GAIN_J
                )

                replay_energy += event.amount_j

                assert (
                    replay_energy
                    == event.total_energy_j
                )

            assert len(energy.events) == drinks

            assert replay_energy == energy.energy_j

            generated = energy.energy_j

            assert math.isclose(
                generated,
                drinks * ENTROPY_DRINK_BAR_ENERGY_GAIN_J,
                rel_tol=1e-10,
            )

            assert math.isclose(
                actor.energy_j - actor_before,
                drinks * ENTROPY_DRINK_ENTITY_ENERGY_GAIN_J,
                rel_tol=1e-10,
            )

            assert god.energy_j == god_before

            assert world.energy_pool == root_energy_before

            # Transfer existing energy using the
            # original managed production API.

            with redirect_stdout(sink):

                gate.transfer_from_bar(
                    bar,
                    generated,
                )

            assert energy.energy_j == 0.0

            assert gate.idea_energy_j == generated

            assert gate.state is EnergyGateProcessState.OPEN

            assert isinstance(
                energy.events[-1],
                BarEnergySpentEvent,
            )

            assert (
                energy.events[-1].amount_j
                == gate.events[-1].amount_j
            )

            gate._verify_managed_energy_provenance()

            assert (
                len(
                    world.world["meeting_place"]
                    ["entropy_reservoir"]["events"]
                )
                == len(entropy.events)
            )

            assert not world.physical_universe_started

            # Full threshold physical origin.

            with redirect_stdout(sink):

                receipt = gate.activate_physical_origin()

            assert receipt is not None

            assert receipt.energy_j == threshold

            assert math.isclose(
                receipt.energy_j + gate.idea_energy_j,
                generated,
                rel_tol=1e-12,
            )

            assert world.big_bang_started
            assert world.physical_universe_started
            assert world.universe_exists

            assert world.physics["time"].tick == 0

            assert world.spacetime.time_axis.tick == 0

            assert len(world.world["cosmic_history"]) == 6

            assert world.library is library
            assert world.god is god
            assert world.idea_universe is idea
            assert world.meeting_place is bar

            assert session.runtime is runtime
            assert session.scene is scene

            assert world.energy_pool == root_energy_before
            assert god.energy_j == god_before

            assert session.reference_tick == reference_before

            assert gate.activate_physical_origin() is receipt

            assert (
                gate_module.PLANCK_ENERGY_THRESHOLD_J
                == threshold
            )

            print("\n=== FULL PLANCK REGRESSION REGISTER ===")

            print("Entropy ticks:", quantum_ticks)
            print("Entropy drinks:", drinks)
            print("Entropy events:", len(entropy.events))
            print("Generated energy J:", generated)
            print("Physical allocation J:", receipt.energy_j)
            print("Gate surplus J:", gate.idea_energy_j)
            print("Physical tick:", world.spacetime.time_axis.tick)

            print("PASS: Full production Planck threshold.")
            print("PASS: Complete source event replay.")
            print("PASS: Managed transfer and origin.")
            print("PASS: Original world identities preserved.")

    finally:

        random.setstate(random_before)
