"""Independent prefysical fire guardian.

No new die, physical location, clock or energy law.
The original fire history owns the guardian's activity.
"""

import math

from dataclasses import dataclass
from enum import Enum

from core.entity.social_entity import SocialEntity

from idea_entities.eternal_fire_objects import (
    EternalFireFuel,
)

from idea_entities.prefysical_fire_origin import (
    PrefysicalFireEvent,
)

from idea_entities.prefysical_fire_origin_state import (
    PrefysicalFireOriginState,
)


GUARDIAN = "pazuzu_masculine_principle"

DEPARTED = "prefysical_guardian_departed_for_fuel"
RETURNED = "prefysical_guardian_returned_from_search"


class GuardianFireActivity(Enum):

    GUARDING = "guarding_fire"
    SEARCHING = "searching_for_wood"


@dataclass(frozen=True, slots=True)
class GuardianFireStepResult:

    activity_before: GuardianFireActivity
    activity_after: GuardianFireActivity

    events: tuple[PrefysicalFireEvent, ...]

    search_attempted: bool
    wood_found: int
    fuel_exhausted: bool

    def to_dict(self):

        return {
            "activity_before": self.activity_before.value,
            "activity_after": self.activity_after.value,
            "events": [
                event.to_dict()
                for event in self.events
            ],
            "search_attempted": self.search_attempted,
            "wood_found": self.wood_found,
            "fuel_exhausted": self.fuel_exhausted,
        }


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def guardian_activity(origin):

    # Recover the current activity from actual canonical
    # events rather than creating a second state history.

    for event in reversed(origin.history):

        if event.name == DEPARTED:
            return GuardianFireActivity.SEARCHING

        if event.name == RETURNED:
            return GuardianFireActivity.GUARDING

    return GuardianFireActivity.GUARDING


def _guardian_event(origin, name, details):

    origin.logical_step += 1

    event = PrefysicalFireEvent(
        name=name,
        layer=origin.layer,
        logical_step=origin.logical_step,
        participants=(GUARDIAN,),
        details=details,
    )

    origin.record_event(event)

    return event


def _verify_presence(day0):

    universe = day0.universe
    ideas = day0.idea_entities
    origin = day0.fire_origin
    fire = origin.eternal_fire

    world = universe.world

    require(
        universe.idea_entities is ideas
        and ideas.prefysical_fire_origin is origin
        and ideas.eternal_fire is fire
        and origin.universe is universe,
        "Canonical fire context required.",
    )

    require(
        day0.eternal_fire_exists
        and origin.fire_significance_understood
        and origin.state is (
            PrefysicalFireOriginState
            .FIRE_GUARDED_FUEL_SEARCH_ACTIVE
        )
        and fire.guardian == GUARDIAN
        and origin.roles.fire_guardian == GUARDIAN,
        "Established guardian role required.",
    )

    require(
        any(
            event.name == "prefysical_first_fuel_return"
            for event in origin.history
        ),
        "First fuel return required.",
    )

    require(
        tuple(fire.fuel_seekers) == ("lilith", "serpent")
        and tuple(origin.roles.fuel_seekers)
        == ("lilith", "serpent"),
        "Canonical fuel seeker roles required.",
    )

    bar = universe.meeting_place
    idea_world = universe.idea_universe

    require(
        bar.universe is universe
        and idea_world.universe is universe,
        "Canonical story worlds required.",
    )

    guardian = world.get(GUARDIAN)

    require(
        isinstance(guardian, SocialEntity)
        and guardian.current_layer == "idea_universe"
        and sum(
            actor is guardian
            for actor in ideas.idea_entities
        ) == 1
        and sum(
            actor is guardian
            for actor in idea_world.entities
        ) == 1
        and not any(
            guest is guardian
            for guest in bar.entities
        ),
        "Pazuzu must remain in Idea Universe.",
    )

    actors = [guardian]

    for name in ("serpent", "lilith"):

        actor = world.get(name)

        require(
            isinstance(actor, SocialEntity)
            and actor.name == name
            and actor.current_layer == "meeting_place"
            and sum(
                guest is actor
                for guest in bar.entities
            ) == 1
            and sum(
                item is actor
                for item in ideas.idea_entities
            ) == 1,
            "Both original seekers must be in the bar.",
        )

        actors.append(actor)

    require(
        len({id(actor) for actor in actors}) == 3,
        "Guardian and seekers must be distinct.",
    )

    from genesis.physical_continuation import (
        require_day0_continuation,
    )

    require_day0_continuation(
        universe,
        "Guardian requires verified physical origin.",
    )


def guardian_fire_step(
    day0,
    *,
    rng,
    search_success_probability,
    stockpile_policy=None,
):

    """One explicit independent guardian cycle.

    The discovery probability is supplied by the caller.
    It is not a permanent law of the universe.
    """

    _verify_presence(day0)

    if (
        type(search_success_probability)
        not in (int, float)
        or not math.isfinite(search_success_probability)
        or not 0.0 <= search_success_probability <= 1.0
    ):
        raise ValueError(
            "Search probability must be between zero and one."
        )

    if not all(
        callable(getattr(rng, name, None))
        for name in ("random", "getstate", "setstate")
    ):
        raise TypeError(
            "Guardian search requires reversible RNG."
        )

    universe = day0.universe
    ideas = day0.idea_entities
    origin = day0.fire_origin
    fire = origin.eternal_fire

    old_fuel = fire.fuel

    if not all(
        math.isfinite(value) and value >= 0.0
        for value in (
            old_fuel.dry_grass,
            old_fuel.wood_sticks,
            old_fuel.total,
        )
    ):
        raise ValueError(
            "Invalid guardian fire fuel."
        )

    require(
        old_fuel.total > 0.0
        and fire.flame_state != "embers",
        "Ember recovery is not defined.",
    )

    world = universe.world
    projection = world.get("idea_entities")

    require(
        isinstance(projection, dict)
        and "eternal_fire" in projection,
        "Canonical Idea projection required.",
    )

    before = guardian_activity(origin)

    active_policy = active_stockpile_policy(origin)

    if stockpile_policy is not None:

        if type(stockpile_policy) is not GuardianStockpilePolicy:
            raise TypeError(
                "Typed guardian stockpile policy required."
            )

    if active_policy is not None:

        require(
            stockpile_policy == active_policy,
            "Active stockpile policy cannot be changed or bypassed.",
        )

    activate_stockpile = (
        stockpile_policy is not None
        and active_policy is None
    )

    if activate_stockpile:

        require(
            before is GuardianFireActivity.GUARDING,
            "Stockpile activation requires a present guardian.",
        )

    rng_state = rng.getstate()

    old_fuel_values = (
        old_fuel.dry_grass,
        old_fuel.wood_sticks,
        old_fuel.wood_added_by,
    )

    old_flame = fire.flame_state
    old_consumption = fire.fuel_consumed_last_step

    old_step = origin.logical_step
    old_origin_history = tuple(origin.history)
    old_day0_history = tuple(day0.history)

    old_fire_projection = projection["eternal_fire"]

    missing = object()

    old_alias = world.get(
        "idea_entities_state",
        missing,
    )

    events = []
    wood_found = 0
    search_attempted = False

    try:

        if activate_stockpile:

            events.append(_guardian_event(
                origin,
                STOCKPILE_STARTED,
                stockpile_policy.to_dict(),
            ))

        if before is GuardianFireActivity.GUARDING:

            # The guardian predicts from his own
            # observations, without future knowledge.
            stockpile = None

            if stockpile_policy is not None:

                transfer = _transfer_guardian_stockpile(
                    origin,
                    stockpile_policy,
                )

                if transfer is not None:
                    events.append(transfer)

                stockpile = guardian_stockpile_forecast(
                    origin
                )

            forecast = guardian_forecast(origin)

            should_depart = (
                forecast.should_depart
                if stockpile is None
                else (
                    stockpile.needs_replenishment
                    or (
                        fire.fuel.total > 0.0
                        and fire.fuel.dry_grass == 0.0
                        and fire.fuel.wood_sticks
                        < stockpile_policy.fire_target_wood
                    )
                )
            )

            if should_depart:

                events.append(_guardian_event(
                    origin,
                    DEPARTED,
                    {
                        "reason": (
                            "low_fuel"
                            if stockpile is None
                            else "stockpile_replenishment"
                        ),
                        "wood_remaining": (
                            fire.fuel.wood_sticks
                        ),
                        "fire_attended": False,
                        "forecast": forecast.to_dict(),
                        **(
                            {}
                            if stockpile is None
                            else {
                                "stockpile_forecast":
                                    stockpile.to_dict()
                            }
                        ),
                    },
                ))

            # Whether guarding or departing, fire burns
            # exactly once during this logical step.

            events.append(origin.advance_fire())

        else:

            # Pazuzu is still away. No automatic fuel
            # delivery and no use of Serpent's die.

            events.append(origin.advance_fire())

            if fire.flame_state != "embers":

                search_attempted = True

                opportunities = (
                    1
                    if stockpile_policy is None
                    else stockpile_policy.search_opportunities
                )

                for _ in range(opportunities):

                    draw = rng.random()

                    if not (
                        type(draw) in (int, float)
                        and math.isfinite(draw)
                        and 0.0 <= draw < 1.0
                    ):
                        raise ValueError(
                            "Invalid guardian discovery draw."
                        )

                    wood_found += int(
                        draw < search_success_probability
                    )

                if wood_found and stockpile_policy is None:

                    current_fuel = fire.fuel

                    new_wood = (
                        current_fuel.wood_sticks + 1.0
                    )

                    if (
                        not math.isfinite(new_wood)
                        or new_wood
                        - current_fuel.wood_sticks
                        != 1.0
                    ):
                        raise ValueError(
                            "Unrepresentable fuel delivery."
                        )

                    fire.set_fuel(EternalFireFuel(
                        dry_grass=current_fuel.dry_grass,
                        wood_sticks=new_wood,
                        wood_added_by=GUARDIAN,
                    ))

                    fire.flame_state = "small"

                events.append(_guardian_event(
                    origin,
                    RETURNED,
                    {
                        "wood_found": wood_found,
                        "wood_added": (
                            wood_found
                            if stockpile_policy is None
                            else 0
                        ),
                        **(
                            {}
                            if stockpile_policy is None
                            else {
                                "wood_stored": wood_found
                            }
                        ),
                        "remaining_fuel": (
                            fire.fuel.to_dict()
                        ),
                        "fire_attended": True,
                    },
                ))

        # Publish exactly the new canonical events.
        # No notifications are sent to other worlds.

        require(
            tuple(origin.history)
            == old_origin_history + tuple(events),
            "Guardian event publication mismatch.",
        )

        result = GuardianFireStepResult(
            activity_before=before,
            activity_after=guardian_activity(origin),
            events=tuple(events),
            search_attempted=search_attempted,
            wood_found=wood_found,
            fuel_exhausted=(
                fire.flame_state == "embers"
            ),
        )

        day0.history.extend(events)

        # Refresh the existing Idea boundary, including
        # the canonical fire history and fuel state.

        ideas.write_to_world()

    except BaseException:

        (
            old_fuel.dry_grass,
            old_fuel.wood_sticks,
            old_fuel.wood_added_by,
        ) = old_fuel_values

        fire.set_fuel(old_fuel)

        fire.flame_state = old_flame

        fire._fuel_consumed_last_step = (
            old_consumption
        )

        origin.logical_step = old_step

        origin.history[:] = old_origin_history
        day0.history[:] = old_day0_history

        projection["eternal_fire"] = (
            old_fire_projection
        )

        world["idea_entities"] = projection

        if old_alias is missing:
            world.pop("idea_entities_state", None)

        else:
            world["idea_entities_state"] = old_alias

        rng.setstate(rng_state)

        raise

    return result



@dataclass(frozen=True, slots=True)
class GuardianFireForecast:
    """Experience-based estimate, not knowledge of the future."""

    completed_trips: int
    successful_trips: int
    failed_trips: int

    current_failure_streak: int
    longest_failure_streak: int
    longest_trip_steps: int

    remaining_burn_steps: int
    planned_attempts: int
    reserve_burn_steps: int

    departure_wood_threshold: float
    should_depart: bool

    @property
    def empirical_success_rate(self):

        if self.completed_trips == 0:
            return None

        return (
            self.successful_trips
            / self.completed_trips
        )

    def to_dict(self):

        return {
            "completed_trips": self.completed_trips,
            "successful_trips": self.successful_trips,
            "failed_trips": self.failed_trips,

            "current_failure_streak":
                self.current_failure_streak,

            "longest_failure_streak":
                self.longest_failure_streak,

            "longest_trip_steps":
                self.longest_trip_steps,

            "remaining_burn_steps":
                self.remaining_burn_steps,

            "planned_attempts":
                self.planned_attempts,

            "reserve_burn_steps":
                self.reserve_burn_steps,

            "departure_wood_threshold":
                self.departure_wood_threshold,

            "empirical_success_rate":
                self.empirical_success_rate,

            "should_depart":
                self.should_depart,
        }


def guardian_forecast(origin):
    """Read the guardian's own completed trips.

    No RNG, hidden dice results, new events or state mutation.
    The original fire history remains the source of truth.
    """

    from fractions import Fraction

    completed = 0
    successes = 0
    failures = 0

    streak = 0
    longest_streak = 0

    longest_trip = 0
    active_trip = False
    trip_steps = 0

    for event in origin.history:

        if event.name == DEPARTED:

            require(
                not active_trip,
                "Overlapping guardian trips.",
            )

            require(
                event.participants == (GUARDIAN,),
                "Invalid guardian departure identity.",
            )

            active_trip = True
            trip_steps = 0

        elif (
            active_trip
            and event.name
            == "prefysical_eternal_fire_consumes_fuel"
        ):

            trip_steps += 1

        elif event.name == RETURNED:

            require(
                active_trip and trip_steps > 0,
                "Guardian return without observed trip.",
            )

            require(
                event.participants == (GUARDIAN,),
                "Invalid guardian return identity.",
            )

            found = event.details["wood_found"]

            require(
                type(found) is int
                and found >= 0,
                "Invalid observed wood search result.",
            )

            completed += 1
            longest_trip = max(
                longest_trip,
                trip_steps,
            )

            if found:

                successes += 1
                streak = 0

            else:

                failures += 1
                streak += 1

                longest_streak = max(
                    longest_streak,
                    streak,
                )

            active_trip = False
            trip_steps = 0

    fire = origin.eternal_fire
    fuel = fire.fuel

    burn_step = origin.WOOD_CONSUMPTION_PER_STEP

    require(
        burn_step == 0.25,
        "Original fire consumption law changed.",
    )

    if not all(
        math.isfinite(value) and value >= 0.0
        for value in (
            fuel.dry_grass,
            fuel.wood_sticks,
            fuel.total,
        )
    ):
        raise ValueError(
            "Invalid fuel for guardian forecast."
        )

    remaining = (
        math.ceil(Fraction(fuel.dry_grass))
        + math.ceil(
            Fraction(fuel.wood_sticks)
            / Fraction(burn_step)
        )
    )

    if completed == 0:

        # Preserve the original first-trip behavior.
        planned_attempts = 1
        reserve_steps = 4

    else:

        # Remember the worst observed sequence.
        # Plan for at least one additional failed attempt
        # and a successful return, plus a safety margin.
        planned_attempts = longest_streak + 2

        reserve_steps = max(
            4,
            planned_attempts * longest_trip + 2,
        )

    threshold = (
        reserve_steps * burn_step
    )

    should_depart = (
        not active_trip
        and fire.flame_state != "embers"
        and fuel.dry_grass == 0.0
        and 0.0 < fuel.wood_sticks < threshold
    )

    return GuardianFireForecast(
        completed_trips=completed,
        successful_trips=successes,
        failed_trips=failures,

        current_failure_streak=streak,
        longest_failure_streak=longest_streak,
        longest_trip_steps=longest_trip,

        remaining_burn_steps=remaining,
        planned_attempts=planned_attempts,
        reserve_burn_steps=reserve_steps,

        departure_wood_threshold=threshold,
        should_depart=should_depart,
    )



STOCKPILE_STARTED = (
    "prefysical_guardian_stockpile_started"
)

STOCKPILE_TRANSFERRED = (
    "prefysical_guardian_stockpile_transferred"
)


@dataclass(frozen=True, slots=True)
class GuardianStockpilePolicy:

    search_opportunities: int
    fire_target_wood: float

    def __post_init__(self):

        if (
            type(self.search_opportunities) is not int
            or not 1 <= self.search_opportunities <= 32
        ):
            raise ValueError(
                "Invalid stockpile search opportunities."
            )

        if (
            type(self.fire_target_wood)
            not in (int, float)
            or not math.isfinite(self.fire_target_wood)
            or self.fire_target_wood < 0.75
        ):
            raise ValueError(
                "Invalid stockpile fire target."
            )

    def to_dict(self):

        return {
            "search_opportunities":
                self.search_opportunities,

            "fire_target_wood":
                self.fire_target_wood,
        }


@dataclass(frozen=True, slots=True)
class GuardianStockpileForecast:

    active: bool
    stored_wood: float

    total_wood_found: int
    total_wood_stored: int
    total_wood_transferred: float

    completed_trips: int

    average_wood_found: float | None

    learned_target_wood: float

    @property
    def needs_replenishment(self):

        return (
            self.stored_wood
            < self.learned_target_wood
        )

    def to_dict(self):

        return {
            "active": self.active,
            "stored_wood": self.stored_wood,

            "total_wood_found":
                self.total_wood_found,

            "total_wood_stored":
                self.total_wood_stored,

            "total_wood_transferred":
                self.total_wood_transferred,

            "completed_trips":
                self.completed_trips,

            "average_wood_found":
                self.average_wood_found,

            "learned_target_wood":
                self.learned_target_wood,

            "needs_replenishment":
                self.needs_replenishment,
        }


def active_stockpile_policy(origin):

    active = None

    for event in origin.history:

        if event.name != STOCKPILE_STARTED:
            continue

        require(
            active is None
            and event.participants == (GUARDIAN,),
            "Invalid stockpile activation history.",
        )

        active = GuardianStockpilePolicy(
            search_opportunities=(
                event.details["search_opportunities"]
            ),
            fire_target_wood=(
                event.details["fire_target_wood"]
            ),
        )

    return active


def guardian_stockpile_forecast(origin):

    """Derive resource inventory from canonical history."""

    from fractions import Fraction

    active = False

    stored = Fraction(0)
    transferred = Fraction(0)

    found_total = 0
    stored_total = 0

    forecast = guardian_forecast(origin)

    for event in origin.history:

        if event.name == STOCKPILE_STARTED:

            require(
                not active
                and event.participants == (GUARDIAN,),
                "Invalid stockpile activation history.",
            )

            active = True

        elif event.name == RETURNED:

            found = event.details["wood_found"]

            require(
                type(found) is int and found >= 0,
                "Invalid discovered wood quantity.",
            )

            found_total += found

            added_to_stockpile = (
                event.details.get("wood_stored", 0)
            )

            require(
                type(added_to_stockpile) is int
                and added_to_stockpile >= 0,
                "Invalid stored wood quantity.",
            )

            if active:

                require(
                    event.participants == (GUARDIAN,)
                    and added_to_stockpile == found
                    and event.details["wood_added"] == 0,
                    "Invalid stockpile delivery.",
                )

            else:

                require(
                    added_to_stockpile == 0,
                    "Wood stored before activation.",
                )

            stored += added_to_stockpile
            stored_total += added_to_stockpile

        elif event.name == STOCKPILE_TRANSFERRED:

            raw_amount = event.details["wood_transferred"]

            require(
                active
                and event.participants == (GUARDIAN,)
                and type(raw_amount) in (int, float)
                and math.isfinite(raw_amount),
                "Invalid stockpile transfer event.",
            )

            amount = Fraction(raw_amount)

            require(
                0 < amount <= stored,
                "Stockpile transfer exceeds inventory.",
            )

            stored -= amount
            transferred += amount

    require(
        stored >= 0
        and stored + transferred == stored_total,
        "Stockpile resource balance mismatch.",
    )

    average = None

    target = Fraction(
        forecast.departure_wood_threshold
    )

    if forecast.completed_trips:

        mean = Fraction(
            found_total,
            forecast.completed_trips,
        )

        average = float(mean)

        trip_burn = (
            Fraction(forecast.longest_trip_steps)
            * Fraction(origin.WOOD_CONSUMPTION_PER_STEP)
        )

        deficit = max(
            Fraction(0),
            trip_burn - mean,
        )

        target += Fraction(
            math.ceil(deficit * 4),
            4,
        )

    return GuardianStockpileForecast(
        active=active,

        stored_wood=float(stored),

        total_wood_found=found_total,
        total_wood_stored=stored_total,

        total_wood_transferred=float(transferred),

        completed_trips=forecast.completed_trips,

        average_wood_found=average,

        learned_target_wood=float(target),
    )


def _transfer_guardian_stockpile(origin, policy):

    """Move existing reserve wood into the original fire."""

    require(
        guardian_activity(origin)
        is GuardianFireActivity.GUARDING,
        "Guardian must be present to transfer wood.",
    )

    stock = guardian_stockpile_forecast(origin)

    require(
        stock.active,
        "Stockpile is not active.",
    )

    fire = origin.eternal_fire

    fuel = fire.fuel

    if fuel.dry_grass > 0.0:
        return None

    amount = min(
        stock.stored_wood,
        max(
            0.0,
            policy.fire_target_wood - fuel.wood_sticks,
        ),
    )

    if amount <= 0.0:
        return None

    new_wood = fuel.wood_sticks + amount

    require(
        math.isfinite(new_wood)
        and new_wood - fuel.wood_sticks == amount,
        "Unrepresentable stockpile transfer.",
    )

    fire.set_fuel(EternalFireFuel(
        dry_grass=fuel.dry_grass,
        wood_sticks=new_wood,
        wood_added_by=GUARDIAN,
    ))

    fire.flame_state = (
        "small"
        if new_wood >= 1.0
        else "small_weakening"
    )

    event = _guardian_event(
        origin,
        STOCKPILE_TRANSFERRED,
        {
            "wood_transferred": amount,

            "stockpile_before":
                stock.stored_wood,

            "stockpile_after":
                stock.stored_wood - amount,

            "burning_wood_before":
                fuel.wood_sticks,

            "burning_wood_after":
                new_wood,
        },
    )

    require(
        guardian_stockpile_forecast(origin).stored_wood
        == stock.stored_wood - amount,
        "Exact stockpile debit required.",
    )

    return event
