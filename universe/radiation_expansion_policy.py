"""Normalized radiation-dominated expansion model.

This policy describes an idealized spatially flat,
radiation-dominated epoch with constant effective
relativistic degrees of freedom.

The initial coordinate is normalized to a = 1.

    a(n) = sqrt(1 + k*n)
    T/T0 = 1/a
    rho_r/rho_r0 = (T/T0)**4

k must be supplied explicitly. No physical duration
in seconds or absolute density is inferred.

The policy does not mutate Universe, advance runtime
clocks, consume origin energy, or publish history.
"""

from dataclasses import dataclass

from math import isfinite, sqrt

from universe.primordial_cosmology_state import (
    PrimordialCosmologyState,
)


@dataclass(frozen=True, slots=True)
class RadiationExpansionPolicy:

    expansion_per_tick: float

    def __post_init__(self):

        value = self.expansion_per_tick

        if type(value) not in (int, float):

            raise TypeError(
                "Expansion parameter must be numeric."
            )

        try:

            value = float(value)

        except OverflowError as error:

            raise ValueError(
                "Expansion parameter is not finite."
            ) from error

        if not isfinite(value) or value <= 0.0:

            raise ValueError(
                "Expansion parameter must be "
                "finite and positive."
            )

        object.__setattr__(
            self,
            "expansion_per_tick",
            value,
        )

    def _coordinates(self, tick):

        try:

            squared_scale = (
                1.0
                + self.expansion_per_tick * tick
            )

        except OverflowError as error:

            raise ValueError(
                "Cosmological coordinate exceeds "
                "numeric representation."
            ) from error

        if (
            not isfinite(squared_scale)
            or squared_scale < 1.0
        ):

            raise ValueError(
                "Invalid radiation scale coordinate."
            )

        scale = sqrt(squared_scale)

        temperature = 1.0 / scale

        # Compute from inverse scale to avoid
        # overflow in scale**4.

        density = temperature ** 4

        if (
            not isfinite(scale)
            or not isfinite(temperature)
            or not isfinite(density)
            or temperature <= 0.0
            or density <= 0.0
        ):

            raise ValueError(
                "Radiation coordinates cannot be "
                "represented as positive finite values."
            )

        return scale, temperature, density

    def advance(self, state):
        """Return the next immutable model coordinate.

        Coordinates are calculated from physical age,
        rather than repeatedly multiplying the previous
        scale or temperature.

        An input must match this exact policy.
        Runtime ownership is checked by a separate
        integration boundary, not by this pure function.
        """

        if not isinstance(
            state,
            PrimordialCosmologyState,
        ):

            raise TypeError(
                "Radiation policy requires "
                "PrimordialCosmologyState."
            )

        actual = (
            state.scale_factor,
            state.temperature_ratio,
            state.energy_density_ratio,
        )

        expected = self._coordinates(
            state.physical_tick
        )

        if actual != expected:

            raise ValueError(
                "Input cosmological state does not "
                "match this radiation policy."
            )

        scale, temperature, density = (
            self._coordinates(
                state.physical_tick + 1
            )
        )

        if (
            scale <= state.scale_factor
            or temperature >= state.temperature_ratio
            or density >= state.energy_density_ratio
        ):

            raise ValueError(
                "Next expansion step cannot be "
                "represented with strict progression."
            )

        return state.next_conditions(
            scale_factor=scale,
            temperature_ratio=temperature,
            energy_density_ratio=density,
        )
