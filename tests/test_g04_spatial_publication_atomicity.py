import pytest
from dataclasses import replace

from test_g03_automatic_recombination import factory, advance
from test_g03_automatic_neutron_decay import prepare
from test_g04_automatic_spatial_evolution import enable

from genesis import canonical_spatial_matter as spatial


KEY = "spatial_matter"


def fail_step(bundle, owner, message):
    session, universe = bundle[:2]
    world = universe.world
    prior = owner.read()
    tick = owner._last_tick
    reference = session.reference_tick

    with pytest.raises(RuntimeError, match=message):
        session.step()

    assert session.failure is not None
    assert session.reference_tick == reference + 1
    assert universe.physics["time"].tick == tick + 1

    assert universe.world is world
    assert owner._state is prior
    assert owner._last_tick == tick
    assert not owner._busy
    assert not session._stepping
    assert session._g02_evolution_stage is None

    if prior is None:
        assert KEY not in world
    else:
        assert world[KEY] is prior
        prior.verify_conservation()

    with pytest.raises(RuntimeError):
        owner.read()

    with pytest.raises(RuntimeError, match="stopped"):
        session.step()


def test_missing_candidate(factory, monkeypatch):
    bundle = factory()
    owner = enable(bundle)
    advance(bundle, 20)

    monkeypatch.setattr(
        spatial, "distribute_spatial_matter",
        lambda *args: None,
    )

    fail_step(bundle, owner, "Invalid spatial candidate")


def test_foreign_candidate(factory, monkeypatch):
    bundle = factory()
    owner = enable(bundle)
    advance(bundle, 20)

    original = spatial.distribute_spatial_matter

    def forged(matter, layout):
        foreign = replace(
            matter, conditions=replace(matter.conditions)
        )
        return original(foreign, layout)

    monkeypatch.setattr(
        spatial, "distribute_spatial_matter", forged
    )

    fail_step(bundle, owner, "Invalid spatial candidate")


def test_wrong_layout(factory, monkeypatch):
    bundle = factory()
    owner = enable(bundle)
    advance(bundle, 20)

    original = spatial.distribute_spatial_matter

    monkeypatch.setattr(
        spatial, "distribute_spatial_matter",
        lambda matter, layout: original(
            matter, (((99, 0, 0), 1),)
        ),
    )

    fail_step(bundle, owner, "Invalid spatial candidate")


def inject_after_write(owner, monkeypatch, target_tick):
    cls = type(owner)
    original = cls._verify
    reached = []

    def fail(self):
        universe = original(self)

        if (
            self is owner
            and self._busy
            and self._last_tick == target_tick
        ):
            if self._state is not None:
                assert universe.world[KEY] is self._state
            else:
                assert KEY not in universe.world

            reached.append(True)
            raise RuntimeError("Injected post-write failure.")

        return universe

    monkeypatch.setattr(cls, "_verify", fail)
    return reached


def test_first_publication_rollback(factory, monkeypatch):
    bundle = factory()
    owner = enable(bundle)
    advance(bundle, 20)

    reached = inject_after_write(owner, monkeypatch, 21)
    fail_step(bundle, owner, "Injected post-write")
    assert reached == [True]


def test_decay_publication_rollback(factory, monkeypatch):
    bundle, decay = prepare(factory)
    owner = enable(bundle)
    advance(bundle, 21)

    prior = owner.read()
    reached = inject_after_write(owner, monkeypatch, 22)

    fail_step(bundle, owner, "Injected post-write")

    assert reached == [True]
    assert owner._state is prior
    assert prior.population.count_for("free_neutron") == 80
    assert decay.record.state.free_neutrons == 76


def test_empty_phase_rollback(factory, monkeypatch):
    bundle = factory()
    owner = enable(bundle)

    reached = inject_after_write(owner, monkeypatch, 1)
    fail_step(bundle, owner, "Injected post-write")
    assert reached == [True]
    assert owner._last_tick == 0


def test_distribution_failure(factory, monkeypatch):
    bundle = factory()
    owner = enable(bundle)
    advance(bundle, 20)

    def fail(*args):
        raise RuntimeError("Injected distribution failure.")

    monkeypatch.setattr(
        spatial, "distribute_spatial_matter", fail
    )

    fail_step(bundle, owner, "Injected distribution")


def test_decay_construction_failure(factory, monkeypatch):
    bundle, decay = prepare(factory)
    owner = enable(bundle)
    advance(bundle, 21)

    def fail(*args):
        raise RuntimeError("Injected decay failure.")

    monkeypatch.setattr(
        spatial, "advance_spatial_decay", fail
    )

    fail_step(bundle, owner, "Injected decay")


def test_reentrant_publication_rejected(factory, monkeypatch):
    bundle = factory()
    owner = enable(bundle)
    advance(bundle, 20)

    original = spatial.distribute_spatial_matter
    reached = []

    def distribute(matter, layout):
        with pytest.raises(RuntimeError, match="in progress"):
            owner._advance()

        reached.append(True)
        return original(matter, layout)

    monkeypatch.setattr(
        spatial, "distribute_spatial_matter", distribute
    )

    advance(bundle, 21)

    assert reached == [True]
    assert owner.read().population.total_nucleons == 1150
    assert bundle[0].failure is None
    assert not owner._busy
