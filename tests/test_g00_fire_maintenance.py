"""G00.3B: one complete prefysical fire cycle."""

import random

import pytest

from dataclasses import FrozenInstanceError

from core.entity.social_entity import SocialEntity
from genesis.day0 import GenesisDay0
from idea_entities import IdeaEntities

from idea_entities.eternal_fire_objects import (
    EternalFireFuel,
)

from idea_entities.prefysical_fire_origin import (
    PrefysicalFireMaintenanceResult,
)

from universe.universe import Universe


def make_scene():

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

    day0 = GenesisDay0(universe, ideas)

    # Reproducible initial story fixture.
    result = day0.attempt_fire(
        rng=random.Random(5)
    )

    assert result.result == (
        "prefysical_fire_ignited"
    )

    day0.understand_fire()
    day0.return_first_fuel()

    return universe, ideas, day0


def test_01_successful_complete_cycle():

    _, ideas, day0 = make_scene()

    die = ideas.serpent_d20
    fire = ideas.eternal_fire
    origin = ideas.prefysical_fire_origin

    rolls = die.roll_count
    step = origin.logical_step
    history_length = len(origin.history)

    result = day0.maintenance_step(
        rng=random.Random(5)
    )

    assert isinstance(
        result,
        PrefysicalFireMaintenanceResult,
    )

    assert die.roll_count == rolls + 1
    assert die.public_history[-1].value == 20

    assert (
        result.search_event.details["total_wood_added"]
        == 2
    )

    assert (
        result.consumption_event.details["consumed"]
        ["dry_grass"] == 1.0
    )

    assert fire.fuel.wood_sticks == 6.0
    assert fire.fuel.dry_grass == 0.0

    assert origin.logical_step == step + 2
    assert len(origin.history) == history_length + 2

    assert day0.history[-2] is result.search_event
    assert day0.history[-1] is result.consumption_event

    assert not result.fuel_exhausted

    with pytest.raises(FrozenInstanceError):
        result.search_event = None


def test_02_failed_search_still_burns():

    _, ideas, day0 = make_scene()

    fire = ideas.eternal_fire
    die = ideas.serpent_d20

    old_fuel = fire.fuel
    old_rolls = die.roll_count

    result = day0.maintenance_step(
        rng=random.Random(42)
    )

    assert die.public_history[-1].value == 4
    assert die.roll_count == old_rolls + 1

    assert (
        result.search_event.details["total_wood_added"]
        == 0
    )

    assert fire.fuel is old_fuel
    assert fire.fuel.dry_grass == 0.0
    assert fire.fuel.wood_sticks == 4.0


def test_03_wood_consumed_after_grass():

    _, ideas, day0 = make_scene()

    first = day0.maintenance_step(
        rng=random.Random(42)
    )

    second = day0.maintenance_step(
        rng=random.Random(42)
    )

    assert (
        first.consumption_event.details["consumed"]
        ["dry_grass"] == 1.0
    )

    assert (
        second.consumption_event.details["consumed"]
        ["wood_sticks"] == 0.25
    )

    assert ideas.eternal_fire.fuel.wood_sticks == 3.75

    assert (
        second.search_event.logical_step
        == first.consumption_event.logical_step + 1
    )


def test_04_embers_stop_further_cycles():

    universe, ideas, day0 = make_scene()

    fire = ideas.eternal_fire
    origin = ideas.prefysical_fire_origin
    die = ideas.serpent_d20

    fire.set_fuel(
        EternalFireFuel(
            dry_grass=0.0,
            wood_sticks=0.25,
        )
    )

    fire.flame_state = "small_weakening"
    origin._refresh_eternal_fire_boundary()

    before = die.roll_count

    result = day0.maintenance_step(
        rng=random.Random(42)
    )

    assert result.fuel_exhausted
    assert fire.fuel.total == 0.0
    assert fire.flame_state == "embers"
    assert die.roll_count == before + 1

    with pytest.raises(
        RuntimeError,
        match="Ember recovery",
    ):
        day0.maintenance_step(
            rng=random.Random(5)
        )

    assert die.roll_count == before + 1
    assert fire.fuel.total == 0.0

    assert (
        universe.world["idea_entities"]
        ["eternal_fire"]["flame_state"]
        == "embers"
    )


@pytest.mark.parametrize(
    "seed",
    [42, 5],
    ids=["no_fuel", "fuel_found"],
)
def test_05_whole_cycle_rollback(
    monkeypatch,
    seed,
):

    universe, ideas, day0 = make_scene()

    fire = ideas.eternal_fire
    origin = ideas.prefysical_fire_origin
    die = ideas.serpent_d20

    rng = random.Random(seed)
    old_rng = rng.getstate()

    old_fuel = fire.fuel

    old_values = (
        old_fuel.dry_grass,
        old_fuel.wood_sticks,
        old_fuel.wood_added_by,
    )

    old_flame = fire.flame_state
    old_consumption = fire.fuel_consumed_last_step

    old_count = die.roll_count
    old_public = tuple(die.public_history)
    old_hidden = tuple(die._hidden_history)
    old_resolutions = tuple(
        die.roll_resolver.history
    )

    old_step = origin.logical_step
    old_origin_history = tuple(origin.history)
    old_day0_history = tuple(day0.history)

    projection = universe.world["idea_entities"]
    old_projection = projection["eternal_fire"]

    original_advance = origin.advance_fire

    def fail_after_consumption():

        original_advance()

        assert fire.fuel.dry_grass == 0.0

        raise RuntimeError(
            "G00_INJECTED_MAINTENANCE_FAILURE"
        )

    with monkeypatch.context() as patch:

        patch.setattr(
            origin,
            "advance_fire",
            fail_after_consumption,
        )

        with pytest.raises(
            RuntimeError,
            match="G00_INJECTED_MAINTENANCE_FAILURE",
        ):
            day0.maintenance_step(rng=rng)

    assert rng.getstate() == old_rng
    assert fire.fuel is old_fuel

    assert (
        fire.fuel.dry_grass,
        fire.fuel.wood_sticks,
        fire.fuel.wood_added_by,
    ) == old_values

    assert fire.flame_state == old_flame
    assert fire.fuel_consumed_last_step is old_consumption

    assert die.roll_count == old_count
    assert tuple(die.public_history) == old_public
    assert tuple(die._hidden_history) == old_hidden

    assert tuple(
        die.roll_resolver.history
    ) == old_resolutions

    assert origin.logical_step == old_step
    assert tuple(origin.history) == old_origin_history
    assert tuple(day0.history) == old_day0_history

    assert projection["eternal_fire"] is old_projection

    result = day0.maintenance_step(rng=rng)

    assert die.roll_count == old_count + 1
    assert fire.fuel.dry_grass == 0.0

    expected_added = 0 if seed == 42 else 2

    assert (
        result.search_event.details["total_wood_added"]
        == expected_added
    )

    assert (
        fire.fuel.wood_sticks
        == 4.0 + expected_added
    )


def test_06_nonreversible_rng_rejected():

    _, ideas, day0 = make_scene()

    die = ideas.serpent_d20
    old_count = die.roll_count
    old_fuel = ideas.eternal_fire.fuel

    with pytest.raises(
        TypeError,
        match="reversible RNG",
    ):
        day0.maintenance_step(rng=object())

    assert die.roll_count == old_count
    assert ideas.eternal_fire.fuel is old_fuel


def test_07_independent_idea_maintenance():

    universe, ideas, day0 = make_scene()

    fire = ideas.eternal_fire

    actor_names = (
        "lilith",
        "serpent",
        "pazuzu_masculine_principle",
    )

    energies = tuple(
        universe.world[name].energy_j
        for name in actor_names
    )

    before_heat = fire.heat_energy_j
    before_tick = universe.universe_tick

    result = day0.maintenance_step(
        rng=random.Random(5)
    )

    for event in (
        result.search_event,
        result.consumption_event,
    ):
        assert event.layer == "idea_universe"
        assert event.universe_tick is None
        assert event.location is None

    assert universe.universe_tick == before_tick
    assert fire.heat_energy_j == before_heat

    assert tuple(
        universe.world[name].energy_j
        for name in actor_names
    ) == energies

    assert not universe.physical_universe_started

    assert getattr(universe, "library", None) is None
    assert getattr(universe, "god", None) is None
    assert getattr(universe, "meeting_place", None) is None

    assert fire.guardian == (
        "pazuzu_masculine_principle"
    )

    assert fire.fuel_seekers == [
        "lilith",
        "serpent",
    ]
