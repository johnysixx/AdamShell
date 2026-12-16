from universe.energy_gate_state import (
    EnergyGateCollectionEvent,
    EnergyGateState,
)
from universe.energy_gate_process_state import (
    EnergyGateProcessState,
)
from universe.energy_gate_result_state import (
    EnergyGateCollectionResult,
)


HBAR_J_S = 1.054_571_817e-34
SPEED_OF_LIGHT_M_S = 299_792_458
GRAVITATIONAL_CONSTANT = 6.67430e-11

PLANCK_ENERGY_THRESHOLD_J = (
    HBAR_J_S * SPEED_OF_LIGHT_M_S ** 5 / GRAVITATIONAL_CONSTANT
) ** 0.5


class EnergyGate:

    def __init__(
        self,
        universe,
        threshold_j=None,
        *,
        managed_origin=False,
    ):
        if type(managed_origin) is not bool:
            raise TypeError(
                "Managed origin flag must be boolean."
            )

        if getattr(
            universe,
            "_g01_managed_origin_gate",
            None,
        ) is not None:
            raise RuntimeError(
                "Managed energy gate cannot be replaced."
            )

        if managed_origin:
            if threshold_j is not None:
                raise ValueError(
                    "Managed origin requires the "
                    "canonical Planck threshold."
                )

            if (
                "energy_gate" in universe.world
                or universe.big_bang_started
                or universe.physical_universe_started
                or universe.big_bang is not None
                or universe.spacetime is not None
                or any(universe.physics.values())
            ):
                raise RuntimeError(
                    "Managed origin requires a fresh "
                    "physical lifecycle and energy gate."
                )

        if (
            getattr(
                universe,
                "physical_origin_receipt",
                None,
            ) is not None
            or getattr(
                universe,
                "_g01_physical_origin_in_progress",
                False,
            )
        ):
            raise RuntimeError(
                "Physical origin gate cannot be replaced."
            )

        self.universe = universe
        self.name = "energy_gate"
        self.type = "pre_physical_threshold"
        self.state = EnergyGateProcessState.CLOSED

        self.threshold_j = threshold_j or PLANCK_ENERGY_THRESHOLD_J
        self.idea_energy_j = 0.0

        self.events = []

        self.gate_state = EnergyGateState(
            threshold_j=self.threshold_j,
        )
        self.result = None

        self.public_state = self._build_public_state()

        self.write_to_world()

        if managed_origin:
            universe._g01_managed_origin_gate = self

    @property
    def state(self):
        return self._state

    @state.setter
    def state(self, state):
        if not isinstance(
            state,
            EnergyGateProcessState,
        ):
            raise TypeError(
                "Energy gate process state must use "
                "EnergyGateProcessState."
            )

        self._state = state

    def _build_public_state(self):
        return {
            "name": self.name,
            "type": self.type,
            "state": self.state.value,
            "gate_state": self.gate_state.to_dict(),
            "events": [
                event.to_dict()
                for event in self.events
            ],
        }

    def _refresh_public_state(self):
        self.public_state = self._build_public_state()

    def transfer_from_bar(self, bar, amount_j):
        """Transfer existing bar energy without creating energy.

        Explicit single-threaded transaction.
        Does not authorize or start cosmic origin.
        """
        from dataclasses import fields, replace
        from math import isclose, isfinite

        universe = self.universe
        self._reject_active_origin_mutation()

        if getattr(
            universe,
            "_g01_energy_transfer_in_progress",
            False,
        ):
            raise RuntimeError(
                "Energy transfer is already in progress."
            )

        if universe.big_bang_started:
            raise RuntimeError(
                "Physical origin has already started."
            )

        if (
            getattr(universe, "meeting_place", None)
            is not bar
            or getattr(bar, "universe", None)
            is not universe
        ):
            raise ValueError(
                "Foreign or noncanonical bar."
            )

        if (
            isinstance(amount_j, bool)
            or not isinstance(amount_j, (int, float))
        ):
            raise TypeError(
                "Energy amount must be numeric."
            )

        amount_j = float(amount_j)

        if not isfinite(amount_j) or amount_j <= 0.0:
            raise ValueError(
                "Energy amount must be finite and positive."
            )

        reservoir = bar.energy_reservoir

        bar_before = reservoir.energy_j
        gate_before = self.idea_energy_j

        if (
            not isfinite(bar_before)
            or not isfinite(gate_before)
            or bar_before < 0.0
            or gate_before < 0.0
        ):
            raise ValueError(
                "Invalid source or destination balance."
            )

        if (
            not isfinite(self.threshold_j)
            or self.threshold_j <= 0.0
        ):
            raise ValueError(
                "Invalid energy gate threshold."
            )

        if amount_j > bar_before:
            raise ValueError(
                "Not enough bar energy."
            )

        expected_bar = bar_before - amount_j
        expected_gate = gate_before + amount_j

        if (
            not isfinite(expected_gate)
            or expected_bar >= bar_before
            or expected_gate <= gate_before
        ):
            raise ValueError(
                "Energy transfer is not representable."
            )

        if not isclose(
            bar_before - expected_bar,
            expected_gate - gate_before,
            rel_tol=1e-10,
            abs_tol=0.0,
        ):
            raise ValueError(
                "Energy transfer loses numeric precision."
            )

        world = universe.world

        if world.get("energy_gate") is not self.public_state:
            raise ValueError(
                "Energy gate publication is not current."
            )

        meeting_record = world["meeting_place"]

        previous_world = world.copy()
        previous_meeting = meeting_record.copy()

        previous_bar_events = tuple(reservoir.events)
        previous_gate_events = tuple(self.events)

        previous_state = self.state
        previous_gate_state = replace(self.gate_state)

        previous_result = self.result
        previous_public_state = self.public_state

        had_guard = hasattr(
            universe,
            "_g01_energy_transfer_in_progress",
        )

        old_guard = getattr(
            universe,
            "_g01_energy_transfer_in_progress",
            False,
        )

        universe._g01_energy_transfer_in_progress = True

        try:
            debit = reservoir.spend_energy(
                purpose="physical_origin_energy_gate",
                amount_j=amount_j,
            )

            # This outer transaction owns rollback.
            # Do not route its failures through the
            # Cronenberg-producing quantum error boundary.
            result = self._collect_energy_unprotected(
                source="bar_energy_reservoir",
                amount_j=amount_j,
            )

            bar.sync_reservoirs_to_world()

            credit = self.events[-1]

            if (
                debit.amount_j != credit.amount_j
                or reservoir.energy_j != expected_bar
                or self.idea_energy_j != expected_gate
            ):
                raise RuntimeError(
                    "Energy transfer balance mismatch."
                )

            return result

        except BaseException:

            reservoir.energy_j = bar_before
            reservoir.events[:] = previous_bar_events

            self.idea_energy_j = gate_before
            self.events[:] = previous_gate_events

            self.state = previous_state

            for field in fields(previous_gate_state):

                setattr(
                    self.gate_state,
                    field.name,
                    getattr(
                        previous_gate_state,
                        field.name,
                    ),
                )

            self.result = previous_result
            self.public_state = previous_public_state

            meeting_record.clear()
            meeting_record.update(previous_meeting)

            world.clear()
            world.update(previous_world)

            raise

        finally:

            if had_guard:

                universe._g01_energy_transfer_in_progress = (
                    old_guard
                )

            else:

                del universe._g01_energy_transfer_in_progress

    def _is_managed_origin_gate(self):
        return getattr(
            self.universe,
            "_g01_managed_origin_gate",
            None,
        ) is self

    def _verify_managed_energy_provenance(self):
        from math import isfinite

        from meeting_place.reservoir_event_state import (
            BarEnergySpentEvent,
        )

        if self.threshold_j != PLANCK_ENERGY_THRESHOLD_J:
            raise ValueError(
                "Managed Planck threshold changed."
            )

        bar = self.universe.meeting_place

        debits = tuple(
            event
            for event in bar.energy_reservoir.events
            if isinstance(event, BarEnergySpentEvent)
            and event.purpose
            == "physical_origin_energy_gate"
        )

        credits = tuple(self.events)

        if len(debits) != len(credits):
            raise ValueError(
                "Managed energy debit/credit count mismatch."
            )

        total = 0.0

        for debit, credit in zip(debits, credits):
            if (
                not isinstance(
                    credit,
                    EnergyGateCollectionEvent,
                )
                or credit.source
                != "bar_energy_reservoir"
                or not isfinite(credit.amount_j)
                or credit.amount_j <= 0.0
                or debit.amount_j != credit.amount_j
            ):
                raise ValueError(
                    "Managed energy provenance mismatch."
                )

            total += credit.amount_j

            if (
                not isfinite(total)
                or total != credit.total_idea_energy_j
            ):
                raise ValueError(
                    "Managed energy ledger mismatch."
                )

        if total != self.idea_energy_j:
            raise ValueError(
                "Managed energy balance is not backed "
                "by collection events."
            )

    def activate_physical_origin(self):
        self._reject_active_origin_mutation()

        if getattr(
            self.universe,
            "_g01_energy_transfer_in_progress",
            False,
        ):
            raise RuntimeError(
                "Energy transfer is already in progress."
            )

        if (
            self._is_managed_origin_gate()
            and getattr(
                self.universe,
                "physical_origin_receipt",
                None,
            ) is None
        ):
            self._verify_managed_energy_provenance()

        from universe.physical_origin_transaction import (
            PhysicalOriginTransaction,
        )

        return PhysicalOriginTransaction.execute(self)

    def _reject_active_origin_mutation(self):
        if getattr(
            self.universe,
            "_g01_physical_origin_in_progress",
            False,
        ):
            raise RuntimeError(
                "Physical origin is already in progress."
            )

    def collect_energy(self, source, amount_j):
        self._reject_active_origin_mutation()

        if self._is_managed_origin_gate():
            raise RuntimeError(
                "Managed origin requires backed energy transfer."
            )

        if getattr(
            self.universe,
            "physical_origin_receipt",
            None,
        ) is not None:
            raise RuntimeError(
                "Physical origin energy is settled."
            )

        if amount_j <= 0:
            raise ValueError("Energy amount must be positive")

        return (
            self.universe
            .quantum_error_boundary.execute(
                operation=lambda: (
                    self._collect_energy_unprotected(
                        source=source,
                        amount_j=amount_j,
                    )
                ),
                source_component="energy_gate",
                source_operation="collect_energy",
            )
        )

    def _collect_energy_unprotected(
        self,
        source,
        amount_j,
    ):
        self.idea_energy_j += amount_j

        self.events.append(
            EnergyGateCollectionEvent(
                source=source,
                amount_j=amount_j,
                total_idea_energy_j=self.idea_energy_j,
            )
        )

        self._update_state_unprotected()

        print(
            f"IDEA ENERGY COLLECTED: {amount_j:.3f} J "
            f"from {source}"
        )
        print(
            f"IDEA ENERGY TOTAL: "
            f"{self.idea_energy_j:.3f} J"
        )
        print(
            f"BIG BANG THRESHOLD: "
            f"{self.threshold_j:.3f} J"
        )

        self.result = EnergyGateCollectionResult(
            state=self.state,
            gate_state=self.gate_state,
            events=tuple(
                self.events
            ),
        )

        return self.result

    def update_state(self):
        self._reject_active_origin_mutation()

        return (
            self.universe
            .quantum_error_boundary.execute(
                operation=self._update_state_unprotected,
                source_component="energy_gate",
                source_operation="update_state",
            )
        )

    def _update_state_unprotected(self):
        energy_ratio = self.idea_energy_j / self.threshold_j

        self.gate_state.idea_energy_j = self.idea_energy_j
        self.gate_state.energy_ratio = energy_ratio

        if self.idea_energy_j >= self.threshold_j:
            self.state = EnergyGateProcessState.OPEN
            self.gate_state.threshold_reached = True
            self.gate_state.physical_seed_created = True
            self.gate_state.big_bang_allowed = True
        else:
            self.state = EnergyGateProcessState.CLOSED
            self.gate_state.threshold_reached = False
            self.gate_state.physical_seed_created = False
            self.gate_state.big_bang_allowed = False

        self.write_to_world()

    def try_start_big_bang(self):
        self._reject_active_origin_mutation()

        if self._is_managed_origin_gate():
            return self.activate_physical_origin() is not None

        receipt = getattr(
            self.universe,
            "physical_origin_receipt",
            None,
        )

        if receipt is not None:
            if getattr(
                self,
                "_physical_origin_receipt",
                None,
            ) is not receipt:
                raise RuntimeError(
                    "Physical origin belongs to another gate."
                )

            return True

        return (
            self.universe
            .quantum_error_boundary.execute(
                operation=(
                    self._try_start_big_bang_unprotected
                ),
                source_component="energy_gate",
                source_operation="try_start_big_bang",
            )
        )

    def _try_start_big_bang_unprotected(self):
        self._update_state_unprotected()

        if not self.gate_state.big_bang_allowed:
            print("ENERGY GATE CLOSED")
            print("BIG BANG NOT ALLOWED YET")
            return False

        if self.universe.big_bang_started:
            print("BIG BANG ALREADY STARTED")
            self.gate_state.big_bang_started = True
            self.write_to_world()
            return True

        print("ENERGY GATE OPEN")
        print("PHYSICAL SEED CREATED")
        print("BIG BANG ALLOWED")

        self.universe.start_big_bang()

        self.gate_state.big_bang_started = True
        self.write_to_world()

        return True

    def write_to_world(self):
        self._refresh_public_state()

        self.universe.world["energy_gate"] = (
            self.public_state
        )
