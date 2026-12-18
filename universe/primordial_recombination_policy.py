"""Explicit normalized conditions for candidate recombination.

This is a deterministic model policy, not calibrated
recombination physics or a reaction-rate calculation.

It neither publishes atoms nor advances cosmological time.
Live ownership and transaction authorization belong
to a separate runtime integration layer.
"""

import math

from dataclasses import dataclass
from enum import Enum

from universe.primordial_cosmology_state import (
    PrimordialCosmologyState,
)

from universe.primordial_charge_balance import (
    NeutralAtomCounts,
    PrimordialChargeBalance,
)


_SPECIES = (
    ("hydrogen1", "hydrogen_1"),
    ("deuterium", "hydrogen_2"),
    ("helium4", "helium_4"),
    ("lithium7", "lithium_7"),
)


class RecombinationStatus(Enum):

    WAITING_TIME = "waiting_time"

    WAITING_COOLING = "waiting_cooling"

    INSUFFICIENT_ELECTRONS = "insufficient_electrons"

    INSUFFICIENT_ISOTOPES = "insufficient_isotopes"

    READY = "ready"


@dataclass(frozen=True, slots=True, eq=False)
class RecombinationDecision:

    conditions: PrimordialCosmologyState

    balance: PrimordialChargeBalance

    batch: NeutralAtomCounts

    status: RecombinationStatus

    candidate: PrimordialChargeBalance | None = None

    @property
    def ready(self):

        return self.status is RecombinationStatus.READY

    @property
    def physical_tick(self):

        return self.conditions.physical_tick

    @property
    def origin_receipt(self):

        return self.conditions.origin_receipt


@dataclass(frozen=True, slots=True)
class PrimordialRecombinationPolicy:

    min_ticks_after_isotopes: int

    maximum_temperature_ratio: float

    def __post_init__(self):

        delay = self.min_ticks_after_isotopes

        threshold = self.maximum_temperature_ratio

        if type(delay) is not int:

            raise TypeError(
                "Recombination delay must be an integer."
            )

        if delay < 1:

            raise ValueError(
                "Recombination must follow isotope formation."
            )

        if type(threshold) not in (int, float):

            raise TypeError(
                "Temperature ratio must be numeric."
            )

        if (
            not 0 < threshold < 1
            or not math.isfinite(threshold)
        ):

            raise ValueError(
                "Invalid normalized recombination temperature."
            )

    def evaluate(self, conditions, balance, batch):

        if type(conditions) is not PrimordialCosmologyState:

            raise TypeError(
                "Typed cosmological conditions required."
            )

        if type(balance) is not PrimordialChargeBalance:

            raise TypeError(
                "Typed charge balance required."
            )

        if type(batch) is not NeutralAtomCounts:

            raise TypeError(
                "Typed neutral atom allocation required."
            )

        if batch.total_atoms == 0:

            raise ValueError(
                "Recombination batch cannot be empty."
            )

        if conditions.origin_receipt is not balance.origin_receipt:

            raise ValueError(
                "Foreign recombination origin."
            )

        elapsed = (
            conditions.physical_tick
            - balance.physical_tick
        )

        if elapsed < 0:

            raise ValueError(
                "Conditions precede isotope formation."
            )

        source_conditions = (
            balance.isotopes.nuclear_catalogue
            .nuclear_record.decision.conditions
        )

        if (
            elapsed == 0
            and conditions is not source_conditions
        ):

            raise ValueError(
                "Isotope epoch conditions identity mismatch."
            )

        balance.verify_conservation()

        def blocked(status):

            return RecombinationDecision(
                conditions=conditions,
                balance=balance,
                batch=batch,
                status=status,
            )

        if elapsed < self.min_ticks_after_isotopes:

            return blocked(
                RecombinationStatus.WAITING_TIME
            )

        if (
            conditions.temperature_ratio
            > self.maximum_temperature_ratio
        ):

            return blocked(
                RecombinationStatus.WAITING_COOLING
            )

        for field, name in _SPECIES:

            if (
                getattr(batch, field)
                > balance.unneutralized_count_for(name)
            ):

                return blocked(
                    RecombinationStatus.INSUFFICIENT_ISOTOPES
                )

        if batch.required_electrons > balance.free_electrons:

            return blocked(
                RecombinationStatus.INSUFFICIENT_ELECTRONS
            )

        candidate = balance.allocate(batch)

        candidate.verify_conservation()

        if (
            candidate.isotopes is not balance.isotopes
            or candidate.electrons is not balance.electrons
            or candidate.origin_receipt is not balance.origin_receipt
            or candidate.total_electrons != balance.total_electrons
            or candidate.total_nucleons != balance.total_nucleons
            or candidate.net_charge_units != balance.net_charge_units
            or candidate.total_atoms
            != balance.total_atoms + batch.total_atoms
        ):

            raise RuntimeError(
                "Invalid recombination candidate."
            )

        return RecombinationDecision(
            conditions=conditions,
            balance=balance,
            batch=batch,
            status=RecombinationStatus.READY,
            candidate=candidate,
        )
