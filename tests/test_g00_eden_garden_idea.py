from dataclasses import FrozenInstanceError

import pytest

from meeting_place.bar_objects import (
    BarDrinkWager,
    BarWagerDecisionMethod,
)

from test_g00_shared_day0_first_bar_shift import (
    make_shared_scene,
    bind,
)


@pytest.fixture
def scene():
    universe, fire_story = make_shared_scene()

    story = bind(universe, fire_story)

    story.advance_to_lilith_entry()
    story.god_leaves_library_and_enters_bar()

    # Supply the already agreed wager as the starting
    # condition of this continuation contract.
    wager = BarDrinkWager()
    wager.accept("lilith")

    wager.add_participant(
        participant="god",
        wager_type="three_way_drink_wager",
    )

    proposal = BarWagerDecisionMethod(
        type="tasting_panel",
        judges=["bartender", "bouncer"],
    )

    proposal.accept(
        participants=["lilith", "god", "serpent"]
    )

    proposal.bouncer_accepted = True

    wager.tasting_panel_proposal = proposal

    wager.decision_method = BarWagerDecisionMethod(
        type="tasting_panel",
        judges=["bartender", "bouncer"],
    )

    story.serpent_lilith_drink_wager = wager
    story.meeting_place.bouncer.wager_judge = True

    return story


def test_eden_idea_is_born_in_bar(scene):
    universe = scene.universe
    bar = scene.meeting_place

    history_before = tuple(scene.history)
    bar_events_before = tuple(bar.events)

    wager = scene.serpent_lilith_drink_wager
    wager_before = wager.to_dict()

    idea_entities_before = tuple(
        universe.idea_universe.entities
    )

    bar_entities_before = tuple(bar.entities)

    world_before = dict(universe.world)

    reservoir = bar.lemonade_reservoir

    lemonade_before = (
        reservoir.amount_litres,
        reservoir.total_served_litres,
        tuple(reservoir.events),
    )

    clocks_before = (
        universe.universe_tick,
        universe.idea_universe.tick_count,
        bar.bar_clock.tick_count,
        bar.bar_clock.time_text,
    )

    result = scene.continue_to_eden_garden_idea()

    from genesis.day0_eden_garden_idea import (
        EdenGardenConversation,
        LilithOrdersCronenbergLemonadeEvent,
        GodProposesEdenGardenEvent,
        EdenGardenIdea,
    )

    assert isinstance(
        result,
        EdenGardenConversation,
    )

    assert scene.eden_garden_conversation is result

    assert isinstance(
        result.order,
        LilithOrdersCronenbergLemonadeEvent,
    )

    assert result.order.guest == "lilith"
    assert result.order.recipient == "bartender"
    assert result.order.drink == "lemonade"
    assert result.order.source == "cronenberg_processing"

    assert isinstance(
        result.proposal,
        GodProposesEdenGardenEvent,
    )

    assert result.proposal.speaker == "god"
    assert result.proposal.listeners == (
        "lilith",
        "serpent",
    )

    assert isinstance(
        result.idea,
        EdenGardenIdea,
    )

    assert result.idea is result.proposal.idea
    assert result.idea.name == "eden"
    assert result.idea.form == "garden"
    assert result.idea.status == "idea"
    assert result.idea.proposed_by == "god"

    assert tuple(scene.history) == history_before + (
        result.order,
        result.proposal,
    )

    assert tuple(bar.events) == bar_events_before + (
        result.order,
        result.proposal,
    )

    assert scene.serpent_lilith_drink_wager is wager
    assert wager.to_dict() == wager_before
    assert wager.resolved is False
    assert wager.winner is None

    assert tuple(
        universe.idea_universe.entities
    ) == idea_entities_before

    assert tuple(bar.entities) == bar_entities_before

    assert universe.world.keys() == world_before.keys()

    assert all(
        universe.world[key] is value
        for key, value in world_before.items()
    )

    assert lemonade_before == (
        reservoir.amount_litres,
        reservoir.total_served_litres,
        tuple(reservoir.events),
    )

    assert clocks_before == (
        universe.universe_tick,
        universe.idea_universe.tick_count,
        bar.bar_clock.tick_count,
        bar.bar_clock.time_text,
    )

    assert universe.physical_universe_started is False


def test_repeated_continuation_does_not_duplicate(scene):
    first = scene.continue_to_eden_garden_idea()

    history = tuple(scene.history)
    events = tuple(scene.meeting_place.events)

    second = scene.continue_to_eden_garden_idea()

    assert first is second
    assert first.idea is second.idea
    assert tuple(scene.history) == history
    assert tuple(scene.meeting_place.events) == events


def test_eden_idea_is_immutable(scene):
    result = scene.continue_to_eden_garden_idea()

    with pytest.raises(FrozenInstanceError):
        result.idea.form = "physical_world"

    with pytest.raises(FrozenInstanceError):
        result.order.guest = "serpent"


@pytest.mark.parametrize(
    "condition",
    (
        "unaccepted_wager",
        "resolved_wager",
        "missing_god",
        "physical_started",
        "missing_judge_acceptance",
    ),
)
def test_invalid_continuation_is_rejected(
    scene,
    condition,
):
    universe = scene.universe
    bar = scene.meeting_place
    wager = scene.serpent_lilith_drink_wager

    if condition == "unaccepted_wager":
        wager.accepted = False

    elif condition == "resolved_wager":
        wager.resolved = True

    elif condition == "missing_god":
        bar.entities.remove(scene.god)

    elif condition == "physical_started":
        universe.physical_universe_started = True

    elif condition == "missing_judge_acceptance":
        wager.tasting_panel_proposal.bouncer_accepted = False

    history = tuple(scene.history)
    events = tuple(bar.events)

    with pytest.raises(RuntimeError):
        scene.continue_to_eden_garden_idea()

    assert scene.eden_garden_conversation is None
    assert tuple(scene.history) == history
    assert tuple(bar.events) == events


def test_failed_publication_can_be_retried(
    scene,
    monkeypatch,
):
    bar = scene.meeting_place

    history = scene.history
    events = bar.events

    history_before = tuple(history)
    events_before = tuple(events)

    emit = bar.emit_event

    reached = []

    def fail_after_proposal(event):
        emit(event)

        if event.name == "god_proposes_eden_garden":
            reached.append(event)

            raise RuntimeError(
                "EDEN_INJECTED_PUBLICATION_FAILURE"
            )

    with monkeypatch.context() as patch:

        patch.setattr(
            bar,
            "emit_event",
            fail_after_proposal,
        )

        with pytest.raises(
            RuntimeError,
            match="EDEN_INJECTED_PUBLICATION_FAILURE",
        ):
            scene.continue_to_eden_garden_idea()

    assert len(reached) == 1

    assert scene.eden_garden_conversation is None
    assert scene.history is history
    assert bar.events is events

    assert tuple(history) == history_before
    assert tuple(events) == events_before

    result = scene.continue_to_eden_garden_idea()

    assert tuple(history) == history_before + (
        result.order,
        result.proposal,
    )

    assert tuple(events) == events_before + (
        result.order,
        result.proposal,
    )


def test_eden_history_serialization_boundary(scene):
    result = scene.continue_to_eden_garden_idea()

    checkpoint = scene.checkpoint()

    order = checkpoint["history"][-2]
    proposal = checkpoint["history"][-1]

    assert order == result.order.to_dict()
    assert proposal == result.proposal.to_dict()

    assert proposal["idea"]["name"] == "eden"

    proposal["idea"]["form"] = "changed"

    assert result.idea.form == "garden"
