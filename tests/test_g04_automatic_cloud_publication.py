import pytest
from dataclasses import replace

from test_g03_automatic_recombination import factory, advance
from test_g03_automatic_neutron_decay import prepare
from test_g04_automatic_spatial_evolution import enable
from test_g04_automatic_matter_transport import configured
from test_g04_spatial_cloud_detection import policy
from test_g04_spatial_publication_atomicity import (
    fail_step, inject_after_write,
)

from genesis import canonical_spatial_matter as spatial

KEY = "spatial_clouds"


def setup(bundle, **changes):
    owner = configured(bundle)
    owner.enable_clouds(policy(**changes))
    return owner


def test_capability_exists():
    assert callable(spatial.CanonicalSpatialMatter.enable_clouds)


def test_opt_in(factory):
    bundle = factory()
    owner = configured(bundle)
    advance(bundle, 24)

    assert owner.cloud_policy is None
    assert owner.read_clouds() is None
    assert KEY not in bundle[1].world


def test_configuration(factory):
    bundle = factory()
    owner = configured(bundle)
    first = policy()

    assert owner.enable_clouds(first) is first
    assert owner.enable_clouds(policy()) is first

    with pytest.raises(ValueError, match="cannot be replaced"):
        owner.enable_clouds(policy(minimum_atoms=2))

    with pytest.raises(TypeError):
        owner.enable_clouds(object())


def test_requires_transport(factory):
    bundle = factory()
    owner = enable(bundle)

    with pytest.raises(RuntimeError, match="transport required"):
        owner.enable_clouds(policy())

    assert owner.cloud_policy is None


def test_late_activation(factory):
    bundle = factory()
    owner = configured(bundle)
    advance(bundle, 1)

    with pytest.raises(RuntimeError, match="physical zero"):
        owner.enable_clouds(policy())


def test_live_timeline(factory):
    bundle = factory()
    owner = setup(bundle)
    world = bundle[1].world

    advance(bundle, 20)
    assert owner.read_clouds() is None
    assert KEY not in world

    advance(bundle, 21)
    first = owner.read_clouds()
    cloud, = first.active

    assert first is world[KEY]
    assert first.density.partition is owner.read()
    assert first.created_ids == (1,)
    assert cloud.age_ticks == 0

    advance(bundle, 24)
    latest = owner.read_clouds()
    current, = latest.active

    assert latest is world[KEY]
    assert latest.density.partition is world["spatial_matter"]
    assert latest.physical_tick == 24
    assert current.cloud_id == cloud.cloud_id
    assert current.age_ticks == 3
    assert current.population.total_nucleons > cloud.population.total_nucleons
    assert first.physical_tick == 21
    assert cloud.age_ticks == 0
    assert owner.read().population.total_nucleons == 1150
    assert "cosmic_clouds" not in world


def test_empty_lifecycle(factory):
    bundle = factory()
    owner = setup(bundle, minimum_nucleons=1151)
    advance(bundle, 24)

    state = owner.read_clouds()

    assert state.active == ()
    assert state.next_cloud_id == 1
    assert state.physical_tick == 24
    assert state is bundle[1].world[KEY]


def test_decay_binding(factory):
    bundle, decay = prepare(factory)
    owner = setup(bundle)
    advance(bundle, 22)

    clouds = owner.read_clouds()
    partition = clouds.density.partition

    assert partition is owner.read()
    assert partition.matter.decay_record is decay.record
    assert partition.population.count_for("free_neutron") == 76
    assert partition.population.produced_antineutrinos == 4
    assert partition.population.total_nucleons == 1150

    clouds.verify()


@pytest.mark.parametrize("remove", (False, True))
def test_corrupt_projection(factory, monkeypatch, remove):
    bundle = factory()
    owner = setup(bundle)
    advance(bundle, 21)

    session, universe = bundle[:2]
    reference = session.reference_tick

    if remove:
        monkeypatch.delitem(universe.world, KEY)
    else:
        monkeypatch.setitem(universe.world, KEY, object())

    with pytest.raises(RuntimeError, match="Cloud projection"):
        session.step()

    assert session.failure is not None
    assert session.reference_tick == reference


def test_orphan_projection(factory, monkeypatch):
    bundle = factory()
    session, universe = bundle[:2]
    reference = session.reference_tick

    monkeypatch.setitem(universe.world, KEY, object())

    with pytest.raises(RuntimeError, match="spatial projection"):
        session.step()

    assert session.failure is not None
    assert session.reference_tick == reference


def test_transition_failure(factory, monkeypatch):
    bundle = factory()
    owner = setup(bundle)
    advance(bundle, 21)

    prior = owner.read_clouds()

    def fail(*args):
        raise RuntimeError("Injected cloud transition failure.")

    monkeypatch.setattr(spatial, "advance_cloud_topology", fail)

    fail_step(bundle, owner, "Injected cloud transition")

    assert owner._cloud_state is prior
    assert bundle[1].world[KEY] is prior


def test_foreign_candidate(factory, monkeypatch):
    bundle = factory()
    owner = setup(bundle)
    advance(bundle, 21)

    prior = owner.read_clouds()
    original = spatial.advance_cloud_topology

    def forged(before, density):
        return replace(original(before, density), after=prior)

    monkeypatch.setattr(spatial, "advance_cloud_topology", forged)

    fail_step(bundle, owner, "Invalid cloud state")

    assert owner._cloud_state is prior
    assert bundle[1].world[KEY] is prior


def test_first_publication_rollback(factory, monkeypatch):
    bundle = factory()
    owner = setup(bundle)
    advance(bundle, 20)

    reached = inject_after_write(owner, monkeypatch, 21)

    fail_step(bundle, owner, "Injected post-write")

    assert reached == [True]
    assert owner._cloud_state is None
    assert KEY not in bundle[1].world


def test_joint_publication_rollback(factory, monkeypatch):
    bundle, decay = prepare(factory)
    owner = setup(bundle)
    advance(bundle, 21)

    prior = owner.read_clouds()
    partition = owner.read()

    cls = type(owner)
    original = cls._verify
    reached = []

    def fail(self):
        universe = original(self)

        if self is owner and self._busy and self._last_tick == 22:
            assert universe.world[KEY] is self._cloud_state
            assert self._cloud_state.density.partition is self._state
            reached.append(True)
            raise RuntimeError("Injected joint publication failure.")

        return universe

    monkeypatch.setattr(cls, "_verify", fail)

    fail_step(bundle, owner, "Injected joint publication")

    assert reached == [True]
    assert owner._cloud_state is prior
    assert bundle[1].world[KEY] is prior
    assert bundle[1].world["spatial_matter"] is partition
    assert prior.density.partition is partition
