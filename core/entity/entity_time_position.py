"""Individual entity position along a world's time dimension.

This coordinate is not an age, a publication sequence,
or a global scheduler clock.

Coordinates are immutable and use exact arithmetic.
"""

from dataclasses import dataclass, replace
from fractions import Fraction


@dataclass(frozen=True, slots=True)
class EntityTimePosition:
    universe_id: str | int
    layer: str
    local_tick: Fraction

    def __post_init__(self):
        identifier = self.universe_id

        if type(identifier) is str:

            if not identifier.strip():
                raise ValueError(
                    "Universe identifier cannot be empty."
                )

        elif type(identifier) is int:

            if identifier <= 0:
                raise ValueError(
                    "Numeric universe identifier "
                    "must be positive."
                )

        else:
            raise TypeError(
                "Universe identifier requires "
                "a string or positive integer."
            )

        if type(self.layer) is not str:
            raise TypeError(
                "Time position layer requires a string."
            )

        if self.layer not in (
            "root_universe",
            "idea_universe",
            "physical_universe",
        ):
            raise ValueError(
                "Unsupported time position layer."
            )

        if type(self.local_tick) not in (
            int,
            Fraction,
        ):
            raise TypeError(
                "Time position requires exact arithmetic."
            )

        coordinate = Fraction(self.local_tick)

        if coordinate < 0:
            raise ValueError(
                "Time position cannot be negative."
            )

        object.__setattr__(
            self,
            "local_tick",
            coordinate,
        )

    def advance(self, ticks=1):

        if type(ticks) is not int:
            raise TypeError(
                "Local tick increment must be an integer."
            )

        if ticks < 0:
            raise ValueError(
                "Local tick increment cannot be negative."
            )

        return replace(
            self,
            local_tick=self.local_tick + ticks,
        )
