"""Relative Newtonian pair interaction proxies.

Nucleon counts approximate mass. The coupling is a model input,
not the SI gravitational constant. No movement or publication.
"""

from dataclasses import dataclass
from fractions import Fraction
from itertools import combinations
from math import hypot, isfinite, fsum

from universe.expanding_spatial_geometry import ExpandingSpatialGeometry


def _finite(value):
    try:
        result = float(value)
    except OverflowError as error:
        raise ValueError("Gravity outside model range.") from error

    if not isfinite(result) or (value != 0 and result == 0):
        raise ValueError("Gravity outside model range.")

    return result


def _coupling(value):
    if type(value) not in (int, float):
        raise TypeError("Numeric gravitational coupling required.")

    result = _finite(value)

    if result < 0:
        raise ValueError("Negative gravitational coupling.")

    return result


def _mass(geometry, address):
    geometry.distance_between(address, address)

    return next(
        cell.population.total_nucleons
        for cell in geometry.partition.cells
        if cell.address == address
    )


@dataclass(frozen=True, slots=True, eq=False)
class PairGravitationalInteraction:
    geometry: ExpandingSpatialGeometry
    first: tuple
    second: tuple
    coupling: float

    def __post_init__(self):
        if type(self.geometry) is not ExpandingSpatialGeometry:
            raise TypeError("Typed expanding geometry required.")

        object.__setattr__(self, "coupling", _coupling(self.coupling))

        if self.distance == 0:
            raise ValueError("Self interaction is not allowed.")

        self.magnitude
        self.force_on_first

    @property
    def distance(self):
        return self.geometry.distance_between(
            self.first, self.second
        )

    @property
    def first_mass_proxy(self):
        return _mass(self.geometry, self.first)

    @property
    def second_mass_proxy(self):
        return _mass(self.geometry, self.second)

    @property
    def magnitude(self):
        if self.distance == 0:
            raise ValueError("Self interaction is not allowed.")

        return _finite(
            Fraction(self.coupling)
            * self.first_mass_proxy
            * self.second_mass_proxy
            / Fraction(self.distance)**2
        )

    @property
    def force_on_first(self):
        delta = tuple(
            b - a for a, b in zip(self.first, self.second)
        )

        norm = hypot(*delta)
        magnitude = Fraction(self.magnitude)

        return tuple(
            _finite(magnitude * x / Fraction(norm))
            for x in delta
        )

    @property
    def force_on_second(self):
        return tuple(-x for x in self.force_on_first)


@dataclass(frozen=True, slots=True, eq=False)
class SpatialGravitation:
    geometry: ExpandingSpatialGeometry
    coupling: float

    def __post_init__(self):
        if type(self.geometry) is not ExpandingSpatialGeometry:
            raise TypeError("Typed expanding geometry required.")

        self.geometry.partition.verify_conservation()
        object.__setattr__(self, "coupling", _coupling(self.coupling))

    @property
    def physical_tick(self):
        return self.geometry.physical_tick

    @property
    def origin_receipt(self):
        return self.geometry.origin_receipt

    def interaction(self, first, second):
        return PairGravitationalInteraction(
            self.geometry, first, second, self.coupling
        )

    @property
    def interactions(self):
        addresses = sorted(
            c.address for c in self.geometry.partition.cells
        )

        return tuple(
            self.interaction(a, b)
            for a, b in combinations(addresses, 2)
        )

    def net_force(self, address):
        self.geometry.distance_between(address, address)
        vectors = []

        for pair in self.interactions:
            if pair.first == address:
                vectors.append(pair.force_on_first)
            elif pair.second == address:
                vectors.append(pair.force_on_second)

        try:
            return tuple(
                _finite(fsum(v[i] for v in vectors))
                for i in range(3)
            )
        except OverflowError as error:
            raise ValueError("Gravity outside model range.") from error
