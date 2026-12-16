"""Day 0 concurrent execution on existing universe clocks.

No independent simulation clock or duplicate domain objects.
Runtime receipts are universe-internal observations.
"""

import math
import random

from genesis.physical_continuation import (
    require_day0_continuation,
)

from dataclasses import dataclass

from genesis.day0_canonical_cats import (
    CanonicalCatFirstBarShift,
)

from idea_entities.prefysical_guardian_fire import (
    GuardianFireActivity,
    GuardianStockpilePolicy,
    active_stockpile_policy,
    guardian_activity,
)

from universe.local_time_schedule import (
    LocalTimeSchedule,
)

from universe.universe_tick_result_state import (
    UniverseTickPhaseCompletedResult,
    UniverseTickPhaseSkippedResult,
)


def require(condition, message):

    if not condition:
        raise RuntimeError(message)


def validate_probability(value):

    if (
        type(value) not in (int, float)
        or not math.isfinite(value)
        or not 0.0 <= value <= 1.0
    ):
        raise ValueError(
            "Probability must be finite and between zero and one."
        )


@dataclass(frozen=True, slots=True)
class Day0ConcurrentPolicy:

    bar_reference_interval: int

    vial_rotation_probability: float

    guardian_search_probability: float

    stockpile_policy: GuardianStockpilePolicy

    def __post_init__(self):

        if (
            type(self.bar_reference_interval) is not int
            or self.bar_reference_interval < 1
        ):
            raise ValueError(
                "Positive bar reference interval required."
            )

        validate_probability(
            self.vial_rotation_probability
        )

        validate_probability(
            self.guardian_search_probability
        )

        if type(self.stockpile_policy) is not GuardianStockpilePolicy:

            raise TypeError(
                "Typed GuardianStockpilePolicy required."
            )


@dataclass(frozen=True, slots=True)
class Day0ConcurrentReceipt:

    reference_tick: int

    universe_tick: int

    idea_advanced: bool

    bar_advanced: bool

    guardian_advanced: bool

    guardian_embers: bool

    guardian_resonance_rolls: int

    scheduled_vial_opportunity: bool

    scheduled_vial_rotation: bool


class Day0ConcurrentRun:

    def __init__(
        self,
        *,
        scene,
        policy,
        guardian_rng,
        vial_scheduler_rng,
        vial_roll_rng,
    ):

        if not isinstance(
            scene,
            CanonicalCatFirstBarShift,
        ):
            raise TypeError(
                "Canonical Day0 scene required."
            )

        if type(policy) is not Day0ConcurrentPolicy:

            raise TypeError(
                "Typed concurrent policy required."
            )

        generators = (
            guardian_rng,
            vial_scheduler_rng,
            vial_roll_rng,
            scene._birth_rng,
        )

        require(
            all(
                isinstance(rng, random.Random)
                for rng in generators
            )
            and len({
                id(rng)
                for rng in generators
            }) == 4,
            "Independent random generators required.",
        )

        self.scene = scene
        self.universe = scene.universe

        universe = self.universe

        require(
            getattr(
                universe,
                "_day0_concurrent_run",
                None,
            ) is None,
            "Concurrent Day0 runtime already installed.",
        )

        require(
            not universe._reference_tick_in_progress,
            "Cannot install during a reference step.",
        )

        self.bar = universe.meeting_place
        self.idea = universe.idea_universe

        self.fire = universe.idea_entities.eternal_fire

        self.die = scene.serpent_d20

        self.execution = scene.fire_story.serpent_execution

        self._policy = policy

        self.guardian_rng = guardian_rng

        self.vial_scheduler_rng = vial_scheduler_rng

        self.vial_roll_rng = vial_roll_rng

        self._history = []

        self._current = None
        self._pending = None

        self._failed_reference_tick = None

        self._bar_due = False
        self._bar_permit = False
        self._guardian_permit = False

        self._verify_bindings()

        origin = scene.fire_story.fire_origin

        active = active_stockpile_policy(origin)

        if active is not None:

            require(
                active == policy.stockpile_policy,
                "Existing stockpile policy must be preserved.",
            )

        else:

            require(
                guardian_activity(origin)
                is GuardianFireActivity.GUARDING,
                "Stockpile activation requires a present guardian.",
            )

        state = universe.local_time_schedule

        if state is None:
            state = LocalTimeSchedule()

        require(
            isinstance(state, LocalTimeSchedule),
            "Existing reference schedule required.",
        )

        # Activate the existing scheduler without
        # consuming any clock coordinate.
        universe._local_time_schedule = state

        self._last = self._coordinates()

        universe._day0_concurrent_run = self

    @property
    def policy(self):
        return self._policy

    @property
    def history(self):
        return tuple(self._history)

    @property
    def failed_reference_tick(self):
        return self._failed_reference_tick

    def _coordinates(self):

        universe = self.universe

        return (
            universe.local_time_schedule.reference_tick,
            universe.universe_tick,
            self.idea.tick_count,
            self.bar.tick_count,
            self.bar.bar_clock.tick_count,
        )

    def _verify_bindings(self):

        universe = self.universe

        scene = self.scene

        require_day0_continuation(
            universe,
            "Concurrent runtime requires verified physical origin.",
        )

        require(
            universe.meeting_place is self.bar
            and universe.idea_universe is self.idea
            and universe.idea_entities.eternal_fire is self.fire
            and universe.idea_entities.serpent_d20 is self.die,
            "Canonical concurrent runtime binding changed.",
        )

        require(
            self.execution is not None
            and universe._day0_serpent_execution is self.execution,
            "Original Serpent execution runtime required.",
        )

        self.execution.require_healthy()

        births = scene.canonical_cats

        births.check_healthy()

        require(
            births.garfield.phase == "ready",
            "Completed canonical bar opening required.",
        )

        births.verify_cat_d20(self.bar)

        require(
            self.bar.dice_vial is not None
            and self.bar.dice_vial.dice is self.die,
            "Original Serpent vial required.",
        )

        for name in ("serpent", "lilith"):

            actor = universe.world.get(name)

            require(
                actor is not None
                and actor.current_layer == "meeting_place"
                and sum(
                    item is actor
                    for item in self.bar.entities
                ) == 1,
                "Concurrent Day0 requires Serpent and Lilith in bar.",
            )

        require(
            scene.fire_guardian
            is universe.world.get(
                "pazuzu_masculine_principle"
            )
            and scene.fire_guardian.current_layer
            == "idea_universe",
            "Original guardian must remain in Idea Universe.",
        )

    def prepare(
        self,
        schedule,
        requested_bar_tick,
    ):

        require(
            self._failed_reference_tick is None,
            "Incomplete concurrent reference step: retry blocked.",
        )

        require(
            self._current is None,
            "Concurrent reference step already active.",
        )

        require(
            self._coordinates() == self._last,
            "Out-of-band concurrent clock change detected.",
        )

        self._verify_bindings()

        require(
            schedule.reference_tick == self._last[0] + 1,
            "Unexpected reference coordinate.",
        )

        bar_due = (
            requested_bar_tick
            or (
                schedule.reference_tick
                % self.policy.bar_reference_interval == 0
            )
        )

        self._public_before = self.die.public_state

        self._hidden_before = tuple(
            self.die._hidden_history
        )

        self._current = schedule
        self._bar_due = bar_due
        self._bar_permit = bar_due

        return bar_due

    def authorize_bar_tick(self, bar):

        require(
            bar is self.bar
            and self._current is not None
            and self.universe._reference_tick_in_progress
            and self._bar_permit,
            "Direct bar tick denied during concurrent run.",
        )

        # The existing scheduler may consume this
        # authorization exactly once.
        self._bar_permit = False

    def authorize_guardian_step(self, scene):

        require(
            scene is self.scene
            and self._current is not None
            and self.universe._reference_tick_in_progress
            and self._guardian_permit,
            "Direct guardian step denied during concurrent run.",
        )

        self._guardian_permit = False

    def _verify_phase(self, phases, name, due):

        matches = tuple(
            phase
            for phase in phases
            if phase.phase == name
        )

        require(
            len(matches) == 1,
            "Unexpected scheduler phase inventory: " + name,
        )

        phase = matches[0]

        require(
            phase.ok and phase.skipped is (not due),
            "Unexpected scheduler phase result: " + name,
        )

    def _phase(
        self,
        name,
        completed,
        reason,
    ):

        if completed:

            return UniverseTickPhaseCompletedResult(
                phase=name,
                source_component="day0_concurrent_run",
                source_operation="dispatch",
                result=None,
            )

        return UniverseTickPhaseSkippedResult(
            phase=name,
            source_component="day0_concurrent_run",
            reason=reason,
        )

    def run_due(
        self,
        schedule,
        phases,
        advance_bar,
    ):

        require(
            self._current is schedule
            and advance_bar is self._bar_due,
            "Concurrent phase admission mismatch.",
        )

        require(
            self._pending is None,
            "Concurrent phase already executed.",
        )

        require(
            all(phase.ok for phase in phases),
            "Existing scheduler phase failed.",
        )

        idea_due = schedule.idea_tick_due

        self._verify_phase(
            phases,
            "idea_universe",
            idea_due,
        )

        self._verify_phase(
            phases,
            "meeting_place",
            advance_bar,
        )

        expected_coordinates = (
            schedule.reference_tick,
            self._last[1] + 1,
            self._last[2] + int(idea_due),
            self._last[3] + int(advance_bar),
            self._last[4] + int(advance_bar),
        )

        require(
            self._coordinates() == expected_coordinates
            and not self._bar_permit,
            "Existing clock advance mismatch.",
        )

        require(
            self.die.public_state == self._public_before
            and tuple(self.die._hidden_history)
            == self._hidden_before,
            "Unexpected Serpent roll outside coordinated phases.",
        )

        self._verify_bindings()

        guardian_advanced = False

        hidden_before_guardian = len(
            self.die._hidden_history
        )

        # Embers do not stop the rest of the universe.
        # They only disable additional guardian fire steps.
        if (
            idea_due
            and self.fire.flame_state != "embers"
        ):

            self._guardian_permit = True

            try:

                self.scene.guardian_fire_step(
                    rng=self.guardian_rng,

                    search_success_probability=(
                        self.policy.guardian_search_probability
                    ),

                    stockpile_policy=(
                        self.policy.stockpile_policy
                    ),
                )

                require(
                    not self._guardian_permit,
                    "Guardian authorization was not consumed.",
                )

                guardian_advanced = True

            finally:

                self._guardian_permit = False

        guardian_rolls = (
            len(self.die._hidden_history)
            - hidden_before_guardian
        )

        require(
            guardian_rolls in (0, 1)
            and (
                guardian_advanced
                or guardian_rolls == 0
            ),
            "Unexpected guardian resonance roll count.",
        )

        rotated = False

        # No random chance is drawn on non-bar steps.
        if advance_bar:

            draw = self.vial_scheduler_rng.random()

            require(
                type(draw) in (int, float)
                and math.isfinite(draw)
                and 0.0 <= draw < 1.0,
                "Invalid vial scheduling draw.",
            )

            if draw < self.policy.vial_rotation_probability:

                before_rotation = len(
                    self.die._hidden_history
                )

                self.bar.advance_secret_dice_rotation(
                    rng=self.vial_roll_rng,
                )

                require(
                    len(self.die._hidden_history)
                    == before_rotation + 1,
                    "Expected one original secret Serpent roll.",
                )

                last = self.die.last_hidden_resolution

                require(
                    self.execution.execution_history[-1].roll_id
                    == last.roll_id,
                    "Scheduled secret roll was not executed.",
                )

                rotated = True

        require(
            self.die.public_state == self._public_before,
            "Autonomous secret rotation changed public die state.",
        )

        require(
            self._coordinates() == expected_coordinates,
            "Concurrent operation advanced an unrelated clock.",
        )

        self._verify_bindings()

        self._pending = Day0ConcurrentReceipt(
            reference_tick=schedule.reference_tick,

            universe_tick=self.universe.universe_tick,

            idea_advanced=idea_due,

            bar_advanced=advance_bar,

            guardian_advanced=guardian_advanced,

            guardian_embers=(
                self.fire.flame_state == "embers"
            ),

            guardian_resonance_rolls=guardian_rolls,

            scheduled_vial_opportunity=advance_bar,

            scheduled_vial_rotation=rotated,
        )

        return (
            self._phase(
                "day0_guardian_fire",
                guardian_advanced,
                (
                    "fire_reached_embers"
                    if self.fire.flame_state == "embers"
                    else "idea_clock_not_due"
                ),
            ),

            self._phase(
                "day0_vial_opportunity",
                advance_bar,
                "bar_clock_not_due",
            ),
        )

    def finish(self, schedule, report):

        require(
            self._current is schedule
            and self._pending is not None,
            "Concurrent reference completion missing.",
        )

        require(
            report.ok
            and report.tick == self._pending.universe_tick,
            "Existing scheduler completion failed.",
        )

        self._verify_bindings()

        self._history.append(self._pending)

        self._last = self._coordinates()

        self._current = None
        self._pending = None

        self._bar_due = False

    def fail(self):

        if self._current is not None:

            self._failed_reference_tick = (
                self._current.reference_tick
            )

        self._current = None
        self._pending = None

        self._bar_due = False
        self._bar_permit = False
        self._guardian_permit = False
