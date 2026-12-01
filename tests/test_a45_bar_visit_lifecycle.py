"""A45.3D integration of actual bar admission and settlement."""

from fractions import Fraction

import pytest

from core.entity.entity import Entity

from core.entity.entity_presence_state import (
    LocalTimeAuthority,
)

from idea_universe import IdeaUniverse

from meeting_place.meeting_place import MeetingPlace

from meeting_place.bar_visit_state import (
    BarGuestOrigin,
    BarTimeConversion,
    BarVisitStatus,
)

from meeting_place.bar_visit_lifecycle import (
    PENDING_RETURN_LOCATION,
)

from meeting_place.meeting_place_entry_state import (
    MeetingPlaceEntryDeniedResult,
)

from multiverse import UniverseRegistry

from universe.universe import Universe


def make_world(label, activate=True):

    root = Universe(
        universe_id="a45_bar_" + label
    )

    root.universe_registry = UniverseRegistry()

    idea = IdeaUniverse(root)
    root.idea_universe = idea

    root.start_big_bang()
    root.bind_spacetime()

    bar = MeetingPlace(root)

    if activate:
        for _ in range(3):
            assert root.tick_reference().ok

    return root, idea, bar


def guest_for(
    root,
    idea,
    origin="root_universe",
    source=None,
    name="serpent",
):
    guest = Entity(name)

    root.add_entity(guest)

    source = origin if source is None else source

    if source == "idea_universe":
        idea.add_entity(guest)

    guest.origin_layer = origin
    guest.current_layer = source
    guest.location = source

    return guest


def count_identity(bar, guest):
    return sum(
        entity is guest
        for entity in bar.entities
    )


def clocks(root, idea, bar):
    return (
        root.universe_tick,
        root.local_time_schedule,
        idea.tick_count,
        root.spacetime.time_axis.tick,
        bar.bar_clock.tick_count,
    )


def admit(bar, guest):
    return bar.add_entity(
        guest,
        time_conversion=BarTimeConversion(1),
    )


def test_01_actual_root_admission_captures_local_time():

    root, idea, bar = make_world("root")

    guest = guest_for(root, idea)

    before = clocks(
        root, idea, bar
    )

    visit = admit(bar, guest)

    assert visit.status is BarVisitStatus.OPEN
    assert visit.origin is BarGuestOrigin.ROOT

    assert visit.source_entry.universe_id == root.id
    assert visit.source_entry.layer is BarGuestOrigin.ROOT

    assert visit.source_entry.local_tick == 1
    assert root.universe_tick == 3

    assert visit.bar_entry_tick == 0
    assert count_identity(bar, guest) == 1

    assert guest.current_layer == "meeting_place"
    assert guest.location == "meeting_place"

    assert bar.bar_visits.current_visit(guest) is visit

    assert clocks(root, idea, bar) == before


def test_02_idea_incidental_membership_is_not_admission():

    root, idea, bar = make_world("idea")

    guest = guest_for(
        root,
        idea,
        origin="idea_universe",
    )

    assert count_identity(bar, guest) == 1

    assert bar.bar_visits.current_visit(
        guest
    ) is None

    assert guest.current_layer == "idea_universe"

    visit = admit(bar, guest)

    assert visit.source_entry.universe_id == (
        idea.universe_id
    )

    assert visit.source_entry.local_tick == (
        idea.tick_count
    )

    assert visit.origin is BarGuestOrigin.IDEA

    assert count_identity(bar, guest) == 1

    assert bar.bar_visits.visits == (visit,)


def test_03_physical_source_and_origin_are_independent():

    root, idea, bar = make_world("physical")

    guest = guest_for(
        root,
        idea,
        origin="idea_universe",
        source="physical_universe",
    )

    visit = bar.add_entity(
        guest,
        time_conversion=BarTimeConversion(
            Fraction(1, 2)
        ),
    )

    assert visit.origin is BarGuestOrigin.IDEA
    assert visit.tariff == 1

    assert visit.source_entry.layer is (
        BarGuestOrigin.PHYSICAL
    )

    assert visit.source_entry.local_tick == 3

    for _ in range(4):
        bar.tick()

    settled = bar.settle_guest_departure(
        guest,
        visit_id=visit.visit_id,
    )

    assert settled.settlement.time_cost == 2

    assert (
        settled.settlement.return_coordinate.local_tick
        == 5
    )


def test_04_duplicate_admission_preserves_original_account():

    root, idea, bar = make_world("duplicate")
    guest = guest_for(root, idea)

    first = admit(bar, guest)

    before_history = list(
        bar.guest_visit_history[guest.name]
    )

    bar.tick()

    assert admit(bar, guest) is first

    # Legacy call cannot bypass an active account.
    assert bar.add_entity(guest) is first

    assert count_identity(bar, guest) == 1

    assert bar.guest_visit_history[
        guest.name
    ] == before_history

    assert first.bar_entry_tick == 0

    with pytest.raises(
        RuntimeError,
        match="cannot change conversion",
    ):
        bar.add_entity(
            guest,
            time_conversion=BarTimeConversion(2),
        )


def test_05_denied_admission_creates_no_account():

    root, idea, bar = make_world("denied")

    guest = guest_for(root, idea)

    before = (
        guest.current_layer,
        guest.location,
        guest.age,
    )

    bar.bar_banned_humans.add(
        guest.name
    )

    denied = admit(bar, guest)

    assert isinstance(
        denied,
        MeetingPlaceEntryDeniedResult,
    )

    assert denied.reason == "bar_entry_banned"

    assert bar.bar_visits.visits == ()
    assert count_identity(bar, guest) == 0

    assert (
        guest.current_layer,
        guest.location,
        guest.age,
    ) == before


def test_06_late_admission_failure_rolls_back_and_retries(
    monkeypatch,
):

    root, idea, bar = make_world("rollback_entry")
    guest = guest_for(root, idea)

    entities = bar.entities
    events = bar.events
    history = bar.guest_visit_history
    registry = bar.bar_visits

    world_entities_before = (
        root.world["meeting_place"]["entities"]
    )

    initial_entities = tuple(entities)
    initial_events = tuple(events)

    initial_history = {
        name: tuple(visits)
        for name, visits in history.items()
    }

    initial_guest = dict(vars(guest))

    def fail(*args, **kwargs):

        assert registry.current_visit(
            guest
        ) is not None

        assert count_identity(bar, guest) == 1

        raise RuntimeError(
            "A45_ACCOUNTED_ENTRY_FAILURE"
        )

    with monkeypatch.context() as patch:
        patch.setattr(
            bar.bartender,
            "guest_arrives",
            fail,
        )

        with pytest.raises(
            RuntimeError,
            match="A45_ACCOUNTED_ENTRY_FAILURE",
        ):
            admit(bar, guest)

        assert bar.entities is entities
        assert bar.events is events
        assert bar.guest_visit_history is history
        assert bar.bar_visits is registry

        assert tuple(entities) == initial_entities
        assert tuple(events) == initial_events

        assert {
            name: tuple(visits)
            for name, visits in history.items()
        } == initial_history

        assert registry.visits == ()

        assert (
            root.world["meeting_place"]["entities"]
            is world_entities_before
        )

        assert dict(vars(guest)) == initial_guest

        assert not bar._visit_transition_in_progress

    retried = admit(bar, guest)

    assert count_identity(bar, guest) == 1
    assert registry.visits == (retried,)


def test_07_normal_departure_settles_without_transport():

    root, idea, bar = make_world("departure")
    guest = guest_for(root, idea)

    visit = admit(bar, guest)

    for _ in range(4):
        bar.tick()

    before = clocks(
        root, idea, bar
    )

    age_before = guest.age
    energy_before = guest.energy

    settled = bar.settle_guest_departure(
        guest,
        visit_id=visit.visit_id,
    )

    assert settled.status is BarVisitStatus.SETTLED
    assert settled.settlement.elapsed_bar_ticks == 4
    assert settled.settlement.time_cost == 8

    assert settled.settlement.return_coordinate.local_tick == 9

    assert count_identity(bar, guest) == 0

    assert guest.current_layer == "meeting_place"
    assert guest.location == PENDING_RETURN_LOCATION

    assert guest.active
    assert guest.age == age_before
    assert guest.energy == energy_before

    assert guest.presence_state.time_authority is (
        LocalTimeAuthority.BAR_GUEST_FROZEN
    )

    assert clocks(root, idea, bar) == before

    assert bar.settle_guest_departure(
        guest,
        visit_id=visit.visit_id,
    ) is settled


def test_08_pending_return_does_not_age_or_reenter():

    root, idea, bar = make_world("pending")
    guest = guest_for(root, idea)

    visit = admit(bar, guest)

    bar.tick()

    settled = bar.settle_guest_departure(
        guest,
        visit_id=visit.visit_id,
    )

    before = (
        guest.age,
        guest.energy,
    )

    for _ in range(4):
        assert root.tick_reference().ok

    assert (
        guest.age,
        guest.energy,
    ) == before

    assert guest.location == PENDING_RETURN_LOCATION
    assert count_identity(bar, guest) == 0

    assert bar.bar_visits.current_visit(
        guest
    ) is settled

    with pytest.raises(
        RuntimeError,
        match="awaiting source-timeline return",
    ):
        admit(bar, guest)

    with pytest.raises(
        RuntimeError,
        match="awaiting source-timeline return",
    ):
        bar.add_entity(guest)


def test_09_direct_bouncer_ejection_closes_account():

    root, idea, bar = make_world("eject")
    guest = guest_for(root, idea)

    visit = admit(bar, guest)

    for _ in range(3):
        bar.tick()

    before = clocks(
        root, idea, bar
    )

    assert bar.bouncer.eject(guest) is True

    settled = bar.bar_visits.current_visit(
        guest
    )

    assert settled.visit_id == visit.visit_id

    assert settled.status is BarVisitStatus.SETTLED
    assert settled.settlement.time_cost == 6

    assert guest.state == "ejected"
    assert guest.location == PENDING_RETURN_LOCATION

    assert count_identity(bar, guest) == 0

    assert clocks(root, idea, bar) == before

    assert bar.bouncer.eject(guest) is True

    assert bar.bar_visits.current_visit(
        guest
    ) is settled


def test_10_failed_departure_rolls_back_settlement(
    monkeypatch,
):

    root, idea, bar = make_world("rollback_departure")
    guest = guest_for(root, idea)

    visit = admit(bar, guest)

    bar.tick()

    entities = bar.entities
    events = bar.events

    original_entities = tuple(entities)
    original_events = tuple(events)

    guest_before = dict(vars(guest))

    before = clocks(
        root, idea, bar
    )

    def fail(event):

        assert count_identity(bar, guest) == 0

        assert bar.bar_visits.current_visit(
            guest
        ).status is BarVisitStatus.SETTLED

        raise RuntimeError(
            "A45_ACCOUNTED_DEPARTURE_FAILURE"
        )

    with monkeypatch.context() as patch:
        patch.setattr(
            bar,
            "emit_event",
            fail,
        )

        with pytest.raises(
            RuntimeError,
            match="A45_ACCOUNTED_DEPARTURE_FAILURE",
        ):
            bar.bouncer.eject(guest)

        assert bar.entities is entities
        assert bar.events is events

        assert tuple(entities) == original_entities
        assert tuple(events) == original_events

        assert bar.bar_visits.current_visit(
            guest
        ) is visit

        assert visit.status is BarVisitStatus.OPEN
        assert dict(vars(guest)) == guest_before

        assert clocks(root, idea, bar) == before

    assert bar.bouncer.eject(guest) is True

    assert bar.bar_visits.current_visit(
        guest
    ).status is BarVisitStatus.SETTLED


def test_11_source_validation_rejects_unresolved_guests():

    root, idea, bar = make_world(
        "invalid_source",
        activate=False,
    )

    guest = guest_for(root, idea)

    with pytest.raises(
        RuntimeError,
        match="Reference clock",
    ):
        admit(bar, guest)

    assert root.tick_reference().ok

    guest.current_layer = "quantum_layer"

    with pytest.raises(
        ValueError,
        match="explicitly supported",
    ):
        admit(bar, guest)

    guest.current_layer = "root_universe"

    guest.origin_layer = "unknown_origin"

    with pytest.raises(
        ValueError,
        match="explicitly supported",
    ):
        admit(bar, guest)

    foreign = Entity("serpent")

    foreign.origin_layer = "root_universe"
    foreign.current_layer = "root_universe"

    with pytest.raises(
        ValueError,
        match="canonical source registration",
    ):
        admit(bar, foreign)

    assert bar.bar_visits.visits == ()

    assert count_identity(bar, guest) == 0


def test_12_equal_names_and_legacy_guests_remain_separate():

    root, idea, bar = make_world("separate")

    first = guest_for(root, idea)
    second = guest_for(root, idea)

    a = admit(bar, first)

    bar.tick()

    b = admit(bar, second)

    legacy = Entity("lilith")

    # Preserve the existing admission API for
    # entities outside the migrated accounting scope.
    bar.add_entity(legacy)

    assert bar.bar_visits.current_visit(
        legacy
    ) is None

    assert count_identity(bar, legacy) == 1

    assert a.guest_id != b.guest_id
    assert a.visit_id != b.visit_id

    bar.tick()

    settled_a = bar.settle_guest_departure(
        first,
        visit_id=a.visit_id,
    )

    assert settled_a.settlement.time_cost == 4

    assert bar.bar_visits.current_visit(
        second
    ) is b

    assert count_identity(bar, first) == 0
    assert count_identity(bar, second) == 1

    # Bouncer must retain legacy behavior for
    # an unaccounted guest even after hook activation.
    assert bar.bouncer.eject(legacy) is True
    assert legacy.state == "ejected"

    assert bar.bar_visits.current_visit(
        legacy
    ) is None


def test_13_native_source_universe_identifier_types():

    from meeting_place.bar_visit_state import (
        SourceTimeCoordinate,
    )

    numeric = SourceTimeCoordinate(
        universe_id=1,
        layer=BarGuestOrigin.IDEA,
        local_tick=10,
    )

    textual = SourceTimeCoordinate(
        universe_id="1",
        layer=BarGuestOrigin.IDEA,
        local_tick=10,
    )

    assert type(numeric.universe_id) is int
    assert type(textual.universe_id) is str

    assert numeric != textual

    shifted = numeric.shifted(5)

    assert type(shifted.universe_id) is int
    assert shifted.universe_id == 1
    assert shifted.local_tick == 15

    assert numeric.local_tick == 10

    for invalid in (
        True, False, 1.0, None, [], {}
    ):
        with pytest.raises(TypeError):
            SourceTimeCoordinate(
                universe_id=invalid,
                layer=BarGuestOrigin.IDEA,
                local_tick=10,
            )

    for invalid in (
        0, -1, "", " "
    ):
        with pytest.raises(ValueError):
            SourceTimeCoordinate(
                universe_id=invalid,
                layer=BarGuestOrigin.IDEA,
                local_tick=10,
            )

    # Verify an actual registered Idea Universe,
    # including preservation through settlement.
    root, idea, bar = make_world(
        "native_identifier"
    )

    guest = guest_for(
        root,
        idea,
        origin="idea_universe",
    )

    visit = admit(bar, guest)

    assert type(
        visit.source_entry.universe_id
    ) is type(idea.universe_id)

    assert (
        visit.source_entry.universe_id
        == idea.universe_id
    )

    bar.tick()

    settled = bar.settle_guest_departure(
        guest,
        visit_id=visit.visit_id,
    )

    target = settled.settlement.return_coordinate

    assert type(target.universe_id) is int
    assert target.universe_id == idea.universe_id

    assert target.local_tick == (
        visit.source_entry.local_tick + 1
    )

    assert settled.status is BarVisitStatus.SETTLED
