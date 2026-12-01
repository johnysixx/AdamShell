"""Individual bar visits and exact time settlements.

Guest origin determines the tariff.
Source presence determines the return destination.

Bar duration uses cumulative bar ticks, never
the repeating display hour.

Conversion into source-local time is mandatory
and explicit. No physical conversion is assumed.

This module does not advance clocks, move entities,
or rewrite universe history.
"""

from dataclasses import dataclass, replace
from enum import Enum
from fractions import Fraction
from uuid import UUID, uuid4


class BarGuestOrigin(Enum):
    IDEA = "idea_universe"
    ROOT = "root_universe"
    PHYSICAL = "physical_universe"

    @property
    def tariff(self):
        if self is BarGuestOrigin.IDEA:
            return 1

        if self is BarGuestOrigin.ROOT:
            return 2

        return 1000


class BarVisitStatus(Enum):
    OPEN = "open"
    SETTLED = "settled"
    RETURNED = "returned"


def _integer(value, name):
    if type(value) is not int:
        raise TypeError(
            name + " must be an integer."
        )

    if value < 0:
        raise ValueError(
            name + " cannot be negative."
        )

    return value


def _exact(value, name):
    if type(value) not in (int, Fraction):
        raise TypeError(
            name + " requires exact rational arithmetic."
        )

    value = Fraction(value)

    if value < 0:
        raise ValueError(
            name + " cannot be negative."
        )

    return value


def _identifier(value, name):
    # Root identifiers are textual; registered
    # Idea Universe identifiers are positive integers.
    # Preserve the native type instead of coercing
    # distinct identities into the same string.
    if type(value) is str:
        if not value.strip():
            raise ValueError(
                name + " cannot be empty."
            )

        return value

    if type(value) is int:
        if value <= 0:
            raise ValueError(
                name + " must be a positive integer."
            )

        return value

    raise TypeError(
        name + " must be a string or positive integer."
    )


def _origin(value):
    if type(value) is not BarGuestOrigin:
        raise TypeError(
            "Origin requires BarGuestOrigin."
        )

    return value


@dataclass(frozen=True, slots=True)
class SourceTimeCoordinate:
    """One coordinate in a particular source world."""

    universe_id: str | int
    layer: BarGuestOrigin
    local_tick: Fraction

    def __post_init__(self):
        _identifier(
            self.universe_id,
            "Source universe identifier",
        )

        _origin(self.layer)

        object.__setattr__(
            self,
            "local_tick",
            _exact(
                self.local_tick,
                "Source local tick",
            ),
        )

    def shifted(self, local_ticks):
        return replace(
            self,
            local_tick=(
                self.local_tick
                + _exact(
                    local_ticks,
                    "Local time shift",
                )
            ),
        )


@dataclass(frozen=True, slots=True)
class BarTimeConversion:
    """Explicit source-local ticks per bar tick.

    The caller must supply this conversion.
    There is deliberately no default ratio.
    """

    source_ticks_per_bar_tick: Fraction

    def __post_init__(self):
        value = _exact(
            self.source_ticks_per_bar_tick,
            "Time conversion",
        )

        if value == 0:
            raise ValueError(
                "Time conversion must be positive."
            )

        object.__setattr__(
            self,
            "source_ticks_per_bar_tick",
            value,
        )

    def convert(self, bar_ticks):
        return (
            _integer(
                bar_ticks,
                "Elapsed bar ticks",
            )
            * self.source_ticks_per_bar_tick
        )


@dataclass(frozen=True, slots=True)
class BarVisitSettlement:
    visit_id: UUID
    origin: BarGuestOrigin
    source_entry: SourceTimeCoordinate
    bar_entry_tick: int
    bar_departure_tick: int
    conversion: BarTimeConversion

    def __post_init__(self):
        if type(self.visit_id) is not UUID:
            raise TypeError(
                "Visit identifier requires UUID."
            )

        _origin(self.origin)

        if type(self.source_entry) is not SourceTimeCoordinate:
            raise TypeError(
                "Source coordinate requires object state."
            )

        if type(self.conversion) is not BarTimeConversion:
            raise TypeError(
                "Explicit time conversion required."
            )

        _integer(
            self.bar_entry_tick,
            "Bar entry tick",
        )

        _integer(
            self.bar_departure_tick,
            "Bar departure tick",
        )

        if self.bar_departure_tick < self.bar_entry_tick:
            raise ValueError(
                "Departure cannot precede arrival."
            )

    @property
    def elapsed_bar_ticks(self):
        return (
            self.bar_departure_tick
            - self.bar_entry_tick
        )

    @property
    def tariff(self):
        return self.origin.tariff

    @property
    def base_local_cost(self):
        return self.conversion.convert(
            self.elapsed_bar_ticks
        )

    @property
    def time_cost(self):
        return (
            self.base_local_cost
            * self.tariff
        )

    @property
    def return_coordinate(self):
        return self.source_entry.shifted(
            self.time_cost
        )


@dataclass(frozen=True, slots=True)
class BarVisitState:
    visit_id: UUID
    guest_id: UUID
    origin: BarGuestOrigin
    source_entry: SourceTimeCoordinate
    bar_entry_tick: int
    conversion: BarTimeConversion
    settlement: BarVisitSettlement | None = None
    returned: bool = False

    def __post_init__(self):
        if (
            type(self.visit_id) is not UUID
            or type(self.guest_id) is not UUID
        ):
            raise TypeError(
                "Visit and guest identifiers require UUID."
            )

        _origin(self.origin)

        if type(self.source_entry) is not SourceTimeCoordinate:
            raise TypeError(
                "Source coordinate requires object state."
            )

        if type(self.conversion) is not BarTimeConversion:
            raise TypeError(
                "Explicit time conversion required."
            )

        _integer(
            self.bar_entry_tick,
            "Bar entry tick",
        )

        if type(self.returned) is not bool:
            raise TypeError(
                "Returned flag must be boolean."
            )

        if self.settlement is None:
            if self.returned:
                raise ValueError(
                    "Unsettled visit cannot be returned."
                )

            return

        if type(self.settlement) is not BarVisitSettlement:
            raise TypeError(
                "Settlement requires object state."
            )

        expected = BarVisitSettlement(
            visit_id=self.visit_id,
            origin=self.origin,
            source_entry=self.source_entry,
            bar_entry_tick=self.bar_entry_tick,
            bar_departure_tick=(
                self.settlement.bar_departure_tick
            ),
            conversion=self.conversion,
        )

        if self.settlement != expected:
            raise ValueError(
                "Settlement does not belong to this visit."
            )

    @property
    def status(self):
        if self.returned:
            return BarVisitStatus.RETURNED

        if self.settlement is not None:
            return BarVisitStatus.SETTLED

        return BarVisitStatus.OPEN

    @property
    def tariff(self):
        return self.origin.tariff

    def elapsed_at(self, bar_tick):
        bar_tick = _integer(
            bar_tick,
            "Current bar tick",
        )

        if bar_tick < self.bar_entry_tick:
            raise ValueError(
                "Clock precedes visit arrival."
            )

        if self.settlement is not None:
            bar_tick = min(
                bar_tick,
                self.settlement.bar_departure_tick,
            )

        return bar_tick - self.bar_entry_tick

    def settle(self, bar_departure_tick):
        departure = _integer(
            bar_departure_tick,
            "Bar departure tick",
        )

        if self.settlement is not None:

            if (
                departure
                == self.settlement.bar_departure_tick
            ):
                return self

            raise RuntimeError(
                "Visit has already been settled."
            )

        settlement = BarVisitSettlement(
            visit_id=self.visit_id,
            origin=self.origin,
            source_entry=self.source_entry,
            bar_entry_tick=self.bar_entry_tick,
            bar_departure_tick=departure,
            conversion=self.conversion,
        )

        return replace(
            self,
            settlement=settlement,
        )

    def record_return(self, coordinate):
        """Record a caller-reported return.

        This records accounting state only.
        It is not a timeline transport operation
        or proof that an entity has physically moved.
        """

        if self.settlement is None:
            raise RuntimeError(
                "Visit must be settled first."
            )

        if type(coordinate) is not SourceTimeCoordinate:
            raise TypeError(
                "Return requires a source coordinate."
            )

        if coordinate != self.settlement.return_coordinate:
            raise ValueError(
                "Return coordinate does not match settlement."
            )

        if self.returned:
            return self

        return replace(
            self,
            returned=True,
        )


@dataclass(frozen=True, slots=True, eq=False)
class _GuestVisitBinding:
    guest: object
    visit: BarVisitState


class BarVisitRegistry:
    """In-memory registry based on object identity.

    Strong references prevent object-id reuse.
    Guest names and structural equality are irrelevant.

    Historical visits are retained as immutable states.
    State changes replace the tuple of bindings.
    """

    def __init__(self):
        self._bindings = ()

    @property
    def visits(self):
        return tuple(
            binding.visit
            for binding in self._bindings
        )

    def visits_for(self, guest):
        return tuple(
            binding.visit
            for binding in self._bindings
            if binding.guest is guest
        )

    def current_visit(self, guest):
        for binding in reversed(self._bindings):

            if (
                binding.guest is guest
                and binding.visit.status
                is not BarVisitStatus.RETURNED
            ):
                return binding.visit

        return None

    def open_visit(
        self,
        guest,
        *,
        origin,
        source_entry,
        bar_entry_tick,
        conversion,
    ):
        if guest is None or isinstance(
            guest,
            (str, bytes, int, float, bool, dict),
        ):
            raise TypeError(
                "Guest requires an entity object."
            )

        _origin(origin)

        if type(source_entry) is not SourceTimeCoordinate:
            raise TypeError(
                "Source coordinate requires object state."
            )

        if type(conversion) is not BarTimeConversion:
            raise TypeError(
                "Explicit time conversion required."
            )

        _integer(
            bar_entry_tick,
            "Bar entry tick",
        )

        current = self.current_visit(guest)

        if current is not None:
            if (
                current.status is BarVisitStatus.OPEN
                and current.origin is origin
                and current.source_entry == source_entry
                and current.bar_entry_tick == bar_entry_tick
                and current.conversion == conversion
            ):
                return current

            raise RuntimeError(
                "Guest already has an unfinished visit."
            )

        previous = self.visits_for(guest)

        if previous:
            last = previous[-1]

            if (
                bar_entry_tick
                < last.settlement.bar_departure_tick
            ):
                raise ValueError(
                    "New visit precedes previous departure."
                )

            guest_id = last.guest_id

        else:
            guest_id = uuid4()

        visit = BarVisitState(
            visit_id=uuid4(),
            guest_id=guest_id,
            origin=origin,
            source_entry=source_entry,
            bar_entry_tick=bar_entry_tick,
            conversion=conversion,
        )

        self._bindings = (
            *self._bindings,
            _GuestVisitBinding(
                guest=guest,
                visit=visit,
            ),
        )

        return visit

    def _find(self, guest, visit_id):
        if type(visit_id) is not UUID:
            raise TypeError(
                "Visit identifier requires UUID."
            )

        for index, binding in enumerate(self._bindings):

            if (
                binding.guest is guest
                and binding.visit.visit_id == visit_id
            ):
                return index, binding

        raise KeyError(
            "Unknown visit for this guest."
        )

    def _replace(self, index, binding, updated):
        if updated is binding.visit:
            return updated

        self._bindings = (
            self._bindings[:index]
            + (
                _GuestVisitBinding(
                    guest=binding.guest,
                    visit=updated,
                ),
            )
            + self._bindings[index + 1:]
        )

        return updated

    def settle_visit(
        self,
        guest,
        visit_id,
        bar_departure_tick,
    ):
        index, binding = self._find(
            guest,
            visit_id,
        )

        return self._replace(
            index,
            binding,
            binding.visit.settle(
                bar_departure_tick
            ),
        )

    def record_return(
        self,
        guest,
        visit_id,
        coordinate,
    ):
        index, binding = self._find(
            guest,
            visit_id,
        )

        return self._replace(
            index,
            binding,
            binding.visit.record_return(
                coordinate
            ),
        )
