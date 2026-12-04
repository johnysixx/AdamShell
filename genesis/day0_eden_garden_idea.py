"""The first idea of Eden is born during the Day0 wager."""

from dataclasses import dataclass, field

from meeting_place.bar_objects import BarDrinkWager

from universe.universe_phase_transaction import (
    PhaseObjectSnapshot,
)


@dataclass(frozen=True, slots=True)
class EdenGardenIdea:
    name: str = field(
        default="eden",
        init=False,
    )

    form: str = field(
        default="garden",
        init=False,
    )

    status: str = field(
        default="idea",
        init=False,
    )

    proposed_by: str = field(
        default="god",
        init=False,
    )

    def to_dict(self):
        return {
            "name": self.name,
            "form": self.form,
            "status": self.status,
            "proposed_by": self.proposed_by,
        }


@dataclass(frozen=True, slots=True)
class LilithOrdersCronenbergLemonadeEvent:
    name: str = field(
        default="lilith_orders_cronenberg_lemonade",
        init=False,
    )

    guest: str = field(
        default="lilith",
        init=False,
    )

    recipient: str = field(
        default="bartender",
        init=False,
    )

    drink: str = field(
        default="lemonade",
        init=False,
    )

    source: str = field(
        default="cronenberg_processing",
        init=False,
    )

    def to_dict(self):
        return {
            "name": self.name,
            "guest": self.guest,
            "recipient": self.recipient,
            "drink": self.drink,
            "source": self.source,
        }


@dataclass(frozen=True, slots=True)
class GodProposesEdenGardenEvent:
    idea: EdenGardenIdea

    name: str = field(
        default="god_proposes_eden_garden",
        init=False,
    )

    speaker: str = field(
        default="god",
        init=False,
    )

    listeners: tuple[str, ...] = field(
        default=("lilith", "serpent"),
        init=False,
    )

    def __post_init__(self):
        if type(self.idea) is not EdenGardenIdea:
            raise TypeError(
                "Canonical EdenGardenIdea required."
            )

    def to_dict(self):
        return {
            "name": self.name,
            "speaker": self.speaker,
            "listeners": list(self.listeners),
            "idea": self.idea.to_dict(),
        }


@dataclass(frozen=True, slots=True)
class EdenGardenConversation:
    order: LilithOrdersCronenbergLemonadeEvent
    proposal: GodProposesEdenGardenEvent

    @property
    def idea(self):
        return self.proposal.idea

    def __post_init__(self):
        if type(self.order) is not (
            LilithOrdersCronenbergLemonadeEvent
        ):
            raise TypeError(
                "Canonical lemonade order required."
            )

        if type(self.proposal) is not (
            GodProposesEdenGardenEvent
        ):
            raise TypeError(
                "Canonical Eden proposal required."
            )


def continue_to_eden_garden_idea(scene):

    universe = scene.universe
    bar = scene.meeting_place

    if universe.physical_universe_started:
        raise RuntimeError(
            "Eden idea conversation requires Day0."
        )

    existing = scene.eden_garden_conversation

    if existing is not None:
        return existing

    if not getattr(
        bar.bartender,
        "shift_active",
        False,
    ):
        raise RuntimeError(
            "An active bartender shift is required."
        )

    wager = getattr(
        scene,
        "serpent_lilith_drink_wager",
        None,
    )

    if (
        not isinstance(wager, BarDrinkWager)
        or not wager.accepted
        or wager.resolved
        or len(wager.participants) != 3
        or set(wager.participants) != {
            "lilith",
            "god",
            "serpent",
        }
    ):
        raise RuntimeError(
            "Accepted unresolved three-way wager required."
        )

    method = wager.decision_method
    panel = wager.tasting_panel_proposal

    if (
        method is None
        or method.type != "tasting_panel"
        or set(method.judges) != {
            "bartender",
            "bouncer",
        }
        or panel is None
        or panel.accepted is not True
        or panel.bouncer_accepted is not True
        or not getattr(
            bar.bouncer,
            "wager_judge",
            False,
        )
    ):
        raise RuntimeError(
            "Accepted wager judges required."
        )

    actors = (
        scene.lilith,
        scene.god,
        scene.serpent,
    )

    if (
        any(actor is None for actor in actors)
        or len({id(actor) for actor in actors}) != 3
        or any(
            sum(
                guest is actor
                for guest in bar.entities
            ) != 1
            for actor in actors
        )
    ):
        raise RuntimeError(
            "All three canonical guests must be in the bar."
        )

    order = LilithOrdersCronenbergLemonadeEvent()

    proposal = GodProposesEdenGardenEvent(
        idea=EdenGardenIdea(),
    )

    result = EdenGardenConversation(
        order=order,
        proposal=proposal,
    )

    snapshot = PhaseObjectSnapshot(
        universe,
        (
            scene.history,
            bar.events,
            bar.back_room_black_box,
            bar.bartender,
        ),
    )

    try:
        # Lilith orders first.
        bar.emit_event(order)
        scene.history.append(order)

        # The drink has not been served yet.
        # God proposes the garden in the meantime.
        bar.emit_event(proposal)
        scene.history.append(proposal)

    except BaseException:
        snapshot.restore()
        raise

    scene._eden_garden_conversation = result

    return result
