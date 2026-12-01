"""G00.2B: the first fuel return in Idea Universe."""

import pytest

from core.entity.social_entity import SocialEntity
from genesis.day0 import GenesisDay0
from idea_entities import IdeaEntities

from idea_entities.eternal_fire_potential_state import (
    EternalFirePotentialState,
)

from universe.universe import Universe


class FixedRng:

    def __init__(self):
        self.used = False

    def randint(self, start, end):
        if not self.used:
            self.used = True
            return 15
        return start

    def random(self):
        return 0.99

    def choice(self, sequence):
        return sequence[0]

    def sample(self, population, k):
        return list(population)[:k]

    def shuffle(self, sequence):
        return None


def make_scene(*, ignite=True, understand=True):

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

    if ignite:
        result = day0.attempt_fire(
            rng=FixedRng()
        )

        assert (
            result.result
            == "prefysical_fire_ignited"
        )

    if understand:
        day0.understand_fire()

    return universe, ideas, day0


def test_01_first_two_sticks():

    universe, ideas, day0 = make_scene()

    fire = ideas.eternal_fire
    origin = ideas.prefysical_fire_origin

    # Grass first, then gradual wood consumption.
    day0.advance_fire()
    day0.advance_fire()

    assert fire.fuel.dry_grass == 0.0
    assert fire.fuel.wood_sticks == 1.75

    energy_before = tuple(
        universe.world[name].energy_j
        for name in (
            "lilith",
            "serpent",
            "pazuzu_masculine_principle",
        )
    )

    heat_before = fire.heat_energy_j
    rolls_before = ideas.serpent_d20.roll_count
    tick_before = universe.universe_tick

    event = day0.return_first_fuel()

    assert event.name == (
        "prefysical_first_fuel_return"
    )

    assert event.details["deliveries"] == (
        ("lilith", 1),
        ("serpent", 1),
    )

    assert event.details["total_wood_added"] == 2

    assert event.details["added_by"] == (
        "pazuzu_masculine_principle"
    )

    assert fire.fuel.wood_sticks == 3.75
    assert fire.fuel.dry_grass == 0.0
    assert fire.flame_state == "small"

    assert fire is origin.eternal_fire

    assert tuple(
        universe.world[name].energy_j
        for name in (
            "lilith",
            "serpent",
            "pazuzu_masculine_principle",
        )
    ) == energy_before

    assert fire.heat_energy_j == heat_before
    assert ideas.serpent_d20.roll_count == rolls_before
    assert universe.universe_tick == tick_before

    assert event.universe_tick is None
    assert event.location is None
    assert event.layer == "idea_universe"

    assert (
        event.ordering_kind
        == "logical_precedence"
    )

    assert (
        universe.world["idea_entities"]
        ["eternal_fire"]["fuel"]["wood_sticks"]
        == 3.75
    )

    assert day0.history[-1] is event
    assert origin.history[-1] is event


def test_02_repeated_delivery_is_not_new_fuel():

    _, ideas, day0 = make_scene()

    event = day0.return_first_fuel()

    day0.advance_fire()
    day0.advance_fire()

    fuel_before = ideas.eternal_fire.fuel.wood_sticks
    origin = ideas.prefysical_fire_origin

    history_before = tuple(origin.history)
    day0_before = tuple(day0.history)
    step_before = origin.logical_step

    assert day0.return_first_fuel() is event

    assert (
        ideas.eternal_fire.fuel.wood_sticks
        == fuel_before
    )

    assert tuple(origin.history) == history_before
    assert tuple(day0.history) == day0_before
    assert origin.logical_step == step_before


def test_03_fire_and_roles_required():

    _, ideas, day0 = make_scene(
        ignite=False,
        understand=False,
    )

    origin = ideas.prefysical_fire_origin

    with pytest.raises(RuntimeError):
        day0.return_first_fuel()

    with pytest.raises(
        RuntimeError,
        match="existing fire",
    ):
        origin.return_first_fuel()

    assert not ideas.eternal_fire.actualized

    day0.attempt_fire(
        rng=FixedRng()
    )

    before = ideas.eternal_fire.fuel

    with pytest.raises(
        RuntimeError,
        match="must first be established",
    ):
        day0.return_first_fuel()

    assert ideas.eternal_fire.fuel is before

    day0.understand_fire()
    day0.return_first_fuel()

    assert ideas.eternal_fire.fuel.wood_sticks == 4.0


def test_04_missing_or_invalid_seeker():

    universe, ideas, day0 = make_scene()

    fire = ideas.eternal_fire
    origin = ideas.prefysical_fire_origin

    old_fuel = fire.fuel
    old_history = tuple(origin.history)

    lilith = universe.world.pop("lilith")

    with pytest.raises(
        TypeError,
        match="canonical",
    ):
        day0.return_first_fuel()

    universe.world["lilith"] = {
        "name": "lilith"
    }

    with pytest.raises(
        TypeError,
        match="canonical",
    ):
        day0.return_first_fuel()

    assert fire.fuel is old_fuel
    assert tuple(origin.history) == old_history

    universe.world["lilith"] = lilith

    day0.return_first_fuel()

    assert fire.fuel.wood_sticks == 4.0


def test_05_guardian_roles_preserved():

    _, ideas, day0 = make_scene()

    fire = ideas.eternal_fire
    origin = ideas.prefysical_fire_origin

    old_fuel = fire.fuel

    fire.guardian = "serpent"

    with pytest.raises(
        RuntimeError,
        match="Inconsistent",
    ):
        day0.return_first_fuel()

    assert fire.fuel is old_fuel

    fire.guardian = (
        "pazuzu_masculine_principle"
    )

    day0.return_first_fuel()

    assert fire.guardian == (
        "pazuzu_masculine_principle"
    )

    assert origin.roles.fire_guardian == fire.guardian

    assert fire.fuel_seekers == [
        "lilith",
        "serpent",
    ]


def test_06_embers_do_not_invent_reignition():

    _, ideas, day0 = make_scene()

    fire = ideas.eternal_fire

    # One grass step, eight wood steps.
    for _ in range(9):
        day0.advance_fire()

    assert fire.fuel.total == 0.0
    assert fire.flame_state == "embers"

    before = tuple(
        ideas.prefysical_fire_origin.history
    )

    with pytest.raises(
        RuntimeError,
        match="Ember recovery is not defined",
    ):
        day0.return_first_fuel()

    assert fire.fuel.total == 0.0
    assert fire.flame_state == "embers"

    assert tuple(
        ideas.prefysical_fire_origin.history
    ) == before


def test_07_failed_publication_rolls_back(
    monkeypatch,
):

    universe, ideas, day0 = make_scene()

    fire = ideas.eternal_fire
    origin = ideas.prefysical_fire_origin

    old_fuel = fire.fuel
    old_flame = fire.flame_state
    old_history = tuple(origin.history)
    old_day0 = tuple(day0.history)
    old_step = origin.logical_step

    projection = universe.world["idea_entities"]

    old_projection = projection["eternal_fire"]

    refresh = origin._refresh_eternal_fire_boundary

    def fail():
        refresh()

        assert fire.fuel.wood_sticks == 4.0

        raise RuntimeError(
            "G00_INJECTED_PUBLICATION_FAILURE"
        )

    with monkeypatch.context() as patch:
        patch.setattr(
            origin,
            "_refresh_eternal_fire_boundary",
            fail,
        )

        with pytest.raises(
            RuntimeError,
            match="G00_INJECTED_PUBLICATION_FAILURE",
        ):
            day0.return_first_fuel()

        assert fire.fuel is old_fuel
        assert fire.flame_state == old_flame

        assert (
            projection["eternal_fire"]
            is old_projection
        )

        assert tuple(origin.history) == old_history
        assert tuple(day0.history) == old_day0
        assert origin.logical_step == old_step

    day0.return_first_fuel()

    assert fire.fuel.wood_sticks == 4.0


def test_08_story_does_not_require_library():

    universe, ideas, day0 = make_scene()

    origin = ideas.prefysical_fire_origin

    library_before = getattr(
        universe,
        "library",
        None,
    )

    god_before = getattr(
        universe,
        "god",
        None,
    )

    bar_before = getattr(
        universe,
        "meeting_place",
        None,
    )

    event = origin.return_first_fuel()

    assert day0.return_first_fuel() is event
    assert day0.return_first_fuel() is event

    assert sum(
        item is event
        for item in day0.history
    ) == 1

    assert ideas.eternal_fire.fuel.wood_sticks == 4.0

    assert (
        ideas.eternal_fire.state
        is EternalFirePotentialState.BURNING
    )

    assert ideas.eternal_fire.physical_time is None
    assert ideas.eternal_fire.physical_location is None

    assert not universe.physical_universe_started

    assert library_before is None
    assert god_before is None
    assert bar_before is None

    assert getattr(
        universe, "library", None
    ) is library_before

    assert getattr(
        universe, "god", None
    ) is god_before

    assert getattr(
        universe, "meeting_place", None
    ) is bar_before
