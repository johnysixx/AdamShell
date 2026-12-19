"""Relative comparison of gravity and thermal pressure.

Only face-adjacent cells are compared.
This is a diagnostic proxy, not a hydrodynamic force solver.
"""

from dataclasses import dataclass
from enum import Enum
from fractions import Fraction
from math import isfinite, isclose

from universe.spatial_gravitation import (
    SpatialGravitation,
    PairGravitationalInteraction,
)
from universe.spatial_thermal_state import SpatialThermalState


class CompetitionRegime(Enum):
    GRAVITY_DOMINANT = "gravity_dominant"
    PRESSURE_DOMINANT = "pressure_dominant"
    BALANCED = "balanced"


def _checked(value):
    try:
        result = float(value)
    except OverflowError as error:
        raise ValueError("Pressure outside model range.") from error

    if not isfinite(result) or (value != 0 and result == 0):
        raise ValueError("Pressure outside model range.")

    return result


def _coefficient(value):
    if type(value) not in (int, float):
        raise TypeError("Numeric pressure coefficient required.")

    result = _checked(value)

    if result < 0:
        raise ValueError("Negative pressure coefficient.")

    return result


@dataclass(frozen=True, slots=True, eq=False)
class PressureGravityComparison:
    gravity: PairGravitationalInteraction
    thermal: SpatialThermalState
    pressure_coefficient: float

    def __post_init__(self):
        if type(self.gravity) is not PairGravitationalInteraction:
            raise TypeError("Typed gravitational interaction required.")

        if type(self.thermal) is not SpatialThermalState:
            raise TypeError("Typed thermal state required.")

        if self.gravity.geometry is not self.thermal.density.geometry:
            raise ValueError("Different spatial geometry.")

        object.__setattr__(
            self, "pressure_coefficient",
            _coefficient(self.pressure_coefficient),
        )

        if sum(
            abs(a - b) for a, b in zip(self.first, self.second)
        ) != 1:
            raise ValueError("Face-adjacent cells required.")

        self.pressure_magnitude

    @property
    def first(self):
        return self.gravity.first

    @property
    def second(self):
        return self.gravity.second

    @property
    def physical_tick(self):
        return self.gravity.geometry.physical_tick

    @property
    def gravity_magnitude(self):
        return self.gravity.magnitude

    @property
    def pressure_difference(self):
        return (
            self.thermal.cell(self.first).pressure_proxy
            - self.thermal.cell(self.second).pressure_proxy
        )

    @property
    def face_area(self):
        edge = self.gravity.geometry.physical_cell_edge
        return _checked(Fraction(edge)**2)

    @property
    def pressure_magnitude(self):
        return _checked(
            Fraction(self.pressure_coefficient)
            * abs(Fraction(self.pressure_difference))
            * Fraction(self.face_area)
        )

    @property
    def pressure_direction(self):
        difference = self.pressure_difference

        if difference == 0 or self.pressure_coefficient == 0:
            return (0, 0, 0)

        sign = 1 if difference > 0 else -1

        return tuple(
            sign * (b - a)
            for a, b in zip(self.first, self.second)
        )

    @property
    def dominance_margin(self):
        return self.gravity_magnitude - self.pressure_magnitude

    @property
    def regime(self):
        gravity = self.gravity_magnitude
        pressure = self.pressure_magnitude

        if isclose(gravity, pressure, rel_tol=1e-12, abs_tol=0):
            return CompetitionRegime.BALANCED

        if gravity > pressure:
            return CompetitionRegime.GRAVITY_DOMINANT

        return CompetitionRegime.PRESSURE_DOMINANT


@dataclass(frozen=True, slots=True, eq=False)
class SpatialPressureCompetition:
    gravity: SpatialGravitation
    thermal: SpatialThermalState
    pressure_coefficient: float

    def __post_init__(self):
        if type(self.gravity) is not SpatialGravitation:
            raise TypeError("Typed spatial gravitation required.")

        if type(self.thermal) is not SpatialThermalState:
            raise TypeError("Typed thermal state required.")

        if self.gravity.geometry is not self.thermal.density.geometry:
            raise ValueError("Different spatial geometry.")

        object.__setattr__(
            self, "pressure_coefficient",
            _coefficient(self.pressure_coefficient),
        )

    def compare(self, first, second):
        return PressureGravityComparison(
            self.gravity.interaction(first, second),
            self.thermal,
            self.pressure_coefficient,
        )
