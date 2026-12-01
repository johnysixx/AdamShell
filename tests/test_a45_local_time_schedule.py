"""A45.2D1 exact clock cadence and routing contracts."""

from dataclasses import FrozenInstanceError

import pytest

from core.entity.entity import Entity
from multiverse import UniverseRegistry
from idea_universe import IdeaUniverse
from universe.universe import Universe

from universe.local_time_schedule import (
    LocalTimeSchedule,
    root_entity_tick_allowed,
    idea_entity_tick_allowed,
)


def make_world(label):
    root = Universe(
        universe_id="a45_schedule_" + label
    )

    root.universe_registry = UniverseRegistry()

    idea = IdeaUniverse(root)
    root.idea_universe = idea

    return root, idea


def test_01_exact_reference_clock_ratios():
    state = LocalTimeSchedule().advance(1000)

    assert state.reference_tick == 1000
    assert state.physical_ticks == 1000
    assert state.root_ticks == 500
    assert state.idea_ticks == 1


def test_02_due_tick_boundaries():
    zero = LocalTimeSchedule()

    assert not zero.physical_tick_due
    assert not zero.root_tick_due
    assert not zero.idea_tick_due

    one = zero.advance()

    assert one.physical_tick_due
    assert not one.root_tick_due
    assert not one.idea_tick_due

    two = one.advance()

    assert two.physical_tick_due
    assert two.root_tick_due
    assert not two.idea_tick_due

    last = LocalTimeSchedule(999)

    assert last.physical_tick_due
    assert not last.root_tick_due
    assert not last.idea_tick_due

    boundary = last.advance()

    assert boundary.physical_tick_due
    assert boundary.root_tick_due
    assert boundary.idea_tick_due


def test_03_incremental_cadence_equals_exact_totals():
    state = LocalTimeSchedule()

    physical = 0
    root = 0
    idea = 0

    for _ in range(3000):
        state = state.advance()

        physical += int(state.physical_tick_due)
        root += int(state.root_tick_due)
        idea += int(state.idea_tick_due)

    assert physical == state.physical_ticks == 3000
    assert root == state.root_ticks == 1500
    assert idea == state.idea_ticks == 3

    assert state == LocalTimeSchedule().advance(3000)


def test_04_clock_schedule_is_exact_and_immutable():
    initial = LocalTimeSchedule(999)
    later = initial.advance()

    assert initial.reference_tick == 999
    assert later.reference_tick == 1000

    with pytest.raises(FrozenInstanceError):
        initial.reference_tick = 0

    for invalid in (
        True, 1.0, "1", None
    ):
        with pytest.raises(TypeError):
            LocalTimeSchedule(invalid)

        with pytest.raises(TypeError):
            initial.advance(invalid)

    with pytest.raises(ValueError):
        LocalTimeSchedule(-1)

    with pytest.raises(ValueError):
        initial.advance(-1)

    assert not hasattr(initial, "__dict__")
    assert not hasattr(initial, "get")


def test_05_presence_not_origin_controls_dispatch():
    root, idea = make_world("presence")

    entity = Entity("OriginIndependent")
    root.add_entity(entity)

    entity.origin_layer = "idea_universe"
    entity.current_layer = "root_universe"

    assert root_entity_tick_allowed(entity)
    assert not idea_entity_tick_allowed(entity, root)

    root.tick_entities()

    assert entity.age == 1

    idea.add_entity(entity)

    assert not root_entity_tick_allowed(entity)
    assert idea_entity_tick_allowed(entity, root)

    idea.tick()

    assert entity.age == 2

    assert entity.universe is root


def test_06_duplicate_idea_membership_cannot_double_age():
    root, idea = make_world("duplicate")

    entity = Entity("DuplicateIdea")

    root.add_entity(entity)
    idea.add_entity(entity)

    # Legacy idea registration is not yet idempotent.
    # A clock must still dispatch the instance once.
    idea.add_entity(entity)

    idea.tick()

    assert entity.age == 1

    root.tick_entities()

    assert entity.age == 1

    idea.tick()

    assert entity.age == 2


def test_07_idea_only_entity_uses_local_clock():
    root, idea = make_world("idea_only")

    entity = Entity("IdeaOnly")

    idea.add_entity(entity)

    assert not any(
        item is entity
        for item in root.entities
    )

    assert idea_entity_tick_allowed(entity, root)

    idea.tick()

    assert entity.age == 1
    assert idea.tick_count == 1

    root.tick_entities()

    assert entity.age == 1


def test_08_failed_idea_tick_rolls_back_local_state(
    monkeypatch,
):
    root, idea = make_world("rollback")

    first = Entity("HealthyIdea")
    second = Entity("FailingIdea")

    for entity in (first, second):
        root.add_entity(entity)
        idea.add_entity(entity)

    before = (
        idea.tick_count,
        root.universe_tick,
        root.energy_pool,
        first.age,
        first.energy,
        second.age,
        second.energy,
    )

    def fail(universe):
        second.energy = 123.0
        universe.energy_pool = 0.0

        raise RuntimeError(
            "A45_INJECTED_IDEA_TICK_FAILURE"
        )

    with monkeypatch.context() as patch:
        patch.setattr(second, "react", fail)

        with pytest.raises(
            RuntimeError,
            match="A45_INJECTED_IDEA_TICK_FAILURE",
        ):
            idea.tick()

        assert (
            idea.tick_count,
            root.universe_tick,
            root.energy_pool,
            first.age,
            first.energy,
            second.age,
            second.energy,
        ) == before

        assert first.universe is root
        assert second.universe is root

        assert first.active
        assert second.active

    # Retry the same local tick.
    idea.tick()

    assert idea.tick_count == before[0] + 1
    assert first.age == before[3] + 1
    assert second.age == before[5] + 1
