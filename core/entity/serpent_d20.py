import random
import uuid
from copy import deepcopy
from dataclasses import dataclass, field

from quantum.serpent_roll_resolver import SerpentRollResolver


@dataclass(slots=True, frozen=True)
class SerpentD20PublicRollEvent:
    roll_id: str
    roller: str
    die: str
    value: int
    roll_number: int
    universe_tick: int | None = None
    name: str = field(
        default="serpent_d20_rolled",
        init=False,
    )
    visibility: str = field(
        default="public",
        init=False,
    )

    def __post_init__(self):
        object.__setattr__(
            self,
            "roll_id",
            str(self.roll_id),
        )
        object.__setattr__(
            self,
            "roller",
            str(self.roller),
        )
        object.__setattr__(
            self,
            "die",
            str(self.die),
        )
        object.__setattr__(
            self,
            "value",
            int(self.value),
        )
        object.__setattr__(
            self,
            "roll_number",
            int(self.roll_number),
        )

    def to_dict(self):
        return {
            "name": self.name,
            "roll_id": self.roll_id,
            "roller": self.roller,
            "die": self.die,
            "value": self.value,
            "roll_number": self.roll_number,
            "universe_tick": self.universe_tick,
            "visibility": self.visibility,
        }


@dataclass(slots=True, frozen=True)
class SerpentD20SecretRollInput(
    SerpentD20PublicRollEvent
):
    """Internal resolver input; never a public event."""

    name: str = field(
        default="serpent_d20_secret_roll",
        init=False,
    )

    visibility: str = field(
        default="universe_only",
        init=False,
    )


@dataclass(slots=True, frozen=True)
class SerpentResolvedConsequence:
    consequence: str
    result: object

    def __post_init__(self):
        object.__setattr__(
            self,
            "consequence",
            str(self.consequence),
        )
        object.__setattr__(
            self,
            "result",
            deepcopy(self.result),
        )

    def to_dict(self):
        to_dict = getattr(
            self.result,
            "to_dict",
            None,
        )

        result = (
            deepcopy(to_dict())
            if callable(to_dict)
            else deepcopy(self.result)
        )

        return {
            "consequence": self.consequence,
            "result": result,
        }


@dataclass(slots=True)
class SerpentD20HiddenResolutionEvent:
    roll_id: str
    value: int
    fire_threshold_reached: bool
    possible_consequences: tuple[str, ...]
    intensity: str
    all_effects_triggered: bool
    resolved_consequences: tuple[
        SerpentResolvedConsequence,
        ...
    ] = ()
    name: str = field(
        default=(
            "serpent_d20_hidden_resolution"
        ),
        init=False,
    )
    visibility: str = field(
        default="universe_only",
        init=False,
    )

    def __post_init__(self):
        self.roll_id = str(
            self.roll_id
        )
        self.value = int(
            self.value
        )
        self.fire_threshold_reached = bool(
            self.fire_threshold_reached
        )
        self.possible_consequences = tuple(
            self.possible_consequences
        )
        self.intensity = str(
            self.intensity
        )
        self.all_effects_triggered = bool(
            self.all_effects_triggered
        )

        self.set_resolved_consequences(
            self.resolved_consequences
        )

    def set_resolved_consequences(
        self,
        resolved_consequences,
    ):
        resolved = tuple(
            resolved_consequences
        )

        if not all(
            isinstance(
                item,
                SerpentResolvedConsequence,
            )
            for item in resolved
        ):
            raise TypeError(
                "Resolved Serpent consequences "
                "must contain "
                "SerpentResolvedConsequence "
                "objects."
            )

        self.resolved_consequences = (
            resolved
        )

        return self

    def to_dict(self):
        return {
            "name": self.name,
            "roll_id": self.roll_id,
            "value": self.value,
            "fire_threshold_reached": (
                self.fire_threshold_reached
            ),
            "possible_consequences": list(
                self.possible_consequences
            ),
            "resolved_consequences": [
                item.to_dict()
                for item
                in self.resolved_consequences
            ],
            "intensity": self.intensity,
            "all_effects_triggered": (
                self.all_effects_triggered
            ),
            "visibility": self.visibility,
        }


class SerpentD20:

    def __init__(self):
        self.name = "serpent_d20"
        self.type = "d20_artifact"
        self.owner = "serpent"
        self.location = "idea_universe"

        self.sides = 20
        self.fire_threshold = 14

        self.roll_count = 0
        self.public_history = []

        self.roll_resolver = SerpentRollResolver()

        # Tento seznam není součástí public_state.
        self._hidden_history = []

    def roll(
        self,
        rng=None,
        universe_tick=None
    ):
        return self.roll_publicly(
            rng=rng,
            universe_tick=universe_tick
        )

    def roll_publicly(
        self,
        rng=None,
        universe_tick=None
    ):
        if getattr(self, "_sealed_vial", None) is not None:
            raise RuntimeError(
                "Public roll unavailable while sealed in vial."
            )

        rng = rng or random

        self.roll_count += 1

        roll_id = (
            f"serpent_roll_"
            f"{uuid.uuid4().hex[:8]}"
        )

        value = rng.randint(
            1,
            self.sides
        )

        public_event = SerpentD20PublicRollEvent(
            roll_id=roll_id,
            roller=self.owner,
            die=self.name,
            value=value,
            roll_number=self.roll_count,
            universe_tick=universe_tick,
        )

        hidden_plan = self.roll_resolver.resolve(
            public_roll=public_event,
            rng=rng
        )

        hidden_event = (
            SerpentD20HiddenResolutionEvent(
                roll_id=roll_id,
                value=value,
                fire_threshold_reached=(
                    value > self.fire_threshold
                ),
                possible_consequences=(
                    hidden_plan.selected_effects
                ),
                intensity=(
                    hidden_plan.intensity.value
                ),
                all_effects_triggered=(
                    hidden_plan.all_effects_triggered
                ),
            )
        )

        self.record_public_roll(
            public_event
        )

        self.record_hidden_resolution(
            hidden_event
        )

        # Volající dostane pouze veřejnou událost.
        return public_event

    def _roll_in_vial(self, vial, *, rng=None):
        """One private rotation of this original object."""

        if (
            getattr(self, "_sealed_vial", None)
            is not vial
            or vial is None
            or vial.dice is not self
            or self.location != "dice_vial"
            or vial.container.state != "sealed"
            or vial.medium.type != "glowing_oily_liquid"
        ):
            raise RuntimeError(
                "Secret rotation requires the sealed liquid vial."
            )

        rng = random if rng is None else rng

        getstate = getattr(rng, "getstate", None)
        setstate = getattr(rng, "setstate", None)

        if (
            not rng
            or not callable(getstate)
            or not callable(setstate)
        ):
            raise TypeError(
                "Secret rotation requires reversible RNG."
            )

        rng_state = getstate()

        old_public = tuple(self.public_history)
        old_count = self.roll_count
        old_hidden = tuple(self._hidden_history)
        old_resolutions = tuple(
            self.roll_resolver.history
        )

        try:
            roll_input = SerpentD20SecretRollInput(
                roll_id=(
                    "serpent_secret_roll_"
                    + uuid.uuid4().hex
                ),
                roller="universe",
                die=self.name,
                value=rng.randint(1, self.sides),
                roll_number=len(old_hidden) + 1,
                universe_tick=None,
            )

            plan = self.roll_resolver.resolve(
                public_roll=roll_input,
                rng=rng,
            )

            hidden = SerpentD20HiddenResolutionEvent(
                roll_id=roll_input.roll_id,
                value=roll_input.value,
                fire_threshold_reached=(
                    roll_input.value > self.fire_threshold
                ),
                possible_consequences=(
                    plan.selected_effects
                ),
                intensity=plan.intensity.value,
                all_effects_triggered=(
                    plan.all_effects_triggered
                ),
            )

            self.record_hidden_resolution(hidden)

            if (
                tuple(self.public_history) != old_public
                or self.roll_count != old_count
            ):
                raise RuntimeError(
                    "Secret rotation leaked into public history."
                )

        except BaseException:

            self.public_history[:] = old_public
            self.roll_count = old_count
            self._hidden_history[:] = old_hidden

            self.roll_resolver.history[:] = (
                old_resolutions
            )

            setstate(rng_state)

            raise

        return hidden


    def record_public_roll(
        self,
        event,
    ):
        if (
            not isinstance(
                event,
                SerpentD20PublicRollEvent,
            )
            or isinstance(
                event,
                SerpentD20SecretRollInput,
            )
        ):
            raise TypeError(
                "Serpent D20 public history "
                "requires a "
                "SerpentD20PublicRollEvent object."
            )

        self.public_history.append(
            event
        )

        return event

    def record_hidden_resolution(
        self,
        event,
    ):
        if not isinstance(
            event,
            SerpentD20HiddenResolutionEvent,
        ):
            raise TypeError(
                "Serpent D20 hidden history "
                "requires a "
                "SerpentD20HiddenResolutionEvent "
                "object."
            )

        self._hidden_history.append(
            event
        )

        return event

    def hidden_resolution_for(self, roll_id):
        event = next(
            (
                item
                for item in self._hidden_history
                if item.roll_id == roll_id
            ),
            None
        )

        if event is None:
            return None

        return event

    @property
    def last_hidden_resolution(self):
        if not self._hidden_history:
            return None

        return self._hidden_history[-1]

    def record_resolved_consequences(
        self,
        roll_id,
        resolved_consequences
    ):
        resolved = tuple(
            resolved_consequences
        )

        if not all(
            isinstance(
                item,
                SerpentResolvedConsequence,
            )
            for item in resolved
        ):
            raise TypeError(
                "Resolved Serpent consequences "
                "must contain "
                "SerpentResolvedConsequence "
                "objects."
            )

        for event in self._hidden_history:
            if event.roll_id != roll_id:
                continue

            event.set_resolved_consequences(
                resolved
            )

            return event

        return None

    @property
    def public_state(self):
        return {
            "name": self.name,
            "type": self.type,
            "owner": self.owner,
            "location": self.location,
            "sides": self.sides,
            "roll_count": self.roll_count,
            "public_history": [
                deepcopy(
                    event.to_dict()
                )
                for event in self.public_history
            ]
        }
