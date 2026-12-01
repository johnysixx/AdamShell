"""A45.2D2 actual multi-clock scheduler integration."""

import pytest

from core.entity.entity import Entity

from idea_universe import IdeaUniverse

from meeting_place.meeting_place import MeetingPlace

from multiverse import UniverseRegistry

from universe.local_time_schedule import (
    LocalTimeSchedule,
)

from universe.universe import Universe

from universe.universe_tick_result_state import (
    UniverseTickReport,
)


def make_world(label, physical=False, bar=False):
    root = Universe(
        universe_id="a45_reference_" + label
    )

    root.universe_registry = UniverseRegistry()

    idea = IdeaUniverse(root)
    root.idea_universe = idea

    if physical:
        root.start_big_bang()
        root.bind_spacetime()

    meeting = (
        MeetingPlace(root)
        if bar else None
    )

    return root, idea, meeting


def add_entity(root, idea, name, layer=None):
    entity = Entity(name)

    root.add_entity(entity)

    if layer == "idea_universe":
        idea.add_entity(entity)

    elif layer is not None:
        entity.current_layer = layer

    return entity


def assert_report(report):
    assert isinstance(report, UniverseTickReport)
    assert report.ok, tuple(report.errors)


def test_01_legacy_scheduler_unchanged_before_activation():
    root = Universe()
    entity = Entity("LegacyEntity")

    root.add_entity(entity)

    assert root.local_time_schedule is None

    report = root.tick()

    assert_report(report)

    assert entity.age == 1
    assert root.universe_tick == 1
    assert root.local_time_schedule is None

    assert len(root.universe_history) == 1


def test_02_actual_thousand_reference_steps():
    root, idea, _ = make_world(
        "full_ratio",
        physical=True,
    )

    physical_entity = add_entity(
        root, idea,
        "PhysicalEntity",
        "physical_universe",
    )

    root_entity = add_entity(
        root, idea,
        "RootEntity",
        "root_universe",
    )

    idea_entity = add_entity(
        root, idea,
        "IdeaEntity",
        "idea_universe",
    )

    assert root.local_time_schedule is None

    for reference_tick in range(1, 1001):
        report = root.tick_reference()

        assert_report(report)

        assert report.tick == reference_tick

        assert (
            physical_entity.age
            == reference_tick
        )

        assert (
            root_entity.age
            == reference_tick // 2
        )

        assert (
            idea_entity.age
            == reference_tick // 1000
        )

    schedule = root.local_time_schedule

    assert schedule.reference_tick == 1000
    assert schedule.physical_ticks == 1000
    assert schedule.root_ticks == 500
    assert schedule.idea_ticks == 1

    assert physical_entity.age == 1000
    assert root_entity.age == 500
    assert idea_entity.age == 1

    assert idea.tick_count == 1
    assert root.spacetime.time_axis.tick == 1000
    assert root.life_cycle_system.day == 1000

    assert len(root.universe_history) == 1000

    assert tuple(
        item.tick
        for item in root.universe_history
    ) == tuple(range(1, 1001))


def test_03_bar_clock_remains_independently_requested():
    root, idea, bar = make_world(
        "independent_bar",
        physical=True,
        bar=True,
    )

    guest = add_entity(
        root, idea,
        "serpent",
        "idea_universe",
    )

    bar.add_entity(guest)

    assert guest.current_layer == "meeting_place"

    clock_before = bar.bar_clock.tick_count
    age_before = guest.age
    energy_before = guest.energy

    assert_report(root.tick_reference())
    assert_report(root.tick())
    assert_report(root.tick_universe())

    assert bar.bar_clock.tick_count == clock_before
    assert guest.age == age_before
    assert guest.energy == energy_before

    assert_report(
        root.tick_reference(
            advance_bar=True
        )
    )

    assert (
        bar.bar_clock.tick_count
        == clock_before + 1
    )

    assert guest.age == age_before
    assert guest.active
    assert guest.universe is root

    assert root.local_time_schedule.reference_tick == 4


def test_04_physical_clock_respects_big_bang_gate():
    root, idea, _ = make_world(
        "physical_gate"
    )

    physical_entity = add_entity(
        root, idea,
        "PhysicalBeforeOrigin",
        "physical_universe",
    )

    root_entity = add_entity(
        root, idea,
        "RootBeforeOrigin",
    )

    assert_report(root.tick_reference())
    assert_report(root.tick_reference())

    assert physical_entity.age == 0
    assert root_entity.age == 1
    assert root.life_cycle_system.day == 0

    root.start_big_bang()
    root.bind_spacetime()

    assert_report(root.tick_reference())

    assert physical_entity.age == 1
    assert root_entity.age == 1
    assert root.life_cycle_system.day == 1
    assert root.spacetime.time_axis.tick == 1

    assert root.local_time_schedule.reference_tick == 3


def test_05_physical_to_root_transfer_cannot_double_tick(
    monkeypatch,
):
    root, idea, _ = make_world(
        "physical_to_root",
        physical=True,
    )

    entity = add_entity(
        root, idea,
        "MovingEntity",
        "physical_universe",
    )

    assert_report(root.tick_reference())
    assert entity.age == 1

    def change_presence(universe):
        entity.current_layer = "root_universe"

    monkeypatch.setattr(
        entity, "react", change_presence
    )

    # Both physical and Root clocks are due.
    assert_report(root.tick_reference())

    assert entity.current_layer == "root_universe"
    assert entity.age == 2

    assert_report(root.tick_reference())
    assert entity.age == 2

    assert_report(root.tick_reference())
    assert entity.age == 3


def test_06_idea_failure_rolls_back_and_reports_error(
    monkeypatch,
):
    root, idea, _ = make_world(
        "idea_failure",
        physical=True,
    )

    good = add_entity(
        root, idea,
        "GoodIdea",
        "idea_universe",
    )

    bad = add_entity(
        root, idea,
        "BadIdea",
        "idea_universe",
    )

    physical_entity = add_entity(
        root, idea,
        "HealthyPhysical",
        "physical_universe",
    )

    # Boundary fixture only. This does not claim that
    # 999 historical simulation steps were executed.
    root._local_time_schedule = LocalTimeSchedule(999)

    before = (
        idea.tick_count,
        good.age,
        good.energy,
        bad.age,
        bad.energy,
    )

    def fail(universe):
        bad.energy = 123.0

        raise RuntimeError(
            "A45_REFERENCE_IDEA_FAILURE"
        )

    with monkeypatch.context() as patch:
        patch.setattr(bad, "react", fail)

        report = root.tick_reference()

        assert not report.ok

        failures = [
            item
            for item in report.errors
            if item.phase == "idea_universe"
        ]

        assert len(failures) == 1

        assert (
            failures[0].error_message
            == "A45_REFERENCE_IDEA_FAILURE"
        )

        assert (
            idea.tick_count,
            good.age,
            good.energy,
            bad.age,
            bad.energy,
        ) == before

        assert physical_entity.age == 1

    assert root.local_time_schedule.reference_tick == 1000

    # A failed due phase is not immediately replayed
    # at a different reference coordinate.
    assert_report(root.tick_reference())

    assert idea.tick_count == before[0]
    assert good.age == before[1]
    assert bad.age == before[3]
    assert physical_entity.age == 2


def test_07_activation_preserves_publication_history():
    root = Universe()

    entity = Entity("ActivationEntity")
    root.add_entity(entity)

    assert_report(root.tick())
    assert_report(root.tick())

    assert entity.age == 2

    original_history = tuple(
        root.universe_history
    )

    assert_report(root.tick_reference())

    assert entity.age == 2
    assert root.universe_tick == 3

    assert root.local_time_schedule.reference_tick == 1

    assert_report(root.tick())

    assert entity.age == 3
    assert root.universe_tick == 4

    assert_report(root.tick_universe())

    assert entity.age == 3
    assert root.universe_tick == 5

    assert root.local_time_schedule.reference_tick == 3

    assert tuple(
        root.universe_history[:2]
    ) == original_history

    assert tuple(
        item.tick
        for item in root.universe_history
    ) == (1, 2, 3, 4, 5)


def test_08_invalid_and_reentrant_reference_ticks(
    monkeypatch,
):
    root, idea, _ = make_world(
        "reentrant",
        physical=True,
    )

    with pytest.raises(TypeError):
        root.tick_reference(advance_bar=1)

    assert root.local_time_schedule is None
    assert root.universe_tick == 0

    entity = add_entity(
        root, idea,
        "ReentrantPhysical",
        "physical_universe",
    )

    def reenter(universe):
        universe.tick_reference()

    monkeypatch.setattr(
        entity, "react", reenter
    )

    report = root.tick_reference()

    assert not report.ok

    assert any(
        item.error_message
        == "Reference tick is already in progress."
        for item in report.errors
    )

    assert root.local_time_schedule.reference_tick == 1
    assert root.universe_tick == 1
    assert entity.age == 0

    assert not root._reference_tick_in_progress


def test_09_idea_to_physical_transfer_ages_once(
    monkeypatch,
):
    root, idea, _ = make_world(
        "idea_to_physical",
        physical=True,
    )

    entity = add_entity(
        root, idea,
        "MovingIdea",
        "idea_universe",
    )

    # Boundary fixture; the full history ratio is
    # independently exercised by test_02.
    root._local_time_schedule = LocalTimeSchedule(999)

    def transfer(universe):
        entity.current_layer = "physical_universe"

    monkeypatch.setattr(
        entity, "react", transfer
    )

    assert_report(root.tick_reference())

    assert entity.current_layer == "physical_universe"
    assert entity.age == 1
    assert idea.tick_count == 1

    assert_report(root.tick_reference())

    assert entity.age == 2
    assert idea.tick_count == 1
