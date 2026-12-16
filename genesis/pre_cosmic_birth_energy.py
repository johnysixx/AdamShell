"""Canonical Day0 birth capture accounting.

The existing capture law is applied to actual
bootstrap milestones. No new energy ratio is defined.
"""

from dataclasses import dataclass
from math import isclose, isfinite

from universe.pre_cosmic_rules import (
    IDEA_UNIVERSE_BIRTH_ENERGY_J,
    PRINCIPLE_BIRTH_ENERGY_J,
    GOD_EMERGENCE_ENERGY_J,
    captured_by_bar,
)

from meeting_place.reservoir_event_state import (
    BarEnergyAddedEvent,
)


@dataclass(frozen=True, slots=True)
class PreCosmicBirthEnergyRecord:

    universe_id: str
    sequence: int
    source: str
    generated_energy_j: float
    captured_energy_j: float


class PreCosmicBirthEnergyLedger:

    __slots__ = (
        "_universe",
        "_records",
        "_settlement",
        "_in_progress",
    )

    def __init__(self, universe):

        self._universe = universe

        self._records = ()

        self._settlement = None

        self._in_progress = False

    @property
    def records(self):
        return self._records

    @property
    def settlement(self):
        return self._settlement

    def _require_owner(self):

        if getattr(
            self._universe,
            "pre_cosmic_birth_energy",
            None,
        ) is not self:

            raise RuntimeError(
                "Noncanonical birth energy ledger."
            )

    @staticmethod
    def _allocations():

        return (
            (
                "god_emergence",
                GOD_EMERGENCE_ENERGY_J,
            ),
            (
                "idea_universe_birth",
                IDEA_UNIVERSE_BIRTH_ENERGY_J,
            ),
            (
                "lilith_birth",
                PRINCIPLE_BIRTH_ENERGY_J,
            ),
            (
                "pazuzu_masculine_principle_birth",
                PRINCIPLE_BIRTH_ENERGY_J,
            ),
        )

    def record(self, source):

        self._require_owner()

        universe = self._universe

        if (
            self._settlement is not None
            or self._in_progress
            or universe.physical_universe_started
            or universe.big_bang_started
            or getattr(universe, "meeting_place", None) is not None
            or universe.universe_tick != 0
        ):

            raise RuntimeError(
                "Birth capture window is closed."
            )

        allocations = self._allocations()

        index = len(self._records)

        if index >= len(allocations):

            raise RuntimeError(
                "All birth contributions are recorded."
            )

        expected, generated = allocations[index]

        if source != expected:

            raise RuntimeError(
                "Duplicate or out-of-order birth."
            )

        if source == "god_emergence":

            subject = universe.god

            if (
                subject is None
                or universe.library is None
                or universe.world.get("god")
                is not subject
            ):

                raise RuntimeError(
                    "God emergence is not present."
                )

        elif source == "idea_universe_birth":

            if universe.idea_universe is None:

                raise RuntimeError(
                    "Idea Universe birth is not present."
                )

        else:

            key = (
                "lilith"
                if source == "lilith_birth"
                else "pazuzu_masculine_principle"
            )

            subject = universe.world.get(key)

            idea = universe.idea_universe

            if (
                subject is None
                or idea is None
                or not any(
                    entity is subject
                    for entity in idea.entities
                )
            ):

                raise RuntimeError(
                    "Canonical principle is not present."
                )

        captured = captured_by_bar(generated)

        if (
            not isfinite(generated)
            or not isfinite(captured)
            or not 0.0 < captured <= generated
        ):

            raise ValueError(
                "Invalid birth energy allocation."
            )

        event = PreCosmicBirthEnergyRecord(
            universe_id=universe.id,
            sequence=index + 1,
            source=source,
            generated_energy_j=generated,
            captured_energy_j=captured,
        )

        self._records += (event,)

        return event

    def settle(self, bar):

        self._require_owner()

        universe = self._universe

        if (
            universe.meeting_place is not bar
            or getattr(bar, "universe", None)
            is not universe
        ):

            raise ValueError(
                "Foreign birth energy recipient."
            )

        if self._in_progress:

            raise RuntimeError(
                "Birth energy settlement in progress."
            )

        if self._settlement is not None:

            return self._settlement

        if (
            universe.big_bang_started
            or universe.physical_universe_started
        ):

            raise RuntimeError(
                "Birth energy settlement is too late."
            )

        allocations = self._allocations()

        if len(self._records) != len(allocations):

            raise RuntimeError(
                "Incomplete birth energy register."
            )

        for index, record in enumerate(
            self._records
        ):

            source, generated = allocations[index]

            if (
                record.universe_id != universe.id
                or record.sequence != index + 1
                or record.source != source
                or record.generated_energy_j != generated
                or record.captured_energy_j
                != captured_by_bar(generated)
            ):

                raise ValueError(
                    "Birth energy register mismatch."
                )

        reservoir = bar.energy_reservoir

        if (
            not isfinite(reservoir.energy_j)
            or reservoir.energy_j < 0.0
        ):

            raise ValueError(
                "Invalid bar energy balance."
            )

        birth_sources = {
            record.source
            for record in self._records
        }

        if any(
            isinstance(event, BarEnergyAddedEvent)
            and event.source in birth_sources
            for event in reservoir.events
        ):

            raise RuntimeError(
                "Birth credit already exists."
            )

        world = universe.world

        if "pre_cosmic_birth_energy" in world:

            raise RuntimeError(
                "Birth energy already published."
            )

        meeting = world["meeting_place"]

        before_world = world.copy()

        before_meeting = meeting.copy()

        before_energy = reservoir.energy_j

        before_events = tuple(reservoir.events)

        self._in_progress = True

        try:

            credits = []

            expected_balance = before_energy

            for record in self._records:

                expected_balance += (
                    record.captured_energy_j
                )

                credit = reservoir.add_energy(
                    source=record.source,
                    amount_j=record.captured_energy_j,
                )

                if (
                    not isinstance(
                        credit,
                        BarEnergyAddedEvent,
                    )
                    or credit is not reservoir.events[-1]
                    or credit.source != record.source
                    or credit.amount_j
                    != record.captured_energy_j
                    or credit.total_energy_j
                    != expected_balance
                ):

                    raise RuntimeError(
                        "Birth energy credit mismatch."
                    )

                credits.append(credit)

            if reservoir.energy_j != expected_balance:

                raise RuntimeError(
                    "Birth energy balance mismatch."
                )

            if len(reservoir.events) != (
                len(before_events) + len(credits)
            ):

                raise RuntimeError(
                    "Birth energy event count mismatch."
                )

            if not isclose(
                reservoir.energy_j - before_energy,
                sum(
                    record.captured_energy_j
                    for record in self._records
                ),
                rel_tol=1e-12,
                abs_tol=0.0,
            ):

                raise RuntimeError(
                    "Birth energy capture mismatch."
                )

            bar.sync_reservoirs_to_world()

            world["pre_cosmic_birth_energy"] = (
                self._records
            )

            self._settlement = tuple(credits)

            return self._settlement

        except BaseException:

            reservoir.energy_j = before_energy

            reservoir.events[:] = before_events

            meeting.clear()
            meeting.update(before_meeting)

            world.clear()
            world.update(before_world)

            self._settlement = None

            raise

        finally:

            self._in_progress = False
