import pytest
from dataclasses import replace, FrozenInstanceError

from test_g03_automatic_recombination import factory, advance
from test_g04_automatic_spatial_evolution import enable
from test_g04_automatic_matter_transport import configured
from test_g04_spatial_cloud_detection import policy
from test_g04_spatial_matter_density import density
from test_g04_spatial_matter_transfer import A, B, C
from universe.spatial_matter_distribution import distribute_spatial_matter


def initial(observation):
    from universe.spatial_cloud_lifecycle import initialize_cloud_lifecycle
    return initialize_cloud_lifecycle(observation, policy())


def step(previous, observation):
    from universe.spatial_cloud_lifecycle import advance_cloud_lifecycle
    return advance_cloud_lifecycle(previous, observation)


@pytest.fixture
def timeline(factory):
    bundle = factory()
    owner = enable(bundle)
    states = []

    for tick in (21, 22, 23):
        advance(bundle, tick)
        states.append(owner.read())

    return tuple(states)


def region(state, weights, edge=1):
    layout = tuple(zip((A, B, C), weights))
    return density(
        distribute_spatial_matter(state.matter, layout), edge
    )


def test_capability_exists():
    from universe.spatial_cloud_lifecycle import CloudLifecycleState
    assert callable(CloudLifecycleState)


def test_initial(timeline):
    state = initial(region(timeline[0], (1, 3, 1)))
    cloud, = state.active

    assert cloud.cloud_id == 1
    assert cloud.birth_tick == 21
    assert cloud.age_ticks == 0
    assert cloud.addresses == (B,)
    assert state.created_ids == (1,)
    assert state.retired_ids == ()
    assert state.next_cloud_id == 2


def test_empty(timeline):
    state = initial(region(timeline[0], (1, 1, 1)))

    assert state.active == ()
    assert state.created_ids == ()
    assert state.next_cloud_id == 1


def test_stable(timeline):
    first = initial(region(timeline[0], (1, 3, 1)))
    latest = step(first, region(timeline[1], (1, 4, 1)))
    old, = first.active
    new, = latest.active

    assert new.cloud_id == old.cloud_id
    assert new.birth_tick == old.birth_tick
    assert new.age_ticks == 1
    assert new.population.total_nucleons > old.population.total_nucleons
    assert latest.created_ids == latest.retired_ids == ()
    assert old.age_ticks == 0


def test_birth(timeline):
    first = initial(region(timeline[0], (1, 1, 1)))
    latest = step(first, region(timeline[1], (3, 1, 1)))

    assert latest.created_ids == (1,)
    assert latest.active[0].birth_tick == 22


def test_death(timeline):
    first = initial(region(timeline[0], (3, 1, 1)))
    latest = step(first, region(timeline[1], (1, 1, 1)))

    assert latest.active == ()
    assert latest.retired_ids == (1,)
    assert latest.next_cloud_id == 2


def test_no_identity_reuse(timeline):
    first = initial(region(timeline[0], (3, 1, 1)))
    second = step(first, region(timeline[1], (1, 1, 1)))
    latest = step(second, region(timeline[2], (3, 1, 1)))

    assert latest.active[0].cloud_id == 2
    assert latest.active[0].birth_tick == 23
    assert latest.next_cloud_id == 3


def test_disjoint_replacement(timeline):
    first = initial(region(timeline[0], (3, 1, 1)))
    latest = step(first, region(timeline[1], (1, 1, 3)))

    assert latest.retired_ids == (1,)
    assert latest.created_ids == (2,)
    assert latest.active[0].addresses == (C,)


def test_two_clouds(timeline):
    first = initial(region(timeline[0], (3, 1, 3)))
    latest = step(first, region(timeline[1], (3, 1, 3)))

    assert tuple(t.addresses for t in latest.active) == ((A,), (C,))
    assert tuple(t.cloud_id for t in latest.active) == (1, 2)
    assert latest.next_cloud_id == 3


def test_topology_change(timeline):
    first = initial(region(timeline[0], (3, 3, 1)))

    with pytest.raises(RuntimeError, match="topology"):
        step(first, region(timeline[1], (1, 3, 1)))

    assert first.active[0].addresses == (A, B)


def test_foreign_origin(factory, timeline):
    first = initial(region(timeline[0], (1, 3, 1)))
    bundle = factory()
    owner = enable(bundle)
    advance(bundle, 22)

    with pytest.raises(ValueError, match="Foreign"):
        step(first, region(owner.read(), (1, 3, 1)))


@pytest.mark.parametrize("index", (0, 2))
def test_clock(timeline, index):
    first = initial(region(timeline[0], (1, 3, 1)))

    with pytest.raises(ValueError, match="One physical tick"):
        step(first, region(timeline[index], (1, 3, 1)))


def test_layout(timeline):
    first = initial(region(timeline[0], (1, 3, 1)))

    changed = distribute_spatial_matter(
        timeline[1].matter, ((A, 1), (B, 3))
    )

    with pytest.raises(ValueError, match="layout"):
        step(first, density(changed))


def test_geometry(timeline):
    first = initial(region(timeline[0], (1, 3, 1)))

    with pytest.raises(ValueError, match="geometry"):
        step(first, region(timeline[1], (1, 3, 1), edge=2))


def test_invalid_counter(timeline):
    first = initial(region(timeline[0], (1, 3, 1)))

    with pytest.raises(ValueError, match="counter"):
        replace(first, next_cloud_id=1)


def test_live_read_only(factory):
    bundle = factory()
    owner = configured(bundle)
    advance(bundle, 21)

    first = initial(density(owner.read()))
    advance(bundle, 22)

    session, universe = bundle[:2]
    world = universe.world
    before = world.copy()
    reference = session.reference_tick
    spatial = owner.read()

    latest = step(first, density(spatial))

    assert latest.active[0].cloud_id == first.active[0].cloud_id
    assert latest.active[0].age_ticks == 1
    assert latest.active[0].population.total_nucleons > (
        first.active[0].population.total_nucleons
    )

    with pytest.raises(FrozenInstanceError):
        latest.next_cloud_id = 1

    assert owner.read() is spatial
    assert universe.world is world
    assert world == before
    assert session.reference_tick == reference
    assert "cosmic_clouds" not in world
