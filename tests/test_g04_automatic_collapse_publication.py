import pytest
from dataclasses import replace, FrozenInstanceError

from test_g03_automatic_recombination import factory, advance
from test_g04_automatic_spatial_evolution import enable
from test_g04_automatic_matter_transport import (
    configured, policy as transport_policy,
)
from test_g04_automatic_cloud_publication import setup
from test_g04_spatial_cloud_detection import policy as cloud_policy
from test_g04_spatial_cloud_collapse import rule
from test_g04_spatial_publication_atomicity import (
    fail_step, inject_after_write,
)

from genesis import canonical_spatial_matter as spatial

KEY = "spatial_cloud_collapse"


def activate(bundle, **changes):
    owner = setup(bundle, **changes)
    owner.enable_collapse(rule())
    return owner


def test_capability_exists():
    assert callable(spatial.CanonicalSpatialMatter.enable_collapse)


def test_opt_out(factory):
    bundle = factory()
    owner = setup(bundle)
    advance(bundle, 24)

    assert owner.read_collapse() is None
    assert owner.collapse_policy is None
    assert KEY not in bundle[1].world


def test_configuration(factory):
    bundle = factory()
    owner = setup(bundle)
    first = rule()

    assert owner.enable_collapse(first) is first
    assert owner.enable_collapse(rule()) is first

    with pytest.raises(ValueError, match="cannot be replaced"):
        owner.enable_collapse(rule(minimum_nucleons=200))

    with pytest.raises(TypeError):
        owner.enable_collapse(object())


def test_requires_clouds(factory):
    bundle = factory()
    owner = configured(bundle)

    with pytest.raises(RuntimeError, match="Automatic clouds"):
        owner.enable_collapse(rule())


def test_late_activation(factory):
    bundle = factory()
    owner = setup(bundle)
    advance(bundle, 1)

    with pytest.raises(RuntimeError, match="physical zero"):
        owner.enable_collapse(rule())


def test_gravity_binding(factory):
    bundle = factory()
    owner = setup(bundle)

    with pytest.raises(ValueError, match="gravity coupling"):
        owner.enable_collapse(rule(gravity_coupling=2))


def test_before_recombination(factory):
    bundle = factory()
    owner = activate(bundle)
    advance(bundle, 20)

    assert owner.read_collapse() is None
    assert KEY not in bundle[1].world


def test_unresolved(factory):
    bundle = factory()
    owner = activate(bundle)
    advance(bundle, 24)

    state = owner.read_collapse()
    assessment, = state.assessments

    assert state is bundle[1].world[KEY]
    assert state.history is owner.read_cloud_history()
    assert state.clouds is owner.read_clouds()
    assert state.eligible_ids == ()
    assert assessment.reason == "unresolved"
    assert state.physical_tick == 24

    with pytest.raises(FrozenInstanceError):
        state.assessments = ()


def test_empty(factory):
    bundle = factory()
    owner = activate(bundle, minimum_nucleons=1151)
    advance(bundle, 23)

    state = owner.read_collapse()

    assert state.assessments == ()
    assert state.eligible_ids == ()
    assert state.physical_tick == 23
    state.verify()


def test_live_candidate(factory):
    bundle = factory()

    layout = (
        ((0,0,0), 4),
        ((1,0,0), 5),
        *(( (i,0,0), 1) for i in (10,20,30,40,50)),
    )

    owner = enable(bundle, layout=layout)
    owner.enable_transport(transport_policy(max_particles=100))
    owner.enable_clouds(cloud_policy())
    owner.enable_collapse(rule())

    advance(bundle, 21)
    first = owner.read_collapse()

    assert first.eligible_ids == ()
    assert first.assessments[0].reason == "new_identity"

    advance(bundle, 22)
    tracking = owner.read_collapse()

    assert tracking.assessments[0].qualifying_ticks == 1
    assert tracking.eligible_ids == ()

    advance(bundle, 23)
    candidate = owner.read_collapse()

    assert candidate.eligible_ids == (1,)
    assert candidate.assessments[0].qualifying_ticks == 2
    assert candidate.assessments[0].eligible
    assert candidate.assessments[0].physical_tick == 23
    assert candidate.history is owner.read_cloud_history()
    assert candidate.clouds.density.partition is owner.read()
    assert owner.read().population.total_nucleons == 1150

    advance(bundle, 24)
    latest = owner.read_collapse()

    assert latest.eligible_ids == ()
    assert latest.assessments[0].reason == "unresolved"
    assert candidate.eligible_ids == (1,)
    assert "stars" not in bundle[1].world


@pytest.mark.parametrize("remove", (False, True))
def test_projection_corruption(factory, monkeypatch, remove):
    bundle = factory()
    owner = activate(bundle)
    advance(bundle, 21)

    session, universe = bundle[:2]
    reference = session.reference_tick

    if remove:
        monkeypatch.delitem(universe.world, KEY)
    else:
        monkeypatch.setitem(universe.world, KEY, object())

    with pytest.raises(RuntimeError, match="Collapse projection"):
        session.step()

    assert session.failure is not None
    assert session.reference_tick == reference


def test_orphan(factory, monkeypatch):
    bundle = factory()
    session, universe = bundle[:2]
    reference = session.reference_tick

    monkeypatch.setitem(universe.world, KEY, object())

    with pytest.raises(RuntimeError, match="spatial projection"):
        session.step()

    assert session.failure is not None
    assert session.reference_tick == reference


def test_forged_assessment(factory, monkeypatch):
    bundle = factory()
    owner = activate(bundle)
    advance(bundle, 21)

    prior = owner.read_collapse()
    original = spatial.build_cloud_collapse

    def forged(history, policy):
        state = original(history, policy)
        item, = state.assessments

        return replace(
            state,
            assessments=(replace(item, qualifying_ticks=999),),
        )

    monkeypatch.setattr(spatial, "build_cloud_collapse", forged)

    fail_step(bundle, owner, "Collapse assessment mismatch")

    assert owner._collapse_state is prior
    assert bundle[1].world[KEY] is prior


def test_first_rollback(factory, monkeypatch):
    bundle = factory()
    owner = activate(bundle)
    advance(bundle, 20)

    reached = inject_after_write(owner, monkeypatch, 21)
    fail_step(bundle, owner, "Injected post-write")

    assert reached == [True]
    assert owner._collapse_state is None

    for key in (
        KEY, "spatial_matter", "spatial_clouds",
        "spatial_cloud_history",
    ):
        assert key not in bundle[1].world


def test_joint_rollback(factory, monkeypatch):
    bundle = factory()
    owner = activate(bundle)
    advance(bundle, 21)

    world = bundle[1].world

    keys = (
        KEY, "spatial_matter", "spatial_clouds",
        "spatial_cloud_history",
    )

    prior = {key: world[key] for key in keys}

    reached = inject_after_write(owner, monkeypatch, 22)
    fail_step(bundle, owner, "Injected post-write")

    assert reached == [True]

    for key in keys:
        assert world[key] is prior[key]

    assert owner._collapse_state is prior[KEY]
