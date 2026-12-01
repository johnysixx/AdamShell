from copy import deepcopy

from genesis.day0_state import (
    GenesisDay0PrinciplesPresentEvent,
    GenesisDay0State,
)
from idea_entities.prefysical_fire_origin import (
    PrefysicalFireAlreadyBurningResult,
    PrefysicalFireIgnitedResult,
)
from idea_entities.prefysical_fire_origin_state import (
    PrefysicalFireOriginState,
)
from idea_entities.eternal_fire_potential_state import (
    EternalFirePotentialState,
)


def _snapshot_day0_history_value(value):
    to_dict = getattr(value, "to_dict", None)

    if callable(to_dict):
        return deepcopy(to_dict())

    return deepcopy(value)


def _snapshot_genesis_day0_state(state):
    return {
        "name": state.name,
        "status": state.status,
        "physical_time_exists": state.physical_time_exists,
        "physical_space_exists": state.physical_space_exists,
        "history": [
            _snapshot_day0_history_value(item)
            for item in state.history
        ],
    }


class GenesisDay0:
    """
    First canonical sequence inside Idea Universe.

    There is no physical time and no physical space.
    Events are ordered only by logical precedence.
    """

    REQUIRED_PRINCIPLES = (
        "serpent",
        "lilith",
        "pazuzu_masculine_principle"
    )

    def __init__(
        self,
        universe,
        idea_entities
    ):
        self.universe = universe
        self.idea_entities = (
            idea_entities
        )

        self.fire_origin = (
            idea_entities
            .prefysical_fire_origin
        )

        self.genesis_day0_state = GenesisDay0State()
        self.state = self.genesis_day0_state

    @property
    def status(self):
        return self.genesis_day0_state.status

    @status.setter
    def status(self, value):
        self.genesis_day0_state.status = value

    @property
    def history(self):
        return self.genesis_day0_state.history

    def verify_principles(
        self
    ):
        missing = [
            key
            for key
            in self.REQUIRED_PRINCIPLES
            if key not in self.universe.world
        ]

        if missing:
            raise RuntimeError(
                "Genesis Day 0 requires "
                "existing idea principles: "
                f"{missing}"
            )

        event = (
            GenesisDay0PrinciplesPresentEvent(
                participants=(
                    self.REQUIRED_PRINCIPLES
                ),
            )
        )

        self.history.append(
            event
        )

        self.status = (
            "ready_for_fire_origin"
        )

        return event

    def begin_fire_origin(
        self
    ):
        if (
            self.status
            == "principles_required"
        ):
            self.verify_principles()

        event = self.fire_origin.begin(
            universe_tick=None
        )

        self.history.append(
            event
        )

        self.status = (
            "seeking_warmth"
        )

        return event

    def attempt_fire(
        self,
        rng=None
    ):
        if (
            self.status
            == "principles_required"
        ):
            self.verify_principles()

        if (
            self.fire_origin.state
            is PrefysicalFireOriginState.PREPARED
        ):
            self.begin_fire_origin()

        result = (
            self.fire_origin
            .attempt_ignition(
                rng=rng,
                universe_tick=None
            )
        )

        self.history.append(
            result
        )

        if isinstance(
            result,
            (
                PrefysicalFireIgnitedResult,
                PrefysicalFireAlreadyBurningResult,
            ),
        ):
            self.status = (
                "eternal_fire_exists"
            )

        else:
            self.status = (
                "seeking_warmth"
            )

        return result

    def understand_fire(
        self
    ):
        if not self.eternal_fire_exists:
            raise RuntimeError(
                "The Eternal Fire does not yet exist."
            )

        result = (
            self.fire_origin
            .understand_fire_significance()
        )

        self.history.append(
            result
        )

        self.status = (
            "fire_guarded_fuel_search_active"
        )

        return result

    def return_first_fuel(self):
        """Continue the established prefysical fire story."""

        if not self.eternal_fire_exists:
            raise RuntimeError(
                "The Eternal Fire does not yet exist."
            )

        event = (
            self.fire_origin.return_first_fuel()
        )

        if not any(
            item is event
            for item in self.history
        ):
            self.history.append(event)

        return event


    def search_fuel(self, *, rng=None):
        """Continue fuel maintenance in Idea Universe."""

        if not self.eternal_fire_exists:
            raise RuntimeError(
                "The Eternal Fire does not yet exist."
            )

        event = self.fire_origin.search_fuel(
            rng=rng
        )

        self.history.append(event)

        return event


    def maintenance_step(self, *, rng=None):
        """Advance the existing Idea fire maintenance."""

        if not self.eternal_fire_exists:
            raise RuntimeError(
                "The Eternal Fire does not yet exist."
            )

        result = self.fire_origin.maintenance_step(
            rng=rng
        )

        self.history.extend((
            result.search_event,
            result.consumption_event,
        ))

        return result


    def advance_fire(
        self
    ):
        if not self.eternal_fire_exists:
            raise RuntimeError(
                "The Eternal Fire does not yet exist."
            )

        result = (
            self.fire_origin
            .advance_fire()
        )

        self.history.append(
            result
        )

        return result

    @property
    def eternal_fire_exists(
        self
    ):
        fire = (
            self.idea_entities
            .eternal_fire
        )

        return bool(
            fire.actualized
            and fire.state
            is EternalFirePotentialState.BURNING
        )

    @property
    def public_state(
        self
    ):
        state_snapshot = _snapshot_genesis_day0_state(
            self.genesis_day0_state
        )

        return {
            "name": self.genesis_day0_state.name,
            "state": self.status,

            "physical_time_exists": (
                self.genesis_day0_state.physical_time_exists
            ),
            "physical_space_exists": (
                self.genesis_day0_state.physical_space_exists
            ),

            "eternal_fire_exists": (
                self.eternal_fire_exists
            ),

            "history": deepcopy(
                state_snapshot[
                    "history"
                ]
            ),

            "genesis_day0_state": (
                state_snapshot
            )
        }
