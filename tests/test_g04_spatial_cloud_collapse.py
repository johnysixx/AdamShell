import pytest
from dataclasses import FrozenInstanceError

from test_g03_automatic_recombination import factory, advance
from test_g04_spatial_cloud_lifecycle import timeline, initial
from test_g04_spatial_cloud_topology import evolve, region
from test_g04_spatial_cloud_contraction import observation
from test_g04_automatic_cloud_publication import setup

from universe.spatial_cloud_history import (
    CloudHistoryFrame, initial_cloud_events,
)


def rule(**changes):
    from universe.spatial_cloud_collapse import CloudCollapsePolicy

    values = dict(
        gravity_coupling=1,
        thermal_coefficient=0,
        minimum_nucleons=100,
        minimum_consecutive_ticks=2,
    )
    values.update(changes)
    return CloudCollapsePolicy(**values)


def series(timeline, *weights):
    states = [
        observation(state, weight)
        for state, weight in zip(timeline, weights)
    ]

    first = initial(states[0])
    frames = [CloudHistoryFrame(first, initial_cloud_events(first))]

    for state in states[1:]:
        transition = evolve(frames[-1].state, state)
        frames.append(
            CloudHistoryFrame(transition.after, transition.events)
        )

    return tuple(frames)


def assess(frames, cloud_id=1, **changes):
    from universe.spatial_cloud_collapse import assess_cloud_collapse

    return assess_cloud_collapse(
        frames, cloud_id, rule(**changes)
    )


@pytest.fixture
def contracting(timeline):
    return series(
        timeline, (2,2,0), (13,7,0), (3,1,0)
    )


def test_capability_exists():
    from universe.spatial_cloud_collapse import assess_cloud_collapse
    assert callable(assess_cloud_collapse)


def test_candidate(contracting):
    result = assess(contracting)

    assert result.qualifying_ticks == 2
    assert result.eligible
    assert result.regime == "collapse_candidate"
    assert result.reason == "qualifying"
    assert result.physical_tick == 23
    assert result.cloud is contracting[-1].state.active[0]


def test_tracking(contracting):
    result = assess(contracting[:2])

    assert result.qualifying_ticks == 1
    assert not result.eligible
    assert result.regime == "tracking"


def test_reset(timeline):
    frames = series(
        timeline, (2,2,0), (13,7,0), (13,7,0)
    )

    assert assess(frames[:2]).qualifying_ticks == 1

    result = assess(frames)

    assert result.qualifying_ticks == 0
    assert result.reason == "not_contracting"
    assert not result.eligible


def test_thermal_support(contracting):
    result = assess(
        contracting, gravity_coupling=0,
        thermal_coefficient=1,
    )

    assert result.qualifying_ticks == 0
    assert result.reason == "gravity_not_dominant"


def test_mass_change(timeline):
    frames = series(timeline, (2,2,1), (2,2,0))
    result = assess(frames)

    assert result.reason == "mass_changed"
    assert not result.eligible


def test_boundary_change(timeline):
    first = initial(region(timeline[0], (0,1)))
    latest = evolve(first, region(timeline[1], (0,1,2)))

    frames = (
        CloudHistoryFrame(first, initial_cloud_events(first)),
        CloudHistoryFrame(latest.after, latest.events),
    )

    result = assess(frames)

    assert result.reason == "boundary_changed"
    assert result.qualifying_ticks == 0


def test_unresolved(timeline):
    frames = series(timeline, (2,2,0), (1,0,0))
    result = assess(frames)

    assert result.reason == "unresolved"
    assert not result.eligible


def test_new_identity(contracting):
    result = assess(contracting[:1])

    assert result.reason == "new_identity"
    assert result.qualifying_ticks == 0
    assert not result.eligible


def test_absent_identity(contracting):
    assert assess(contracting, cloud_id=999) is None
    assert assess(()) is None


def test_minimum_mass(contracting):
    result = assess(contracting, minimum_nucleons=1151)

    assert result.reason == "below_minimum"
    assert not result.eligible


@pytest.mark.parametrize("changes", (
    {"gravity_coupling": True},
    {"thermal_coefficient": float("nan")},
    {"minimum_nucleons": 0},
    {"minimum_consecutive_ticks": 1},
))
def test_invalid_policy(changes):
    with pytest.raises((TypeError, ValueError)):
        rule(**changes)


def test_live_read_only(factory):
    bundle = factory()
    owner = setup(bundle)
    advance(bundle, 24)

    session, universe = bundle[:2]
    world = universe.world
    before = world.copy()
    reference = session.reference_tick

    partition = owner.read()
    clouds = owner.read_clouds()
    history = owner.read_cloud_history()

    result = assess(history, clouds.active[0].cloud_id)

    assert not result.eligible
    assert result.reason == "unresolved"

    with pytest.raises(FrozenInstanceError):
        result.qualifying_ticks = 999

    with pytest.raises(FrozenInstanceError):
        result.policy.minimum_nucleons = 1

    assert owner.read() is partition
    assert owner.read_clouds() is clouds
    assert owner.read_cloud_history() is history
    assert universe.world is world
    assert world == before
    assert session.reference_tick == reference
    assert partition.population.total_nucleons == 1150
    assert "stars" not in world
