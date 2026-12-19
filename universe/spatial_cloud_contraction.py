"""Relative cloud concentration diagnostics.

A decreasing radius is observational evidence only.
No material trajectory, calibrated collapse or energy solver.
"""

from dataclasses import dataclass
from enum import Enum
from fractions import Fraction
from itertools import combinations

from universe.spatial_cloud_lifecycle import CloudIdentity
from universe.spatial_cloud_history import (
    CloudHistoryFrame, verify_cloud_history,
)


class CloudContractionRegime(Enum):
    UNRESOLVED = "unresolved"
    CONTRACTING = "contracting"
    EXPANDING = "expanding"
    BALANCED = "balanced"
    ACCRETING = "accreting"
    LOSING_MATTER = "losing_matter"


def cloud_radius_squared(cloud):
    candidate = cloud.candidate
    density = candidate.density

    occupied = tuple(
        (address, density.cell(address).population.total_nucleons)
        for address in candidate.addresses
        if density.cell(address).population.total_nucleons > 0
    )

    if len(occupied) < 2:
        return None

    total = sum(mass for _, mass in occupied)
    weighted = 0

    for (a, m), (b, n) in combinations(occupied, 2):
        separation = sum((x-y)**2 for x,y in zip(a,b))
        weighted += m * n * separation

    edge = Fraction(density.geometry.physical_cell_edge)

    return Fraction(weighted, total**2) * edge**2


@dataclass(frozen=True, slots=True, eq=False)
class CloudContractionObservation:
    before: CloudIdentity
    after: CloudIdentity

    def __post_init__(self):
        if any(
            type(c) is not CloudIdentity
            for c in (self.before, self.after)
        ):
            raise TypeError("Typed cloud identities required.")

        a = self.before.candidate
        b = self.after.candidate

        if (
            self.before.cloud_id != self.after.cloud_id
            or self.before.birth_tick != self.after.birth_tick
            or a.origin_receipt is not b.origin_receipt
            or b.physical_tick != a.physical_tick + 1
            or not set(a.addresses).intersection(b.addresses)
        ):
            raise ValueError("Continuous cloud identity required.")

        first = a.density.geometry
        latest = b.density.geometry

        if (
            first.reference_cell_edge != latest.reference_cell_edge
            or first.partition.matter.recombination_record
            is not latest.partition.matter.recombination_record
            or {c.address for c in first.partition.cells}
            != {c.address for c in latest.partition.cells}
        ):
            raise ValueError("Cloud geometry or origin changed.")

        first.partition.verify_conservation()
        latest.partition.verify_conservation()

    @property
    def cloud_id(self):
        return self.after.cloud_id

    @property
    def physical_tick(self):
        return self.after.physical_tick

    @property
    def nucleon_delta(self):
        return (
            self.after.population.total_nucleons
            - self.before.population.total_nucleons
        )

    @property
    def previous_radius_squared(self):
        return cloud_radius_squared(self.before)

    @property
    def current_radius_squared(self):
        return cloud_radius_squared(self.after)

    @property
    def radius_squared_ratio(self):
        before = self.previous_radius_squared
        after = self.current_radius_squared

        if before is None or after is None:
            return None

        return after / before

    @property
    def volume_ratio(self):
        return (
            Fraction(self.after.candidate.volume)
            / Fraction(self.before.candidate.volume)
        )

    @property
    def nucleon_density_ratio(self):
        before = self.before.population.total_nucleons
        after = self.after.population.total_nucleons

        if before == 0:
            return None

        return Fraction(after, before) / self.volume_ratio

    @property
    def regime(self):
        ratio = self.radius_squared_ratio
        cls = CloudContractionRegime

        if ratio is None:
            return cls.UNRESOLVED

        if self.nucleon_delta > 0:
            return cls.ACCRETING

        if self.nucleon_delta < 0:
            return cls.LOSING_MATTER

        if ratio < 1:
            return cls.CONTRACTING

        if ratio > 1:
            return cls.EXPANDING

        return cls.BALANCED


def observe_cloud_contraction(history, cloud_id):
    if type(cloud_id) is not int or cloud_id <= 0:
        raise ValueError("Positive integer cloud identity required.")

    if type(history) is not tuple:
        raise RuntimeError("Invalid cloud history.")

    if not history:
        return None

    if type(history[-1]) is not CloudHistoryFrame:
        raise RuntimeError("Invalid cloud history frame.")

    verify_cloud_history(history, history[-1].state)

    if len(history) < 2:
        return None

    before, after = (
        next(
            (c for c in frame.state.active if c.cloud_id == cloud_id),
            None,
        )
        for frame in history[-2:]
    )

    if before is None or after is None:
        return None

    return CloudContractionObservation(before, after)
