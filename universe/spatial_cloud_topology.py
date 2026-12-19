"""Deterministic cloud topology transitions.

Spatial overlap defines observational lineage.
No additional matter, clock or live publication.
"""

from dataclasses import dataclass

from universe.spatial_cloud_lifecycle import (
    CloudIdentity, CloudLifecycleState,
)
from universe.spatial_matter_density import SpatialMatterDensity


@dataclass(frozen=True, slots=True)
class CloudTopologyEvent:
    kind: str
    previous_ids: tuple
    current_ids: tuple


@dataclass(frozen=True, slots=True, eq=False)
class CloudTopologyTransition:
    before: CloudLifecycleState
    after: CloudLifecycleState
    events: tuple


def _groups(old, new):
    # Bipartite graph: old and new cloud footprints.
    graph = {
        (side, i): set()
        for side, entries in enumerate((old, new))
        for i in range(len(entries))
    }

    for i, first in enumerate(old):
        for j, second in enumerate(new):
            if set(first.addresses).intersection(second.addresses):
                graph[0, i].add((1, j))
                graph[1, j].add((0, i))

    remaining = set(graph)

    while remaining:
        first = min(remaining)
        remaining.remove(first)
        component = {first}
        frontier = [first]

        while frontier:
            for node in sorted(graph[frontier.pop()]):
                if node in remaining:
                    remaining.remove(node)
                    component.add(node)
                    frontier.append(node)

        yield (
            tuple(sorted(i for side, i in component if side == 0)),
            tuple(sorted(i for side, i in component if side == 1)),
        )


def _kind(old, new):
    if not old:
        return "birth"
    if not new:
        return "retirement"
    if len(old) > 1 and len(new) > 1:
        return "reorganization"
    if len(old) > 1:
        return "merge"
    if len(new) > 1:
        return "split"

    before = set(old[0].addresses)
    after = set(new[0].addresses)

    if before == after:
        return "stable"
    if before < after:
        return "growth"
    if after < before:
        return "shrink"
    return "reshape"


def advance_cloud_topology(previous, density):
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

    old = previous.active
    candidates = previous.policy.detect(density)
    groups = tuple(_groups(old, candidates))

    inherited = {
        right[0]: old[left[0]]
        for left, right in groups
        if len(left) == len(right) == 1
    }

    active = []
    created = []
    next_id = previous.next_cloud_id

    for i, candidate in enumerate(candidates):
        prior = inherited.get(i)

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

    active = tuple(active)
    surviving = {t.cloud_id for t in active}

    retired = tuple(sorted(
        t.cloud_id for t in old
        if t.cloud_id not in surviving
    ))

    state = CloudLifecycleState(
        density, previous.policy, active,
        next_id, tuple(created), retired,
    )

    events = tuple(
        CloudTopologyEvent(
            _kind(
                tuple(old[i] for i in left),
                tuple(active[i] for i in right),
            ),
            tuple(sorted(old[i].cloud_id for i in left)),
            tuple(sorted(active[i].cloud_id for i in right)),
        )
        for left, right in groups
    )

    return CloudTopologyTransition(previous, state, events)
