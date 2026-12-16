"""Single-threaded atomic physical origin boundary."""

from dataclasses import dataclass, fields, replace
from math import isclose, isfinite


@dataclass(frozen=True, slots=True)
class PhysicalOriginReceipt:

    universe_id: str
    energy_j: float
    gate_balance_before_j: float
    gate_balance_after_j: float
    collection_count: int
    physical_tick: int = 0


class PhysicalOriginTransaction:

    @staticmethod
    def execute(gate):

        universe = gate.universe

        if getattr(
            universe,
            "_g01_physical_origin_in_progress",
            False,
        ):
            raise RuntimeError(
                "Physical origin is already in progress."
            )

        if getattr(
            universe,
            "_g01_energy_transfer_in_progress",
            False,
        ):
            raise RuntimeError(
                "Energy transfer is already in progress."
            )

        managed_gate = getattr(
            universe,
            "_g01_managed_origin_gate",
            None,
        )

        if managed_gate is not None:

            if gate is not managed_gate:

                raise ValueError(
                    "Foreign managed origin gate."
                )

            if getattr(
                universe,
                "_reference_tick_in_progress",
                False,
            ):

                raise RuntimeError(
                    "Physical origin cannot start during a reference tick."
                )

            if getattr(
                universe,
                "physical_origin_receipt",
                None,
            ) is None:

                gate._verify_managed_energy_provenance()

        world = universe.world

        receipt = getattr(
            universe,
            "physical_origin_receipt",
            None,
        )

        if receipt is not None:

            if (
                getattr(
                    gate,
                    "_physical_origin_receipt",
                    None,
                ) is not receipt
                or world.get("energy_gate")
                is not gate.public_state
                or not universe.big_bang_started
                or universe.spacetime is None
            ):
                raise RuntimeError(
                    "Invalid physical origin ownership."
                )

            return receipt

        if world.get("energy_gate") is not gate.public_state:

            raise ValueError(
                "Energy gate publication is not current."
            )

        if (
            universe.big_bang_started
            or universe.physical_universe_started
            or universe.universe_exists
            or universe.big_bang is not None
            or universe.spacetime is not None
            or any(universe.physics.values())
            or "cosmic_history" in world
            or "big_bang" in world
            or "physical_origin_receipt" in world
        ):

            raise RuntimeError(
                "Physical origin requires a fresh "
                "physical lifecycle."
            )

        threshold = gate.threshold_j
        balance = gate.idea_energy_j

        if (
            not isfinite(threshold)
            or threshold <= 0.0
            or not isfinite(balance)
            or balance < 0.0
        ):

            raise ValueError(
                "Invalid physical origin energy."
            )

        if balance < threshold:
            return None

        remaining = balance - threshold

        if (
            remaining >= balance
            or not isclose(
                balance - remaining,
                threshold,
                rel_tol=1e-12,
                abs_tol=0.0,
            )
        ):

            raise ValueError(
                "Origin energy allocation is not "
                "numerically representable."
            )

        # Only the existing origin and physics boot
        # operations are executed inside this boundary.
        # Existing prefysical objects are not replaced.

        previous_world = world.copy()

        physics = universe.physics
        previous_physics = physics.copy()

        previous_origin = (
            universe.big_bang,
            universe.big_bang_started,
            universe.physical_universe_started,
            universe.universe_exists,
            universe.state,
            universe.spacetime,
        )

        gate_state = gate.gate_state
        previous_gate_state = replace(gate_state)

        previous_process_state = gate.state
        previous_public_state = gate.public_state
        previous_result = gate.result

        previous_events = tuple(gate.events)

        missing = object()

        previous_guard = getattr(
            universe,
            "_g01_physical_origin_in_progress",
            missing,
        )

        previous_universe_receipt = getattr(
            universe,
            "physical_origin_receipt",
            missing,
        )

        previous_gate_receipt = getattr(
            gate,
            "_physical_origin_receipt",
            missing,
        )

        def restore_attribute(
            owner,
            name,
            value,
        ):

            if value is missing:

                if hasattr(owner, name):
                    delattr(owner, name)

            else:

                setattr(owner, name, value)

        universe._g01_physical_origin_in_progress = True

        try:

            result = universe.start_big_bang()

            universe.boot_physics()

            if (
                not universe.big_bang_started
                or not universe.physical_universe_started
                or not universe.universe_exists
                or universe.spacetime is None
                or universe.spacetime.time_axis.tick != 0
                or universe.physics["time"].tick != 0
                or universe.world["spacetime"]
                is not universe.spacetime
                or len(result.phases) != 6
                or len(world["cosmic_history"]) != 6
            ):

                raise RuntimeError(
                    "Incomplete physical origin."
                )

            # Move the threshold energy into the
            # immutable physical origin allocation.
            # Do not credit the symbolic Root pool.

            gate.idea_energy_j = remaining

            gate.gate_state.big_bang_started = True

            gate._update_state_unprotected()

            receipt = PhysicalOriginReceipt(
                universe_id=universe.id,
                energy_j=threshold,
                gate_balance_before_j=balance,
                gate_balance_after_j=remaining,
                collection_count=len(gate.events),
            )

            universe.physical_origin_receipt = receipt
            gate._physical_origin_receipt = receipt

            world["physical_origin_receipt"] = receipt

            return receipt

        except BaseException:

            (
                universe.big_bang,
                universe.big_bang_started,
                universe.physical_universe_started,
                universe.universe_exists,
                universe.state,
                universe.spacetime,
            ) = previous_origin

            physics.clear()
            physics.update(previous_physics)

            universe.physics = physics

            gate.idea_energy_j = balance

            gate.events[:] = previous_events

            gate.state = previous_process_state

            gate.gate_state = gate_state

            for field in fields(previous_gate_state):

                setattr(
                    gate_state,
                    field.name,
                    getattr(
                        previous_gate_state,
                        field.name,
                    ),
                )

            gate.result = previous_result
            gate.public_state = previous_public_state

            world.clear()
            world.update(previous_world)

            universe.world = world

            restore_attribute(
                universe,
                "physical_origin_receipt",
                previous_universe_receipt,
            )

            restore_attribute(
                gate,
                "_physical_origin_receipt",
                previous_gate_receipt,
            )

            raise

        finally:

            restore_attribute(
                universe,
                "_g01_physical_origin_in_progress",
                previous_guard,
            )
