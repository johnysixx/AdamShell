import random
from dataclasses import dataclass, field

from universe.logger import UniverseLogger
from .bar_objects import DiceVialContainer, DiceVialMedium, DiceVialDie


@dataclass(slots=True, frozen=True)
class DiceVialSecretRotationEvent:
    roll: int
    box_created: bool
    quantum_tick_requested: bool

    name: str = field(
        default="dice_vial_secret_rotation",
        init=False,
    )

    def __post_init__(self):
        roll = int(
            self.roll
        )

        if not 1 <= roll <= 20:
            raise ValueError(
                "Dice vial D20 roll must be "
                "between 1 and 20."
            )

        object.__setattr__(
            self,
            "roll",
            roll,
        )

        object.__setattr__(
            self,
            "box_created",
            bool(self.box_created),
        )

        object.__setattr__(
            self,
            "quantum_tick_requested",
            bool(
                self.quantum_tick_requested
            ),
        )

    def __deepcopy__(self, memo):
        return self

    def to_dict(self):
        return {
            "name": self.name,
            "roll": self.roll,
            "box_created":
                self.box_created,
            "quantum_tick_requested":
                self.quantum_tick_requested,
        }


class DiceVial:

    def __init__(self):
        self.name = "dice_vial"
        self.type = "bar_artifact"
        self.location = "on_bar_counter"

        self.container = DiceVialContainer(
            type="glass_vial",
            state="sealed"
        )

        self.medium = DiceVialMedium(
            type="glowing_oily_liquid",
            state="shimmering"
        )

        self.dice = DiceVialDie(
            type="d20",
            state="floating"
        )

        self._secret_roll = None
        self._secret_event = None

        UniverseLogger.boot("DICE VIAL CREATED")
        UniverseLogger.boot(
            "D20 FLOATS IN GLOWING OILY LIQUID"
        )

    @property
    def public_state(self):
        return {
            "name": self.name,
            "type": self.type,
            "location": self.location,
            "container": self.container.to_dict(),
            "medium": self.medium.to_dict(),
            "dice": self.dice.to_dict(),
            "display_state": "displayed",
            "visibility_scope": "inside_bar_only",
        }

    def roll(self, rng=None):
        rng = rng or random

        self._secret_roll = rng.randint(
            1,
            20
        )

        box_created = rng.choice(
            [True, False]
        )

        quantum_tick_requested = rng.choice(
            [True, False]
        )

        self._secret_event = (
            DiceVialSecretRotationEvent(
                roll=self._secret_roll,
                box_created=box_created,
                quantum_tick_requested=(
                    quantum_tick_requested
                ),
            )
        )

        return self._secret_event

    @property
    def secret_event(self):
        return self._secret_event

    def resolve_missing_universe(self, rng=None):
        event = self.roll(
            rng=rng
        )

        if event.roll <= 10:
            return {
                "layer": "multiverse",
                "universe_id": 0,
                "secret_event": event.to_dict()
            }

        return {
            "layer": "quantum_layer",
            "universe_id": 0.5,
            "secret_event": event.to_dict()
        }

    def clear_secret(self):
        self._secret_roll = None
        self._secret_event = None


@dataclass(slots=True, frozen=True)
class SerpentD20PlacedInVialEvent:

    participants: tuple[str, ...] = (
        "serpent",
        "bartender",
    )

    name: str = field(
        default="serpent_d20_placed_in_vial",
        init=False,
    )

    def to_dict(self):
        return {
            "name": self.name,
            "participants": list(self.participants),
        }


class SerpentDiceVial(DiceVial):
    """Canonical vial containing the existing Serpent die."""

    def __init__(self, die):

        from core.entity.serpent_d20 import SerpentD20

        if not isinstance(die, SerpentD20):
            raise TypeError(
                "Vial requires the original SerpentD20."
            )

        if getattr(die, "_sealed_vial", None) is not None:
            raise RuntimeError(
                "Serpent die is already sealed."
            )

        # Do not call the legacy constructor.
        # It would create an unrelated die representation.
        self.name = "dice_vial"
        self.type = "bar_artifact"
        self.location = "on_bar_counter"

        self.container = DiceVialContainer(
            type="glass_vial",
            state="sealed",
        )

        self.medium = DiceVialMedium(
            type="glowing_oily_liquid",
            state="shimmering",
        )

        self.dice = die

        self._secret_roll = None
        self._secret_event = None

    @property
    def public_state(self):

        # Static visible physical description only.
        # No value, history or count of hidden rotations.
        return {
            "name": self.name,
            "type": self.type,
            "location": self.location,
            "container": self.container.to_dict(),
            "medium": self.medium.to_dict(),
            "dice": {
                "type": "d20",
                "state": "floating",
            },
            "display_state": "displayed",
            "visibility_scope": "inside_bar_only",
        }

    def roll(self, rng=None):
        raise RuntimeError(
            "Canonical vial rotation is universe-managed."
        )

    def _rotate_secretly(self, *, rng=None):

        hidden = self.dice._roll_in_vial(
            self,
            rng=rng,
        )

        effects = hidden.possible_consequences

        # Compatibility-shaped internal observation.
        # No second random draw.
        self._secret_event = DiceVialSecretRotationEvent(
            roll=hidden.value,
            box_created=("quantum_box" in effects),
            quantum_tick_requested=(
                "quantum_tick" in effects
            ),
        )

        self._secret_roll = hidden.value

        # No public return value.
        return None
