from copy import deepcopy
from dataclasses import dataclass, field
from core.entity.social_entity import SocialEntity

from core.entity.serpent_d20 import (
    SerpentD20PublicRollEvent,
)
from types import MappingProxyType

from idea_entities.eternal_fire_objects import (
    EternalFireFuel,
    EternalFireMeaning,
)
from idea_entities.eternal_fire_potential import EternalFirePotential
from idea_entities.eternal_fire_potential_state import (
    EternalFirePotentialState,
)
from idea_entities.prefysical_fire_state import (
    PrefysicalFireEnergyConversion,
    PrefysicalFireMaterials,
    PrefysicalFireRoles,
)
from idea_entities.prefysical_fire_origin_state import (
    PrefysicalFireOriginState,
)
from universe.logger import UniverseLogger


class _FrozenPrefysicalFireList(tuple):
    pass


class _FrozenPrefysicalFireSet(frozenset):
    pass


def _freeze_prefysical_fire_payload(
    value
):
    if isinstance(
        value,
        dict
    ):
        return MappingProxyType(
            {
                key: (
                    _freeze_prefysical_fire_payload(
                        item
                    )
                )
                for key, item
                in value.items()
            }
        )

    if isinstance(
        value,
        list
    ):
        return _FrozenPrefysicalFireList(
            _freeze_prefysical_fire_payload(
                item
            )
            for item in value
        )

    if isinstance(
        value,
        tuple
    ):
        return tuple(
            _freeze_prefysical_fire_payload(
                item
            )
            for item in value
        )

    if isinstance(
        value,
        set
    ):
        return _FrozenPrefysicalFireSet(
            _freeze_prefysical_fire_payload(
                item
            )
            for item in value
        )

    return value


def _thaw_prefysical_fire_payload(
    value
):
    if isinstance(
        value,
        MappingProxyType
    ):
        return {
            key: (
                _thaw_prefysical_fire_payload(
                    item
                )
            )
            for key, item
            in value.items()
        }

    if isinstance(
        value,
        _FrozenPrefysicalFireList
    ):
        return [
            _thaw_prefysical_fire_payload(
                item
            )
            for item in value
        ]

    if isinstance(
        value,
        tuple
    ):
        return tuple(
            _thaw_prefysical_fire_payload(
                item
            )
            for item in value
        )

    if isinstance(
        value,
        _FrozenPrefysicalFireSet
    ):
        return {
            _thaw_prefysical_fire_payload(
                item
            )
            for item in value
        }

    if isinstance(
        value,
        frozenset
    ):
        return frozenset(
            _thaw_prefysical_fire_payload(
                item
            )
            for item in value
        )

    return value


@dataclass(
    slots=True,
    frozen=True
)
class PrefysicalFireEvent:

    name: str
    layer: str
    logical_step: int
    participants: tuple[str, ...]
    details: object

    location: object = field(
        default=None,
        init=False,
    )

    universe_tick: object = field(
        default=None,
        init=False,
    )

    ordering_kind: str = field(
        default="logical_precedence",
        init=False,
    )

    def __post_init__(
        self
    ):
        object.__setattr__(
            self,
            "name",
            str(
                self.name
            ),
        )

        object.__setattr__(
            self,
            "layer",
            str(
                self.layer
            ),
        )

        object.__setattr__(
            self,
            "logical_step",
            int(
                self.logical_step
            ),
        )

        object.__setattr__(
            self,
            "participants",
            tuple(
                str(item)
                for item
                in self.participants
            ),
        )

        object.__setattr__(
            self,
            "details",
            _freeze_prefysical_fire_payload(
                self.details
            ),
        )

    def __deepcopy__(
        self,
        memo
    ):
        return self

    def to_dict(
        self
    ):
        return {
            "name": self.name,
            "layer": self.layer,
            "location": self.location,
            "universe_tick": (
                self.universe_tick
            ),
            "logical_step": (
                self.logical_step
            ),
            "ordering_kind": (
                self.ordering_kind
            ),
            "participants": list(
                self.participants
            ),
            "details": deepcopy(
                _thaw_prefysical_fire_payload(
                    self.details
                )
            ),
        }


@dataclass(
    slots=True,
    frozen=True,
)
class PrefysicalFireEnergyConversionEvent:

    source: str
    source_energy_before_j: float
    source_energy_after_j: float
    converted_to_friction_heat_j: float
    friction_heat_total_j: float

    energy_destroyed_j: float = field(
        default=0.0,
        init=False,
    )

    def __post_init__(
        self,
    ):
        object.__setattr__(
            self,
            "source",
            str(self.source),
        )

        for field_name in (
            "source_energy_before_j",
            "source_energy_after_j",
            "converted_to_friction_heat_j",
            "friction_heat_total_j",
        ):
            object.__setattr__(
                self,
                field_name,
                float(
                    getattr(
                        self,
                        field_name,
                    )
                ),
            )

    def to_dict(
        self,
    ):
        return {
            "source": self.source,
            "source_energy_before_j": (
                self.source_energy_before_j
            ),
            "source_energy_after_j": (
                self.source_energy_after_j
            ),
            "converted_to_friction_heat_j": (
                self.converted_to_friction_heat_j
            ),
            "friction_heat_total_j": (
                self.friction_heat_total_j
            ),
            "energy_destroyed_j": (
                self.energy_destroyed_j
            ),
        }


@dataclass(
    slots=True,
    frozen=True,
)
class PrefysicalFireIgnitionFailedResult:

    public_roll: SerpentD20PublicRollEvent
    energy_conversion: PrefysicalFireEnergyConversionEvent
    attempt_event: PrefysicalFireEvent

    result: str = field(
        default="fire_not_ignited",
        init=False,
    )

    def __post_init__(
        self,
    ):
        if not isinstance(
            self.public_roll,
            SerpentD20PublicRollEvent,
        ):
            raise TypeError(
                "Failed fire result requires "
                "SerpentD20PublicRollEvent."
            )

        if not isinstance(
            self.energy_conversion,
            PrefysicalFireEnergyConversionEvent,
        ):
            raise TypeError(
                "Failed fire result requires "
                "PrefysicalFireEnergyConversionEvent."
            )

        if not isinstance(
            self.attempt_event,
            PrefysicalFireEvent,
        ):
            raise TypeError(
                "Failed fire result requires "
                "PrefysicalFireEvent."
            )

    def to_dict(
        self,
    ):
        return {
            "result": self.result,
            "public_roll": (
                self.public_roll.to_dict()
            ),
            "energy_conversion": (
                self.energy_conversion.to_dict()
            ),
            "attempt_event": (
                self.attempt_event.to_dict()
            ),
        }


@dataclass(
    slots=True,
    frozen=True,
)
class PrefysicalFireIgnitedResult:

    public_roll: SerpentD20PublicRollEvent
    energy_conversion: PrefysicalFireEnergyConversionEvent
    ignition_event: PrefysicalFireEvent

    result: str = field(
        default="prefysical_fire_ignited",
        init=False,
    )

    def __post_init__(
        self,
    ):
        if not isinstance(
            self.public_roll,
            SerpentD20PublicRollEvent,
        ):
            raise TypeError(
                "Ignited fire result requires "
                "SerpentD20PublicRollEvent."
            )

        if not isinstance(
            self.energy_conversion,
            PrefysicalFireEnergyConversionEvent,
        ):
            raise TypeError(
                "Ignited fire result requires "
                "PrefysicalFireEnergyConversionEvent."
            )

        if not isinstance(
            self.ignition_event,
            PrefysicalFireEvent,
        ):
            raise TypeError(
                "Ignited fire result requires "
                "PrefysicalFireEvent."
            )

    def to_dict(
        self,
    ):
        return {
            "result": self.result,
            "public_roll": (
                self.public_roll.to_dict()
            ),
            "energy_conversion": (
                self.energy_conversion.to_dict()
            ),
            "ignition_event": (
                self.ignition_event.to_dict()
            ),
        }


@dataclass(
    slots=True,
    frozen=True,
)
class PrefysicalFireAlreadyBurningResult:

    event: PrefysicalFireEvent

    result: str = field(
        default=(
            "prefysical_eternal_fire_"
            "already_burns"
        ),
        init=False,
    )

    def __post_init__(
        self,
    ):
        if not isinstance(
            self.event,
            PrefysicalFireEvent,
        ):
            raise TypeError(
                "Already-burning result requires "
                "PrefysicalFireEvent."
            )

    def to_dict(
        self,
    ):
        return {
            "result": self.result,
            "event": self.event.to_dict(),
        }


@dataclass(frozen=True, slots=True)
class PrefysicalFireMaintenanceResult:

    search_event: PrefysicalFireEvent
    consumption_event: PrefysicalFireEvent

    def __post_init__(self):
        if not isinstance(
            self.search_event,
            PrefysicalFireEvent,
        ):
            raise TypeError("Invalid fuel search event.")

        if not isinstance(
            self.consumption_event,
            PrefysicalFireEvent,
        ):
            raise TypeError("Invalid fuel consumption event.")

        if (
            self.search_event.name
            != "prefysical_fuel_search_resolved"
            or self.consumption_event.name
            != "prefysical_eternal_fire_consumes_fuel"
        ):
            raise ValueError("Invalid maintenance event sequence.")

        if (
            self.consumption_event.logical_step
            != self.search_event.logical_step + 1
        ):
            raise ValueError("Nonconsecutive maintenance events.")

    @property
    def fuel_exhausted(self):
        return (
            self.consumption_event.details["flame_state"]
            == "embers"
        )

    def to_dict(self):
        return {
            "search_event": self.search_event.to_dict(),
            "consumption_event": (
                self.consumption_event.to_dict()
            ),
            "fuel_exhausted": self.fuel_exhausted,
        }


class PrefysicalFireOrigin:

    # Each attempt converts 5 % of the masculine
    # principle's currently available energy.
    FRICTION_ENERGY_RATIO = 0.05

    # Once wood itself is burning, it is consumed
    # gradually, not instantaneously.
    WOOD_CONSUMPTION_PER_STEP = 0.25

    def __init__(
        self,
        eternal_fire,
        serpent_d20,
        universe=None
    ):
        if not isinstance(
            eternal_fire,
            EternalFirePotential
        ):
            raise TypeError(
                "Prefysical fire requires "
                "the idea eternal_fire."
            )

        if (
            eternal_fire.name
            != "eternal_fire"
        ):
            raise ValueError(
                "Invalid eternal fire idea."
            )

        self.name = (
            "prefysical_fire_origin"
        )

        self.layer = "idea_universe"

        # Day 0 has no physical place.
        self.location = None
        self.physical_time = None
        self.physical_space = None

        self.logical_step = 0

        self.universe = universe
        self.eternal_fire = eternal_fire
        self.serpent_d20 = serpent_d20

        self.participants = [
            "serpent",
            "lilith",
            "pazuzu_masculine_principle"
        ]

        self.temperature_state = "freezing"

        # Serpent finds them.
        # They do not yet belong to the fire.
        self.materials = PrefysicalFireMaterials()

        self.thinking_prompt_given = False

        self.friction_active = False
        self.friction_attempts = 0

        # No energy disappears.
        self.energy_conversion = (
            PrefysicalFireEnergyConversion()
        )

        self.fire_significance_understood = False

        self.roles = PrefysicalFireRoles()

        self.state = PrefysicalFireOriginState.PREPARED
        self.history = []

    @property
    def state(self):
        return self._state

    @state.setter
    def state(self, state):
        if not isinstance(
            state,
            PrefysicalFireOriginState,
        ):
            raise TypeError(
                "Prefysical fire origin state must use "
                "PrefysicalFireOriginState."
            )

        self._state = state

    def begin(
        self,
        universe_tick=None
    ):
        if (
            self.state
            is not PrefysicalFireOriginState.PREPARED
        ):
            return self._event(
                name=(
                    "prefysical_fire_origin_"
                    "already_started"
                )
            )

        # Serpent gives the sticks to the
        # masculine principle.
        self.materials.handed_to = (
            "pazuzu_masculine_principle"
        )

        self.thinking_prompt_given = True
        self.friction_active = True

        self.state = (
            PrefysicalFireOriginState.SEEKING_WARMTH
        )

        event = self._event(
            name=(
                "prefysical_fire_origin_started"
            ),
            details={
                "temperature_state": (
                    self.temperature_state
                ),

                "materials": self.materials.to_dict(),

                "serpent_action": (
                    "finds_wood_and_hands_it_to_"
                    "masculine_principle"
                ),

                "serpent_prompt": (
                    "asks_masculine_principle_"
                    "to_think_how_to_get_warm"
                ),

                "masculine_principle_action": (
                    "rubs_wood_sticks"
                )
            }
        )

        UniverseLogger.event(
            "PREFYSICAL FIRE ORIGIN STARTED"
        )

        return event

    def attempt_ignition(
        self,
        rng=None,
        universe_tick=None
    ):
        if (
            self.eternal_fire.state
            is EternalFirePotentialState.BURNING
        ):
            event = self._event_object(
                name=(
                    "prefysical_eternal_fire_"
                    "already_burns"
                )
            )

            return (
                PrefysicalFireAlreadyBurningResult(
                    event=event,
                )
            )

        if not self.friction_active:
            raise RuntimeError(
                "Wood friction has not started."
            )

        self.friction_attempts += 1

        # ----------------------------------------------------
        # Pazuzu expends usable idea energy.
        #
        # It is not destroyed:
        #
        # masculine energy
        #       ->
        # friction / heat energy
        # ----------------------------------------------------

        energy_event = (
            self._convert_masculine_energy_to_heat()
        )

        # ----------------------------------------------------
        # Exactly one existing Serpent d20 roll
        # per fire attempt.
        #
        # We do NOT modify the d20 itself.
        # ----------------------------------------------------

        public_roll = (
            self.serpent_d20
            .roll_publicly(
                rng=rng,
                universe_tick=None
            )
        )

        hidden = (
            self.serpent_d20
            .hidden_resolution_for(
                public_roll.roll_id
            )
        )

        attempt_event = self._event_object(
            name=(
                "prefysical_fire_"
                "ignition_attempt"
            ),
            details={
                "attempt": (
                    self.friction_attempts
                ),
                "public_roll": (
                    public_roll.to_dict()
                ),
                "friction_active": True,
                "energy_conversion": (
                    energy_event.to_dict()
                ),
            }
        )

        if not hidden.fire_threshold_reached:
            return (
                PrefysicalFireIgnitionFailedResult(
                    public_roll=public_roll,
                    energy_conversion=energy_event,
                    attempt_event=attempt_event,
                )
            )

        # ----------------------------------------------------
        # SUCCESS:
        # the Eternal Fire NOW comes into existence.
        # ----------------------------------------------------

        self._actualize_eternal_fire(
            public_roll
        )

        ignition_event = self._event_object(
            name=(
                "prefysical_eternal_fire_ignited"
            ),
            details={
                "public_roll": (
                    public_roll.to_dict()
                ),
                "ignited_by": (
                    "pazuzu_masculine_principle"
                ),
                "flame_state": "small",
                "fuel": (
                    self.eternal_fire
                    .fuel
                    .to_dict()
                ),
                "heat_energy_j": (
                    self.eternal_fire
                    .heat_energy_j
                ),
            }
        )

        UniverseLogger.event(
            "PREFYSICAL ETERNAL FIRE IGNITED"
        )

        return (
            PrefysicalFireIgnitedResult(
                public_roll=public_roll,
                energy_conversion=energy_event,
                ignition_event=ignition_event,
            )
        )

    def understand_fire_significance(
        self
    ):
        if (
            self.eternal_fire.state
            is not EternalFirePotentialState.BURNING
        ):
            raise RuntimeError(
                "Fire cannot be understood "
                "before it exists."
            )

        if self.fire_significance_understood:
            return self._event(
                name=(
                    "prefysical_fire_significance_"
                    "already_understood"
                ),
                details={
                    "roles": self.roles.to_dict()
                }
            )

        # ----------------------------------------------------
        # Idea entities understand what just happened.
        # ----------------------------------------------------

        self.fire_significance_understood = True

        self.eternal_fire.set_meaning(
            EternalFireMeaning()
        )

        # ----------------------------------------------------
        # Roles now emerge from understanding the fire.
        # ----------------------------------------------------

        self.roles.fire_guardian = (
            "pazuzu_masculine_principle"
        )

        self.roles.fuel_seekers = [
            "lilith",
            "serpent"
        ]

        self.eternal_fire.guardian = (
            "pazuzu_masculine_principle"
        )

        self.eternal_fire.fuel_seekers = [
            "lilith",
            "serpent"
        ]

        self.state = (
            PrefysicalFireOriginState
            .FIRE_GUARDED_FUEL_SEARCH_ACTIVE
        )

        self._refresh_eternal_fire_boundary()

        return self._event(
            name=(
                "prefysical_fire_significance_"
                "understood"
            ),
            details={
                "meaning": self.eternal_fire.meaning.to_dict(),

                "fire_guardian": (
                    "pazuzu_masculine_principle"
                ),

                "fuel_seekers": [
                    "lilith",
                    "serpent"
                ],

                "guardian_action": (
                    "guards_fire"
                ),

                "fuel_seeker_action": (
                    "search_for_something_"
                    "to_feed_fire"
                )
            }
        )

    def return_first_fuel(self):
        """Publish the first return of Lilith and Serpent.

        Each seeker brings one small dry stick.
        The guardian adds both sticks to the existing fire.

        This is a one-time story event, not an unlimited
        fuel-generation operation.
        """

        event_name = (
            "prefysical_first_fuel_return"
        )

        for event in self.history:
            if event.name == event_name:
                return event

        fire = self.eternal_fire

        if (
            not fire.actualized
            or fire.state
            is not EternalFirePotentialState.BURNING
        ):
            raise RuntimeError(
                "First fuel requires an existing fire."
            )

        if (
            not self.fire_significance_understood
            or self.state
            is not PrefysicalFireOriginState
            .FIRE_GUARDED_FUEL_SEARCH_ACTIVE
        ):
            raise RuntimeError(
                "Fire guardian and fuel seekers "
                "must first be established."
            )

        guardian_name = (
            "pazuzu_masculine_principle"
        )

        seeker_names = (
            "lilith",
            "serpent",
        )

        if (
            self.roles.fire_guardian != guardian_name
            or fire.guardian != guardian_name
            or tuple(self.roles.fuel_seekers)
            != seeker_names
            or tuple(fire.fuel_seekers)
            != seeker_names
        ):
            raise RuntimeError(
                "Inconsistent fire maintenance roles."
            )

        if self.universe is None:
            raise RuntimeError(
                "First fuel requires Idea context."
            )

        guardian = self._masculine_principle()

        world = self.universe.world

        seekers = tuple(
            world.get(name)
            for name in seeker_names
        )

        if not all(
            isinstance(actor, SocialEntity)
            and actor.name == name
            for actor, name in zip(
                seekers,
                seeker_names,
            )
        ):
            raise TypeError(
                "First fuel requires canonical "
                "Lilith and Serpent objects."
            )

        if len({
            id(guardian),
            *(id(actor) for actor in seekers),
        }) != 3:
            raise ValueError(
                "Fire participants must be distinct."
            )

        old_fuel = fire.fuel

        # No new law of extinction or reignition is
        # inferred from the existing embers state.
        if (
            old_fuel.total <= 0.0
            or fire.flame_state == "embers"
        ):
            raise RuntimeError(
                "Ember recovery is not defined."
            )

        projection = world.get(
            "idea_entities"
        )

        if (
            not isinstance(projection, dict)
            or "eternal_fire" not in projection
        ):
            raise RuntimeError(
                "Idea fire projection unavailable."
            )

        new_fuel = EternalFireFuel(
            dry_grass=old_fuel.dry_grass,
            wood_sticks=old_fuel.wood_sticks + 2.0,
            wood_added_by=guardian_name,
        )

        old_flame_state = fire.flame_state
        old_projection = projection["eternal_fire"]
        old_step = self.logical_step
        old_history = tuple(self.history)

        try:
            fire.set_fuel(new_fuel)
            fire.flame_state = "small"

            self._refresh_eternal_fire_boundary()

            event = self._event_object(
                name=event_name,
                details={
                    "deliveries": (
                        ("lilith", 1),
                        ("serpent", 1),
                    ),
                    "material": "small_dry_wood_stick",
                    "added_by": guardian_name,
                    "wood_before": (
                        old_fuel.wood_sticks
                    ),
                    "wood_after": (
                        new_fuel.wood_sticks
                    ),
                    "total_wood_added": 2,
                    "remaining_fuel": (
                        new_fuel.to_dict()
                    ),
                    "flame_state": "small",
                },
            )

        except BaseException:
            fire.set_fuel(old_fuel)
            fire.flame_state = old_flame_state
            projection["eternal_fire"] = old_projection
            self.logical_step = old_step
            self.history[:] = old_history
            raise

        return event


    def search_fuel(self, *, rng=None):
        """Resolve another fuel search with the existing Serpent d20.

        The hidden plan's effect count determines the number
        of successful seekers. Quantum effect names retain
        their existing meaning and are not executed here.
        """

        import math
        import random

        from core.entity.serpent_d20 import (
            SerpentD20,
            SerpentResolvedConsequence,
        )

        fire = self.eternal_fire

        if (
            not fire.actualized
            or fire.state
            is not EternalFirePotentialState.BURNING
        ):
            raise RuntimeError(
                "Fuel search requires an existing fire."
            )

        if (
            not self.fire_significance_understood
            or self.state
            is not PrefysicalFireOriginState
            .FIRE_GUARDED_FUEL_SEARCH_ACTIVE
        ):
            raise RuntimeError(
                "Fire maintenance roles are required."
            )

        if not any(
            event.name == "prefysical_first_fuel_return"
            for event in self.history
        ):
            raise RuntimeError(
                "First fuel return must precede further searches."
            )

        guardian_name = "pazuzu_masculine_principle"
        seeker_names = ("lilith", "serpent")

        if (
            self.roles.fire_guardian != guardian_name
            or fire.guardian != guardian_name
            or tuple(self.roles.fuel_seekers) != seeker_names
            or tuple(fire.fuel_seekers) != seeker_names
        ):
            raise RuntimeError(
                "Inconsistent fire maintenance roles."
            )

        guardian = self._masculine_principle()
        world = self.universe.world

        seekers = tuple(
            world.get(name)
            for name in seeker_names
        )

        if not all(
            isinstance(actor, SocialEntity)
            and actor.name == name
            for actor, name in zip(seekers, seeker_names)
        ):
            raise TypeError(
                "Fuel search requires canonical seekers."
            )

        if len({
            id(guardian),
            *(id(actor) for actor in seekers),
        }) != 3:
            raise ValueError(
                "Fire participants must be distinct."
            )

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
                "Invalid current fire fuel."
            )

        if (
            old_fuel.total <= 0.0
            or fire.flame_state == "embers"
        ):
            raise RuntimeError(
                "Ember recovery is not defined."
            )

        projection = world.get("idea_entities")

        if (
            not isinstance(projection, dict)
            or "eternal_fire" not in projection
        ):
            raise RuntimeError(
                "Idea fire projection unavailable."
            )

        die = self.serpent_d20

        if not isinstance(die, SerpentD20):
            raise TypeError(
                "Existing SerpentD20 object required."
            )

        rng = random if rng is None else rng

        getstate = getattr(rng, "getstate", None)
        setstate = getattr(rng, "setstate", None)

        reversible_rng = (
            callable(getstate)
            and callable(setstate)
        )

        rng_state = (
            getstate()
            if reversible_rng
            else None
        )

        old_count = die.roll_count
        old_public = tuple(die.public_history)
        old_hidden = tuple(die._hidden_history)
        old_resolutions = tuple(die.roll_resolver.history)

        old_flame = fire.flame_state
        old_projection = projection["eternal_fire"]
        old_step = self.logical_step
        old_history = tuple(self.history)

        try:
            # One existing public d20 roll.
            public_roll = die.roll_publicly(
                rng=rng,
                universe_tick=None,
            )

            hidden = die.hidden_resolution_for(
                public_roll.roll_id
            )

            if (
                hidden is None
                or hidden.value != public_roll.value
                or hidden.resolved_consequences
            ):
                raise RuntimeError(
                    "Invalid fresh hidden resolution."
                )

            effect_count = len(
                hidden.possible_consequences
            )

            if not 0 <= effect_count <= 6:
                raise RuntimeError(
                    "Unsupported hidden effect count."
                )

            if effect_count <= 1:
                found_by = ()

            elif effect_count <= 3:
                selected = rng.choice(seeker_names)

                if selected not in seeker_names:
                    raise RuntimeError(
                        "Invalid fuel seeker selection."
                    )

                found_by = (selected,)

            else:
                found_by = seeker_names

            added = len(found_by)

            if added:
                wood_after = (
                    old_fuel.wood_sticks + float(added)
                )

                if (
                    not math.isfinite(wood_after)
                    or wood_after - old_fuel.wood_sticks
                    != float(added)
                ):
                    raise ValueError(
                        "Fuel addition is not representable."
                    )

                fire.set_fuel(
                    EternalFireFuel(
                        dry_grass=old_fuel.dry_grass,
                        wood_sticks=wood_after,
                        wood_added_by=guardian_name,
                    )
                )

                fire.flame_state = "small"

                self._refresh_eternal_fire_boundary()

            event = self._event_object(
                name="prefysical_fuel_search_resolved",
                details={
                    "public_roll": public_roll.to_dict(),
                    "deliveries": tuple(
                        (name, 1)
                        for name in found_by
                    ),
                    "total_wood_added": added,
                    "wood_before": old_fuel.wood_sticks,
                    "wood_after": fire.fuel.wood_sticks,
                    "added_by": (
                        guardian_name if added else None
                    ),
                    "remaining_fuel": fire.fuel.to_dict(),
                    "flame_state": fire.flame_state,
                },
            )

            # Actual observed fuel result is associated
            # with the same roll in its hidden history.
            recorded = die.record_resolved_consequences(
                public_roll.roll_id,
                (
                    SerpentResolvedConsequence(
                        consequence="prefysical_fuel_search",
                        result=event,
                    ),
                ),
            )

            if recorded is not hidden:
                raise RuntimeError(
                    "Fuel consequence was not recorded."
                )

        except BaseException:
            fire.set_fuel(old_fuel)
            fire.flame_state = old_flame

            projection["eternal_fire"] = old_projection

            self.logical_step = old_step
            self.history[:] = old_history

            die.roll_count = old_count
            die.public_history[:] = old_public
            die._hidden_history[:] = old_hidden

            die.roll_resolver.history[:] = (
                old_resolutions
            )

            if reversible_rng:
                setstate(rng_state)

            raise

        return event


    def maintenance_step(self, *, rng=None):
        """One logical fuel search and consumption cycle."""

        import random

        rng = random if rng is None else rng

        getstate = getattr(rng, "getstate", None)
        setstate = getattr(rng, "setstate", None)

        if (
            not rng
            or not callable(getstate)
            or not callable(setstate)
        ):
            raise TypeError(
                "Maintenance requires a reversible RNG."
            )

        fire = self.eternal_fire

        if (
            not fire.actualized
            or fire.state
            is not EternalFirePotentialState.BURNING
        ):
            raise RuntimeError(
                "Maintenance requires an existing fire."
            )

        if (
            fire.fuel.total <= 0.0
            or fire.flame_state == "embers"
        ):
            raise RuntimeError(
                "Ember recovery is not defined."
            )

        if self.universe is None:
            raise RuntimeError(
                "Maintenance requires Idea context."
            )

        projection = self.universe.world.get(
            "idea_entities"
        )

        if (
            not isinstance(projection, dict)
            or "eternal_fire" not in projection
        ):
            raise RuntimeError(
                "Idea fire projection unavailable."
            )

        rng_state = getstate()

        die = self.serpent_d20

        old_count = die.roll_count
        old_public = tuple(die.public_history)
        old_hidden = tuple(die._hidden_history)
        old_resolutions = tuple(
            die.roll_resolver.history
        )

        old_fuel = fire.fuel

        old_fuel_values = (
            old_fuel.dry_grass,
            old_fuel.wood_sticks,
            old_fuel.wood_added_by,
        )

        old_flame = fire.flame_state
        old_consumption = fire.fuel_consumed_last_step

        old_projection = projection["eternal_fire"]
        old_step = self.logical_step
        old_history = tuple(self.history)

        try:
            search_event = self.search_fuel(
                rng=rng
            )

            consumption_event = self.advance_fire()

            result = PrefysicalFireMaintenanceResult(
                search_event=search_event,
                consumption_event=consumption_event,
            )

            if die.roll_count != old_count + 1:
                raise RuntimeError(
                    "Maintenance requires exactly one roll."
                )

            if (
                len(self.history)
                != len(old_history) + 2
                or self.history[-2] is not search_event
                or self.history[-1] is not consumption_event
            ):
                raise RuntimeError(
                    "Invalid maintenance history."
                )

        except BaseException:

            (
                old_fuel.dry_grass,
                old_fuel.wood_sticks,
                old_fuel.wood_added_by,
            ) = old_fuel_values

            fire.set_fuel(old_fuel)
            fire.flame_state = old_flame

            # Restore None as well as an earlier
            # canonical consumption record.
            fire._fuel_consumed_last_step = (
                old_consumption
            )

            projection["eternal_fire"] = old_projection

            self.logical_step = old_step
            self.history[:] = old_history

            die.roll_count = old_count
            die.public_history[:] = old_public
            die._hidden_history[:] = old_hidden

            die.roll_resolver.history[:] = (
                old_resolutions
            )

            setstate(rng_state)

            raise

        return result


    def advance_fire(
        self
    ):
        if (
            self.eternal_fire.state
            is not EternalFirePotentialState.BURNING
        ):
            raise RuntimeError(
                "Eternal fire is not burning."
            )

        fuel = self.eternal_fire.fuel
        consumed = fuel.consume_next(
            wood_step=self.WOOD_CONSUMPTION_PER_STEP
        )

        if fuel.total <= 0.0:
            self.eternal_fire.flame_state = "embers"

        elif fuel.wood_sticks < 1.0:
            self.eternal_fire.flame_state = "small_weakening"

        else:
            self.eternal_fire.flame_state = "small"

        self.eternal_fire.record_fuel_consumption(
            consumed
        )

        self._refresh_eternal_fire_boundary()

        return self._event(
            name=(
                "prefysical_eternal_fire_"
                "consumes_fuel"
            ),
            details={
                "consumed": consumed.to_dict(),

                "remaining_fuel": fuel.to_dict(),

                "flame_state": (
                    self.eternal_fire.flame_state
                )
            }
        )

    def _convert_masculine_energy_to_heat(
        self
    ):
        masculine = (
            self._masculine_principle()
        )

        before = float(
            masculine.energy_j
        )

        converted = (
            before
            * self.FRICTION_ENERGY_RATIO
        )

        converted = min(
            before,
            max(
                0.0,
                converted
            )
        )

        after = before - converted
        masculine.energy_j = after

        self.energy_conversion.masculine_energy_spent_j += (
            converted
        )

        self.energy_conversion.friction_heat_j += (
            converted
        )



        return (
            PrefysicalFireEnergyConversionEvent(
                source=(
                    "pazuzu_masculine_principle"
                ),
                source_energy_before_j=before,
                source_energy_after_j=after,
                converted_to_friction_heat_j=(
                    converted
                ),
                friction_heat_total_j=(
                    self.energy_conversion
                    .friction_heat_j
                ),
            )
        )

    def _actualize_eternal_fire(
        self,
        public_roll
    ):
        self.eternal_fire.state = (
            EternalFirePotentialState.BURNING
        )

        self.eternal_fire.actualized = True

        self.eternal_fire.type = "idea_focal_point"

        self.eternal_fire.ignited_by = (
            "pazuzu_masculine_principle"
        )

        self.eternal_fire.physical_time = None

        self.eternal_fire.physical_location = None

        self.eternal_fire.ignited_at_idea_tick = None

        self.eternal_fire.ignited_at_logical_step = (
            self.logical_step + 1
        )

        # ----------------------------------------------------
        # The initial flame is deliberately small.
        #
        # Dry grass catches.
        # Pazuzu lays the two sticks onto it.
        # ----------------------------------------------------

        self.eternal_fire.flame_state = "small"

        self.eternal_fire.set_fuel(
            EternalFireFuel(
                dry_grass=1.0,
                wood_sticks=float(
                    self.materials.wood_sticks
                ),
                wood_added_by=(
                    "pazuzu_masculine_principle"
                ),
            )
        )

        # All friction heat generated by all attempts
        # becomes the initial heat of the fire.
        self.eternal_fire.heat_energy_j = (
            self.energy_conversion.friction_heat_j
        )

        self.eternal_fire.origin_roll_id = public_roll.roll_id

        self.friction_active = False
        self.state = (
            PrefysicalFireOriginState.FIRE_BURNING
        )
        self._refresh_eternal_fire_boundary()

    def _refresh_eternal_fire_boundary(
        self
    ):
        if self.universe is None:
            return

        idea_entities = self.universe.world.get(
            "idea_entities"
        )

        if isinstance(idea_entities, dict):
            idea_entities["eternal_fire"] = (
                self.eternal_fire.to_dict()
            )

    def _masculine_principle(
        self
    ):
        if self.universe is None:
            raise RuntimeError(
                "Prefysical fire origin requires "
                "Universe for energy conversion."
            )

        masculine = (
            self.universe.world.get(
                "pazuzu_masculine_principle"
            )
        )

        if masculine is None:
            raise RuntimeError(
                "Pazuzu masculine principle "
                "is missing."
            )

        if not isinstance(masculine, SocialEntity):
            raise TypeError(
                "Pazuzu masculine principle "
                "requires SocialEntity."
            )

        return masculine

    def record_event(
        self,
        event
    ):
        if not isinstance(
            event,
            PrefysicalFireEvent
        ):
            raise TypeError(
                "Prefysical fire history requires "
                "a PrefysicalFireEvent object."
            )

        self.history.append(
            event
        )

        return event

    def _event_object(
        self,
        name,
        universe_tick=None,
        details=None
    ):
        self.logical_step += 1

        event = PrefysicalFireEvent(
            name=name,
            layer=self.layer,
            logical_step=self.logical_step,
            participants=tuple(
                self.participants
            ),
            details=(
                details or {}
            ),
        )

        self.record_event(
            event
        )

        return event

    def _event(
        self,
        name,
        universe_tick=None,
        details=None
    ):
        return self._event_object(
            name=name,
            universe_tick=universe_tick,
            details=details,
        )

    @property
    def public_state(
        self
    ):
        return {
            "name": self.name,
            "layer": self.layer,
            "location": None,

            "physical_time": None,
            "physical_space": None,

            "logical_step": (
                self.logical_step
            ),

            "participants": list(
                self.participants
            ),

            "temperature_state": (
                self.temperature_state
            ),

            "materials": self.materials.to_dict(),

            "thinking_prompt_given": (
                self.thinking_prompt_given
            ),

            "friction_active": (
                self.friction_active
            ),

            "friction_attempts": (
                self.friction_attempts
            ),

            "energy_conversion": (
                self.energy_conversion.to_dict()
            ),

            "fire_significance_understood": (
                self.fire_significance_understood
            ),

            "roles": self.roles.to_dict(),

            "state": self.state.value,

            "history": [
                deepcopy(
                    event.to_dict()
                )
                for event in self.history
            ]
        }
