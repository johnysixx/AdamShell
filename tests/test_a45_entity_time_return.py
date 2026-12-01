"""A45.3E: actual individual time-coordinate return."""

from dataclasses import FrozenInstanceError
from fractions import Fraction
from uuid import uuid4

import pytest

from core.entity.entity import Entity

from core.entity.entity_time_position import (
    EntityTimePosition,
)

from core.entity.entity_presence_state import (
    LocalTimeAuthority,
)

from idea_universe import IdeaUniverse

from meeting_place.meeting_place import MeetingPlace

from meeting_place.bar_visit_state import (
    BarTimeConversion,
    BarVisitStatus,
)

from meeting_place.bar_visit_lifecycle import (
    PENDING_RETURN_LOCATION,
)

from multiverse import UniverseRegistry
from universe.universe import Universe


def make_world(label):

    root = Universe(
        universe_id="a45_return_" + label
    )

    root.universe_registry = UniverseRegistry()

    idea = IdeaUniverse(root)
    root.idea_universe = idea

    root.start_big_bang()
    root.bind_spacetime()

    bar = MeetingPlace(root)

    for _ in range(3):
        assert root.tick_reference().ok

    return root, idea, bar


def make_guest(
    root,
    idea,
    layer="root_universe",
    name="serpent",
):

    guest = Entity(name)
    root.add_entity(guest)

    if layer == "idea_universe":
        idea.add_entity(guest)

    guest.origin_layer = layer
    guest.current_layer = layer
    guest.location = layer

    return guest


def admit(bar, guest, conversion=1):

    return bar.add_entity(
        guest,
        time_conversion=BarTimeConversion(
            conversion
        ),
    )


def settle(bar, guest, visit, duration):

    for _ in range(duration):
        bar.tick()

    return bar.settle_guest_departure(
        guest,
        visit_id=visit.visit_id,
    )


def return_guest(bar, guest, visit):

    return bar.return_guest_to_source(
        guest,
        visit_id=visit.visit_id,
    )


def clocks(root, idea, bar):

    return (
        root.universe_tick,
        root.local_time_schedule,
        idea.tick_count,
        root.spacetime.time_axis.tick,
        bar.bar_clock.tick_count,
    )


def test_01_immutable_exact_individual_position():

    position = EntityTimePosition(
        universe_id=1,
        layer="idea_universe",
        local_tick=Fraction(3, 2),
    )

    assert position.advance().local_tick == (
        Fraction(5, 2)
    )

    assert position.local_tick == Fraction(3, 2)

    with pytest.raises(FrozenInstanceError):
        position.local_tick = 99

    with pytest.raises(TypeError):
        EntityTimePosition(
            universe_id=True,
            layer="idea_universe",
            local_tick=1,
        )

    with pytest.raises(TypeError):
        EntityTimePosition(
            universe_id=1,
            layer="idea_universe",
            local_tick=1.5,
        )

    with pytest.raises(ValueError):
        EntityTimePosition(
            universe_id=1,
            layer="meeting_place",
            local_tick=1,
        )

    with pytest.raises(ValueError):
        position.advance(-1)

    guest = Entity("guest")

    with pytest.raises(TypeError):
        guest.time_position = {
            "local_tick": 10
        }

    assert guest.time_position is None


def test_02_future_coordinate_return_is_immediate():

    root, idea, bar = make_world("future")
    guest = make_guest(root, idea)

    visit = admit(bar, guest)

    settled = settle(
        bar, guest, visit, 4
    )

    assert (
        settled.settlement.return_coordinate.local_tick
        == 9
    )

    before_clocks = clocks(
        root, idea, bar
    )

    before_age = guest.age
    before_energy = guest.energy

    assert root.local_time_schedule.root_ticks == 1

    returned = return_guest(
        bar, guest, visit
    )

    assert returned.status is BarVisitStatus.RETURNED

    assert guest.current_layer == "root_universe"
    assert guest.location == "root_universe"

    assert guest.time_position == EntityTimePosition(
        root.id,
        "root_universe",
        9,
    )

    assert guest.age == before_age
    assert guest.energy == before_energy

    assert clocks(root, idea, bar) == before_clocks

    assert not any(
        item is guest
        for item in bar.entities
    )

    assert bar.bar_visits.current_visit(
        guest
    ) is None


def test_03_earlier_coordinate_return_is_immediate():

    root, idea, bar = make_world("earlier")
    guest = make_guest(root, idea)

    visit = admit(bar, guest)

    settle(
        bar, guest, visit, 1
    )

    for _ in range(8):
        assert root.tick_reference().ok

    assert root.local_time_schedule.root_ticks == 5

    before = clocks(
        root, idea, bar
    )

    age_before = guest.age

    return_guest(bar, guest, visit)

    assert guest.time_position.local_tick == 3
    assert guest.age == age_before

    assert clocks(root, idea, bar) == before

    # Reference step 12: Root local tick is due.
    assert root.tick_reference().ok

    assert root.local_time_schedule.root_ticks == 6

    assert guest.time_position.local_tick == 4
    assert guest.age == age_before + 1


def test_04_two_guests_have_independent_time_positions():

    root, idea, bar = make_world("independent")

    first = make_guest(root, idea)
    second = make_guest(root, idea)

    a = admit(bar, first)

    bar.tick()
    bar.tick()

    b = admit(bar, second)

    bar.tick()
    bar.tick()

    bar.settle_guest_departure(
        first,
        visit_id=a.visit_id,
    )

    bar.settle_guest_departure(
        second,
        visit_id=b.visit_id,
    )

    return_guest(bar, first, a)
    return_guest(bar, second, b)

    assert first.time_position.local_tick == 9
    assert second.time_position.local_tick == 5

    assert root.tick_reference().ok

    assert first.time_position.local_tick == 10
    assert second.time_position.local_tick == 6

    assert first.age == 1
    assert second.age == 1


def test_05_reentry_uses_personal_position():

    root, idea, bar = make_world("reentry")
    guest = make_guest(root, idea)

    first = admit(bar, guest)

    settle(
        bar, guest, first, 4
    )

    return_guest(bar, guest, first)

    assert root.tick_reference().ok

    assert guest.time_position.local_tick == 10
    assert root.local_time_schedule.root_ticks == 2

    second = admit(bar, guest)

    assert second.source_entry.local_tick == 10

    assert second.visit_id != first.visit_id
    assert second.guest_id == first.guest_id

    assert guest.time_position is None

    settle(
        bar, guest, second, 2
    )

    return_guest(bar, guest, second)

    assert guest.time_position.local_tick == 14
    assert guest.age == 1


def test_06_idea_return_and_idea_local_tick():

    root, idea, bar = make_world("idea")

    guest = make_guest(
        root,
        idea,
        layer="idea_universe",
    )

    visit = admit(bar, guest)

    settle(
        bar, guest, visit, 4
    )

    returned = return_guest(
        bar, guest, visit
    )

    assert returned.status is BarVisitStatus.RETURNED

    position = guest.time_position

    assert type(position.universe_id) is int

    assert position.universe_id == idea.universe_id

    assert position.layer == "idea_universe"
    assert position.local_tick == 4

    assert guest.presence_state.time_authority is (
        LocalTimeAuthority.IDEA_UNIVERSE
    )

    assert guest.age == 0

    # Root cadence must not advance Idea guest.
    assert root.tick_reference().ok

    assert guest.time_position is position
    assert guest.age == 0

    idea.tick()

    assert guest.time_position.local_tick == 5
    assert guest.age == 1


def test_07_physical_fractional_return_and_local_tick():

    root, idea, bar = make_world("physical")

    guest = make_guest(
        root,
        idea,
        layer="physical_universe",
    )

    visit = admit(
        bar,
        guest,
        conversion=Fraction(1, 3),
    )

    settle(
        bar, guest, visit, 1
    )

    return_guest(bar, guest, visit)

    assert guest.time_position.local_tick == (
        Fraction(1009, 3)
    )

    assert guest.age == 0

    assert root.tick_reference().ok

    assert guest.time_position.local_tick == (
        Fraction(1012, 3)
    )

    assert guest.age == 1


def test_08_failed_return_rolls_back_and_retries(
    monkeypatch,
):

    root, idea, bar = make_world("rollback")
    guest = make_guest(root, idea)

    visit = admit(bar, guest)

    settled = settle(
        bar, guest, visit, 4
    )

    before = clocks(
        root, idea, bar
    )

    before_guest = dict(vars(guest))
    before_events = tuple(bar.events)

    def fail(event):

        assert guest.time_position.local_tick == 9

        assert (
            bar.bar_visits.visits_for(guest)[-1].status
            is BarVisitStatus.RETURNED
        )

        raise RuntimeError(
            "A45_INJECTED_RETURN_FAILURE"
        )

    with monkeypatch.context() as patch:

        patch.setattr(
            bar,
            "emit_event",
            fail,
        )

        with pytest.raises(
            RuntimeError,
            match="A45_INJECTED_RETURN_FAILURE",
        ):
            return_guest(
                bar, guest, visit
            )

        assert dict(vars(guest)) == before_guest

        assert tuple(bar.events) == before_events

        assert (
            bar.bar_visits.current_visit(guest)
            is settled
        )

        assert guest.time_position is None

        assert guest.location == (
            PENDING_RETURN_LOCATION
        )

        assert clocks(root, idea, bar) == before

        assert not bar._visit_transition_in_progress

    return_guest(bar, guest, visit)

    assert guest.time_position.local_tick == 9


def test_09_ejection_return_and_idempotent_retry():

    root, idea, bar = make_world("ejected")
    guest = make_guest(root, idea)

    visit = admit(bar, guest)

    bar.tick()

    assert bar.bouncer.eject(guest) is True

    assert guest.location == PENDING_RETURN_LOCATION

    returned = return_guest(
        bar, guest, visit
    )

    assert guest.time_position.local_tick == 3

    assert root.tick_reference().ok

    assert guest.time_position.local_tick == 4
    assert guest.age == 1

    # Repeating the transport result must not
    # reset the already advanced position.
    assert return_guest(
        bar, guest, visit
    ) is returned

    assert guest.time_position.local_tick == 4
    assert guest.age == 1


def test_10_unsettled_wrong_and_stale_return_rejected():

    root, idea, bar = make_world("stale")
    guest = make_guest(root, idea)

    first = admit(bar, guest)

    with pytest.raises(
        RuntimeError,
        match="settled before return",
    ):
        return_guest(bar, guest, first)

    with pytest.raises(KeyError):

        bar.return_guest_to_source(
            guest,
            visit_id=uuid4(),
        )

    settle(
        bar, guest, first, 1
    )

    return_guest(bar, guest, first)

    second = admit(bar, guest)

    with pytest.raises(
        KeyError,
        match="latest visit",
    ):
        return_guest(bar, guest, first)

    assert bar.bar_visits.current_visit(
        guest
    ) is second

    assert guest.time_position is None
    assert guest.location == "meeting_place"


def test_11_failed_reentry_restores_personal_coordinate(
    monkeypatch,
):

    root, idea, bar = make_world("failed_reentry")
    guest = make_guest(root, idea)

    first = admit(bar, guest)

    settle(
        bar, guest, first, 4
    )

    returned = return_guest(
        bar, guest, first
    )

    position = guest.time_position

    def fail(*args, **kwargs):

        assert guest.time_position is None

        raise RuntimeError(
            "A45_INJECTED_REENTRY_FAILURE"
        )

    with monkeypatch.context() as patch:

        patch.setattr(
            bar.bartender,
            "guest_arrives",
            fail,
        )

        with pytest.raises(
            RuntimeError,
            match="A45_INJECTED_REENTRY_FAILURE",
        ):
            admit(bar, guest)

        assert guest.time_position is position

        assert guest.current_layer == "root_universe"

        assert bar.bar_visits.visits_for(
            guest
        ) == (returned,)

        assert bar.bar_visits.current_visit(
            guest
        ) is None

    second = admit(bar, guest)

    assert second.source_entry.local_tick == 9


def test_12_source_identity_cannot_be_substituted():

    root, idea, bar = make_world("identity")

    guest = make_guest(
        root,
        idea,
        layer="idea_universe",
    )

    visit = admit(bar, guest)

    settled = settle(
        bar, guest, visit, 1
    )

    original_id = idea.universe_id

    idea.universe_id = original_id + 1

    before = clocks(
        root, idea, bar
    )

    try:
        with pytest.raises(
            ValueError,
            match="identity no longer matches",
        ):
            return_guest(
                bar, guest, visit
            )

        assert guest.time_position is None

        assert guest.location == (
            PENDING_RETURN_LOCATION
        )

        assert bar.bar_visits.current_visit(
            guest
        ) is settled

        assert clocks(root, idea, bar) == before

    finally:
        idea.universe_id = original_id

    return_guest(bar, guest, visit)

    assert guest.time_position.universe_id == original_id
    assert guest.time_position.local_tick == 1
