"""Admission of existing Day0 worlds after physical origin."""

from universe.physical_origin_transaction import (
    PhysicalOriginReceipt,
)


def require_day0_continuation(
    universe,
    message,
):

    receipt = getattr(
        universe,
        "physical_origin_receipt",
        None,
    )

    if (
        not universe.physical_universe_started
        and receipt is None
    ):
        return

    gate = getattr(
        universe,
        "_g01_managed_origin_gate",
        None,
    )

    if (
        not isinstance(
            receipt,
            PhysicalOriginReceipt,
        )
        or gate is None
        or gate.universe is not universe
        or getattr(
            gate,
            "_physical_origin_receipt",
            None,
        ) is not receipt
        or universe.world.get(
            "physical_origin_receipt"
        ) is not receipt
        or universe.world.get(
            "energy_gate"
        ) is not gate.public_state
        or not universe.physical_universe_started
        or not universe.big_bang_started
        or not universe.universe_exists
        or universe.big_bang is None
        or universe.big_bang.result is None
        or universe.spacetime is None
        or universe.world.get(
            "spacetime"
        ) is not universe.spacetime
        or not gate.gate_state.big_bang_started
        or getattr(
            universe,
            "_g01_physical_origin_in_progress",
            False,
        )
        or receipt.universe_id != universe.id
    ):

        raise RuntimeError(message)
