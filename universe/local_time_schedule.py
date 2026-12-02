"""Relative clock cadence and scoped base-entity routing.

A reference tick is a scheduling unit, not an SI second.
A local tick advances local life by one unit.

The cadence object is pure and does not advance any
universe by itself. Global scheduler integration is separate.
"""

from dataclasses import dataclass

from core.entity.entity import Entity

from core.entity.entity_presence_state import (
    LocalTimeAuthority,
)


PHYSICAL_TICK_INTERVAL = 1
ROOT_TICK_INTERVAL = 2
IDEA_TICK_INTERVAL = 1000


@dataclass(frozen=True, slots=True)
class LocalTimeSchedule:
    reference_tick: int = 0

    def __post_init__(self):
        if type(self.reference_tick) is not int:
            raise TypeError(
                "Reference tick must be an integer."
            )

        if self.reference_tick < 0:
            raise ValueError(
                "Reference tick cannot be negative."
            )

    def advance(self, ticks=1):
        if type(ticks) is not int:
            raise TypeError(
                "Tick increment must be an integer."
            )

        if ticks < 0:
            raise ValueError(
                "Tick increment cannot be negative."
            )

        return LocalTimeSchedule(
            self.reference_tick + ticks
        )

    @property
    def physical_ticks(self):
        return (
            self.reference_tick
            // PHYSICAL_TICK_INTERVAL
        )

    @property
    def root_ticks(self):
        return (
            self.reference_tick
            // ROOT_TICK_INTERVAL
        )

    @property
    def idea_ticks(self):
        return (
            self.reference_tick
            // IDEA_TICK_INTERVAL
        )

    def _due(self, interval):
        return (
            self.reference_tick > 0
            and self.reference_tick % interval == 0
        )

    @property
    def physical_tick_due(self):
        return self._due(
            PHYSICAL_TICK_INTERVAL
        )

    @property
    def root_tick_due(self):
        return self._due(
            ROOT_TICK_INTERVAL
        )

    @property
    def idea_tick_due(self):
        return self._due(
            IDEA_TICK_INTERVAL
        )


def uses_base_entity_tick(entity):
    """Only migrate the existing base Entity tick protocol.

    Specialized tick overrides keep their existing dispatch
    until their own lifecycle contracts are migrated.
    """
    return (
        isinstance(entity, Entity)
        and type(entity).tick is Entity.tick
    )


def root_entity_tick_allowed(entity):
    if not uses_base_entity_tick(entity):
        return True

    # A manifested cat owns its actual presence.
    # Its registration wrapper must not age in the bar.
    cat = getattr(entity, "cat_data", None)

    if cat is not None:
        from cats.cat import Cat

        if (
            isinstance(cat, Cat)
            and cat.current_layer == "meeting_place"
        ):
            return False

    authority = entity.presence_state.time_authority

    if authority in (
        LocalTimeAuthority.IDEA_UNIVERSE,
        LocalTimeAuthority.BAR_GUEST_FROZEN,
    ):
        return False

    # Preserve the existing dispatch for legacy entities
    # and physical/quantum layers not yet migrated.
    return True


def idea_entity_tick_allowed(entity, root_universe):
    if not uses_base_entity_tick(entity):
        return False

    if not getattr(entity, "active", True):
        return False

    owner = getattr(entity, "universe", None)

    if owner is not None and owner is not root_universe:
        # Inter-root travel requires a separate binding
        # and transfer contract.
        return False

    return (
        entity.presence_state.time_authority
        is LocalTimeAuthority.IDEA_UNIVERSE
    )
