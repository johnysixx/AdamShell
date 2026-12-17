"""Normalized immutable coordinates of the physical universe.

No expansion law, absolute temperature, volume, density,
or SI duration is inferred by this object.

The origin receipt is preserved as the original allocation
record, not interpreted as the current radiation energy.
"""

from dataclasses import dataclass, replace
from math import isfinite

from universe.physical_origin_transaction import (
    PhysicalOriginReceipt,
)


def _positive_finite(value, label):

    if type(value) not in (int, float):

        raise TypeError(
            label + " must be numeric."
        )

    try:

        normalized = float(value)

    except OverflowError as error:

        raise ValueError(
            label + " must be finite."
        ) from error

    if (
        not isfinite(normalized)
        or normalized <= 0.0
    ):

        raise ValueError(
            label + " must be finite and positive."
        )

    return normalized


@dataclass(frozen=True, slots=True)
class PrimordialCosmologyState:

    origin_receipt: PhysicalOriginReceipt

    physical_tick: int = 0

    scale_factor: float = 1.0

    temperature_ratio: float = 1.0

    energy_density_ratio: float = 1.0

    def __post_init__(self):

        receipt = self.origin_receipt

        if not isinstance(
            receipt,
            PhysicalOriginReceipt,
        ):

            raise TypeError(
                "Cosmology requires PhysicalOriginReceipt."
            )

        if (
            type(receipt.universe_id) is not str
            or not receipt.universe_id.strip()
        ):

            raise ValueError(
                "Origin universe identity is missing."
            )

        if (
            type(receipt.physical_tick) is not int
            or receipt.physical_tick != 0
        ):

            raise ValueError(
                "Physical origin must have coordinate zero."
            )

        _positive_finite(
            receipt.energy_j,
            "Origin energy",
        )

        if type(self.physical_tick) is not int:

            raise TypeError(
                "Physical coordinate must be an integer."
            )

        if self.physical_tick < 0:

            raise ValueError(
                "Physical coordinate cannot be negative."
            )

        for field in (
            "scale_factor",
            "temperature_ratio",
            "energy_density_ratio",
        ):

            value = _positive_finite(
                getattr(self, field),
                field,
            )

            if (
                self.physical_tick == 0
                and value != 1.0
            ):

                raise ValueError(
                    "Origin coordinates must be normalized."
                )

            object.__setattr__(
                self,
                field,
                value,
            )

    @classmethod
    def initial(cls, receipt):
        """Create normalized conditions at physical zero."""

        return cls(
            origin_receipt=receipt,
        )

    @property
    def universe_id(self):

        return self.origin_receipt.universe_id

    @property
    def origin_energy_j(self):

        return self.origin_receipt.energy_j

    def next_conditions(
        self,
        *,
        scale_factor,
        temperature_ratio,
        energy_density_ratio,
    ):
        """Create the next immutable coordinate.

        Values are supplied explicitly. A later
        evolution policy will determine the values
        and enforce their physical relationships.

        This method does not advance Universe clocks
        or publish anything into the runtime world.
        """

        return replace(
            self,
            physical_tick=self.physical_tick + 1,
            scale_factor=scale_factor,
            temperature_ratio=temperature_ratio,
            energy_density_ratio=energy_density_ratio,
        )
