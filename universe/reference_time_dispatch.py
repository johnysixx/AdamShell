"""Reference-clock dispatch for actual universe phases.

The reference clock schedules local time. It does not
apply additional aging multipliers.

Universe.universe_tick remains the monotonic publication
sequence. LocalTimeSchedule describes the relative-clock
epoch started by the explicit reference-mode activation.

A failed phase retains existing scheduler error semantics:
its mutations are rolled back, its error is reported,
and the reference step is not replayed automatically.
"""

from core.entity.entity_presence_state import (
    LocalTimeAuthority,
)

from universe.local_time_schedule import (
    LocalTimeSchedule,
)

from universe.universe_tick_result_state import (
    UniverseTickPhaseSkippedResult,
    UniverseTickReport,
)


def advance_reference_tick(universe, *, advance_bar=False):

    from genesis.primordial_evolution_access import (
        require_reference_access,
    )

    require_reference_access(universe)

    if type(advance_bar) is not bool:
        raise TypeError(
            "advance_bar must be a boolean."
        )

    if universe._reference_tick_in_progress:
        raise RuntimeError(
            "Reference tick is already in progress."
        )

    state = universe._local_time_schedule

    if state is None:
        state = LocalTimeSchedule()

    if not isinstance(state, LocalTimeSchedule):
        raise TypeError(
            "Relative time requires LocalTimeSchedule."
        )

    schedule = state.advance()

    # Capture the physical lifecycle gate at the
    # start of this reference step.
    physical_started = bool(
        universe.physical_universe_started
    )

    concurrent = getattr(
        universe,
        "_day0_concurrent_run",
        None,
    )

    if concurrent is not None:

        advance_bar = concurrent.prepare(
            schedule,
            advance_bar,
        )

    universe._reference_tick_in_progress = True
    universe._local_time_schedule = schedule

    try:
        universe.universe_tick += 1

        report = _dispatch(
            universe,
            schedule,
            physical_started,
            advance_bar,
        )

        if concurrent is not None:

            concurrent.finish(
                schedule,
                report,
            )

        return report

    except BaseException:

        if concurrent is not None:
            concurrent.fail()

        raise

    finally:
        # Keep the reference coordinate consumed even
        # if a protected phase reports a simulation error.
        universe._local_time_schedule = schedule
        universe._reference_tick_in_progress = False


def _dispatch(
    universe,
    schedule,
    physical_started,
    advance_bar,
):
    from genesis.primordial_evolution_access import (
        require_physical_clock_access,
    )

    require_physical_clock_access(universe)

    phases = []

    # Store object references as well as identity keys.
    # This prevents id reuse after an entity is removed.
    dispatched = {}

    root_due = schedule.root_tick_due
    idea_due = schedule.idea_tick_due
    physical_due = (
        schedule.physical_tick_due
        and physical_started
    )

    def skip(phase, component, reason):
        phases.append(
            UniverseTickPhaseSkippedResult(
                phase=phase,
                source_component=component,
                reason=reason,
            )
        )

    def optional(
        phase,
        component,
        target,
        due,
        reason="local_clock_not_due",
    ):
        if not due:
            skip(phase, component, reason)
            return

        phases.append(
            universe._run_optional_tick(
                phase=phase,
                target=target,
                source_component=component,
            )
        )

    def operation(
        phase,
        component,
        name,
        callback,
        due=True,
        reason="local_clock_not_due",
        kwargs=None,
    ):
        if not due:
            skip(phase, component, reason)
            return

        phases.append(
            universe._run_tick_operation(
                phase=phase,
                operation=callback,
                source_component=component,
                source_operation=name,
                kwargs=kwargs,
            )
        )

    optional(
        "layers",
        "layers",
        getattr(universe, "layers", None),
        root_due,
    )

    idea = getattr(
        universe, "idea_universe", None
    )

    if idea_due:
        # Import lazily to avoid introducing a module
        # initialization dependency between universes.
        from idea_universe import IdeaUniverse

        tick = getattr(idea, "tick", None)

        if (
            getattr(tick, "__func__", None)
            is IdeaUniverse.tick
        ):
            operation(
                "idea_universe",
                "idea_universe",
                "tick",
                tick,
                kwargs={
                    "_dispatched": dispatched,
                },
            )

        else:
            optional(
                "idea_universe",
                "idea_universe",
                idea,
                True,
            )

    else:
        skip(
            "idea_universe",
            "idea_universe",
            "local_clock_not_due",
        )

    operation(
        "aroma",
        "universe",
        "tick_aroma_residues",
        universe._tick_aroma_residues,
        root_due,
    )

    operation(
        "spacetime",
        "universe",
        "tick_spacetime",
        universe.tick_spacetime,
        physical_due,
        reason="physical_universe_not_started",
    )

    operation(
        "quantum",
        "universe",
        "tick_quantum",
        universe.tick_quantum,
        root_due,
    )

    # Before the Big Bang, update_physics is also the
    # existing symbolic Root energy/entropy operation.
    # Preserve that operation on the Root cadence.
    physics_due = (
        physical_due
        if physical_started
        else root_due
    )

    operation(
        "physics",
        "universe",
        "update_physics",
        universe.update_physics,
        physics_due,
    )

    operation(
        "biology",
        "life_cycle_system",
        "tick_day",
        universe.life_cycle_system.tick_day,
        physical_due,
        reason="physical_universe_not_started",
    )

    if physical_due:
        results = universe.tick_entities(
            _local_authority=(
                LocalTimeAuthority.PHYSICAL_UNIVERSE
            ),
            _dispatched=dispatched,
        )

        if results:
            phases.extend(results)

        else:
            skip(
                "physical_entities",
                "universe",
                "no_eligible_entities",
            )

    else:
        skip(
            "physical_entities",
            "universe",
            "physical_universe_not_started",
        )

    if root_due:
        phases.extend(
            universe.tick_entities(
                _local_authority=(
                    LocalTimeAuthority.ROOT_UNIVERSE
                ),
                _dispatched=dispatched,
            )
        )

    else:
        skip(
            "entities",
            "universe",
            "local_clock_not_due",
        )

    # Existing cat behavior remains on a compatibility
    # cadence. Individual cat lifecycle migration is
    # outside this scheduler implementation.
    optional(
        "cats",
        "cats",
        getattr(universe, "cats_layer", None),
        root_due,
    )

    optional(
        "meeting_place",
        "meeting_place",
        getattr(universe, "meeting_place", None),
        advance_bar,
        reason="independent_bar_clock_not_requested",
    )

    concurrent = getattr(
        universe,
        "_day0_concurrent_run",
        None,
    )

    if concurrent is not None:

        phases.extend(
            concurrent.run_due(
                schedule,
                phases,
                advance_bar,
            )
        )

    operation(
        "statistics",
        "cronenberg_population_statistics",
        "record_snapshot",
        universe.cronenberg_population_statistics.record_snapshot,
        root_due,
    )

    # History retains its existing unique publication
    # coordinate even when the Root clock is not due.
    operation(
        "history",
        "universe",
        "record_universe_state",
        universe.record_universe_state,
    )

    return UniverseTickReport(
        tick=universe.universe_tick,
        phases=tuple(phases),
        cronenberg_count=universe.cronenberg_count,
    )
