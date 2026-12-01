"""Atomic integration of accounted visits into MeetingPlace.

Only the already migrated base Entity tick protocol
is supported here.

Admission captures actual source presence before the
legacy successful-admission operation changes it.

Settlement removes the guest from the active bar
inventory, but retains frozen time authority while
the guest awaits actual source-timeline transport.

No transport, global clock advance, or history rewrite
is performed by this module.
"""

from core.entity.entity_time_position import (
    EntityTimePosition,
)

from meeting_place.bar_visit_state import (
    BarGuestOrigin,
    BarTimeConversion,
    BarVisitStatus,
    SourceTimeCoordinate,
)

from meeting_place.meeting_place_entry_state import (
    MeetingPlaceEntryDeniedResult,
)


PENDING_RETURN_LOCATION = "bar_return_pending"


def _identity_count(items, guest):
    return sum(
        item is guest
        for item in items
    )


def _transaction(bar, guest, operation):
    # Lazy import avoids adding an initialization
    # dependency to the existing Universe modules.
    from universe.universe_phase_transaction import (
        UniversePhaseTransaction,
    )

    if bar._visit_transition_in_progress:
        raise RuntimeError(
            "Bar visit transition already in progress."
        )

    bar._visit_transition_in_progress = True

    try:
        # The target includes the guest even if not
        # yet present in the bar's entity inventory.
        # Include the world mapping as a mutable root.
        return UniversePhaseTransaction.execute(
            bar.universe,
            "meeting_place",
            operation,
            target=(
                bar,
                guest,
                bar.universe.world,
            ),
        )

    finally:
        bar._visit_transition_in_progress = False


def _capture_source(bar, guest):
    from universe.local_time_schedule import (
        LocalTimeSchedule,
        uses_base_entity_tick,
    )

    universe = bar.universe

    if not uses_base_entity_tick(guest):
        raise TypeError(
            "Accounted admission requires "
            "the migrated base Entity tick protocol."
        )

    if bar._is_cat(guest):
        raise TypeError(
            "Cat-specific time accounting is not migrated."
        )

    if not guest.active:
        raise ValueError(
            "Inactive guest cannot enter."
        )

    if (
        getattr(guest, "universe", None)
        is not universe
        or _identity_count(
            universe.entities, guest
        ) != 1
    ):
        raise ValueError(
            "Guest requires canonical source registration."
        )

    if getattr(
        universe,
        "_reference_tick_in_progress",
        False,
    ):
        raise RuntimeError(
            "Accounted admission requires a stable "
            "reference-clock boundary."
        )

    schedule = universe.local_time_schedule

    if type(schedule) is not LocalTimeSchedule:
        raise RuntimeError(
            "Reference clock must be activated first."
        )

    try:
        origin = BarGuestOrigin(
            getattr(
                guest,
                "origin_layer",
                None,
            )
        )

        source_layer = BarGuestOrigin(
            getattr(
                guest,
                "current_layer",
                None,
            )
        )

    except ValueError as error:
        raise ValueError(
            "Guest origin and source presence "
            "must be explicitly supported."
        ) from error

    if source_layer is BarGuestOrigin.ROOT:

        # Root uses the scheduled local coordinate of
        # the current reference epoch, not the global
        # history/publication counter.
        universe_id = universe.id
        local_tick = schedule.root_ticks

    elif source_layer is BarGuestOrigin.IDEA:

        idea = getattr(
            universe,
            "idea_universe",
            None,
        )

        if (
            idea is None
            or getattr(
                idea,
                "universe",
                None,
            ) is not universe
            or _identity_count(
                idea.entities, guest
            ) < 1
        ):
            raise ValueError(
                "Idea source requires actual "
                "Idea Universe registration."
            )

        universe_id = idea.universe_id
        local_tick = idea.tick_count

    else:

        if (
            not universe.physical_universe_started
            or universe.spacetime is None
        ):
            raise RuntimeError(
                "Physical source has not started."
            )

        # Root and physical space currently share
        # the root runtime container. The layer
        # distinguishes their time authorities.
        universe_id = universe.id
        local_tick = universe.spacetime.time_axis.tick

    # A guest with an established individual position
    # arrives from that coordinate, not from the scheduler.
    position = guest.time_position

    if position is not None:

        if (
            type(position.universe_id) is not type(universe_id)
            or position.universe_id != universe_id
            or position.layer != source_layer.value
        ):
            raise ValueError(
                "Individual time position does not "
                "match the source universe."
            )

        local_tick = position.local_tick

    return (
        origin,
        SourceTimeCoordinate(
            universe_id=universe_id,
            layer=source_layer,
            local_tick=local_tick,
        ),
    )


def existing_accounted_visit(
    bar,
    guest,
    time_conversion,
):
    current = bar.bar_visits.current_visit(
        guest
    )

    if current is None:
        return None

    if current.status is not BarVisitStatus.OPEN:
        raise RuntimeError(
            "Guest is awaiting source-timeline return."
        )

    if (
        time_conversion is not None
        and current.conversion != time_conversion
    ):
        raise RuntimeError(
            "An open visit cannot change conversion."
        )

    if (
        getattr(
            guest,
            "current_layer",
            None,
        ) != "meeting_place"
        or getattr(
            guest,
            "location",
            None,
        ) != "meeting_place"
        or _identity_count(
            bar.entities, guest
        ) != 1
    ):
        raise RuntimeError(
            "Open visit has inconsistent guest presence."
        )

    # Repeated admission cannot reset the entry
    # coordinate, increase membership, or charge again.
    return current


def admit_accounted(
    bar,
    guest,
    time_conversion,
):
    if type(time_conversion) is not BarTimeConversion:
        raise TypeError(
            "Explicit BarTimeConversion required."
        )

    if bar._visit_transition_in_progress:
        raise RuntimeError(
            "Bar visit transition already in progress."
        )

    current = existing_accounted_visit(
        bar,
        guest,
        time_conversion,
    )

    if current is not None:
        return current

    origin, source = _capture_source(
        bar,
        guest,
    )

    entry_tick = bar.bar_clock.tick_count

    def operation():

        name = bar._get_entity_name(guest)

        if name in bar.bar_banned_humans:
            return MeetingPlaceEntryDeniedResult(
                entity=name,
                reason="bar_entry_banned",
            )

        if not bar.bouncer.can_enter(guest):
            return MeetingPlaceEntryDeniedResult(
                entity=name,
                reason="bouncer_denied",
            )

        visit = bar.bar_visits.open_visit(
            guest,
            origin=origin,
            source_entry=source,
            bar_entry_tick=entry_tick,
            conversion=time_conversion,
        )

        # IdeaUniverse historically creates incidental
        # bar-list membership before actual arrival.
        # Remove only references to this exact object.
        bar.entities[:] = [
            entity
            for entity in bar.entities
            if entity is not guest
        ]

        # Execute the existing actual admission path:
        # bartender, presence, events and visit history.
        # The source position is retained in the visit.
        # The guest is now outside that source time axis.
        guest.time_position = None

        bar._admit_entity(
            guest,
            name,
        )

        if (
            _identity_count(
                bar.entities,
                guest,
            ) != 1
            or guest.current_layer != "meeting_place"
            or guest.location != "meeting_place"
        ):
            raise RuntimeError(
                "Accounted admission did not establish "
                "canonical bar presence."
            )

        if bar.bar_clock.tick_count != entry_tick:
            raise RuntimeError(
                "Bar clock changed during admission."
            )

        # Activate accounting-aware ejection only
        # after an actual accounted guest exists.
        bar.bouncer._accounted_eject = (
            bar._eject_accounted_guest
        )

        return visit

    return _transaction(
        bar,
        guest,
        operation,
    )


def prepare_departure(
    bar,
    guest,
    *,
    visit_id,
    ejected=False,
):
    if bar._visit_transition_in_progress:
        raise RuntimeError(
            "Bar visit transition already in progress."
        )

    current = bar.bar_visits.current_visit(
        guest
    )

    if (
        current is None
        or current.visit_id != visit_id
    ):
        raise KeyError(
            "No matching unfinished visit."
        )

    if current.status is BarVisitStatus.SETTLED:

        if (
            guest.current_layer != "meeting_place"
            or guest.location != PENDING_RETURN_LOCATION
            or _identity_count(
                bar.entities, guest
            ) != 0
        ):
            raise RuntimeError(
                "Settled visit has inconsistent "
                "pending-return presence."
            )

        return current

    if (
        _identity_count(
            bar.entities, guest
        ) != 1
        or guest.current_layer != "meeting_place"
        or guest.location != "meeting_place"
    ):
        raise RuntimeError(
            "Guest is not canonically present in bar."
        )

    departure_tick = bar.bar_clock.tick_count

    def operation():

        settled = bar.bar_visits.settle_visit(
            guest,
            visit_id,
            departure_tick,
        )

        if ejected:
            if not bar.bouncer._eject_unaccounted(
                guest
            ):
                raise RuntimeError(
                    "Bouncer ejection failed."
                )

        bar.entities[:] = [
            entity
            for entity in bar.entities
            if entity is not guest
        ]

        # Keep the frozen-time authority until the
        # actual source-timeline transport succeeds.
        # This is not a new inhabited world.
        guest.current_layer = "meeting_place"
        guest.location = PENDING_RETURN_LOCATION

        bar.universe.world[
            "meeting_place"
        ]["entities"] = bar.entities

        bar.emit_event(
            f"{guest.name} visit settled; "
            "source return pending"
        )

        if (
            _identity_count(
                bar.entities, guest
            ) != 0
            or guest.location != PENDING_RETURN_LOCATION
            or bar.bar_clock.tick_count != departure_tick
        ):
            raise RuntimeError(
                "Departure preparation is inconsistent."
            )

        return settled

    return _transaction(
        bar,
        guest,
        operation,
    )


def eject_accounted(bar, guest):
    current = bar.bar_visits.current_visit(
        guest
    )

    if current is None:
        # None tells Bouncer.eject to preserve
        # its existing unaccounted behavior.
        return None

    prepare_departure(
        bar,
        guest,
        visit_id=current.visit_id,
        ejected=True,
    )

    return True


def return_to_source(
    bar,
    guest,
    *,
    visit_id,
):
    """Restore source presence at the guest's own coordinate.

    No comparison with current global time is performed.
    Neither a future nor an earlier coordinate is a reason
    to defer or refuse an otherwise valid return.

    The existing spatial position is not reconstructed.
    This is individual time-coordinate transport, not
    reconstruction of historical environmental state.
    """

    from uuid import UUID

    from universe.local_time_schedule import (
        LocalTimeSchedule,
        uses_base_entity_tick,
    )

    if type(visit_id) is not UUID:
        raise TypeError(
            "Visit identifier requires UUID."
        )

    if bar._visit_transition_in_progress:
        raise RuntimeError(
            "Bar visit transition already in progress."
        )

    visits = bar.bar_visits.visits_for(
        guest
    )

    if (
        not visits
        or visits[-1].visit_id != visit_id
    ):
        raise KeyError(
            "No matching latest visit."
        )

    visit = visits[-1]

    # Repeating the same successful return is a no-op.
    # It must never rewind a guest that has since aged.
    if visit.status is BarVisitStatus.RETURNED:
        return visit

    if visit.status is not BarVisitStatus.SETTLED:
        raise RuntimeError(
            "Visit must be settled before return."
        )

    universe = bar.universe

    if not uses_base_entity_tick(guest):
        raise TypeError(
            "Return requires migrated base Entity."
        )

    if (
        getattr(guest, "universe", None) is not universe
        or _identity_count(
            universe.entities, guest
        ) != 1
        or not guest.active
    ):
        raise ValueError(
            "Return requires canonical active guest."
        )

    if (
        guest.current_layer != "meeting_place"
        or guest.location != PENDING_RETURN_LOCATION
        or guest.time_position is not None
        or _identity_count(
            bar.entities, guest
        ) != 0
    ):
        raise RuntimeError(
            "Guest has inconsistent pending-return state."
        )

    if (
        getattr(
            universe,
            "_reference_tick_in_progress",
            False,
        )
        or type(universe.local_time_schedule)
        is not LocalTimeSchedule
    ):
        raise RuntimeError(
            "Return requires a stable reference boundary."
        )

    target = visit.settlement.return_coordinate

    if target.layer is BarGuestOrigin.IDEA:

        idea = getattr(
            universe,
            "idea_universe",
            None,
        )

        if (
            idea is None
            or idea.universe is not universe
            or _identity_count(
                idea.entities, guest
            ) < 1
        ):
            raise ValueError(
                "Original Idea source is unavailable."
            )

        actual_id = idea.universe_id

    else:

        actual_id = universe.id

        if target.layer is BarGuestOrigin.PHYSICAL:

            if (
                not universe.physical_universe_started
                or universe.spacetime is None
            ):
                raise ValueError(
                    "Original physical source is unavailable."
                )

    if (
        type(actual_id) is not type(target.universe_id)
        or actual_id != target.universe_id
    ):
        raise ValueError(
            "Source universe identity no longer matches."
        )

    position = EntityTimePosition(
        universe_id=target.universe_id,
        layer=target.layer.value,
        local_tick=target.local_tick,
    )

    age_before = guest.age
    energy_before = guest.energy
    spatial_before = guest.position

    def operation():

        # This is the actual individual relocation.
        # There is no global clock assignment.
        guest.current_layer = position.layer
        guest.location = position.layer
        guest.time_position = position

        returned = bar.bar_visits.record_return(
            guest,
            visit_id,
            target,
        )

        bar.emit_event(
            f"{guest.name} returned to "
            f"{position.layer} at local time "
            f"{position.local_tick}"
        )

        if (
            returned.status is not BarVisitStatus.RETURNED
            or bar.bar_visits.current_visit(guest)
            is not None
            or guest.current_layer != position.layer
            or guest.location != position.layer
            or guest.time_position != position
            or guest.age != age_before
            or guest.energy != energy_before
            or guest.position != spatial_before
            or _identity_count(
                bar.entities, guest
            ) != 0
        ):
            raise RuntimeError(
                "Individual return publication inconsistent."
            )

        return returned

    return _transaction(
        bar,
        guest,
        operation,
    )
