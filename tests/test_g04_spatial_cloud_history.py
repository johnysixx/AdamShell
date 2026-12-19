import pytest
from dataclasses import replace, FrozenInstanceError

from test_g03_automatic_recombination import factory, advance
from test_g04_automatic_matter_transport import configured
from test_g04_automatic_cloud_publication import setup
from test_g04_spatial_publication_atomicity import (
    fail_step, inject_after_write,
)
from test_g04_spatial_cloud_lifecycle import timeline, initial
from test_g04_spatial_cloud_topology import region, evolve

from genesis import canonical_spatial_matter as spatial

KEY = "spatial_cloud_history"


def test_capability_exists():
    assert callable(spatial.CanonicalSpatialMatter.read_cloud_history)


def test_before_recombination(factory):
    bundle = factory()
    owner = setup(bundle)
    advance(bundle, 20)

    assert owner.read_cloud_history() == ()
    assert KEY not in bundle[1].world


def test_initial_history(factory):
    bundle = factory()
    owner = setup(bundle)
    advance(bundle, 21)

    history = owner.read_cloud_history()
    frame, = history
    event, = frame.events

    assert history is bundle[1].world[KEY]
    assert frame.state is owner.read_clouds()
    assert frame.physical_tick == 21
    assert event.kind == "birth"
    assert event.previous_ids == ()
    assert event.current_ids == (1,)

    with pytest.raises(FrozenInstanceError):
        frame.events = ()


def test_continuous_history(factory):
    bundle = factory()
    owner = setup(bundle)
    advance(bundle, 21)

    first = owner.read_cloud_history()

    advance(bundle, 24)
    history = owner.read_cloud_history()

    assert tuple(f.physical_tick for f in history) == (21, 22, 23, 24)
    assert history[0] is first[0]
    assert len(first) == 1
    assert history[-1].state is owner.read_clouds()
    assert history[-1].state.density.partition is owner.read()
    assert history[-1].state.active[0].age_ticks == 3

    assert all(
        frame.events[0].kind == "stable"
        for frame in history[1:]
    )

    assert owner.read().population.total_nucleons == 1150


def test_empty_history_frames(factory):
    bundle = factory()
    owner = setup(bundle, minimum_nucleons=1151)
    advance(bundle, 23)

    history = owner.read_cloud_history()

    assert len(history) == 3
    assert all(f.state.active == () for f in history)
    assert all(f.events == () for f in history)


def test_opt_out(factory):
    bundle = factory()
    owner = configured(bundle)
    advance(bundle, 23)

    assert owner.read_cloud_history() == ()
    assert KEY not in bundle[1].world


def test_merge_split_replay(timeline):
    from universe.spatial_cloud_history import (
        CloudHistoryFrame, initial_cloud_events, verify_cloud_history,
    )

    first = initial(region(timeline[0], (0, 2)))
    merged = evolve(first, region(timeline[1], (0, 1, 2)))
    split = evolve(merged.after, region(timeline[2], (0, 2)))

    history = (
        CloudHistoryFrame(first, initial_cloud_events(first)),
        CloudHistoryFrame(merged.after, merged.events),
        CloudHistoryFrame(split.after, split.events),
    )

    verify_cloud_history(history, split.after)

    assert history[1].events[0].kind == "merge"
    assert history[1].events[0].current_ids == (3,)
    assert history[2].events[0].kind == "split"
    assert history[2].events[0].previous_ids == (3,)
    assert history[2].events[0].current_ids == (4, 5)

    with pytest.raises(RuntimeError, match="origin"):
        verify_cloud_history(history[1:], split.after)


def test_forged_events(factory, monkeypatch):
    bundle = factory()
    owner = setup(bundle)
    advance(bundle, 21)
    prior = owner.read_cloud_history()

    original = spatial.advance_cloud_topology

    def forged(before, density):
        return replace(original(before, density), events=())

    monkeypatch.setattr(spatial, "advance_cloud_topology", forged)

    fail_step(bundle, owner, "Cloud history event mismatch")

    assert owner._cloud_history is prior
    assert bundle[1].world[KEY] is prior


def test_forged_identity(factory, monkeypatch):
    bundle = factory()
    owner = setup(bundle)
    advance(bundle, 21)
    prior = owner.read_cloud_history()

    original = spatial.advance_cloud_topology

    def forged(before, density):
        transition = original(before, density)
        state = transition.after
        cloud, = state.active

        wrong = replace(
            state,
            active=(replace(cloud, cloud_id=2),),
            next_cloud_id=3,
        )

        return replace(transition, after=wrong)

    monkeypatch.setattr(spatial, "advance_cloud_topology", forged)

    fail_step(bundle, owner, "Cloud history identity mismatch")

    assert owner._cloud_history is prior
    assert bundle[1].world[KEY] is prior


@pytest.mark.parametrize("remove", (False, True))
def test_projection_corruption(factory, monkeypatch, remove):
    bundle = factory()
    owner = setup(bundle)
    advance(bundle, 21)

    session, universe = bundle[:2]
    reference = session.reference_tick

    if remove:
        monkeypatch.delitem(universe.world, KEY)
    else:
        monkeypatch.setitem(universe.world, KEY, ())

    with pytest.raises(RuntimeError, match="Cloud history projection"):
        session.step()

    assert session.failure is not None
    assert session.reference_tick == reference


def test_orphan_history(factory, monkeypatch):
    bundle = factory()
    session, universe = bundle[:2]
    reference = session.reference_tick

    monkeypatch.setitem(universe.world, KEY, ())

    with pytest.raises(RuntimeError, match="spatial projection"):
        session.step()

    assert session.failure is not None
    assert session.reference_tick == reference


def test_first_history_rollback(factory, monkeypatch):
    bundle = factory()
    owner = setup(bundle)
    advance(bundle, 20)

    reached = inject_after_write(owner, monkeypatch, 21)

    fail_step(bundle, owner, "Injected post-write")

    assert reached == [True]
    assert owner._cloud_history == ()
    assert KEY not in bundle[1].world
    assert "spatial_clouds" not in bundle[1].world


def test_joint_history_rollback(factory, monkeypatch):
    bundle = factory()
    owner = setup(bundle)
    advance(bundle, 21)

    prior = owner.read_cloud_history()
    clouds = owner.read_clouds()
    partition = owner.read()
    original = type(owner)._verify
    reached = []

    def fail(self):
        universe = original(self)

        if self is owner and self._busy and self._last_tick == 22:
            assert universe.world[KEY] is self._cloud_history
            assert len(self._cloud_history) == 2
            assert self._cloud_history[-1].state is self._cloud_state
            reached.append(True)
            raise RuntimeError("Injected history publication failure.")

        return universe

    monkeypatch.setattr(type(owner), "_verify", fail)

    fail_step(bundle, owner, "Injected history publication")

    assert reached == [True]
    assert owner._cloud_history is prior
    assert bundle[1].world[KEY] is prior
    assert bundle[1].world["spatial_clouds"] is clouds
    assert bundle[1].world["spatial_matter"] is partition
