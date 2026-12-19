import pytest
from fractions import Fraction
from dataclasses import FrozenInstanceError

from test_g03_automatic_recombination import factory, advance
from test_g04_spatial_cloud_lifecycle import timeline, initial
from test_g04_spatial_cloud_topology import evolve
from test_g04_spatial_matter_density import density
from test_g04_automatic_cloud_publication import setup

from universe.spatial_cloud_history import (
    CloudHistoryFrame, initial_cloud_events,
)
from universe.spatial_matter_state import (
    SpatialMatterCell, SpatialMatterCounts, SpatialMatterPartition,
)


def observation(state, weights):
    total = sum(weights)
    populations = [[], [], [], [], []]

    for count in state.population.counts:
        a = count * weights[0] // total
        b = (
            count * weights[1] // total
            if weights[2] else count - a
        )

        for target, n in zip(
            populations, (a, b, 0, 0, count-a-b)
        ):
            target.append(n)

    cells = tuple(
        SpatialMatterCell(
            (i, 0, 0), SpatialMatterCounts(tuple(counts))
        )
        for i, counts in enumerate(populations)
    )

    return density(SpatialMatterPartition(state.matter, cells))


def history(timeline, first, latest):
    before = initial(observation(timeline[0], first))
    transition = evolve(
        before, observation(timeline[1], latest)
    )

    return (
        CloudHistoryFrame(before, initial_cloud_events(before)),
        CloudHistoryFrame(transition.after, transition.events),
    )


def inspect(frames, cloud_id=1):
    from universe.spatial_cloud_contraction import (
        observe_cloud_contraction,
    )

    return observe_cloud_contraction(frames, cloud_id)


def test_capability_exists():
    from universe.spatial_cloud_contraction import (
        observe_cloud_contraction,
    )
    assert callable(observe_cloud_contraction)


def test_formula(timeline):
    frames = history(timeline, (2,2,0), (3,1,0))
    result = inspect(frames)

    cloud = result.before.candidate
    geometry = cloud.density.geometry

    a, b = (
        cloud.density.cell(address).population.total_nucleons
        for address in cloud.addresses
    )

    expected = (
        Fraction(a*b, (a+b)**2)
        * Fraction(geometry.physical_cell_edge)**2
    )

    assert result.previous_radius_squared == expected
    assert result.cloud_id == 1
    assert result.physical_tick == 22


def test_contraction(timeline):
    result = inspect(history(
        timeline, (2,2,0), (3,1,0)
    ))

    assert result.nucleon_delta == 0
    assert result.radius_squared_ratio < 1
    assert result.volume_ratio > 1
    assert result.nucleon_density_ratio < 1
    assert result.regime.value == "contracting"


def test_expansion(timeline):
    result = inspect(history(
        timeline, (2,2,0), (2,2,0)
    ))

    assert result.nucleon_delta == 0
    assert result.radius_squared_ratio > 1
    assert result.regime.value == "expanding"


def test_accretion(timeline):
    result = inspect(history(
        timeline, (2,2,1), (2,2,0)
    ))

    assert result.nucleon_delta > 0
    assert result.regime.value == "accreting"


def test_mass_loss(timeline):
    result = inspect(history(
        timeline, (2,2,0), (2,2,1)
    ))

    assert result.nucleon_delta < 0
    assert result.regime.value == "losing_matter"


def test_unresolved(timeline):
    result = inspect(history(
        timeline, (2,2,0), (1,0,0)
    ))

    assert result.current_radius_squared is None
    assert result.radius_squared_ratio is None
    assert result.regime.value == "unresolved"


def test_new_and_retired_identity(timeline):
    frames = history(
        timeline, (2,2,0), (0,0,1)
    )

    assert frames[-1].state.retired_ids == (1,)
    assert frames[-1].state.created_ids == (2,)

    assert inspect(frames, 1) is None
    assert inspect(frames, 2) is None
    assert inspect(frames[:1]) is None
    assert inspect(()) is None


@pytest.mark.parametrize("cloud_id", (True, 0, -1))
def test_invalid_identity(cloud_id):
    with pytest.raises(ValueError):
        inspect((), cloud_id)


def test_invalid_history(timeline):
    frames = history(timeline, (2,2,0), (3,1,0))

    with pytest.raises(RuntimeError, match="origin"):
        inspect(frames[1:])


def test_immutable(timeline):
    result = inspect(history(
        timeline, (2,2,0), (3,1,0)
    ))

    with pytest.raises(FrozenInstanceError):
        result.after = result.before


def test_live_read_only(factory):
    bundle = factory()
    owner = setup(bundle)
    advance(bundle, 24)

    session, universe = bundle[:2]
    world = universe.world
    before = world.copy()

    partition = owner.read()
    clouds = owner.read_clouds()
    frames = owner.read_cloud_history()
    reference = session.reference_tick

    result = inspect(frames, clouds.active[0].cloud_id)

    assert result.after is clouds.active[0]
    assert result.regime.value == "unresolved"
    assert result.physical_tick == 24
    assert owner.read() is partition
    assert owner.read_cloud_history() is frames
    assert owner.read_clouds() is clouds
    assert universe.world is world
    assert world == before
    assert session.reference_tick == reference
    assert "stars" not in world
