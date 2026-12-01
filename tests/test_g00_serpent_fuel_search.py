"""Fuel maintenance uses the existing Serpent d20."""

import random

import pytest

from core.entity.social_entity import SocialEntity
from genesis.day0 import GenesisDay0
from idea_entities import IdeaEntities
from universe.universe import Universe


class FixedRng:

    def __init__(
        self,
        value,
        count=2,
        choose_last=False,
    ):
        self.value = value
        self.count = count
        self.choose_last = choose_last
        self.used = False

    def randint(self, start, end):

        if not self.used:
            self.used = True
            return self.value

        assert start <= self.count <= end

        return self.count

    def random(self):
        return 0.99

    def choice(self, sequence):
        return (
            sequence[-1]
            if self.choose_last
            else sequence[0]
        )

    def sample(self, population, k):
        return list(population)[:k]

    def shuffle(self, sequence):
        return None


def make_scene(*, first_fuel=True):

    universe = Universe()
    ideas = IdeaEntities(universe)

    for name in (
        "lilith",
        "serpent",
        "pazuzu_masculine_principle",
    ):
        universe.world[name] = SocialEntity(
            name=name,
            type="idea_entity",
            energy_j=100.0,
        )

    day0 = GenesisDay0(
        universe,
        ideas,
    )

    result = day0.attempt_fire(
        rng=FixedRng(15, 3)
    )

    assert result.result == (
        "prefysical_fire_ignited"
    )

    day0.understand_fire()

    if first_fuel:
        day0.return_first_fuel()

    return universe, ideas, day0


def test_01_low_roll_finds_no_fuel():

    _, ideas, day0 = make_scene()

    die = ideas.serpent_d20
    before_count = die.roll_count
    before_fuel = ideas.eternal_fire.fuel

    event = day0.search_fuel(
        rng=FixedRng(1)
    )

    assert event.details["deliveries"] == ()
    assert event.details["total_wood_added"] == 0

    assert ideas.eternal_fire.fuel is before_fuel
    assert die.roll_count == before_count + 1
    assert die.public_history[-1].value == 1

    assert (
        day0.history[-1]
        is event
    )


def test_02_single_seeker_finds_fuel():

    _, ideas, day0 = make_scene()

    event = day0.search_fuel(
        rng=FixedRng(14, 2)
    )

    assert event.details["deliveries"] == (
        ("lilith", 1),
    )

    assert ideas.eternal_fire.fuel.wood_sticks == 5.0

    second = day0.search_fuel(
        rng=FixedRng(
            14,
            2,
            choose_last=True,
        )
    )

    assert second.details["deliveries"] == (
        ("serpent", 1),
    )

    assert ideas.eternal_fire.fuel.wood_sticks == 6.0


def test_03_same_public_roll_different_hidden_outcome():

    _, ideas_a, day0_a = make_scene()
    _, ideas_b, day0_b = make_scene()

    event_a = day0_a.search_fuel(
        rng=FixedRng(14, 2)
    )

    event_b = day0_b.search_fuel(
        rng=FixedRng(14, 4)
    )

    assert (
        ideas_a.serpent_d20.public_history[-1].value
        == ideas_b.serpent_d20.public_history[-1].value
        == 14
    )

    assert event_a.details["total_wood_added"] == 1
    assert event_b.details["total_wood_added"] == 2

    assert ideas_a.eternal_fire.fuel.wood_sticks == 5.0
    assert ideas_b.eternal_fire.fuel.wood_sticks == 6.0


def test_04_natural_twenty_finds_two_sticks():

    _, ideas, day0 = make_scene()

    die = ideas.serpent_d20
    before = die.roll_count

    event = day0.search_fuel(
        rng=FixedRng(20, 5)
    )

    assert die.roll_count == before + 1

    assert event.details["deliveries"] == (
        ("lilith", 1),
        ("serpent", 1),
    )

    assert ideas.eternal_fire.fuel.wood_sticks == 6.0


def test_05_each_search_has_own_roll_and_hidden_result():

    _, ideas, day0 = make_scene()

    die = ideas.serpent_d20

    before_count = die.roll_count
    before_resolutions = len(
        die.roll_resolver.history
    )

    first = day0.search_fuel(
        rng=FixedRng(14, 2)
    )

    second = day0.search_fuel(
        rng=FixedRng(14, 4)
    )

    assert first is not second
    assert die.roll_count == before_count + 2

    assert len(die.roll_resolver.history) == (
        before_resolutions + 2
    )

    assert ideas.eternal_fire.fuel.wood_sticks == 7.0

    roll_ids = []

    for event in (first, second):

        roll_id = event.details["public_roll"]["roll_id"]
        roll_ids.append(roll_id)

        hidden = die.hidden_resolution_for(
            roll_id
        )

        assert hidden.visibility == "universe_only"

        assert len(
            hidden.resolved_consequences
        ) == 1

        consequence = hidden.resolved_consequences[0]

        assert consequence.consequence == (
            "prefysical_fuel_search"
        )

        assert consequence.result is event

    assert len(set(roll_ids)) == 2

    public = die.public_state

    assert "hidden_history" not in public
    assert "possible_consequences" not in public
    assert "resolved_consequences" not in public

    for roll in public["public_history"]:
        assert "possible_consequences" not in roll
        assert "resolved_consequences" not in roll
        assert "deliveries" not in roll


def test_06_first_return_required_before_search():

    _, ideas, day0 = make_scene(
        first_fuel=False
    )

    die = ideas.serpent_d20
    before_count = die.roll_count
    before_fuel = ideas.eternal_fire.fuel

    with pytest.raises(
        RuntimeError,
        match="First fuel return",
    ):
        day0.search_fuel(
            rng=FixedRng(20, 5)
        )

    assert die.roll_count == before_count
    assert ideas.eternal_fire.fuel is before_fuel


def test_07_missing_seeker_and_embers_reject_before_roll():

    universe, ideas, day0 = make_scene()

    die = ideas.serpent_d20
    before_count = die.roll_count

    lilith = universe.world.pop("lilith")

    with pytest.raises(
        TypeError,
        match="canonical seekers",
    ):
        day0.search_fuel(
            rng=FixedRng(20, 5)
        )

    universe.world["lilith"] = lilith

    for _ in range(17):
        day0.advance_fire()

    assert ideas.eternal_fire.fuel.total == 0.0
    assert ideas.eternal_fire.flame_state == "embers"

    with pytest.raises(
        RuntimeError,
        match="Ember recovery",
    ):
        day0.search_fuel(
            rng=FixedRng(20, 5)
        )

    assert die.roll_count == before_count
    assert ideas.eternal_fire.fuel.total == 0.0


def test_08_failed_resolution_restores_state_and_rng(
    monkeypatch,
):

    universe, ideas, day0 = make_scene()

    fire = ideas.eternal_fire
    origin = ideas.prefysical_fire_origin
    die = ideas.serpent_d20

    rng = random.Random(42)

    before_rng = rng.getstate()

    before_fuel = fire.fuel
    before_flame = fire.flame_state

    before_history = tuple(origin.history)
    before_day0 = tuple(day0.history)
    before_step = origin.logical_step

    before_count = die.roll_count
    before_public = tuple(die.public_history)
    before_hidden = tuple(die._hidden_history)

    before_resolutions = tuple(
        die.roll_resolver.history
    )

    projection = universe.world["idea_entities"]
    before_projection = projection["eternal_fire"]

    record = die.record_resolved_consequences

    def fail(*args, **kwargs):

        record(*args, **kwargs)

        raise RuntimeError(
            "G00_INJECTED_FUEL_FAILURE"
        )

    with monkeypatch.context() as patch:

        patch.setattr(
            die,
            "record_resolved_consequences",
            fail,
        )

        with pytest.raises(
            RuntimeError,
            match="G00_INJECTED_FUEL_FAILURE",
        ):
            day0.search_fuel(rng=rng)

    assert rng.getstate() == before_rng

    assert fire.fuel is before_fuel
    assert fire.flame_state == before_flame

    assert tuple(origin.history) == before_history
    assert tuple(day0.history) == before_day0
    assert origin.logical_step == before_step

    assert die.roll_count == before_count
    assert tuple(die.public_history) == before_public
    assert tuple(die._hidden_history) == before_hidden

    assert tuple(
        die.roll_resolver.history
    ) == before_resolutions

    assert projection["eternal_fire"] is before_projection

    expected_value = random.Random(42).randint(1, 20)

    result = day0.search_fuel(rng=rng)

    assert die.public_history[-1].value == expected_value
    assert die.roll_count == before_count + 1

    assert day0.history[-1] is result


def test_09_idea_fire_independent_of_other_layers():

    universe, ideas, day0 = make_scene()

    fire = ideas.eternal_fire
    origin = ideas.prefysical_fire_origin

    actors = tuple(
        universe.world[name]
        for name in (
            "lilith",
            "serpent",
            "pazuzu_masculine_principle",
        )
    )

    energy_before = tuple(
        actor.energy_j for actor in actors
    )

    heat_before = fire.heat_energy_j
    tick_before = universe.universe_tick

    event = day0.search_fuel(
        rng=FixedRng(14, 4)
    )

    assert event.layer == "idea_universe"
    assert event.location is None
    assert event.universe_tick is None

    assert event.ordering_kind == (
        "logical_precedence"
    )

    assert universe.universe_tick == tick_before

    assert tuple(
        actor.energy_j for actor in actors
    ) == energy_before

    assert fire.heat_energy_j == heat_before

    assert origin.eternal_fire is fire

    assert fire.guardian == (
        "pazuzu_masculine_principle"
    )

    assert fire.fuel_seekers == [
        "lilith",
        "serpent",
    ]

    assert fire.fuel.wood_sticks == 6.0
    assert fire.fuel.dry_grass == 1.0

    assert (
        universe.world["idea_entities"]
        ["eternal_fire"]["fuel"]["wood_sticks"]
        == 6.0
    )

    assert not universe.physical_universe_started

    assert getattr(universe, "library", None) is None
    assert getattr(universe, "god", None) is None
    assert getattr(universe, "meeting_place", None) is None

    day0.advance_fire()

    assert fire.fuel.dry_grass == 0.0
    assert fire.fuel.wood_sticks == 6.0
