import pytest
from dataclasses import FrozenInstanceError

from test_g03_automatic_recombination import factory, advance
from test_g04_automatic_spatial_evolution import enable
from test_g04_spatial_cloud_lifecycle import timeline, initial
from test_g04_spatial_matter_density import density

from universe.spatial_matter_distribution import distribute_spatial_matter
from universe.spatial_matter_state import SpatialMatterPartition


def region(state, occupied, edge=1, size=9):
    layout = tuple(
        ((i, 0, 0), 5 if i in occupied else 1)
        for i in range(size)
    )
    return density(
        distribute_spatial_matter(state.matter, layout), edge
    )


def evolve(previous, observation):
    from universe.spatial_cloud_topology import advance_cloud_topology
    return advance_cloud_topology(previous, observation)


def transition(timeline, old, new):
    first = initial(region(timeline[0], old))
    return evolve(first, region(timeline[1], new))


def test_capability_exists():
    from universe.spatial_cloud_topology import advance_cloud_topology
    assert callable(advance_cloud_topology)


@pytest.mark.parametrize("old,new,kind", (
    ((1, 2), (1, 2), "stable"),
    ((1,), (1, 2), "growth"),
    ((1, 2), (2,), "shrink"),
    ((1, 2), (2, 3), "reshape"),
))
def test_preserved_identity(timeline, old, new, kind):
    result = transition(timeline, old, new)
    cloud, = result.after.active
    event, = result.events

    assert cloud.cloud_id == 1
    assert cloud.birth_tick == 21
    assert cloud.age_ticks == 1
    assert result.after.created_ids == ()
    assert result.after.retired_ids == ()
    assert event.kind == kind
    assert event.previous_ids == event.current_ids == (1,)


def test_merge(timeline):
    result = transition(timeline, (0, 2), (0, 1, 2))
    event, = result.events

    assert event.kind == "merge"
    assert event.previous_ids == (1, 2)
    assert event.current_ids == (3,)
    assert result.after.retired_ids == (1, 2)
    assert result.after.created_ids == (3,)
    assert result.after.active[0].birth_tick == 22
    assert result.after.next_cloud_id == 4


def test_split(timeline):
    result = transition(timeline, (0, 1, 2), (0, 2))
    event, = result.events

    assert event.kind == "split"
    assert event.previous_ids == (1,)
    assert event.current_ids == (2, 3)
    assert result.after.retired_ids == (1,)
    assert result.after.created_ids == (2, 3)


def test_complex_reorganization(timeline):
    result = transition(
        timeline, (0, 1, 2, 4, 5, 6), (1, 2, 3, 4, 6)
    )
    event, = result.events

    assert event.kind == "reorganization"
    assert event.previous_ids == (1, 2)
    assert event.current_ids == (3, 4)
    assert result.after.retired_ids == (1, 2)
    assert result.after.created_ids == (3, 4)


def test_disjoint(timeline):
    result = transition(timeline, (0,), (8,))

    assert tuple(e.kind for e in result.events) == (
        "retirement", "birth",
    )
    assert result.after.retired_ids == (1,)
    assert result.after.created_ids == (2,)


def test_no_reuse(timeline):
    result = transition(timeline, (0,), ())
    latest = evolve(result.after, region(timeline[2], (0,)))

    assert latest.after.created_ids == (2,)
    assert latest.after.next_cloud_id == 3


def test_empty(timeline):
    result = transition(timeline, (), ())

    assert result.events == ()
    assert result.after.active == ()
    assert result.after.next_cloud_id == 1


def test_foreign(factory, timeline):
    first = initial(region(timeline[0], (0,)))
    bundle = factory()
    owner = enable(bundle)
    advance(bundle, 22)

    with pytest.raises(ValueError, match="Foreign"):
        evolve(first, region(owner.read(), (0,)))


@pytest.mark.parametrize("index", (0, 2))
def test_clock(timeline, index):
    first = initial(region(timeline[0], (0,)))

    with pytest.raises(ValueError, match="One physical tick"):
        evolve(first, region(timeline[index], (0,)))


def test_layout(timeline):
    first = initial(region(timeline[0], (0,)))

    with pytest.raises(ValueError, match="layout"):
        evolve(first, region(timeline[1], (0,), size=8))


def test_geometry(timeline):
    first = initial(region(timeline[0], (0,)))

    with pytest.raises(ValueError, match="geometry"):
        evolve(first, region(timeline[1], (0,), edge=2))


def test_immutable_and_conserved(timeline):
    result = transition(timeline, (0, 2), (0, 1, 2))

    with pytest.raises(FrozenInstanceError):
        result.events = ()

    with pytest.raises(FrozenInstanceError):
        result.events[0].kind = "birth"

    assert len(result.before.active) == 2
    assert result.before.next_cloud_id == 3
    assert result.after.density.partition.population == (
        result.before.density.partition.population
    )

    result.after.verify()


def test_order_independent(timeline):
    first = initial(region(timeline[0], (0, 2)))
    observation = region(timeline[1], (0, 1, 2))
    partition = observation.partition

    reverse = SpatialMatterPartition(
        partition.matter, tuple(reversed(partition.cells))
    )

    a = evolve(first, observation)
    b = evolve(first, density(reverse))

    assert a.events == b.events
    assert a.after.created_ids == b.after.created_ids
    assert a.after.retired_ids == b.after.retired_ids
    assert tuple(
        (c.cloud_id, c.addresses) for c in a.after.active
    ) == tuple(
        (c.cloud_id, c.addresses) for c in b.after.active
    )
