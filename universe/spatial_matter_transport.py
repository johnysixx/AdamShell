"""Bounded conservative gas transport.

A deterministic redistribution heuristic.
No independent clock, momentum solver or live publication.
"""

from dataclasses import dataclass
from fractions import Fraction
from itertools import combinations

from universe.spatial_matter_state import (
    SPECIES, SpatialMatterCounts, SpatialMatterPartition,
)
from universe.spatial_matter_transfer import transfer_spatial_matter
from universe.spatial_pressure_competition import (
    CompetitionRegime, SpatialPressureCompetition,
)


def _sign(value):
    return (value > 0) - (value < 0)


def _gas_inventory(population):
    return tuple(
        count if species != "electron_antineutrino" else 0
        for species, count in zip(SPECIES, population.counts)
    )


def _allocate(population, limit):
    available = _gas_inventory(population)
    total = sum(available)
    count = min(limit, total)

    if count == 0:
        return SpatialMatterCounts((0,) * len(SPECIES))

    quotas = [divmod(count * n, total) for n in available]
    result = [whole for whole, _ in quotas]
    remaining = count - sum(result)

    ranking = sorted(
        range(len(available)),
        key=lambda i: (-quotas[i][1], i),
    )

    for i in ranking[:remaining]:
        result[i] += 1

    if sum(result) != count or any(
        not 0 <= n <= capacity
        for n, capacity in zip(result, available)
    ):
        raise RuntimeError("Transport allocation violated.")

    return SpatialMatterCounts(tuple(result))


@dataclass(frozen=True, slots=True, eq=False)
class MatterTransportDecision:
    before: SpatialMatterPartition
    after: SpatialMatterPartition
    source_address: tuple | None
    destination_address: tuple | None
    population: SpatialMatterCounts
    drive: Fraction

    @property
    def moved(self):
        return self.source_address is not None


def transport_matter(competition, *, max_particles):
    if type(competition) is not SpatialPressureCompetition:
        raise TypeError("Typed pressure competition required.")

    if type(max_particles) is not int:
        raise TypeError("Integer transport budget required.")

    if max_particles <= 0:
        raise ValueError("Positive transport budget required.")

    partition = competition.gravity.geometry.partition
    partition.verify_conservation()

    cells = {
        cell.address: cell.population
        for cell in partition.cells
    }

    routes = []

    for first, second in combinations(sorted(cells), 2):
        if sum(abs(a-b) for a,b in zip(first, second)) != 1:
            continue

        pair = competition.compare(first, second)

        gravity_sign = _sign(
            cells[second].total_nucleons
            - cells[first].total_nucleons
        )

        pressure_sign = _sign(pair.pressure_difference)

        if (
            gravity_sign * pressure_sign == -1
            and pair.regime is CompetitionRegime.BALANCED
        ):
            continue

        score = (
            gravity_sign * Fraction(pair.gravity_magnitude)
            + pressure_sign * Fraction(pair.pressure_magnitude)
        )

        if score == 0:
            continue

        donor, recipient = (
            (first, second) if score > 0
            else (second, first)
        )

        if sum(_gas_inventory(cells[donor])) == 0:
            continue

        routes.append((abs(score), donor, recipient))

    if not routes:
        return MatterTransportDecision(
            partition, partition, None, None,
            SpatialMatterCounts((0,) * len(SPECIES)),
            Fraction(0),
        )

    drive, donor, recipient = min(
        routes, key=lambda route: (
            -route[0], route[1], route[2]
        ),
    )

    amount = _allocate(cells[donor], max_particles)

    candidate = transfer_spatial_matter(
        partition, donor, recipient, amount
    )

    if (
        candidate.matter is not partition.matter
        or candidate.population != partition.population
        or candidate.physical_tick != partition.physical_tick
    ):
        raise RuntimeError("Transport conservation violated.")

    return MatterTransportDecision(
        partition, candidate, donor, recipient, amount, drive
    )


@dataclass(frozen=True, slots=True)
class MatterTransportPolicy:
    reference_cell_edge: float
    gravity_coupling: float
    pressure_coefficient: float
    max_particles: int

    def __post_init__(self):
        from math import isfinite

        for name in (
            "reference_cell_edge",
            "gravity_coupling",
            "pressure_coefficient",
        ):
            value = getattr(self, name)

            if type(value) not in (int, float):
                raise TypeError("Exact numeric transport parameter required.")

            try:
                value = float(value)
            except OverflowError as error:
                raise ValueError("Transport parameter outside range.") from error

            if not isfinite(value) or value < 0:
                raise ValueError("Invalid transport parameter.")

            if name == "reference_cell_edge" and value == 0:
                raise ValueError("Positive cell edge required.")

            object.__setattr__(self, name, value)

        if type(self.max_particles) is not int:
            raise TypeError("Integer transport budget required.")

        if self.max_particles <= 0:
            raise ValueError("Positive transport budget required.")

    def evaluate(self, partition):
        from universe.expanding_spatial_geometry import ExpandingSpatialGeometry
        from universe.spatial_gravitation import SpatialGravitation
        from universe.spatial_matter_density import SpatialMatterDensity
        from universe.spatial_thermal_state import SpatialThermalState

        geometry = ExpandingSpatialGeometry(
            partition, self.reference_cell_edge
        )

        competition = SpatialPressureCompetition(
            SpatialGravitation(geometry, self.gravity_coupling),
            SpatialThermalState(SpatialMatterDensity(geometry)),
            self.pressure_coefficient,
        )

        return transport_matter(
            competition, max_particles=self.max_particles
        )


def validate_transport_decision(before, decision, policy):
    if (
        type(before) is not SpatialMatterPartition
        or type(decision) is not MatterTransportDecision
        or type(policy) is not MatterTransportPolicy
        or decision.before is not before
        or type(decision.after) is not SpatialMatterPartition
        or type(decision.population) is not SpatialMatterCounts
        or type(decision.drive) is not Fraction
    ):
        raise RuntimeError("Invalid transport decision.")

    before.verify_conservation()
    amount = decision.population
    count = sum(amount.counts)

    if not decision.moved:
        if (
            decision.destination_address is not None
            or decision.after is not before
            or count != 0
            or decision.drive != 0
        ):
            raise RuntimeError("Invalid transport decision.")

        return before

    if (
        not 0 < count <= policy.max_particles
        or amount.produced_antineutrinos != 0
        or decision.drive <= 0
    ):
        raise RuntimeError("Invalid transport decision.")

    expected = transfer_spatial_matter(
        before,
        decision.source_address,
        decision.destination_address,
        amount,
    )

    candidate = decision.after

    if (
        candidate.matter is not before.matter
        or candidate.cells != expected.cells
        or candidate.population != before.population
    ):
        raise RuntimeError("Invalid transport decision.")

    candidate.verify_conservation()
    return candidate
