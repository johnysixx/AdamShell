"""Collect completed quantum clock events into bar entropy.

This opt-in policy starts at attachment, not at
historical bootstrap coordinates. It does not serve
drinks, transfer energy, or authorize physical origin.
"""

import random

from dataclasses import dataclass
from math import isfinite

from universe.quantum_tick_advanced_state import (
    UniverseQuantumTickAdvancedEvent,
)

from meeting_place.reservoir_event_state import (
    QuantumEntropyTickEvent,
)

from universe.pre_cosmic_rules import (
    QUANTUM_ENTROPY_TICK_MAX_UNITS,
)


@dataclass(frozen=True, slots=True)
class PreCosmicQuantumEntropyRecord:

    universe_id: str

    clock_event: UniverseQuantumTickAdvancedEvent

    entropy_event: QuantumEntropyTickEvent


class PreCosmicQuantumEntropyCollector:

    def __init__(self, universe):

        self._universe = universe

        self._bar = universe.meeting_place

        self._reservoir = self._bar.entropy_reservoir

        self._clock = universe.quantum_clock_events

        if not isinstance(self._clock, list):

            raise TypeError(
                "Quantum clock register must be a list."
            )

        previous_tick = 0

        for event in self._clock:

            if (
                not isinstance(
                    event,
                    UniverseQuantumTickAdvancedEvent,
                )
                or event.tick != previous_tick + 1
            ):

                raise ValueError(
                    "Invalid initial quantum clock history."
                )

            previous_tick = event.tick

        if (
            previous_tick
            != universe.quantum_state.tick_count
        ):

            raise ValueError(
                "Quantum clock history is incomplete."
            )

        self._cursor = len(self._clock)

        self._last = (
            self._clock[-1]
            if self._clock
            else None
        )

        self._last_tick = previous_tick

        self._records = ()

        # Independent reproducible policy RNG.
        # Never consume the global universe RNG.

        self._rng = random.Random(7)

        self._in_progress = False

    @property
    def records(self):

        return self._records

    def collect(self):

        universe = self._universe

        if getattr(
            universe,
            "pre_cosmic_quantum_entropy",
            None,
        ) is not self:

            raise RuntimeError(
                "Noncanonical entropy collector."
            )

        if self._in_progress:

            raise RuntimeError(
                "Entropy collection already in progress."
            )

        if getattr(
            universe,
            "_reference_tick_in_progress",
            False,
        ):

            raise RuntimeError(
                "Entropy requires a completed reference boundary."
            )

        if getattr(
            universe,
            "_g01_physical_origin_in_progress",
            False,
        ):

            raise RuntimeError(
                "Physical origin is in progress."
            )

        if universe.physical_universe_started:

            return ()

        bar = self._bar

        reservoir = self._reservoir

        clock = self._clock

        if (
            universe.meeting_place is not bar
            or bar.entropy_reservoir is not reservoir
            or universe.quantum_clock_events is not clock
        ):

            raise RuntimeError(
                "Canonical entropy binding changed."
            )

        if len(clock) < self._cursor:

            raise RuntimeError(
                "Quantum clock history was truncated."
            )

        if (
            self._cursor
            and clock[self._cursor - 1] is not self._last
        ):

            raise RuntimeError(
                "Previously collected clock event changed."
            )

        pending = tuple(clock[self._cursor:])

        last_tick = self._last_tick

        for event in pending:

            if (
                not isinstance(
                    event,
                    UniverseQuantumTickAdvancedEvent,
                )
                or event.tick != last_tick + 1
            ):

                raise ValueError(
                    "Invalid or repeated quantum clock event."
                )

            last_tick = event.tick

        if last_tick != universe.quantum_state.tick_count:

            raise RuntimeError(
                "Quantum clock and history disagree."
            )

        if not pending:

            return ()

        if (
            not isfinite(reservoir.entropy_units)
            or reservoir.entropy_units < 0.0
        ):

            raise ValueError(
                "Invalid entropy balance."
            )

        world = universe.world

        meeting = world["meeting_place"]

        before_world = world.copy()

        before_meeting = meeting.copy()

        before_balance = reservoir.entropy_units

        events = reservoir.events

        before_events = tuple(events)

        before_rng = self._rng.getstate()

        before_records = self._records

        before_cursor = self._cursor

        before_last = self._last

        before_tick = self._last_tick

        self._in_progress = True

        try:

            collected = []

            expected_balance = before_balance

            for clock_event in pending:

                entropy_event = reservoir.quantum_tick(
                    self._rng
                )

                if not isinstance(
                    entropy_event,
                    QuantumEntropyTickEvent,
                ):

                    raise TypeError(
                        "Unexpected quantum entropy event."
                    )

                amount = entropy_event.amount_units

                if (
                    not isfinite(amount)
                    or not 0.0 <= amount
                    <= QUANTUM_ENTROPY_TICK_MAX_UNITS
                ):

                    raise ValueError(
                        "Quantum entropy exceeds existing law."
                    )

                expected_balance += amount

                if (
                    entropy_event is not events[-1]
                    or entropy_event.total_entropy_units
                    != expected_balance
                    or reservoir.entropy_units
                    != expected_balance
                ):

                    raise RuntimeError(
                        "Quantum entropy publication mismatch."
                    )

                collected.append(
                    PreCosmicQuantumEntropyRecord(
                        universe_id=universe.id,
                        clock_event=clock_event,
                        entropy_event=entropy_event,
                    )
                )

            if len(events) != (
                len(before_events) + len(collected)
            ):

                raise RuntimeError(
                    "Unexpected entropy event count."
                )

            # Publish the completed collection once.

            bar.sync_reservoirs_to_world()

            if (
                len(clock) != before_cursor + len(pending)
                or any(
                    clock[before_cursor + index]
                    is not event
                    for index, event in enumerate(pending)
                )
                or universe.quantum_state.tick_count
                != last_tick
            ):

                raise RuntimeError(
                    "Quantum source changed during collection."
                )

            published = (
                world["meeting_place"]
                ["entropy_reservoir"]
            )

            if (
                published["entropy_units"]
                != expected_balance
                or len(published["events"]) != len(events)
            ):

                raise RuntimeError(
                    "Incomplete entropy publication."
                )

            result = tuple(collected)

            self._records += result

            self._cursor += len(result)

            self._last = pending[-1]

            self._last_tick = last_tick

            return result

        except BaseException:

            reservoir.entropy_units = before_balance

            reservoir.events = events

            events[:] = before_events

            meeting.clear()
            meeting.update(before_meeting)

            world.clear()
            world.update(before_world)

            self._rng.setstate(before_rng)

            self._records = before_records

            self._cursor = before_cursor

            self._last = before_last

            self._last_tick = before_tick

            raise

        finally:

            self._in_progress = False
