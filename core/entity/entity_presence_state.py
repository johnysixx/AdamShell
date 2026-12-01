"""Canonical derived presence state for base entities.

Registration ownership, origin, spatial coordinates and
world-existence percentages are separate concepts.

This value object does not own mutable entity location.
It describes the current_layer and origin_layer observed
when the snapshot is created.

Time authority is a domain classification, not a concrete
universe instance or a clock implementation.
"""

from dataclasses import dataclass
from enum import Enum


class LocalTimeAuthority(Enum):
    ROOT_UNIVERSE = "root_universe"
    IDEA_UNIVERSE = "idea_universe"
    PHYSICAL_UNIVERSE = "physical_universe"
    BAR_GUEST_FROZEN = "bar_guest_frozen"
    UNRESOLVED = "unresolved"


@dataclass(frozen=True, slots=True)
class EntityPresenceState:
    current_layer: str | None = None
    origin_layer: str | None = None

    def __post_init__(self):
        for name, value in (
            ("current_layer", self.current_layer),
            ("origin_layer", self.origin_layer),
        ):
            if value is None:
                continue

            if not isinstance(value, str):
                raise TypeError(
                    name + " requires a string or None."
                )

            if not value.strip():
                raise ValueError(
                    name + " must not be empty."
                )

    @classmethod
    def from_entity(cls, entity):
        if isinstance(entity, dict):
            raise TypeError(
                "Presence requires an object entity."
            )

        return cls(
            current_layer=getattr(
                entity, "current_layer", None
            ),
            origin_layer=getattr(
                entity, "origin_layer", None
            ),
        )

    @property
    def in_meeting_place(self):
        return self.current_layer == "meeting_place"

    @property
    def time_authority(self):
        layer = self.current_layer

        if layer == "root_universe":
            return LocalTimeAuthority.ROOT_UNIVERSE

        if layer == "idea_universe":
            return LocalTimeAuthority.IDEA_UNIVERSE

        if layer == "physical_universe":
            return LocalTimeAuthority.PHYSICAL_UNIVERSE

        if self.in_meeting_place:
            return LocalTimeAuthority.BAR_GUEST_FROZEN

        return LocalTimeAuthority.UNRESOLVED
