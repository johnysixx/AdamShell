"""Immutable lifecycle of detected cosmic cloud regions.

Identity is preserved for unchanged spatial footprints.
Topology changes require a separate transition policy.
No live publication or independent matter ownership.
"""

from dataclasses import dataclass

from universe.spatial_cloud_detection import (
    CosmicCloudCandidate, CosmicCloudDetectionPolicy,
)
from universe.spatial_matter_density import SpatialMatterDensity


@dataclass(frozen=True, slots=True, eq=False)
class CloudIdentity:
    cloud_id: int
    birth_tick: int
    candidate: CosmicCloudCandidate

    def __post_init__(self):
        if type(self.cloud_id) is not int or self.cloud_id <= 0:
            raise ValueError("Invalid cloud identity.")

        if type(self.candidate) is not CosmicCloudCandidate:
            raise TypeError("Typed cloud candidate required.")

        if (
            type(self.birth_tick) is not int
            or not 0 <= self.birth_tick <= self.physical_tick
        ):
            raise ValueError("Invalid cloud birth tick.")

    @property
    def physical_tick(self):
        return self.candidate.physical_tick

    @property
    def age_ticks(self):
        return self.physical_tick - self.birth_tick

    @property
    def addresses(self):
        return self.candidate.addresses

    @property
    def population(self):
        return self.candidate.population


@dataclass(frozen=True, slots=True, eq=False)
class CloudLifecycleState:
    density: SpatialMatterDensity
    policy: CosmicCloudDetectionPolicy
    active: tuple
    next_cloud_id: int
    created_ids: tuple
    retired_ids: tuple

    def __post_init__(self):
        self.verify()

    @property
    def physical_tick(self):
        return self.density.physical_tick

    @property
    def origin_receipt(self):
        return self.density.origin_receipt

    def verify(self):
        if type(self.density) is not SpatialMatterDensity:
            raise TypeError("Typed spatial density required.")

        if type(self.policy) is not CosmicCloudDetectionPolicy:
            raise TypeError("Typed detection policy required.")

        if type(self.active) is not tuple:
            raise TypeError("Immutable active clouds required.")

        if (
            type(self.next_cloud_id) is not int
            or self.next_cloud_id <= 0
        ):
            raise ValueError("Invalid next cloud identity.")

        for track in self.active:
            if type(track) is not CloudIdentity:
                raise TypeError("Typed cloud identity required.")

            if track.candidate.density is not self.density:
                raise ValueError("Foreign cloud observation.")

        ids = tuple(track.cloud_id for track in self.active)

        if len(set(ids)) != len(ids):
            raise ValueError("Duplicate cloud identity.")

        expected = tuple(
            c.addresses for c in self.policy.detect(self.density)
        )

        if tuple(t.addresses for t in self.active) != expected:
            raise ValueError("Cloud detection mismatch.")

        for group in (self.created_ids, self.retired_ids):
            if type(group) is not tuple or any(
                type(i) is not int or i <= 0 for i in group
            ):
                raise ValueError("Invalid lifecycle identities.")

            if group != tuple(sorted(set(group))):
                raise ValueError("Duplicate lifecycle identities.")

        created = tuple(sorted(
            t.cloud_id for t in self.active
            if t.birth_tick == self.physical_tick
        ))

        if self.created_ids != created:
            raise ValueError("Cloud creation mismatch.")

        if set(ids).intersection(self.retired_ids):
            raise ValueError("Retired cloud remains active.")

        if any(
            i >= self.next_cloud_id
            for i in ids + self.retired_ids
        ):
            raise ValueError("Cloud identity counter regressed.")


def initialize_cloud_lifecycle(density, policy):
    if type(density) is not SpatialMatterDensity:
        raise TypeError("Typed spatial density required.")

    if type(policy) is not CosmicCloudDetectionPolicy:
        raise TypeError("Typed detection policy required.")

    active = tuple(
        CloudIdentity(i, density.physical_tick, candidate)
        for i, candidate in enumerate(policy.detect(density), 1)
    )

    return CloudLifecycleState(
        density, policy, active, len(active) + 1,
        tuple(t.cloud_id for t in active), (),
    )


def advance_cloud_lifecycle(previous, density):
    if type(previous) is not CloudLifecycleState:
        raise TypeError("Typed previous lifecycle required.")

    if type(density) is not SpatialMatterDensity:
        raise TypeError("Typed spatial density required.")

    previous.verify()

    before = previous.density.partition
    after = density.partition

    if (
        after.origin_receipt is not before.origin_receipt
        or after.matter.recombination_record
        is not before.matter.recombination_record
    ):
        raise ValueError("Foreign cloud origin.")

    if after.physical_tick != before.physical_tick + 1:
        raise ValueError("One physical tick required.")

    if {c.address for c in before.cells} != {
        c.address for c in after.cells
    }:
        raise ValueError("Spatial layout changed.")

    if (
        density.geometry.reference_cell_edge
        != previous.density.geometry.reference_cell_edge
    ):
        raise ValueError("Reference geometry changed.")

    old = {t.addresses: t for t in previous.active}
    candidates = previous.policy.detect(density)

    for candidate in candidates:
        for addresses in old:
            if (
                addresses != candidate.addresses
                and set(addresses).intersection(candidate.addresses)
            ):
                raise RuntimeError(
                    "Cloud topology requires transition policy."
                )

    active = []
    created = []
    next_id = previous.next_cloud_id

    for candidate in candidates:
        prior = old.get(candidate.addresses)

        if prior is None:
            track = CloudIdentity(
                next_id, density.physical_tick, candidate
            )
            created.append(next_id)
            next_id += 1
        else:
            track = CloudIdentity(
                prior.cloud_id, prior.birth_tick, candidate
            )

        active.append(track)

    surviving = {t.cloud_id for t in active}
    retired = tuple(sorted(
        t.cloud_id for t in previous.active
        if t.cloud_id not in surviving
    ))

    return CloudLifecycleState(
        density, previous.policy, tuple(active),
        next_id, tuple(created), retired,
    )
