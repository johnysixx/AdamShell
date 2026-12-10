"""Canonical shared Library, Idea and first bar shift."""

import random

import pytest

from genesis.day0 import GenesisDay0

from genesis.shared_day0_first_bar_shift import (
    SharedDay0FirstBarShift,
)

from core.entity.serpent_d20 import SerpentD20

from idea_entities import IdeaEntities

from idea_entities.archetype_state import (
    ArchetypePrincipleState,
    IdeaEntityAccessProfile,
)

from idea_universe import IdeaUniverse

from meeting_place.meeting_place import MeetingPlace

from multiverse import UniverseRegistry

from universe.universe import Universe

from universe.bootstraps.universe_bootstrap import (
    UniverseBootstrap,
)


def make_shared_scene(*, genesis_class=None):

    universe = Universe()
    registry = UniverseRegistry()

    bootstrap = UniverseBootstrap(
        universe_registry=registry,
        universe=universe,
    )

    library = bootstrap.begin_library_origin()

    # Independent Idea story initialization.
    idea_world = IdeaUniverse(universe)
    universe.idea_universe = idea_world

    ideas = IdeaEntities(universe)
    universe.idea_entities = ideas

    universe.d20_registry.register(
        ideas.serpent_d20
    )

    actors = {}

    for key, name, role in (
        (
            "serpent",
            "serpent",
            "primordial_idea_entity",
        ),
        (
            "lilith",
            "lilith",
            "archetype_principle",
        ),
        (
            "pazuzu_masculine_principle",
            "pazuzu",
            "archetype_principle",
        ),
    ):

        actor = ideas.create_idea_entity(
            name=name,
            role=role,
            active=True,
            existence_pct=100.0,
        )

        actor.energy_j = 100.0

        universe.world[key] = actor

        # Existing Idea registration is performed before
        # construction of the bar in this test fixture.
        # This avoids its legacy automatic bar membership.
        idea_world.add_entity(actor)

        actors[key] = actor

    actors["serpent"].access = (
        IdeaEntityAccessProfile(
            meeting_place=True,
            quantum_layer="via_meeting_place",
        )
    )

    actors["lilith"].access = (
        IdeaEntityAccessProfile(
            meeting_place=True,
            library="read",
            quantum_layer="via_meeting_place",
        )
    )

    actors["lilith"].principle = (
        ArchetypePrincipleState(
            name="feminine_principle",
            domain=(
                "woman",
                "creation",
                "feminine_archetype",
            ),
            origin="lilith",
        )
    )

    fire_story = (genesis_class or GenesisDay0)(
        universe,
        ideas,
    )

    ignition = fire_story.attempt_fire(
        rng=random.Random(5)
    )

    assert ignition.result == (
        "prefysical_fire_ignited"
    )

    fire_story.understand_fire()
    fire_story.return_first_fuel()

    ideas.write_to_world()

    bar = MeetingPlace(
        universe,
        defer_dice_vial=True,
    )

    assert bar.entities == []
    assert library.god_present

    return universe, fire_story


def bind(universe, fire_story):

    return SharedDay0FirstBarShift(
        universe=universe,
        fire_story=fire_story,
    )


def test_01_existing_identities_are_bound():

    universe, fire_story = make_shared_scene()

    ideas = universe.idea_entities
    book = universe.god.book

    scene = bind(universe, fire_story)

    assert scene.serpent is universe.world["serpent"]
    assert scene.lilith is universe.world["lilith"]

    assert scene.fire_guardian is (
        universe.world["pazuzu_masculine_principle"]
    )

    assert scene.god is universe.god
    assert scene.first_book is book

    assert scene.fire_story is fire_story

    assert scene.serpent_d20 is ideas.serpent_d20

    assert scene.fire_story.fire_origin.eternal_fire is (
        ideas.eternal_fire
    )

    assert len(ideas.idea_entities) == 3
    assert len(universe.gods.gods) == 1
    assert len(universe.library.books) == 1

    assert universe.meeting_place.entities == []


def test_02_active_shift_and_existing_fire_coexist():

    universe, fire_story = make_shared_scene()

    scene = bind(universe, fire_story)

    fire = universe.idea_entities.eternal_fire
    die = scene.serpent_d20

    scene.start_shift()

    assert universe.meeting_place.bartender.shift_active

    clock = universe.meeting_place.bar_clock
    before_bar_time = clock.time_text
    before_bar_tick = clock.tick_count

    before_root = universe.universe_tick
    before_idea = universe.idea_universe.tick_count

    before_rolls = die.roll_count

    result = scene.fire_story.maintenance_step(
        rng=random.Random(5)
    )

    assert (
        result.search_event.details["total_wood_added"]
        == 2
    )

    assert die.roll_count == before_rolls + 1

    assert fire.fuel.wood_sticks == 6.0

    assert clock.time_text == before_bar_time
    assert clock.tick_count == before_bar_tick

    assert universe.universe_tick == before_root

    assert (
        universe.idea_universe.tick_count
        == before_idea
    )

    assert universe.library.god_present
    assert not universe.physical_universe_started


def test_03_opening_reuses_actors_and_catalogue():

    universe, fire_story = make_shared_scene()

    scene = bind(universe, fire_story)

    fire = universe.idea_entities.eternal_fire
    die = scene.serpent_d20
    book = scene.first_book

    origin_step = fire_story.fire_origin.logical_step
    rolls = die.roll_count

    energy_before = scene.serpent.energy_j

    checkpoint = scene.advance_to_lilith_entry()

    assert checkpoint["bar_time"] == "04:20"
    assert checkpoint["shift_active"]

    assert checkpoint["serpent"]["in_bar"]
    assert checkpoint["lilith"]["in_bar"]
    assert checkpoint["god"]["in_library"]

    assert scene.serpent.energy_j == energy_before

    assert checkpoint["serpent"]["bar_state"]["drinks"] == [
        "wine",
        "beer",
        "mead",
    ]

    assert not checkpoint["serpent"]["tab"]["paid"]

    assert scene.serpent.bar_state.bet.offered
    assert not scene.serpent.bar_state.bet.accepted

    assert universe.meeting_place.entities == [
        scene.serpent,
        scene.lilith,
    ]

    assert scene.serpent.current_layer == "meeting_place"
    assert scene.lilith.current_layer == "meeting_place"

    assert scene.fire_guardian.current_layer == "idea_universe"

    assert universe.world["serpent"] is scene.serpent
    assert universe.world["lilith"] is scene.lilith

    assert len(universe.idea_entities.idea_entities) == 3
    assert len(universe.gods.gods) == 1

    assert book is universe.library.books[0]
    assert book.title == "Seznam knih"
    assert book.entries[0].title == "Seznam knih"

    assert fire.fuel.wood_sticks == 4.0
    assert die.roll_count == rolls
    assert fire_story.fire_origin.logical_step == origin_step

    names = [
        event.name
        for event in scene.history
    ]

    assert "serpent_entered_bar" in names
    assert "lilith_entered_bar" in names

    for forbidden in (
        "serpent_born",
        "lilith_born",
        "god_born",
        "god_begins_first_unnamed_book",
    ):
        assert forbidden not in names

    assert not universe.physical_universe_started


def test_04_repeated_opening_creates_no_duplicates():

    universe, fire_story = make_shared_scene()

    scene = bind(universe, fire_story)

    scene.advance_to_lilith_entry()

    bar = universe.meeting_place

    before_history = tuple(scene.history)
    before_guests = tuple(bar.entities)

    receipts = tuple(
        bar.bar_counter.cash_register.receipts
    )

    scene.advance_to_lilith_entry()

    assert tuple(scene.history) == before_history
    assert tuple(bar.entities) == before_guests

    assert tuple(
        bar.bar_counter.cash_register.receipts
    ) == receipts

    assert len(receipts) == 1
    assert len(bar.entities) == 2

    assert len(universe.idea_entities.idea_entities) == 3
    assert len(universe.gods.gods) == 1


def test_05_duplicate_actor_rejected():

    universe, fire_story = make_shared_scene()

    universe.idea_entities.create_idea_entity(
        name="serpent",
        active=True,
    )

    with pytest.raises(
        RuntimeError,
        match="Duplicate or missing Idea identity",
    ):
        bind(universe, fire_story)

    assert universe.meeting_place.entities == []


def test_06_duplicate_d20_rejected():

    universe, fire_story = make_shared_scene()

    original = universe.idea_entities.serpent_d20

    universe.d20_registry.register(
        SerpentD20()
    )

    with pytest.raises(
        RuntimeError,
        match="Duplicate or foreign Serpent d20",
    ):
        bind(universe, fire_story)

    assert universe.idea_entities.serpent_d20 is original

    assert universe.meeting_place.entities == []


def test_07_premature_bar_membership_rejected():

    universe, fire_story = make_shared_scene()

    serpent = universe.world["serpent"]

    # Simulate the legacy inconsistent membership.
    universe.meeting_place.entities.append(
        serpent
    )

    assert serpent.current_layer == "idea_universe"

    with pytest.raises(
        RuntimeError,
        match="Premature or duplicate bar membership",
    ):
        bind(universe, fire_story)

    assert serpent.current_layer == "idea_universe"


def test_08_god_visits_bar_without_rewriting_book():

    universe, fire_story = make_shared_scene()

    scene = bind(universe, fire_story)

    scene.advance_to_lilith_entry()

    book = scene.first_book
    god = scene.god

    entries = tuple(book.entries)
    old_state = book.state
    old_location = book.location
    old_status = book.library_status

    result = scene.god_leaves_library_and_enters_bar()

    assert result.god is god
    assert result.book is book

    assert not universe.library.god_present

    assert god.current_layer == "meeting_place"

    assert universe.library.librarian is god
    assert universe.gods.gods == [god]

    assert universe.library.books == [book]
    assert universe.library.catalog == [book]

    assert god.book is book
    assert book.title == "Seznam knih"
    assert tuple(book.entries) == entries
    assert book.entries[0] is entries[0]

    assert book.state == old_state
    assert book.location == old_location
    assert book.library_status is old_status

    assert universe.meeting_place.entities == [
        scene.serpent,
        scene.lilith,
        god,
    ]

    with pytest.raises(
        RuntimeError,
        match="God departure already started",
    ):
        scene.god_leaves_library_and_enters_bar()

    assert len(universe.meeting_place.entities) == 3


def test_09_existing_births_cannot_be_replayed():

    universe, fire_story = make_shared_scene()

    scene = bind(universe, fire_story)

    for operation in (
        scene.serpent_is_born_and_enters,
        scene.lilith_is_born_and_enters_bar,
        scene.god_is_born_and_goes_to_library,
    ):
        with pytest.raises(
            RuntimeError,
            match="already exists",
        ):
            operation()

    assert len(universe.idea_entities.idea_entities) == 3
    assert len(universe.gods.gods) == 1

    assert scene.history == []
    assert universe.meeting_place.entities == []



def test_10_shared_bar_begins_without_vial():

    universe, fire_story = make_shared_scene()

    scene = bind(universe, fire_story)

    bar = universe.meeting_place
    die = scene.serpent_d20

    assert bar.dice_vial is None
    assert bar.state.dice_vial is None

    assert (
        universe.world["meeting_place"]["dice_vial"]
        is None
    )

    assert die.location == "idea_universe"
    assert die.owner == "serpent"

    assert not any(
        item.name == "dice_vial"
        for item in universe.d20_registry.artifacts
    )

    rng = random.Random(5)
    before = rng.getstate()

    assert bar.advance_secret_dice_rotation(
        rng=rng
    ) is None

    assert rng.getstate() == before


def test_11_original_die_installed_before_lilith():

    universe, fire_story = make_shared_scene()

    scene = bind(universe, fire_story)

    die = scene.serpent_d20

    public = tuple(die.public_history)
    hidden = tuple(die._hidden_history)
    plans = tuple(die.roll_resolver.history)

    scene.advance_to_lilith_entry()

    vial = universe.meeting_place.dice_vial

    assert vial.dice is die

    assert (
        fire_story.fire_origin.serpent_d20
        is vial.dice
    )

    assert die.owner == "serpent"
    assert die.location == "dice_vial"

    assert tuple(die.public_history) == public
    assert tuple(die._hidden_history) == hidden

    assert tuple(
        die.roll_resolver.history
    ) == plans

    names = [
        event.name
        for event in scene.history
    ]

    assert (
        names.index("serpent_entered_bar")
        < names.index("serpent_d20_placed_in_vial")
        < names.index("lilith_entered_bar")
    )

    assert (
        names.count("serpent_d20_placed_in_vial")
        == 1
    )

    scene.advance_to_lilith_entry()

    assert universe.meeting_place.dice_vial is vial

    assert sum(
        item is die
        for item in universe.d20_registry.artifacts
    ) == 1


def test_12_secret_rotation_reuses_resolver():

    universe, fire_story = make_shared_scene()

    scene = bind(universe, fire_story)
    scene.advance_to_lilith_entry()

    bar = universe.meeting_place
    die = scene.serpent_d20

    resolver = die.roll_resolver

    before_hidden = len(die._hidden_history)
    before_plans = len(resolver.history)

    before_count = die.roll_count
    before_public = tuple(die.public_history)

    returned = bar.advance_secret_dice_rotation(
        rng=random.Random(5)
    )

    assert returned is None

    assert len(die._hidden_history) == before_hidden + 1
    assert len(resolver.history) == before_plans + 1

    hidden = die.last_hidden_resolution
    plan = resolver.history[-1]

    assert hidden.value == 20
    assert hidden.visibility == "universe_only"

    assert hidden.roll_id == plan.roll_id
    assert hidden.value == plan.value

    assert (
        hidden.possible_consequences
        == plan.selected_effects
    )

    assert die.roll_count == before_count
    assert tuple(die.public_history) == before_public


def test_13_secret_rotation_failure_rolls_back(
    monkeypatch,
):

    universe, fire_story = make_shared_scene()

    scene = bind(universe, fire_story)
    scene.advance_to_lilith_entry()

    bar = universe.meeting_place
    die = scene.serpent_d20
    vial = bar.dice_vial

    rng = random.Random(5)
    rng_state = rng.getstate()

    public = tuple(die.public_history)
    hidden = tuple(die._hidden_history)
    plans = tuple(die.roll_resolver.history)

    old_count = die.roll_count
    old_event = vial.secret_event

    original = die.roll_resolver.resolve

    def fail_after_resolution(*args, **kwargs):

        original(*args, **kwargs)

        raise RuntimeError(
            "G00_INJECTED_SECRET_FAILURE"
        )

    with monkeypatch.context() as patch:

        patch.setattr(
            die.roll_resolver,
            "resolve",
            fail_after_resolution,
        )

        with pytest.raises(
            RuntimeError,
            match="G00_INJECTED_SECRET_FAILURE",
        ):
            bar.advance_secret_dice_rotation(
                rng=rng
            )

    assert rng.getstate() == rng_state

    assert die.roll_count == old_count
    assert tuple(die.public_history) == public
    assert tuple(die._hidden_history) == hidden

    assert tuple(
        die.roll_resolver.history
    ) == plans

    assert vial.secret_event is old_event

    bar.advance_secret_dice_rotation(rng=rng)

    assert len(die._hidden_history) == len(hidden) + 1
    assert die.last_hidden_resolution.value == 20


def test_14_public_roll_and_old_fuel_search_stop():

    universe, fire_story = make_shared_scene()

    scene = bind(universe, fire_story)
    scene.advance_to_lilith_entry()

    die = scene.serpent_d20

    fire = universe.idea_entities.eternal_fire

    public = tuple(die.public_history)
    hidden = tuple(die._hidden_history)

    before_fuel = fire.fuel.to_dict()
    before_history = tuple(fire_story.history)

    rng = random.Random(5)
    rng_state = rng.getstate()

    with pytest.raises(
        RuntimeError,
        match="Public roll unavailable",
    ):
        die.roll_publicly(rng=rng)

    with pytest.raises(
        RuntimeError,
        match="Public roll unavailable",
    ):
        fire_story.maintenance_step(rng=rng)

    assert rng.getstate() == rng_state
    assert tuple(die.public_history) == public
    assert tuple(die._hidden_history) == hidden

    assert fire.fuel.to_dict() == before_fuel
    assert tuple(fire_story.history) == before_history


def test_15_no_public_observation_of_secret_roll(
    capsys,
):

    universe, fire_story = make_shared_scene()

    scene = bind(universe, fire_story)
    scene.advance_to_lilith_entry()

    bar = universe.meeting_place
    die = scene.serpent_d20

    before_die = die.public_state
    before_vial = bar.dice_vial.public_state

    before_events = tuple(bar.events)

    before_memory = tuple(
        bar.bartender.event_memory
    )

    before_story = tuple(scene.history)

    before_registry = (
        universe.d20_registry.public_state
    )

    before_clock = bar.bar_clock.time_text

    capsys.readouterr()

    for seed in (5, 42, 17):

        assert bar.advance_secret_dice_rotation(
            rng=random.Random(seed)
        ) is None

    captured = capsys.readouterr()

    assert captured.out == ""
    assert captured.err == ""

    assert die.public_state == before_die
    assert bar.dice_vial.public_state == before_vial

    assert tuple(bar.events) == before_events

    assert tuple(
        bar.bartender.event_memory
    ) == before_memory

    assert tuple(scene.history) == before_story

    assert (
        universe.d20_registry.public_state
        == before_registry
    )

    assert bar.bar_clock.time_text == before_clock

    assert (
        universe.world["meeting_place"]["dice_vial"]
        == before_vial
    )


def test_16_rotation_requires_sealed_liquid():

    universe, fire_story = make_shared_scene()

    scene = bind(universe, fire_story)
    scene.advance_to_lilith_entry()

    bar = universe.meeting_place
    vial = bar.dice_vial
    die = scene.serpent_d20

    before = tuple(die._hidden_history)

    rng = random.Random(5)
    rng_state = rng.getstate()

    vial.container.state = "opened"

    with pytest.raises(
        RuntimeError,
        match="sealed liquid vial",
    ):
        bar.advance_secret_dice_rotation(
            rng=rng
        )

    vial.container.state = "sealed"
    vial.medium.type = "empty"

    with pytest.raises(
        RuntimeError,
        match="sealed liquid vial",
    ):
        bar.advance_secret_dice_rotation(
            rng=rng
        )

    assert rng.getstate() == rng_state

    assert tuple(die._hidden_history) == before

    vial.medium.type = "glowing_oily_liquid"

    bar.advance_secret_dice_rotation(rng=rng)

    assert len(die._hidden_history) == len(before) + 1


def test_17_invalid_or_repeated_installation_rejected():

    universe, fire_story = make_shared_scene()

    scene = bind(universe, fire_story)

    bar = universe.meeting_place
    die = scene.serpent_d20

    with pytest.raises(
        RuntimeError,
        match="Serpent alone",
    ):
        bar.install_serpent_d20(scene.serpent)

    assert bar.dice_vial is None
    assert die.location == "idea_universe"

    scene.advance_to_lilith_entry()

    vial = bar.dice_vial

    with pytest.raises(
        RuntimeError,
        match="installation unavailable",
    ):
        bar.install_serpent_d20(scene.serpent)

    assert bar.dice_vial is vial
    assert vial.dice is die


def test_18_generic_registry_cannot_rotate_shared_die():

    universe, fire_story = make_shared_scene()

    scene = bind(universe, fire_story)

    die = scene.serpent_d20
    registry = universe.d20_registry

    public = tuple(die.public_history)
    hidden = tuple(die._hidden_history)

    assert all(
        item is not die
        for item in registry._rotation_candidates()
    )

    result = registry.rotate_layer(
        "idea_universe"
    )

    assert "serpent_d20" not in result.artifact_names

    assert tuple(die.public_history) == public
    assert tuple(die._hidden_history) == hidden

    scene.advance_to_lilith_entry()

    result = registry.rotate_layer(
        "dice_vial"
    )

    assert "serpent_d20" not in result.artifact_names
    assert "dice_vial" not in result.artifact_names

    assert tuple(die.public_history) == public
    assert tuple(die._hidden_history) == hidden

    with pytest.raises(
        RuntimeError,
        match="universe-managed",
    ):
        universe.meeting_place.dice_vial.roll(
            rng=random.Random(5)
        )



def test_19_bartender_preserves_vial_legend(
    capsys,
):

    universe, fire_story = make_shared_scene()

    scene = bind(universe, fire_story)

    bar = universe.meeting_place
    die = scene.serpent_d20

    # Before installation there is no vial to discuss.
    assert bar.dice_vial is None

    capsys.readouterr()

    before_events = tuple(bar.events)

    assert bar.guest_asks_about_dice_vial(
        "lilith"
    ) is None

    captured = capsys.readouterr()

    assert captured.out == ""
    assert captured.err == ""

    assert tuple(bar.events) == before_events

    # Real installation by Serpent and Bartender.
    scene.advance_to_lilith_entry()

    vial = bar.dice_vial

    assert vial.dice is die

    # Preserve the actual origin in canonical history.
    installation = next(
        event
        for event in scene.history
        if event.name == "serpent_d20_placed_in_vial"
    )

    assert installation.participants == (
        "serpent",
        "bartender",
    )

    story_before = tuple(scene.history)
    public_before = die.public_state

    hidden_before = tuple(die._hidden_history)
    resolver_before = tuple(die.roll_resolver.history)

    vial_before = vial.public_state

    capsys.readouterr()

    # The guest receives the legend, not the real origin.
    bar.guest_asks_about_dice_vial(
        scene.lilith.name
    )

    captured = capsys.readouterr()

    assert (
        "BARTENDER ANSWERS: "
        "It is just a kind of dice. "
        "It was here before me."
    ) in captured.out

    assert (
        "Serpent brought that die here."
        not in captured.out
    )

    assert installation in scene.history
    assert tuple(scene.history) == story_before

    assert bar.dice_vial is vial
    assert vial.dice is die

    assert die.public_state == public_before
    assert tuple(die._hidden_history) == hidden_before

    assert tuple(
        die.roll_resolver.history
    ) == resolver_before

    assert vial.public_state == vial_before



def make_guardian_scene(wood=None):

    from idea_entities.eternal_fire_objects import (
        EternalFireFuel,
    )

    universe, fire_story = make_shared_scene()

    scene = bind(universe, fire_story)

    scene.advance_to_lilith_entry()

    if wood is not None:

        fire = universe.idea_entities.eternal_fire

        fire.set_fuel(EternalFireFuel(
            dry_grass=0.0,
            wood_sticks=wood,
        ))

        fire.flame_state = (
            "small_weakening"
            if wood < 1.0
            else "small"
        )

        universe.idea_entities.write_to_world()

    return universe, scene


def guardian_step(scene, rng, probability=0.5):

    return scene.guardian_fire_step(
        rng=rng,
        search_success_probability=probability,
    )


def test_20_guardian_waits_and_fire_consumes_fuel():

    from idea_entities.prefysical_guardian_fire import (
        GuardianFireActivity,
    )

    universe, scene = make_guardian_scene()

    fire = universe.idea_entities.eternal_fire

    rng = random.Random(1)
    rng_state = rng.getstate()

    rolls = scene.serpent_d20.roll_count

    result = guardian_step(scene, rng)

    assert result.activity_before is (
        GuardianFireActivity.GUARDING
    )

    assert result.activity_after is (
        GuardianFireActivity.GUARDING
    )

    assert fire.fuel.dry_grass == 0.0
    assert fire.fuel.wood_sticks == 4.0

    assert not result.search_attempted
    assert result.wood_found == 0

    assert rng.getstate() == rng_state

    assert scene.serpent_d20.roll_count == rolls

    assert len(result.events) == 1


def test_21_low_fuel_causes_independent_departure():

    from idea_entities.prefysical_guardian_fire import (
        GuardianFireActivity,
        DEPARTED,
    )

    universe, scene = make_guardian_scene(0.75)

    fire = universe.idea_entities.eternal_fire

    rng = random.Random(1)
    before = rng.getstate()

    result = guardian_step(scene, rng)

    assert result.activity_after is (
        GuardianFireActivity.SEARCHING
    )

    assert scene.guardian_activity is (
        GuardianFireActivity.SEARCHING
    )

    assert result.events[0].name == DEPARTED

    assert result.events[0].participants == (
        "pazuzu_masculine_principle",
    )

    assert not result.events[0].details["fire_attended"]

    assert fire.fuel.wood_sticks == 0.5

    assert not result.search_attempted

    assert rng.getstate() == before

    assert (
        scene.fire_guardian.current_layer
        == "idea_universe"
    )


def test_22_guardian_finds_wood_and_returns():

    from idea_entities.prefysical_guardian_fire import (
        GuardianFireActivity,
        RETURNED,
    )

    universe, scene = make_guardian_scene(0.75)

    fire = universe.idea_entities.eternal_fire

    rng = random.Random(1)

    guardian_step(scene, rng)

    result = guardian_step(scene, rng)

    assert result.search_attempted
    assert result.wood_found == 1

    # 0.75 - 0.25 - 0.25 + 1.0
    assert fire.fuel.wood_sticks == 1.25

    assert fire.fuel.wood_added_by == (
        "pazuzu_masculine_principle"
    )

    assert fire.flame_state == "small"

    assert result.activity_after is (
        GuardianFireActivity.GUARDING
    )

    assert result.events[-1].name == RETURNED

    assert result.events[-1].participants == (
        "pazuzu_masculine_principle",
    )

    assert result.events[-1].details["fire_attended"]

    assert result.events[-1] is (
        scene.fire_story.history[-1]
    )

    assert result.events[-1] is (
        scene.fire_story.fire_origin.history[-1]
    )

    # Reconstruct the activity from canonical history.
    assert scene.guardian_activity is (
        GuardianFireActivity.GUARDING
    )


def test_23_failed_search_does_not_create_fuel():

    from idea_entities.prefysical_guardian_fire import (
        GuardianFireActivity,
    )

    universe, scene = make_guardian_scene(0.75)

    fire = universe.idea_entities.eternal_fire

    rng = random.Random(2)

    guardian_step(scene, rng)

    result = guardian_step(scene, rng)

    assert result.search_attempted
    assert result.wood_found == 0

    assert fire.fuel.wood_sticks == 0.25
    assert fire.flame_state == "small_weakening"

    assert result.activity_after is (
        GuardianFireActivity.GUARDING
    )


def test_24_fire_can_reach_embers_while_unattended():

    from idea_entities.prefysical_guardian_fire import (
        GuardianFireActivity,
    )

    universe, scene = make_guardian_scene(0.5)

    fire = universe.idea_entities.eternal_fire

    rng = random.Random(1)

    guardian_step(scene, rng)

    before_search = rng.getstate()

    result = guardian_step(scene, rng)

    assert result.fuel_exhausted

    assert fire.fuel.total == 0.0
    assert fire.flame_state == "embers"

    assert not result.search_attempted
    assert result.wood_found == 0

    assert result.activity_after is (
        GuardianFireActivity.SEARCHING
    )

    assert rng.getstate() == before_search

    history = tuple(scene.fire_story.history)

    with pytest.raises(
        RuntimeError,
        match="Ember recovery is not defined",
    ):
        guardian_step(scene, rng)

    assert tuple(scene.fire_story.history) == history


def test_25_guardian_independent_of_bar_library_and_die():

    universe, scene = make_guardian_scene(0.75)

    bar = universe.meeting_place
    library = universe.library

    die = scene.serpent_d20

    # An unrelated hidden rotation may already exist.
    bar.advance_secret_dice_rotation(
        rng=random.Random(5)
    )

    public = die.public_state
    hidden = tuple(die._hidden_history)
    plans = tuple(die.roll_resolver.history)

    registry = tuple(
        universe.d20_registry.artifacts
    )

    bar_time = bar.bar_clock.time_text
    bar_tick = bar.bar_clock.tick_count

    root_tick = universe.universe_tick
    idea_tick = universe.idea_universe.tick_count

    bar_events = tuple(bar.events)
    bartender_memory = tuple(
        bar.bartender.event_memory
    )

    book = scene.first_book
    entries = tuple(book.entries)

    guardian_energy = scene.fire_guardian.energy_j

    rng = random.Random(1)

    guardian_step(scene, rng)
    guardian_step(scene, rng)

    assert die.public_state == public

    assert tuple(die._hidden_history) == hidden

    assert tuple(
        die.roll_resolver.history
    ) == plans

    assert tuple(
        universe.d20_registry.artifacts
    ) == registry

    assert bar.dice_vial.dice is die

    assert bar.bar_clock.time_text == bar_time
    assert bar.bar_clock.tick_count == bar_tick

    assert universe.universe_tick == root_tick

    assert (
        universe.idea_universe.tick_count
        == idea_tick
    )

    assert tuple(bar.events) == bar_events

    assert tuple(
        bar.bartender.event_memory
    ) == bartender_memory

    assert library.god_present
    assert library.books[0] is book
    assert tuple(book.entries) == entries

    assert scene.fire_guardian.energy_j == guardian_energy

    assert scene.serpent in bar.entities
    assert scene.lilith in bar.entities

    assert not universe.physical_universe_started


def test_26_guardian_transaction_restores_state_and_rng(
    monkeypatch,
):

    universe, scene = make_guardian_scene(0.75)

    ideas = universe.idea_entities

    origin = scene.fire_story.fire_origin

    fire = ideas.eternal_fire

    rng = random.Random(1)

    guardian_step(scene, rng)

    old_rng = rng.getstate()

    old_fuel = fire.fuel
    old_fuel_values = old_fuel.to_dict()

    old_flame = fire.flame_state

    old_consumption = fire.fuel_consumed_last_step

    old_activity = scene.guardian_activity
    old_step = origin.logical_step

    old_history = tuple(origin.history)
    old_day0 = tuple(scene.fire_story.history)

    projection = universe.world["idea_entities"]

    fire_projection = projection["eternal_fire"]

    original = ideas.write_to_world

    def fail_after_publication():

        original()

        raise RuntimeError(
            "G00_GUARDIAN_PUBLICATION_FAILURE"
        )

    with monkeypatch.context() as patch:

        patch.setattr(
            ideas,
            "write_to_world",
            fail_after_publication,
        )

        with pytest.raises(
            RuntimeError,
            match="G00_GUARDIAN_PUBLICATION_FAILURE",
        ):
            guardian_step(scene, rng)

    assert rng.getstate() == old_rng

    assert fire.fuel is old_fuel
    assert fire.fuel.to_dict() == old_fuel_values

    assert fire.flame_state == old_flame

    assert (
        fire.fuel_consumed_last_step
        is old_consumption
    )

    assert scene.guardian_activity is old_activity

    assert origin.logical_step == old_step

    assert tuple(origin.history) == old_history

    assert (
        tuple(scene.fire_story.history)
        == old_day0
    )

    assert (
        universe.world["idea_entities"]
        is projection
    )

    assert (
        projection["eternal_fire"]
        is fire_projection
    )

    result = guardian_step(scene, rng)

    assert result.wood_found == 1
    assert fire.fuel.wood_sticks == 1.25


def test_27_invalid_guardian_policy_rejected():

    universe, scene = make_guardian_scene(0.75)

    fire = universe.idea_entities.eternal_fire

    fuel = fire.fuel.to_dict()

    history = tuple(scene.fire_story.history)

    rng = random.Random(1)
    rng_state = rng.getstate()

    for invalid in (
        -0.01,
        1.01,
        float("nan"),
        True,
        None,
    ):

        with pytest.raises(
            ValueError,
            match="Search probability",
        ):
            guardian_step(scene, rng, invalid)

    with pytest.raises(
        TypeError,
        match="reversible RNG",
    ):
        guardian_step(scene, object())

    assert fire.fuel.to_dict() == fuel
    assert tuple(scene.fire_story.history) == history

    assert rng.getstate() == rng_state


def test_28_guardian_policy_requires_absent_seekers():

    universe, fire_story = make_shared_scene()

    scene = bind(universe, fire_story)

    rng = random.Random(1)

    with pytest.raises(
        RuntimeError,
        match="first bar opening",
    ):
        guardian_step(scene, rng)

    scene.advance_to_lilith_entry()

    fire = universe.idea_entities.eternal_fire

    old_fuel = fire.fuel.to_dict()

    old_history = tuple(fire_story.history)

    rng_state = rng.getstate()

    # Guardian-only policy cannot continue once a
    # canonical seeker is no longer in the bar.

    scene.lilith.current_layer = "idea_universe"

    with pytest.raises(
        RuntimeError,
        match="Both original seekers",
    ):
        guardian_step(scene, rng)

    assert fire.fuel.to_dict() == old_fuel

    assert tuple(fire_story.history) == old_history

    assert rng.getstate() == rng_state



def test_29_guardian_cold_start_forecast():

    universe, scene = make_guardian_scene()

    forecast = scene.guardian_forecast

    assert forecast.completed_trips == 0

    assert forecast.successful_trips == 0
    assert forecast.failed_trips == 0

    assert forecast.longest_trip_steps == 0

    assert forecast.empirical_success_rate is None

    # One grass step plus sixteen wood steps.
    assert forecast.remaining_burn_steps == 17

    assert forecast.reserve_burn_steps == 4

    assert forecast.departure_wood_threshold == 1.0

    assert not forecast.should_depart

    _, low_fuel_scene = make_guardian_scene(0.75)

    assert (
        low_fuel_scene.guardian_forecast
        .remaining_burn_steps
        == 3
    )

    assert low_fuel_scene.guardian_forecast.should_depart


def test_30_guardian_learns_from_first_success():

    from idea_entities.prefysical_guardian_fire import (
        GuardianFireActivity,
    )

    universe, scene = make_guardian_scene(0.75)

    rng = random.Random(1)

    guardian_step(scene, rng)
    result = guardian_step(scene, rng)

    assert result.wood_found == 1

    forecast = scene.guardian_forecast

    assert forecast.completed_trips == 1
    assert forecast.successful_trips == 1
    assert forecast.failed_trips == 0

    assert forecast.empirical_success_rate == 1.0

    assert forecast.longest_trip_steps == 2

    assert forecast.planned_attempts == 2
    assert forecast.reserve_burn_steps == 6

    assert forecast.departure_wood_threshold == 1.5

    assert forecast.remaining_burn_steps == 5

    assert forecast.should_depart

    # The guardian now leaves at 1.25 rather than
    # waiting until the original 0.75 level.
    result = guardian_step(scene, rng)

    assert result.activity_after is (
        GuardianFireActivity.SEARCHING
    )

    assert (
        universe.idea_entities.eternal_fire
        .fuel.wood_sticks
        == 1.0
    )


def test_31_guardian_remembers_failed_trip():

    universe, scene = make_guardian_scene(0.75)

    rng = random.Random(2)

    guardian_step(scene, rng)

    result = guardian_step(scene, rng)

    assert result.wood_found == 0

    forecast = scene.guardian_forecast

    assert forecast.completed_trips == 1
    assert forecast.successful_trips == 0
    assert forecast.failed_trips == 1

    assert forecast.empirical_success_rate == 0.0

    assert forecast.current_failure_streak == 1
    assert forecast.longest_failure_streak == 1

    assert forecast.longest_trip_steps == 2

    assert forecast.planned_attempts == 3
    assert forecast.reserve_burn_steps == 8

    assert forecast.departure_wood_threshold == 2.0

    assert forecast.remaining_burn_steps == 1

    # Learning cannot magically create missing fuel.
    assert (
        universe.idea_entities.eternal_fire
        .fuel.wood_sticks
        == 0.25
    )


def test_32_learning_survives_first_later_failure():

    universe, scene = make_guardian_scene()

    fire = universe.idea_entities.eternal_fire

    rng = random.Random(3)

    outcomes = []

    for _ in range(24):

        result = guardian_step(scene, rng)

        assert not result.fuel_exhausted

        if result.search_attempted:
            outcomes.append(result.wood_found)

        if len(outcomes) == 3:
            break

    assert outcomes == [1, 0, 1]

    forecast = scene.guardian_forecast

    assert forecast.completed_trips == 3
    assert forecast.successful_trips == 2
    assert forecast.failed_trips == 1

    assert forecast.empirical_success_rate == 2 / 3

    assert forecast.current_failure_streak == 0
    assert forecast.longest_failure_streak == 1

    assert forecast.departure_wood_threshold == 2.0

    assert fire.fuel.wood_sticks == 1.25
    assert fire.flame_state == "small"


def test_33_forecast_is_read_only_and_detached():

    from dataclasses import FrozenInstanceError

    universe, scene = make_guardian_scene(0.75)

    rng = random.Random(1)

    guardian_step(scene, rng)
    guardian_step(scene, rng)

    origin = scene.fire_story.fire_origin

    rng_state = rng.getstate()

    old_history = tuple(origin.history)
    old_day0 = tuple(scene.fire_story.history)

    old_step = origin.logical_step

    old_fuel = (
        universe.idea_entities.eternal_fire
        .fuel.to_dict()
    )

    first = scene.guardian_forecast
    second = scene.guardian_forecast

    assert first == second

    with pytest.raises(FrozenInstanceError):
        first.completed_trips = 999

    detached = first.to_dict()

    detached["completed_trips"] = 999

    assert scene.guardian_forecast.completed_trips == 1

    assert tuple(origin.history) == old_history
    assert tuple(scene.fire_story.history) == old_day0

    assert origin.logical_step == old_step

    assert rng.getstate() == rng_state

    assert (
        universe.idea_entities.eternal_fire
        .fuel.to_dict()
        == old_fuel
    )


def test_34_consecutive_failures_increase_reserve():

    universe, scene = make_guardian_scene(0.75)

    rng = random.Random(1)

    guardian_step(scene, rng, 1.0)
    guardian_step(scene, rng, 1.0)

    assert (
        scene.guardian_forecast
        .departure_wood_threshold
        == 1.5
    )

    guardian_step(scene, rng, 0.0)
    first_failure = guardian_step(scene, rng, 0.0)

    assert first_failure.wood_found == 0

    assert (
        scene.guardian_forecast
        .departure_wood_threshold
        == 2.0
    )

    guardian_step(scene, rng, 0.0)
    second_failure = guardian_step(scene, rng, 0.0)

    assert second_failure.wood_found == 0

    forecast = scene.guardian_forecast

    assert forecast.completed_trips == 3

    assert forecast.current_failure_streak == 2
    assert forecast.longest_failure_streak == 2

    assert forecast.planned_attempts == 4

    assert forecast.reserve_burn_steps == 10

    assert forecast.departure_wood_threshold == 2.5

    assert (
        universe.idea_entities.eternal_fire
        .fuel.wood_sticks
        == 0.25
    )


def test_35_departure_preserves_its_original_forecast():

    from idea_entities.prefysical_guardian_fire import (
        DEPARTED,
    )

    universe, scene = make_guardian_scene(0.75)

    rng = random.Random(1)

    guardian_step(scene, rng)
    guardian_step(scene, rng)

    old_forecast = scene.guardian_forecast

    result = guardian_step(scene, rng)

    departure = result.events[0]

    assert departure.name == DEPARTED

    assert departure.participants == (
        "pazuzu_masculine_principle",
    )

    assert departure.details["wood_remaining"] == 1.25

    assert (
        departure.details["forecast"]
        == old_forecast.to_dict()
    )

    saved = departure.to_dict()

    assert (
        saved["details"]["forecast"]
        ["departure_wood_threshold"]
        == 1.5
    )

    guardian_step(scene, rng, 0.0)

    assert (
        scene.guardian_forecast
        .departure_wood_threshold
        == 2.0
    )

    assert departure.to_dict() == saved

    with pytest.raises(TypeError):

        departure.details["forecast"][
            "completed_trips"
        ] = 999


def test_36_learned_departure_rollback(
    monkeypatch,
):

    universe, scene = make_guardian_scene(0.75)

    ideas = universe.idea_entities
    fire = ideas.eternal_fire

    rng = random.Random(1)

    guardian_step(scene, rng)
    guardian_step(scene, rng)

    before_forecast = scene.guardian_forecast

    assert before_forecast.should_depart

    origin = scene.fire_story.fire_origin

    old_history = tuple(origin.history)
    old_day0 = tuple(scene.fire_story.history)

    old_fuel = fire.fuel
    old_values = old_fuel.to_dict()

    old_rng = rng.getstate()

    old_activity = scene.guardian_activity

    projection = universe.world["idea_entities"]
    old_projection = projection["eternal_fire"]

    original = ideas.write_to_world

    def fail_after_publication():

        original()

        raise RuntimeError(
            "G00_LEARNED_DEPARTURE_FAILURE"
        )

    with monkeypatch.context() as patch:

        patch.setattr(
            ideas,
            "write_to_world",
            fail_after_publication,
        )

        with pytest.raises(
            RuntimeError,
            match="G00_LEARNED_DEPARTURE_FAILURE",
        ):
            guardian_step(scene, rng)

    assert scene.guardian_forecast == before_forecast

    assert scene.guardian_activity is old_activity

    assert tuple(origin.history) == old_history
    assert tuple(scene.fire_story.history) == old_day0

    assert fire.fuel is old_fuel
    assert fire.fuel.to_dict() == old_values

    assert rng.getstate() == old_rng

    assert universe.world["idea_entities"] is projection
    assert projection["eternal_fire"] is old_projection

    result = guardian_step(scene, rng)

    assert (
        result.activity_after.value
        == "searching_for_wood"
    )

    assert len(result.events) == 2


def test_37_prediction_has_no_future_or_dice_knowledge():

    first_universe, first = make_guardian_scene(0.75)
    second_universe, second = make_guardian_scene(0.75)

    first_rng = random.Random(1)
    second_rng = random.Random(2)

    assert (
        first.guardian_forecast
        == second.guardian_forecast
    )

    first_state = first_rng.getstate()
    second_state = second_rng.getstate()

    first_die = first.serpent_d20
    first_hidden = tuple(first_die._hidden_history)
    first_public = first_die.public_state

    root_tick = first_universe.universe_tick

    idea_tick = (
        first_universe.idea_universe.tick_count
    )

    bar_time = (
        first_universe.meeting_place
        .bar_clock.time_text
    )

    # Different environmental chances cannot change
    # the decision before actual experience exists.

    guardian_step(first, first_rng, 1.0)
    guardian_step(second, second_rng, 0.0)

    assert first_rng.getstate() == first_state
    assert second_rng.getstate() == second_state

    assert (
        first.guardian_forecast
        == second.guardian_forecast
    )

    success = guardian_step(first, first_rng, 1.0)

    failure = guardian_step(
        second,
        second_rng,
        0.0,
    )

    assert success.wood_found == 1
    assert failure.wood_found == 0

    assert (
        first.guardian_forecast
        .departure_wood_threshold
        == 1.5
    )

    assert (
        second.guardian_forecast
        .departure_wood_threshold
        == 2.0
    )

    assert first_die.public_state == first_public

    assert (
        tuple(first_die._hidden_history)
        == first_hidden
    )

    assert first_universe.universe_tick == root_tick

    assert (
        first_universe.idea_universe.tick_count
        == idea_tick
    )

    assert (
        first_universe.meeting_place
        .bar_clock.time_text
        == bar_time
    )

    assert not first_universe.physical_universe_started



def stockpile_policy(
    opportunities=3,
    target=1.0,
):

    from idea_entities.prefysical_guardian_fire import (
        GuardianStockpilePolicy,
    )

    return GuardianStockpilePolicy(
        search_opportunities=opportunities,
        fire_target_wood=target,
    )


def stockpile_step(
    scene,
    rng,
    probability=0.5,
    policy=None,
):

    if policy is None:
        policy = stockpile_policy()

    return scene.guardian_fire_step(
        rng=rng,
        search_success_probability=probability,
        stockpile_policy=policy,
    )


def test_38_guardian_starts_stockpiling_before_low_fuel():

    from idea_entities.prefysical_guardian_fire import (
        STOCKPILE_STARTED,
        DEPARTED,
    )

    universe, scene = make_guardian_scene()

    fire = universe.idea_entities.eternal_fire

    rng = random.Random(1)
    rng_state = rng.getstate()

    before = scene.guardian_stockpile_forecast

    assert not before.active
    assert before.stored_wood == 0.0
    assert before.average_wood_found is None

    result = stockpile_step(scene, rng)

    assert result.activity_after.value == "searching_for_wood"

    assert result.events[0].name == STOCKPILE_STARTED
    assert result.events[1].name == DEPARTED

    assert (
        result.events[1].details["wood_remaining"]
        == 4.0
    )

    assert fire.fuel.wood_sticks == 4.0
    assert fire.fuel.dry_grass == 0.0

    assert scene.guardian_stockpile_forecast.active

    assert not result.search_attempted
    assert rng.getstate() == rng_state


def test_39_multi_stick_delivery_stays_in_stockpile():

    universe, scene = make_guardian_scene()

    fire = universe.idea_entities.eternal_fire

    rng = random.Random(1)

    stockpile_step(scene, rng, 1.0)

    result = stockpile_step(scene, rng, 1.0)

    assert result.search_attempted
    assert result.wood_found == 3

    assert fire.fuel.wood_sticks == 3.75

    stock = scene.guardian_stockpile_forecast

    assert stock.stored_wood == 3.0
    assert stock.total_wood_found == 3
    assert stock.total_wood_stored == 3
    assert stock.total_wood_transferred == 0.0

    assert stock.average_wood_found == 3.0

    assert scene.guardian_forecast.successful_trips == 1

    assert result.events[-1].details["wood_stored"] == 3
    assert result.events[-1].details["wood_added"] == 0

    assert result.events[-1] is scene.fire_story.history[-1]


def test_40_stockpile_transfer_conserves_total_fuel():

    from idea_entities.prefysical_guardian_fire import (
        STOCKPILE_TRANSFERRED,
    )

    universe, scene = make_guardian_scene(0.75)

    fire = universe.idea_entities.eternal_fire

    rng = random.Random(1)

    stockpile_step(scene, rng, 1.0)
    stockpile_step(scene, rng, 1.0)

    stock = scene.guardian_stockpile_forecast

    assert fire.fuel.wood_sticks == 0.25
    assert stock.stored_wood == 3.0

    before_total = fire.fuel.total + stock.stored_wood

    result = stockpile_step(scene, rng, 1.0)

    transfer = next(
        event
        for event in result.events
        if event.name == STOCKPILE_TRANSFERRED
    )

    assert transfer.details["wood_transferred"] == 0.75

    after = scene.guardian_stockpile_forecast

    assert after.stored_wood == 2.25
    assert after.total_wood_transferred == 0.75

    assert fire.fuel.wood_sticks == 0.75

    assert (
        fire.fuel.total + after.stored_wood
        == before_total - 0.25
    )

    assert result.activity_after.value == "guarding_fire"
    assert not result.search_attempted


def test_41_failed_search_increases_learned_reserve():

    universe, scene = make_guardian_scene()

    rng = random.Random(1)

    stockpile_step(scene, rng, 0.0)

    result = stockpile_step(scene, rng, 0.0)

    assert result.search_attempted
    assert result.wood_found == 0

    stock = scene.guardian_stockpile_forecast

    assert stock.stored_wood == 0.0
    assert stock.total_wood_found == 0

    assert stock.average_wood_found == 0.0

    assert scene.guardian_forecast.failed_trips == 1

    # Failure raises the original threshold to two.
    # An observed half-stick trip deficit adds 0.5.

    assert (
        scene.guardian_forecast
        .departure_wood_threshold
        == 2.0
    )

    assert stock.learned_target_wood == 2.5

    assert stock.needs_replenishment


def test_42_actual_yield_memory_distinguishes_trip_results():

    universe, scene = make_guardian_scene()

    rng = random.Random(1)

    stockpile_step(scene, rng)

    first = stockpile_step(scene, rng)

    assert first.wood_found == 1

    before = scene.guardian_stockpile_forecast

    assert before.average_wood_found == 1.0
    assert before.stored_wood == 1.0

    stockpile_step(scene, rng)

    second = stockpile_step(scene, rng)

    assert second.wood_found == 3

    after = scene.guardian_stockpile_forecast

    assert after.completed_trips == 2
    assert after.total_wood_found == 4
    assert after.total_wood_stored == 4

    assert after.average_wood_found == 2.0
    assert after.stored_wood == 4.0

    assert scene.guardian_forecast.successful_trips == 2

    assert not after.needs_replenishment


def test_43_stockpile_does_not_feed_fire_while_away():

    from idea_entities.prefysical_guardian_fire import (
        STOCKPILE_TRANSFERRED,
    )

    universe, scene = make_guardian_scene(0.75)

    fire = universe.idea_entities.eternal_fire

    policy = stockpile_policy(
        opportunities=1,
    )

    rng = random.Random(1)

    stockpile_step(scene, rng, 1.0, policy)
    stockpile_step(scene, rng, 1.0, policy)

    assert scene.guardian_stockpile_forecast.stored_wood == 1.0
    assert fire.fuel.wood_sticks == 0.25

    departure = stockpile_step(
        scene,
        rng,
        1.0,
        policy,
    )

    assert departure.activity_after.value == "searching_for_wood"

    assert fire.fuel.wood_sticks == 0.75

    before = scene.guardian_stockpile_forecast

    assert before.stored_wood == 0.25

    returned = stockpile_step(
        scene,
        rng,
        1.0,
        policy,
    )

    assert not any(
        event.name == STOCKPILE_TRANSFERRED
        for event in returned.events
    )

    assert fire.fuel.wood_sticks == 0.5

    assert (
        scene.guardian_stockpile_forecast.stored_wood
        == 1.25
    )

    assert (
        scene.guardian_stockpile_forecast
        .total_wood_transferred
        == before.total_wood_transferred
    )


def test_44_active_stockpile_policy_cannot_be_bypassed():

    universe, scene = make_guardian_scene()

    rng = random.Random(1)

    stockpile_step(scene, rng)

    old_history = tuple(scene.fire_story.history)

    old_stock = scene.guardian_stockpile_forecast

    old_rng = rng.getstate()

    with pytest.raises(
        RuntimeError,
        match="cannot be changed or bypassed",
    ):
        guardian_step(scene, rng)

    with pytest.raises(
        RuntimeError,
        match="cannot be changed or bypassed",
    ):
        stockpile_step(
            scene,
            rng,
            1.0,
            stockpile_policy(opportunities=2),
        )

    with pytest.raises(
        TypeError,
        match="Typed guardian stockpile policy",
    ):
        scene.guardian_fire_step(
            rng=rng,
            search_success_probability=0.5,
            stockpile_policy={},
        )

    assert tuple(scene.fire_story.history) == old_history

    assert scene.guardian_stockpile_forecast == old_stock
    assert rng.getstate() == old_rng


def test_45_stockpile_storage_and_transfer_rollback(
    monkeypatch,
):

    universe, scene = make_guardian_scene(0.75)

    ideas = universe.idea_entities
    fire = ideas.eternal_fire

    rng = random.Random(1)

    stockpile_step(scene, rng, 1.0)

    original = ideas.write_to_world

    def fail_after_publication():

        original()

        raise RuntimeError(
            "G00_STOCKPILE_PUBLICATION_FAILURE"
        )

    # First inject failure while storing newly found wood.
    # Then inject failure while transferring stored wood.

    for expected_phase in ("storage", "transfer"):

        old_rng = rng.getstate()

        old_fuel = fire.fuel
        old_values = old_fuel.to_dict()

        old_flame = fire.flame_state
        old_consumption = fire.fuel_consumed_last_step

        old_stock = scene.guardian_stockpile_forecast
        old_forecast = scene.guardian_forecast

        old_origin = tuple(
            scene.fire_story.fire_origin.history
        )

        old_day0 = tuple(scene.fire_story.history)

        projection = universe.world["idea_entities"]
        old_projection = projection["eternal_fire"]

        with monkeypatch.context() as patch:

            patch.setattr(
                ideas,
                "write_to_world",
                fail_after_publication,
            )

            with pytest.raises(
                RuntimeError,
                match="G00_STOCKPILE_PUBLICATION_FAILURE",
            ):
                stockpile_step(scene, rng, 1.0)

        assert rng.getstate() == old_rng

        assert fire.fuel is old_fuel
        assert fire.fuel.to_dict() == old_values

        assert fire.flame_state == old_flame

        assert (
            fire.fuel_consumed_last_step
            is old_consumption
        )

        assert scene.guardian_stockpile_forecast == old_stock
        assert scene.guardian_forecast == old_forecast

        assert (
            tuple(scene.fire_story.fire_origin.history)
            == old_origin
        )

        assert tuple(scene.fire_story.history) == old_day0

        assert universe.world["idea_entities"] is projection
        assert projection["eternal_fire"] is old_projection

        result = stockpile_step(scene, rng, 1.0)

        if expected_phase == "storage":

            assert result.wood_found == 3

            assert (
                scene.guardian_stockpile_forecast.stored_wood
                == 3.0
            )

        else:

            assert (
                scene.guardian_stockpile_forecast.stored_wood
                == 2.25
            )

            assert fire.fuel.wood_sticks == 0.75


def test_46_stockpile_preserves_other_worlds_and_ember_boundary():

    universe, scene = make_guardian_scene(0.5)

    fire = universe.idea_entities.eternal_fire

    bar = universe.meeting_place
    die = scene.serpent_d20

    before_die = die.public_state

    hidden = tuple(die._hidden_history)

    registry = tuple(
        universe.d20_registry.artifacts
    )

    before_bar = bar.bar_clock.time_text
    before_events = tuple(bar.events)

    before_idea_tick = universe.idea_universe.tick_count
    before_root_tick = universe.universe_tick

    book = scene.first_book

    entries = tuple(book.entries)

    energy = scene.fire_guardian.energy_j

    rng = random.Random(1)

    stockpile_step(scene, rng, 1.0)

    rng_before_search = rng.getstate()

    result = stockpile_step(scene, rng, 1.0)

    assert result.fuel_exhausted
    assert not result.search_attempted
    assert result.wood_found == 0

    assert fire.flame_state == "embers"

    assert scene.guardian_stockpile_forecast.stored_wood == 0.0

    assert rng.getstate() == rng_before_search

    history = tuple(scene.fire_story.history)

    with pytest.raises(
        RuntimeError,
        match="Ember recovery is not defined",
    ):
        stockpile_step(scene, rng, 1.0)

    assert tuple(scene.fire_story.history) == history

    assert die.public_state == before_die
    assert tuple(die._hidden_history) == hidden

    assert tuple(universe.d20_registry.artifacts) == registry
    assert bar.dice_vial.dice is die

    assert bar.bar_clock.time_text == before_bar
    assert tuple(bar.events) == before_events

    assert universe.idea_universe.tick_count == before_idea_tick
    assert universe.universe_tick == before_root_tick

    assert universe.library.books[0] is book
    assert tuple(book.entries) == entries

    assert scene.fire_guardian.energy_j == energy

    assert not universe.physical_universe_started



def make_canonical_cat_scene(*, open_bar=True):

    from genesis.day0_canonical_cats import (
        CanonicalCatGenesisDay0,
        CanonicalCatFirstBarShift,
    )

    universe, fire_story = make_shared_scene(
        genesis_class=CanonicalCatGenesisDay0,
    )

    scene = CanonicalCatFirstBarShift(
        universe=universe,
        fire_story=fire_story,
        birth_rng=random.Random(2),
    )

    if open_bar:
        scene.advance_to_lilith_entry()

    return universe, scene


def test_47_garfield_born_during_original_ignition():

    universe, scene = make_canonical_cat_scene(
        open_bar=False,
    )

    births = scene.canonical_cats
    garfield = births.garfield.cat

    assert births.garfield.phase == "born"

    assert garfield.name == "garfield"
    assert garfield.canonical_identity == "garfield"

    assert garfield.color == "orange"
    assert garfield.fur_length == "short"
    assert garfield.pattern == "tabby"
    assert garfield.eye_color == "yellow"
    assert garfield.sex == "male"

    assert garfield.birth_canonical.occurrence == 1
    assert garfield.birth_percentile is None

    assert births.garfield.birth_event.source == (
        "day0_fire_ignition"
    )

    assert (
        births.garfield.birth_event
        in scene.fire_story.history
    )

    assert len(births.matching_cats("garfield")) == 1
    assert len(births.matching_wrappers("garfield")) == 1
    assert len(births.matching_births("garfield")) == 1

    assert births.pazuzu.cat is None
    assert births.cat_d20.cat is None

    assert universe.meeting_place.dice_vial is None

    count = scene.serpent_d20.roll_count

    scene.fire_story.attempt_fire(
        rng=random.Random(5)
    )

    assert scene.serpent_d20.roll_count == count
    assert births.garfield.cat is garfield
    assert len(births.matching_births("garfield")) == 1


def test_48_cat_d20_ready_and_garfield_effects_once():

    universe, scene = make_canonical_cat_scene(
        open_bar=False,
    )

    births = scene.canonical_cats

    quantum = universe.quantum_die
    before_quantum = quantum.roll_count

    scene.advance_to_lilith_entry()

    bar = universe.meeting_place
    cat = births.cat_d20.cat

    assert cat is scene.cat_d20
    assert cat is births.verify_cat_d20(bar)

    assert cat.cat_d20_box is bar.cat_d20_box
    assert cat.current_layer == "meeting_place"

    assert bar.dice_vial.dice is scene.serpent_d20

    effect = births.garfield.effects

    # Random seed 2 selects the original combination
    # of all three Garfield birth effects.
    assert effect.effect_mask == 7

    assert effect.cat_d20_rotated
    assert effect.quantum_d20_rotated

    assert quantum.roll_count == before_quantum + 1

    cat_turns = cat.cat_d20.turn_count
    quantum_rolls = quantum.roll_count
    events = tuple(universe.quantum_events)

    scene.advance_to_lilith_entry()

    assert births.garfield.effects is effect
    assert scene.cat_d20 is cat

    assert cat.cat_d20.turn_count == cat_turns
    assert quantum.roll_count == quantum_rolls

    assert tuple(universe.quantum_events) == events

    assert len(births.matching_births("cat_d20")) == 1


def test_49_pazuzu_cat_birth_and_original_dice_resonance():

    from meeting_place.pazuzu_birth_dice_resonance_state import (
        PazuzuBirthDiceResonanceEvent,
    )

    universe, scene = make_canonical_cat_scene()

    births = scene.canonical_cats
    bar = universe.meeting_place

    die = scene.serpent_d20
    quantum = universe.quantum_die
    cat_d20 = scene.cat_d20

    guardian = scene.fire_guardian

    assert births.pazuzu.cat is None

    old_hidden = len(die._hidden_history)
    old_public = die.public_state

    old_quantum = quantum.roll_count
    old_cat_turns = cat_d20.cat_d20.turn_count

    old_box_rotations = len(
        getattr(
            bar.dice_box,
            "rotation_history",
            (),
        )
    )

    old_registry = tuple(
        universe.d20_registry.artifacts
    )

    result = stockpile_step(
        scene,
        random.Random(1),
        1.0,
    )

    assert not result.fuel_exhausted

    pazuzu = births.pazuzu.cat

    assert pazuzu is not guardian

    assert pazuzu.name == "pazuzu"
    assert pazuzu.type == "cat"
    assert pazuzu.canonical_identity == "pazuzu"

    assert pazuzu.color == "black"
    assert pazuzu.fur_length == "short"
    assert pazuzu.pattern == "solid"
    assert pazuzu.eye_color == "green"
    assert pazuzu.sex == "female"

    assert universe.world[
        "pazuzu_masculine_principle"
    ] is guardian

    assert guardian.current_layer == "idea_universe"

    assert births.pazuzu.birth_event.source == (
        "day0_guardian_fire_maintenance"
    )

    resonance = births.pazuzu.effects

    assert isinstance(
        resonance,
        PazuzuBirthDiceResonanceEvent,
    )

    assert resonance.triggered

    assert quantum.roll_count == old_quantum + 1

    assert (
        cat_d20.cat_d20.turn_count
        == old_cat_turns + 1
    )

    assert (
        len(bar.dice_box.rotation_history)
        == old_box_rotations + 1
    )

    assert len(die._hidden_history) == old_hidden + 1
    assert die.public_state == old_public

    assert bar.dice_vial.dice is die

    assert (
        resonance.dice_vial.roll
        == die.last_hidden_resolution.value
    )

    assert tuple(
        universe.d20_registry.artifacts
    ) == old_registry

    assert sum(
        item is quantum for item in old_registry
    ) == 1

    assert sum(
        item is die for item in old_registry
    ) == 1

    assert not any(
        isinstance(
            event,
            PazuzuBirthDiceResonanceEvent,
        )
        for event in bar.cat_d20_secret_history
    )

    assert not universe.physical_universe_started


def test_50_repeated_guardian_steps_do_not_repeat_birth():

    universe, scene = make_canonical_cat_scene()

    rng = random.Random(1)

    stockpile_step(scene, rng, 1.0)

    births = scene.canonical_cats
    bar = universe.meeting_place

    pazuzu = births.pazuzu.cat
    effect = births.pazuzu.effects

    die = scene.serpent_d20

    hidden = tuple(die._hidden_history)
    quantum_count = universe.quantum_die.roll_count

    cat_turns = scene.cat_d20.cat_d20.turn_count

    box_rotations = len(
        bar.dice_box.rotation_history
    )

    for _ in range(5):

        stockpile_step(scene, rng, 1.0)

        assert births.pazuzu.cat is pazuzu
        assert births.pazuzu.effects is effect

    repeated = bar.trigger_pazuzu_birth_dice_resonance(
        rng=rng
    )

    assert repeated.already_triggered

    assert tuple(die._hidden_history) == hidden

    assert (
        universe.quantum_die.roll_count
        == quantum_count
    )

    assert (
        scene.cat_d20.cat_d20.turn_count
        == cat_turns
    )

    assert (
        len(bar.dice_box.rotation_history)
        == box_rotations
    )

    for slot in births.slots:

        assert len(
            births.matching_cats(slot.name)
        ) == 1

        assert len(
            births.matching_wrappers(slot.name)
        ) == 1

        assert len(
            births.matching_births(slot.name)
        ) == 1


def test_51_reserved_cat_creation_cannot_bypass_chronology():

    universe, scene = make_canonical_cat_scene(
        open_bar=False,
    )

    births = scene.canonical_cats

    before_cats = tuple(universe.cats_layer.cats)
    before_entities = tuple(universe.entities)
    before_events = tuple(universe.quantum_events)

    for name in (
        "garfield",
        "Garfield",
        "pazuzu",
        "cat_d20",
    ):

        with pytest.raises(
            RuntimeError,
            match="Reserved canonical cat creation denied",
        ):

            universe.manifest_cat(
                name=name,
                source="g00_duplicate_probe",
            )

    assert tuple(universe.cats_layer.cats) == before_cats
    assert tuple(universe.entities) == before_entities
    assert tuple(universe.quantum_events) == before_events

    with pytest.raises(
        RuntimeError,
        match="Reserved canonical cat creation denied",
    ):

        universe.cats_layer.create_cat(
            name="garfield",
            color="orange",
            fur_length="short",
        )

    assert tuple(universe.cats_layer.cats) == before_cats

    assert births.pazuzu.cat is None
    assert births.cat_d20.cat is None


def test_52_later_garfield_arrival_is_not_second_birth():

    universe, scene = make_canonical_cat_scene()

    births = scene.canonical_cats

    garfield = births.garfield.cat
    effect = births.garfield.effects

    quantum_count = universe.quantum_die.roll_count

    assert garfield not in universe.meeting_place.entities

    scene.cat_d20_sets_next_birth_to_garfield()

    result = (
        scene.garfield_arrives_from_cat_d20_setting()
    )

    assert result.garfield is garfield
    assert not result.event.created

    assert garfield in universe.meeting_place.entities

    assert len(
        births.matching_cats("garfield")
    ) == 1

    assert len(
        births.matching_wrappers("garfield")
    ) == 1

    assert len(
        births.matching_births("garfield")
    ) == 1

    assert births.garfield.effects is effect

    assert (
        universe.quantum_die.roll_count
        == quantum_count
    )


def test_53_failed_resonance_cannot_repeat_partial_effects(
    monkeypatch,
):

    universe, scene = make_canonical_cat_scene()

    bar = universe.meeting_place
    births = scene.canonical_cats

    before_quantum = universe.quantum_die.roll_count

    def fail_turn(*args, **kwargs):

        raise RuntimeError(
            "G00_RESONANCE_PARTIAL_FAILURE"
        )

    rng = random.Random(1)

    with monkeypatch.context() as patch:

        patch.setattr(
            bar,
            "turn_cat_d20_in_box",
            fail_turn,
        )

        with pytest.raises(
            RuntimeError,
            match="G00_RESONANCE_PARTIAL_FAILURE",
        ):

            stockpile_step(scene, rng, 1.0)

    assert births.pazuzu.phase == "failed"

    assert (
        universe.quantum_die.roll_count
        == before_quantum + 1
    )

    assert len(
        births.matching_births("pazuzu")
    ) == 1

    history = tuple(scene.fire_story.history)
    quantum_count = universe.quantum_die.roll_count
    rng_state = rng.getstate()

    with pytest.raises(
        RuntimeError,
        match="Canonical birth incomplete",
    ):

        stockpile_step(scene, rng, 1.0)

    assert tuple(scene.fire_story.history) == history
    assert rng.getstate() == rng_state

    assert (
        universe.quantum_die.roll_count
        == quantum_count
    )

    assert len(
        births.matching_births("pazuzu")
    ) == 1


def test_54_duplicate_adapter_and_ember_boundary():

    from meeting_place.cat_d20_adapter import (
        CatD20Adapter,
    )

    from idea_entities.eternal_fire_objects import (
        EternalFireFuel,
    )

    universe, scene = make_canonical_cat_scene()

    births = scene.canonical_cats
    bar = universe.meeting_place

    registry = universe.d20_registry

    rogue = CatD20Adapter(bar)

    registry.register(rogue)

    before_history = tuple(scene.fire_story.history)

    rng = random.Random(1)
    rng_state = rng.getstate()

    with pytest.raises(
        RuntimeError,
        match="Duplicate or inconsistent Cat D20 adapter",
    ):

        stockpile_step(scene, rng, 1.0)

    assert tuple(scene.fire_story.history) == before_history
    assert rng.getstate() == rng_state

    assert births.pazuzu.cat is None

    registry.artifacts[:] = [
        item
        for item in registry.artifacts
        if item is not rogue
    ]

    fire = universe.idea_entities.eternal_fire

    fire.set_fuel(EternalFireFuel(
        dry_grass=0.0,
        wood_sticks=0.25,
    ))

    fire.flame_state = "small_weakening"

    universe.idea_entities.write_to_world()

    quantum_count = universe.quantum_die.roll_count
    hidden = tuple(scene.serpent_d20._hidden_history)

    result = stockpile_step(scene, rng, 1.0)

    assert result.fuel_exhausted
    assert fire.flame_state == "embers"

    assert births.pazuzu.cat is None
    assert not births.matching_births("pazuzu")

    assert universe.quantum_die.roll_count == quantum_count

    assert (
        tuple(scene.serpent_d20._hidden_history)
        == hidden
    )



def all_effects_roll_seed():

    for seed in range(10000):

        rng = random.Random(seed)

        if (
            rng.randint(1, 20) == 20
            and rng.random() < 0.5
        ):
            return seed

    raise AssertionError("Natural all-effects seed not found.")


def zero_effects_roll_seed():

    for seed in range(10000):

        rng = random.Random(seed)

        if (
            rng.randint(1, 20) <= 5
            and rng.random() < 0.08
        ):
            return seed

    raise AssertionError("Natural zero-effects seed not found.")


def test_55_original_ignition_plans_are_executed():

    universe, scene = make_canonical_cat_scene(
        open_bar=False,
    )

    runtime = scene.fire_story.serpent_execution

    die = scene.serpent_d20

    assert runtime.die is die

    assert runtime is universe._day0_serpent_execution

    assert die._hidden_history

    assert len(runtime.execution_history) == len(
        die._hidden_history
    )

    for hidden, event in zip(
        die._hidden_history,
        runtime.execution_history,
    ):

        assert hidden.roll_id == event.roll_id

        assert tuple(
            item.consequence
            for item in event.resolved_consequences
        ) == hidden.possible_consequences

        assert event.visibility == "universe_only"

        assert event in universe.quantum_events

    assert scene.canonical_cats.garfield.cat is not None

    assert not universe.physical_universe_started


def test_56_fuel_search_result_is_not_overwritten():

    universe, scene = make_canonical_cat_scene(
        open_bar=False,
    )

    die = scene.serpent_d20
    runtime = scene.fire_story.serpent_execution

    old_rolls = die.roll_count

    result = scene.fire_story.maintenance_step(
        rng=random.Random(5),
    )

    assert die.roll_count == old_rolls + 1

    hidden = die.last_hidden_resolution
    execution = runtime.execution_history[-1]

    assert execution.roll_id == hidden.roll_id

    previous = hidden.resolved_consequences[0]

    assert previous.consequence == "prefysical_fuel_search"

    assert (
        previous.result.to_dict()
        == result.search_event.to_dict()
    )

    assert tuple(
        hidden.resolved_consequences[1:]
    ) == execution.resolved_consequences

    assert tuple(
        item.consequence
        for item in execution.resolved_consequences
    ) == hidden.possible_consequences


def test_57_secret_twenty_executes_all_original_effects():

    universe, scene = make_canonical_cat_scene()

    bar = universe.meeting_place
    die = scene.serpent_d20

    runtime = scene.fire_story.serpent_execution

    public = die.public_state

    old_hidden = len(die._hidden_history)

    old_executions = len(runtime.execution_history)

    old_boxes = (
        universe.statistics.total_quantum_boxes_created
    )

    old_cats = len(universe.cats_layer.cats)

    old_quantum_rolls = universe.quantum_die.roll_count

    old_quantum_tick = universe.quantum_state.tick_count

    old_registry = tuple(
        universe.d20_registry.artifacts
    )

    rng = random.Random(all_effects_roll_seed())

    assert bar.advance_secret_dice_rotation(
        rng=rng,
    ) is None

    hidden = die.last_hidden_resolution
    event = runtime.execution_history[-1]

    assert hidden.value == 20
    assert hidden.all_effects_triggered

    assert len(event.resolved_consequences) == 6

    assert set(
        item.consequence
        for item in event.resolved_consequences
    ) == set(die.roll_resolver.ALL_EFFECTS)

    assert len(die._hidden_history) == old_hidden + 1

    assert len(runtime.execution_history) == old_executions + 1

    assert (
        universe.statistics.total_quantum_boxes_created
        == old_boxes + 1
    )

    assert universe.quantum_state.tick_count == old_quantum_tick + 1

    assert len(universe.cats_layer.cats) >= old_cats + 1

    assert universe.quantum_die.roll_count == old_quantum_rolls

    assert tuple(
        universe.d20_registry.artifacts
    ) == old_registry

    assert die.public_state == public

    assert event in universe.quantum_events

    for slot in scene.canonical_cats.slots:

        expected = 0 if slot.cat is None else 1

        assert len(
            scene.canonical_cats.matching_cats(slot.name)
        ) == expected

    assert not universe.physical_universe_started


def test_58_other_executor_cannot_repeat_same_roll():

    from quantum.serpent_consequence_executor import (
        SerpentConsequenceExecutor,
    )

    universe, scene = make_canonical_cat_scene()

    runtime = scene.fire_story.serpent_execution
    die = scene.serpent_d20

    bar = universe.meeting_place

    bar.advance_secret_dice_rotation(
        rng=random.Random(all_effects_roll_seed()),
    )

    event = runtime.execution_history[-1]

    before = (
        tuple(universe.quantum_events),
        tuple(universe.quantum_boxes),
        tuple(universe.cronenbergs),
        tuple(universe.cats_layer.cats),
        tuple(die._hidden_history),
        universe.quantum_state.tick_count,
    )

    second_executor = SerpentConsequenceExecutor(universe)

    for _ in range(3):

        assert second_executor.execute_hidden_plan(
            die,
            event.roll_id,
        ) is event

    assert before == (
        tuple(universe.quantum_events),
        tuple(universe.quantum_boxes),
        tuple(universe.cronenbergs),
        tuple(universe.cats_layer.cats),
        tuple(die._hidden_history),
        universe.quantum_state.tick_count,
    )

    assert sum(
        item is event
        for item in universe.quantum_events
    ) == 1


def test_59_zero_effect_roll_is_completed_once():

    universe, scene = make_canonical_cat_scene()

    runtime = scene.fire_story.serpent_execution

    die = scene.serpent_d20

    before_events = len(universe.quantum_events)
    before_executions = len(runtime.execution_history)

    universe.meeting_place.advance_secret_dice_rotation(
        rng=random.Random(zero_effects_roll_seed()),
    )

    hidden = die.last_hidden_resolution
    execution = runtime.execution_history[-1]

    assert hidden.possible_consequences == ()
    assert execution.resolved_consequences == ()

    assert len(runtime.execution_history) == before_executions + 1

    assert len(universe.quantum_events) == before_events + 1

    assert runtime.execute(
        die,
        hidden.roll_id,
    ) is execution

    assert len(runtime.execution_history) == before_executions + 1


def test_60_partial_effect_failure_blocks_repeat(
    monkeypatch,
):

    universe, scene = make_canonical_cat_scene()

    runtime = scene.fire_story.serpent_execution
    die = scene.serpent_d20
    bar = universe.meeting_place

    calls = []

    for name, handler in tuple(
        runtime.engine.handlers.items()
    ):

        def wrapped(
            name=name,
            handler=handler,
        ):

            calls.append(name)

            if len(calls) == 2:
                raise RuntimeError(
                    "G00_PARTIAL_CONSEQUENCE_FAILURE"
                )

            return handler()

        monkeypatch.setitem(
            runtime.engine.handlers,
            name,
            wrapped,
        )

    with pytest.raises(
        RuntimeError,
        match="G00_PARTIAL_CONSEQUENCE_FAILURE",
    ):

        bar.advance_secret_dice_rotation(
            rng=random.Random(all_effects_roll_seed()),
        )

    roll_id = die.last_hidden_resolution.roll_id

    assert runtime.failed_roll_id == roll_id

    assert len(calls) == 2

    before = (
        len(die._hidden_history),
        len(universe.quantum_events),
        len(runtime.execution_history),
    )

    with pytest.raises(
        RuntimeError,
        match="automatic retry blocked",
    ):

        runtime.execute(die, roll_id)

    with pytest.raises(
        RuntimeError,
        match="automatic retry blocked",
    ):

        bar.advance_secret_dice_rotation(
            rng=random.Random(1),
        )

    with pytest.raises(
        RuntimeError,
        match="automatic retry blocked",
    ):

        stockpile_step(
            scene,
            random.Random(1),
            1.0,
        )

    assert len(calls) == 2

    assert before == (
        len(die._hidden_history),
        len(universe.quantum_events),
        len(runtime.execution_history),
    )


def test_61_reentrant_rotation_is_rejected(
    monkeypatch,
):

    universe, scene = make_canonical_cat_scene()

    runtime = scene.fire_story.serpent_execution

    die = scene.serpent_d20
    bar = universe.meeting_place

    before = len(die._hidden_history)

    def nested_rotation():

        return bar.advance_secret_dice_rotation(
            rng=random.Random(1),
        )

    for key in tuple(runtime.engine.handlers):

        monkeypatch.setitem(
            runtime.engine.handlers,
            key,
            nested_rotation,
        )

    with pytest.raises(
        RuntimeError,
        match="Reentrant Serpent execution denied",
    ):

        bar.advance_secret_dice_rotation(
            rng=random.Random(all_effects_roll_seed()),
        )

    assert len(die._hidden_history) == before + 1

    assert runtime.failed_roll_id == (
        die.last_hidden_resolution.roll_id
    )


def test_62_duplicate_roll_id_rejected_before_effects():

    universe, scene = make_canonical_cat_scene()

    runtime = scene.fire_story.serpent_execution
    die = scene.serpent_d20

    hidden = die.last_hidden_resolution

    before = tuple(universe.quantum_events)

    die._hidden_history.append(hidden)

    try:

        with pytest.raises(
            RuntimeError,
            match="Duplicate Serpent roll_id",
        ):

            runtime.execute(
                die,
                hidden.roll_id,
            )

        assert tuple(universe.quantum_events) == before

    finally:

        assert die._hidden_history.pop() is hidden


def test_63_birth_resonance_and_private_information(
    capsys,
):

    universe, scene = make_canonical_cat_scene(
        open_bar=False,
    )

    capsys.readouterr()

    scene.advance_to_lilith_entry()

    opening = capsys.readouterr()

    bar = universe.meeting_place

    runtime = scene.fire_story.serpent_execution

    births = scene.canonical_cats

    assert births.garfield.effects in universe.quantum_events

    assert births.garfield.effects not in bar.events

    assert (
        "BARTENDER OBSERVED EVENT: "
        "GarfieldBirthEffectCombinationEvent"
        not in opening.out
    )

    assert (
        "BACK ROOM BLACK BOX ENTRY: "
        "[meeting_place] garfield_birth_effect_combination"
        not in opening.out
    )

    old_hidden = len(scene.serpent_d20._hidden_history)
    old_execution = len(runtime.execution_history)

    quantum_rolls = universe.quantum_die.roll_count

    stockpile_step(
        scene,
        random.Random(1),
        1.0,
    )

    assert births.pazuzu.cat is not None

    assert births.pazuzu.effects.triggered

    assert len(
        scene.serpent_d20._hidden_history
    ) == old_hidden + 1

    assert len(runtime.execution_history) == old_execution + 1

    assert universe.quantum_die.roll_count == quantum_rolls + 1

    assert runtime.execution_history[-1].roll_id == (
        scene.serpent_d20.last_hidden_resolution.roll_id
    )

    before_bar = tuple(bar.events)

    before_memory = tuple(bar.bartender.event_memory)

    public = scene.serpent_d20.public_state

    bar.advance_secret_dice_rotation(
        rng=random.Random(all_effects_roll_seed()),
    )

    assert tuple(bar.events) == before_bar

    assert tuple(bar.bartender.event_memory) == before_memory

    assert scene.serpent_d20.public_state == public

    for slot in births.slots:

        assert len(births.matching_cats(slot.name)) == 1
        assert len(births.matching_wrappers(slot.name)) == 1
        assert len(births.matching_births(slot.name)) == 1

    assert births.pazuzu.cat is not scene.fire_guardian



def make_concurrent_scene(
    *,
    reference_start=None,
    bar_interval=1000,
    vial_probability=0.25,
    guardian_probability=0.5,
    embers=False,
):

    from genesis.day0_concurrent_run import (
        Day0ConcurrentPolicy,
        Day0ConcurrentRun,
    )

    from universe.local_time_schedule import (
        LocalTimeSchedule,
    )

    from idea_entities.eternal_fire_objects import (
        EternalFireFuel,
    )

    universe, scene = make_canonical_cat_scene()

    if reference_start is not None:

        # Boundary fixture only.
        # No skipped historical ticks are claimed.
        universe._local_time_schedule = (
            LocalTimeSchedule(reference_start)
        )

    if embers:

        fire = universe.idea_entities.eternal_fire

        fire.set_fuel(EternalFireFuel(
            dry_grass=0.0,
            wood_sticks=0.0,
        ))

        fire.flame_state = "embers"

        universe.idea_entities.write_to_world()

    policy = Day0ConcurrentPolicy(
        bar_reference_interval=bar_interval,

        vial_rotation_probability=vial_probability,

        guardian_search_probability=guardian_probability,

        stockpile_policy=stockpile_policy(),
    )

    runtime = Day0ConcurrentRun(
        scene=scene,
        policy=policy,

        guardian_rng=random.Random(1),

        vial_scheduler_rng=random.Random(1),

        vial_roll_rng=random.Random(5),
    )

    return universe, scene, runtime


def test_64_concurrent_activation_reuses_original_clocks():

    from genesis.day0_concurrent_run import (
        Day0ConcurrentRun,
    )

    universe, scene, runtime = make_concurrent_scene()

    bar = universe.meeting_place
    idea = universe.idea_universe

    clock = bar.bar_clock
    fire = universe.idea_entities.eternal_fire

    assert universe.local_time_schedule.reference_tick == 0

    assert runtime.history == ()

    assert universe._day0_concurrent_run is runtime

    assert runtime.bar is bar
    assert runtime.idea is idea
    assert runtime.fire is fire

    before = (
        universe.universe_tick,
        idea.tick_count,
        bar.tick_count,
        clock.tick_count,
        fire.fuel.to_dict(),
    )

    with pytest.raises(
        RuntimeError,
        match="runtime already installed",
    ):

        Day0ConcurrentRun(
            scene=scene,
            policy=runtime.policy,
            guardian_rng=random.Random(1),
            vial_scheduler_rng=random.Random(2),
            vial_roll_rng=random.Random(3),
        )

    assert before == (
        universe.universe_tick,
        idea.tick_count,
        bar.tick_count,
        clock.tick_count,
        fire.fuel.to_dict(),
    )

    report = universe.tick()

    assert report.ok

    receipt = runtime.history[-1]

    assert receipt.reference_tick == 1

    assert not receipt.idea_advanced
    assert not receipt.bar_advanced
    assert not receipt.guardian_advanced
    assert not receipt.scheduled_vial_opportunity

    assert universe.universe_tick == before[0] + 1

    assert universe.meeting_place.bar_clock is clock

    assert not universe.physical_universe_started


def test_65_idea_boundary_runs_one_guardian_step():

    universe, scene, runtime = make_concurrent_scene(
        reference_start=998,
        vial_probability=0.0,
        guardian_probability=1.0,
    )

    bar = universe.meeting_place

    fire = universe.idea_entities.eternal_fire

    old_idea = universe.idea_universe.tick_count

    old_bar = bar.bar_clock.tick_count

    old_hidden = len(
        scene.serpent_d20._hidden_history
    )

    old_origin = tuple(
        scene.fire_story.fire_origin.history
    )

    guests = [
        universe.world["serpent"],
        universe.world["lilith"],
    ]

    guest_states = tuple(
        (guest.energy_j, guest.existence_pct, guest.current_layer)
        for guest in guests
    )

    assert all(
        guest.current_layer == "meeting_place"
        for guest in guests
    )

    assert universe.tick().ok

    assert universe.local_time_schedule.reference_tick == 999

    assert tuple(
        scene.fire_story.fire_origin.history
    ) == old_origin

    assert universe.tick().ok

    receipt = runtime.history[-1]

    assert receipt.reference_tick == 1000

    assert receipt.idea_advanced
    assert receipt.bar_advanced
    assert receipt.guardian_advanced

    assert receipt.guardian_resonance_rolls == 1

    assert receipt.scheduled_vial_opportunity
    assert not receipt.scheduled_vial_rotation

    assert (
        universe.idea_universe.tick_count
        == old_idea + 1
    )

    assert bar.bar_clock.tick_count == old_bar + 1

    assert tuple(
        (guest.energy_j, guest.existence_pct, guest.current_layer)
        for guest in guests
    ) == guest_states

    assert all(
        sum(item is guest for item in bar.entities) == 1
        for guest in guests
    )

    assert fire.fuel.dry_grass == 0.0
    assert fire.fuel.wood_sticks == 4.0

    assert scene.canonical_cats.pazuzu.cat is not None

    assert len(
        scene.serpent_d20._hidden_history
    ) == old_hidden + 1

    consumption = [
        event
        for event in scene.fire_story.fire_origin.history[
            len(old_origin):
        ]
        if event.name == (
            "prefysical_eternal_fire_consumes_fuel"
        )
    ]

    assert len(consumption) == 1

    assert universe.tick().ok

    assert not runtime.history[-1].guardian_advanced

    assert universe.idea_universe.tick_count == old_idea + 1

    assert bar.bar_clock.tick_count == old_bar + 1


def test_66_independent_bar_cadence_and_manual_request():

    universe, scene, runtime = make_concurrent_scene(
        bar_interval=3,
        vial_probability=1.0,
    )

    bar = universe.meeting_place
    die = scene.serpent_d20

    clock = bar.bar_clock

    old_bar = clock.tick_count

    old_idea = universe.idea_universe.tick_count

    old_hidden = len(die._hidden_history)

    old_public = die.public_state

    assert universe.tick().ok
    assert universe.tick().ok

    assert clock.tick_count == old_bar

    assert universe.tick_reference(
        advance_bar=True
    ).ok

    # Scheduled and explicitly requested on the same
    # coordinate: one bar tick, not two.
    assert clock.tick_count == old_bar + 1

    assert runtime.history[-1].bar_advanced
    assert runtime.history[-1].scheduled_vial_rotation

    assert universe.tick_reference(
        advance_bar=True
    ).ok

    # An explicit independent request on a non-due
    # coordinate remains supported.
    assert clock.tick_count == old_bar + 2

    assert len(die._hidden_history) == old_hidden + 2

    assert die.public_state == old_public

    assert (
        universe.idea_universe.tick_count
        == old_idea
    )

    assert not any(
        item.guardian_advanced
        for item in runtime.history
    )

    assert not universe.physical_universe_started


def test_67_vial_random_streams_remain_separate():

    universe, scene, runtime = make_concurrent_scene(
        bar_interval=1,
        vial_probability=0.0,
    )

    guardian_before = runtime.guardian_rng.getstate()

    roll_before = runtime.vial_roll_rng.getstate()

    expected_scheduler = random.Random(1)

    expected_scheduler.random()

    old_hidden = tuple(
        scene.serpent_d20._hidden_history
    )

    assert universe.tick().ok

    assert runtime.history[-1].scheduled_vial_opportunity

    assert not runtime.history[-1].scheduled_vial_rotation

    assert (
        runtime.vial_scheduler_rng.getstate()
        == expected_scheduler.getstate()
    )

    assert (
        runtime.guardian_rng.getstate()
        == guardian_before
    )

    assert (
        runtime.vial_roll_rng.getstate()
        == roll_before
    )

    assert tuple(
        scene.serpent_d20._hidden_history
    ) == old_hidden


def test_68_embers_stop_fire_but_not_other_clocks():

    universe, scene, runtime = make_concurrent_scene(
        reference_start=999,
        vial_probability=1.0,
        embers=True,
    )

    fire = universe.idea_entities.eternal_fire

    bar = universe.meeting_place

    old_history = tuple(
        scene.fire_story.fire_origin.history
    )

    old_bar = bar.bar_clock.tick_count

    old_hidden = len(
        scene.serpent_d20._hidden_history
    )

    guardian_rng = runtime.guardian_rng.getstate()

    assert universe.tick().ok

    receipt = runtime.history[-1]

    assert receipt.idea_advanced
    assert receipt.bar_advanced

    assert not receipt.guardian_advanced

    assert receipt.guardian_embers
    assert receipt.scheduled_vial_rotation

    assert fire.flame_state == "embers"
    assert fire.fuel.total == 0.0

    assert scene.canonical_cats.pazuzu.cat is None

    assert tuple(
        scene.fire_story.fire_origin.history
    ) == old_history

    assert (
        runtime.guardian_rng.getstate()
        == guardian_rng
    )

    assert bar.bar_clock.tick_count == old_bar + 1

    assert len(
        scene.serpent_d20._hidden_history
    ) == old_hidden + 1


def test_69_existing_phase_failure_stops_concurrent_run(
    monkeypatch,
):

    universe, scene, runtime = make_concurrent_scene(
        reference_start=999,
        bar_interval=5000,
        vial_probability=1.0,
    )

    origin_history = tuple(
        scene.fire_story.fire_origin.history
    )

    old_rng = runtime.guardian_rng.getstate()

    hidden = tuple(
        scene.serpent_d20._hidden_history
    )

    def fail():

        raise RuntimeError(
            "G00_CONCURRENT_IDEA_FAILURE"
        )

    with monkeypatch.context() as patch:

        patch.setattr(
            universe.idea_universe,
            "tick",
            fail,
        )

        with pytest.raises(
            RuntimeError,
            match="Existing scheduler phase failed",
        ):

            universe.tick()

    assert runtime.failed_reference_tick == 1000

    assert universe.local_time_schedule.reference_tick == 1000

    assert runtime.history == ()

    assert tuple(
        scene.fire_story.fire_origin.history
    ) == origin_history

    assert tuple(
        scene.serpent_d20._hidden_history
    ) == hidden

    assert runtime.guardian_rng.getstate() == old_rng

    root_tick = universe.universe_tick

    with pytest.raises(
        RuntimeError,
        match="retry blocked",
    ):

        universe.tick()

    assert universe.universe_tick == root_tick

    assert universe.local_time_schedule.reference_tick == 1000


def test_70_vial_failure_cannot_repeat_bar_hour(
    monkeypatch,
):

    universe, scene, runtime = make_concurrent_scene(
        bar_interval=1,
        vial_probability=1.0,
    )

    bar = universe.meeting_place

    old_bar = bar.bar_clock.tick_count

    calls = []

    def fail(*args, **kwargs):

        calls.append(True)

        raise RuntimeError(
            "G00_CONCURRENT_VIAL_FAILURE"
        )

    monkeypatch.setattr(
        bar,
        "advance_secret_dice_rotation",
        fail,
    )

    with pytest.raises(
        RuntimeError,
        match="G00_CONCURRENT_VIAL_FAILURE",
    ):

        universe.tick()

    assert bar.bar_clock.tick_count == old_bar + 1

    assert runtime.failed_reference_tick == 1

    assert universe.local_time_schedule.reference_tick == 1

    assert runtime.history == ()

    with pytest.raises(
        RuntimeError,
        match="retry blocked",
    ):

        universe.tick()

    assert calls == [True]

    assert bar.bar_clock.tick_count == old_bar + 1


def test_71_direct_duplicate_clock_operations_denied():

    universe, scene, runtime = make_concurrent_scene()

    bar = universe.meeting_place

    origin = scene.fire_story.fire_origin

    before = (
        bar.tick_count,
        bar.bar_clock.tick_count,
        tuple(origin.history),
    )

    with pytest.raises(
        RuntimeError,
        match="Direct bar tick denied",
    ):

        bar.tick()

    with pytest.raises(
        RuntimeError,
        match="Direct guardian step denied",
    ):

        stockpile_step(
            scene,
            random.Random(1),
            1.0,
        )

    assert before == (
        bar.tick_count,
        bar.bar_clock.tick_count,
        tuple(origin.history),
    )

    # A direct unsupported low-level clock mutation
    # is detected before the next reference step.
    bar.bar_clock.tick()

    old_reference = (
        universe.local_time_schedule.reference_tick
    )

    old_root = universe.universe_tick

    with pytest.raises(
        RuntimeError,
        match="Out-of-band concurrent clock change",
    ):

        universe.tick()

    assert universe.universe_tick == old_root

    assert (
        universe.local_time_schedule.reference_tick
        == old_reference
    )

    assert runtime.history == ()


def test_72_resonance_and_scheduled_rotation_distinct():

    universe, scene, runtime = make_concurrent_scene(
        reference_start=999,
        vial_probability=1.0,
        guardian_probability=1.0,
    )

    die = scene.serpent_d20

    bar = universe.meeting_place

    execution = scene.fire_story.serpent_execution

    old_hidden = len(die._hidden_history)

    old_executions = len(
        execution.execution_history
    )

    public = die.public_state

    old_registry = tuple(
        universe.d20_registry.artifacts
    )

    assert universe.tick().ok

    receipt = runtime.history[-1]

    assert receipt.reference_tick == 1000

    assert receipt.guardian_advanced

    assert receipt.guardian_resonance_rolls == 1

    assert receipt.scheduled_vial_rotation

    assert len(die._hidden_history) == old_hidden + 2

    first, second = die._hidden_history[-2:]

    assert first.roll_id != second.roll_id

    assert len(
        execution.execution_history
    ) == old_executions + 2

    assert tuple(
        event.roll_id
        for event in execution.execution_history[-2:]
    ) == (
        first.roll_id,
        second.roll_id,
    )

    assert die.public_state == public

    assert bar.dice_vial.dice is die

    assert tuple(
        universe.d20_registry.artifacts
    ) == old_registry

    for slot in scene.canonical_cats.slots:

        assert len(
            scene.canonical_cats.matching_cats(slot.name)
        ) == 1

        assert len(
            scene.canonical_cats.matching_wrappers(slot.name)
        ) == 1

        assert len(
            scene.canonical_cats.matching_births(slot.name)
        ) == 1

    assert scene.canonical_cats.pazuzu.cat is not scene.fire_guardian

    assert not universe.physical_universe_started



def test_73_cat_d20_does_not_age_in_bar():

    u, scene, runtime = make_concurrent_scene(
        reference_start=1,
        vial_probability=0.0,
    )

    cat = scene.cat_d20
    garfield = scene.canonical_cats.garfield.cat

    wrapper = next(
        e for e in u.entities
        if getattr(e, "cat_data", None) is cat
    )

    outside = next(
        e for e in u.entities
        if getattr(e, "cat_data", None) is garfield
    )

    assert cat.current_layer == "meeting_place"
    assert garfield.current_layer == "quantum_layer"

    before = (
        wrapper.age,
        wrapper.energy,
        wrapper.time_position,
    )

    outside_age = outside.age
    needs_tick = cat.needs.tick

    assert u.tick().ok

    assert u.local_time_schedule.reference_tick == 2

    assert (
        wrapper.age,
        wrapper.energy,
        wrapper.time_position,
    ) == before

    assert outside.age == outside_age + 1

    # Subjective experience remains possible.
    assert cat.needs.tick > needs_tick

    assert scene.cat_d20 is cat

    assert len(
        scene.canonical_cats.matching_wrappers("cat_d20")
    ) == 1


def test_74_manifested_cats_have_birth_positions():

    from core.entity.components import SpatialVector3

    u, scene = make_canonical_cat_scene(open_bar=False)

    births = scene.canonical_cats

    assert births.garfield.cat.position == SpatialVector3.zero()

    assert (
        births.garfield.birth_event.position
        == births.garfield.cat.position
    )

    scene.advance_to_lilith_entry()

    stockpile_step(scene, random.Random(1), 1.0)

    pazuzu = births.pazuzu.cat

    assert pazuzu is not scene.fire_guardian

    assert pazuzu.position == SpatialVector3.zero()

    assert pazuzu.current_layer == "quantum_layer"

    assert births.pazuzu.birth_event.position == pazuzu.position

    ordinary = [
        c for c in u.cats_layer.cats
        if c.origin == "serpent_d20_hidden_roll"
    ]

    assert ordinary

    assert all(
        isinstance(c.position, SpatialVector3)
        for c in ordinary
    )

    for slot in births.slots:
        assert len(births.matching_cats(slot.name)) == 1
        assert len(births.matching_wrappers(slot.name)) == 1
        assert len(births.matching_births(slot.name)) == 1

    assert not u.physical_universe_started


def test_75_first_cats_can_act_autonomously():

    u, scene = make_canonical_cat_scene()

    stockpile_step(scene, random.Random(1), 1.0)

    births = scene.canonical_cats

    garfield = births.garfield.cat
    pazuzu = births.pazuzu.cat

    assert garfield.position is not None
    assert pazuzu.position is not None

    report = u.cats_layer.tick()

    assert report.ok

    results = {
        item.cat: item
        for item in report.cats
    }

    for cat in (garfield, pazuzu):

        result = results[cat.name]

        assert result.ok
        assert result.result.completed

        assert getattr(
            result.result, "reason", None
        ) != "no_position"

        assert cat.position is not None

        assert len(
            births.matching_cats(cat.name)
        ) == 1

    assert births.garfield.cat is garfield
    assert births.pazuzu.cat is pazuzu
    assert not u.physical_universe_started



def test_76_linked_cronenbergs_can_be_processed():

    from universe.universe import Universe

    from meeting_place.cronenberg_pen import (
        CronenbergPen,
    )

    from core.entity.cronenberg_system.quantum_links import (
        CronenbergQuantumLinkSnapshot,
    )

    u = Universe()

    first = u.create_cronenberg_from_quantum_error(
        RuntimeError("linked_batch_test"),
        "test",
        "linked_batch",
    )

    second = (
        u.create_cronenberg_quantum_counterpart(first)
        .counterpart
    )

    assert first is not second

    links = first.quantum_links + second.quantum_links

    assert links

    assert all(
        isinstance(link, CronenbergQuantumLinkSnapshot)
        for link in links
    )

    assert all(
        not hasattr(link, "get")
        for link in links
    )

    pen = CronenbergPen(u, capacity=2)

    expected_mass = first.size + second.size

    assert pen.add_cronenberg(first)
    assert pen.processing_count == 0

    assert pen.add_cronenberg(second)

    assert pen.processing_count == 1
    assert len(pen.processing_history) == 1
    assert not pen.cronenbergs

    record = pen.processing_history[0]
    profile = record.lemonade_profile

    assert profile.entangled_pair_count == 1

    pair = profile.entangled_pairs[0]

    assert set(pair.cronenberg_ids) == {
        first.id, second.id,
    }

    assert pair.strength == round(
        max(link.strength for link in links), 4
    )

    assert set(pair.link_types) == {
        link.link_type for link in links
    }

    assert pen.total_lemonade_produced == expected_mass
    assert first.state == "processed_into_lemonade"
    assert second.state == "processed_into_lemonade"


def test_77_cat_perception_respects_world_layers():

    from core.entity.components import SpatialVector3

    u, scene = make_canonical_cat_scene()

    garfield = scene.canonical_cats.garfield.cat
    cat_d20 = scene.cat_d20

    assert garfield.current_layer == "quantum_layer"
    assert cat_d20.current_layer == "meeting_place"

    garfield.position = SpatialVector3.zero()
    cat_d20.position = SpatialVector3.zero()

    other = u.cats_layer.create_cat(
        name="g00_local_perception_probe",
        color="black",
        fur_length="short",
    )

    other.position = SpatialVector3.zero()
    other.current_layer = "quantum_layer"

    outside = u.cats_layer.observe_cat(garfield)
    inside = u.cats_layer.observe_cat(cat_d20)

    assert other.name in outside.nearby_cats

    assert cat_d20.name not in outside.nearby_cats
    assert garfield.name not in inside.nearby_cats
    assert other.name not in inside.nearby_cats

    assert all(
        x.name != cat_d20.name
        for x in outside.nearby_cat_details
    )

    assert all(
        x.name != garfield.name
        for x in inside.nearby_cat_details
    )



def test_78_repeated_bar_intention_reuses_route():

    from cats.cat_intention_state import CatIntentionCandidate

    u, scene = make_canonical_cat_scene()

    cat = scene.canonical_cats.garfield.cat
    space = u.quantum_space

    cat.position = space.bar_front_door.position.translated(dx=3.0)

    cat.mind.current_intention = CatIntentionCandidate(
        type="visit_bar",
        target=None,
        score=0.8,
        reasons=["navigation_contract"],
    )

    first = u.cats_layer.execute_cat_intention(
        cat, step_size=1.0,
    )

    route = space.find_cat_route(cat.name)

    assert first.executed
    assert route is not None

    for _ in range(10):

        result = u.cats_layer.execute_cat_intention(
            cat, step_size=1.0,
        )

        assert result.executed
        assert result.route_id == first.route_id
        assert space.find_cat_route(cat.name) is route

    routes = [
        r for r in space.cat_routes
        if r.cat_id == cat.name
    ]

    assert routes == [route]
    assert cat.active_route_id == route.route_id
    assert route.current_step_index == 0


def test_79_replacement_preserves_old_route_history():

    u, scene = make_canonical_cat_scene()

    cat = scene.canonical_cats.garfield.cat
    space = u.quantum_space

    start = cat.position

    first = space.plan_direct_cat_route(
        cat_id=cat.name,
        start_position=start,
        destination_position=start.translated(dx=3.0),
        destination="first",
        step_size=1.0,
    ).route

    second = space.plan_direct_cat_route(
        cat_id=cat.name,
        start_position=start,
        destination_position=start.translated(dy=4.0),
        destination="second",
        step_size=1.0,
    ).route

    assert first is not second
    assert not first.observation_active
    assert second.observation_active

    assert first in space.cat_routes
    assert second in space.cat_routes

    assert space.find_cat_route(cat.name) is second

    assert len([
        r for r in space.cat_routes
        if r.cat_id == cat.name and r.observation_active
    ]) == 1


def test_80_stale_offer_cannot_control_other_route():

    u, scene = make_canonical_cat_scene()

    cat = scene.canonical_cats.garfield.cat
    space = u.quantum_space

    cat.position = space.bar_front_door.position.translated(dx=3.0)
    cat.suggested_intent = "return_to_bar"

    offered = u.cats_layer.offer_navigation_for_suggested_intent(
        cat, step_size=1.0,
    )

    assert offered.offered

    first = space.find_cat_route(cat.name)

    replacement = space.plan_direct_cat_route(
        cat_id=cat.name,
        start_position=cat.position,
        destination_position=cat.position.translated(dy=3.0),
        destination="different_target",
        step_size=1.0,
    ).route

    assert not first.observation_active

    accepted = u.cats_layer.accept_navigation_offer(cat)

    assert not accepted.accepted
    assert accepted.reason == "offered_route_mismatch"

    declined = u.cats_layer.decline_navigation_offer(cat)

    assert not declined.declined
    assert declined.reason == "offered_route_mismatch"

    assert replacement.observation_active
    assert space.find_cat_route(cat.name) is replacement
    assert not cat.navigation_offer.accepted
    assert not cat.navigation_offer.declined


def test_81_cat_inside_bar_does_not_visit_bar_again():

    from cats.cat_mind import CatMind
    from cats.cat_intention_state import CatIntentionCandidate

    u, scene = make_canonical_cat_scene()

    cat = scene.cat_d20
    space = u.quantum_space

    assert cat.current_layer == "meeting_place"

    observation = u.cats_layer.observe_cat(cat)

    candidates = CatMind.consider(
        cat=cat,
        observations=observation,
    )

    assert candidates
    assert all(c.type != "visit_bar" for c in candidates)

    before = len(space.cat_routes)

    cat.mind.current_intention = CatIntentionCandidate(
        type="visit_bar",
        target=None,
        score=0.8,
        reasons=["stale_intention_contract"],
    )

    result = u.cats_layer.execute_cat_intention(cat)

    assert not result.executed
    assert result.reason == "already_in_bar"

    assert len(space.cat_routes) == before

    assert sum(
        item is cat for item in u.meeting_place.entities
    ) == 1

    assert cat.current_layer == "meeting_place"



def make_bar_navigation_probe(distance=3.0):

    from universe.universe import Universe
    from cats.cats import Cats
    from cats.cat_intention_state import CatIntentionCandidate

    u = Universe()
    u.enable_quantum_layer()

    cats = Cats(u)

    cat = cats.create_cat(
        name="bar_navigation_probe",
        color="orange",
        fur_length="short",
    )

    door = u.quantum_space.bar_front_door.position

    cat.position = door.translated(dx=distance)
    cat.current_layer = "quantum_layer"

    cat.mind.current_intention = CatIntentionCandidate(
        type="visit_bar",
        target=None,
        score=0.8,
        reasons=["controlled_navigation_contract"],
    )

    result = cats.execute_cat_intention(
        cat,
        step_size=1.0,
    )

    assert result.executed

    route = u.quantum_space.find_cat_route(cat.name)

    assert route is not None

    return u, cats, cat, route, door


def test_82_autonomous_tick_advances_accepted_bar_route():

    u, cats, cat, route, door = make_bar_navigation_probe()

    decisions = cat.mind.decision_count
    needs = cat.needs.tick

    report = cats.tick()

    assert report.ok

    event = report.cats[0].result

    assert event.mode == "bar_navigation"
    assert event.completed

    assert route.current_step_index == 1
    assert cat.position == door.translated(dx=2.0)

    assert cat.needs.tick == needs + 1
    assert cat.mind.decision_count == decisions

    assert u.quantum_space.find_cat_route(cat.name) is route

    assert cat.active_route_id == route.route_id


def test_83_autonomous_bar_route_reaches_door_and_remembers():

    u, cats, cat, route, door = make_bar_navigation_probe()

    for step in range(1, 4):

        report = cats.tick()

        assert report.ok
        assert report.cats[0].result.mode == "bar_navigation"
        assert route.current_step_index == step

    assert cat.position == door
    assert cat.current_layer == "quantum_layer"

    assert cat.state == "at_bar_front_door"
    assert cat.mind.current_intention is None

    assert route.has_arrived
    assert not route.observation_active

    assert cat.navigation_offer is None
    assert getattr(cat, "active_route_id", None) is None

    memories = [
        m.event_type
        for m in cat.memory.records()
        if m.event_type.startswith("route_")
    ]

    assert memories == [
        "route_started",
        "route_step",
        "route_step",
        "route_step",
        "route_arrived",
    ]

    assert u.quantum_space.cat_routes == [route]


def test_84_cancelled_intention_releases_old_bar_route():

    from cats.cat_mind import CatMind

    u, cats, cat, route, door = make_bar_navigation_probe()

    assert cats.tick().ok

    CatMind.clear_intention(
        cat,
        reason="cat_changed_its_mind",
    )

    report = cats.tick()

    assert report.ok

    assert not route.observation_active
    assert route.current_step_index == 1

    assert route in u.quantum_space.cat_routes

    assert report.cats[0].result.mode == "thought_cycle"

    assert len([
        r for r in u.quantum_space.cat_routes
        if r.cat_id == cat.name and r.observation_active
    ]) <= 1


def test_85_bar_route_handles_real_cronenberg_obstacle():

    from universe.quantum_cat_route_advance_state import (
        QuantumCatRouteDetouredEvent,
        QuantumCatRouteParadoxResult,
    )

    u, cats, cat, route, door = make_bar_navigation_probe()

    obstacle = u.create_cronenberg_from_quantum_error(
        RuntimeError("navigation obstacle"),
        "test",
        "bar_navigation",
    )

    obstacle.size = 10.0
    obstacle.position = route.next_position
    obstacle.location = "quantum_layer"
    obstacle.current_layer = "quantum_layer"

    first = cats.tick()

    assert first.ok

    detour = first.cats[0].result.result

    assert isinstance(detour, QuantumCatRouteDetouredEvent)
    assert cat.position == detour.position
    assert cat.position == route.current_position
    assert route.current_step_index == 0

    before = len(u.cronenbergs)

    second = cats.tick()

    assert second.ok

    paradox = second.cats[0].result.result

    assert isinstance(paradox, QuantumCatRouteParadoxResult)

    assert len(u.cronenbergs) == before + 1

    assert not route.observation_active
    assert cat.navigation_offer is None
    assert cat.mind.current_intention is None

    assert cat.current_layer == "quantum_layer"


def test_86_other_layer_obstacle_does_not_block_bar_route():

    u, cats, cat, route, door = make_bar_navigation_probe()

    obstacle = u.create_cronenberg_from_quantum_error(
        RuntimeError("other layer obstacle"),
        "test",
        "bar_navigation",
    )

    obstacle.size = 10.0
    obstacle.position = route.next_position
    obstacle.location = "cronenberg_pen"
    obstacle.current_layer = "meeting_place"

    report = cats.tick()

    assert report.ok
    assert route.current_step_index == 1
    assert cat.position == door.translated(dx=2.0)
    assert not route.encounters


def test_87_zero_length_bar_route_finishes_without_fake_step():

    u, cats, cat, route, door = make_bar_navigation_probe(
        distance=0.0,
    )

    assert route.has_arrived

    report = cats.tick()

    assert report.ok

    event = report.cats[0].result

    assert event.mode == "bar_navigation"

    assert cat.position == door
    assert route.current_step_index == 0
    assert not route.observation_active

    assert cat.state == "at_bar_front_door"
    assert cat.current_layer == "quantum_layer"

    assert cat.navigation_offer is None

    assert not cat.memory.recall(event_type="route_step")



def make_day0_admission_probe(distance=0.0):

    from cats.cat_intention_state import CatIntentionCandidate

    u, scene, runtime = make_concurrent_scene(
        bar_interval=1000,
        vial_probability=0.25,
        guardian_probability=0.5,
    )

    cat = scene.canonical_cats.garfield.cat
    bar = u.meeting_place
    space = u.quantum_space

    cat.position = space.bar_front_door.position.translated(
        dx=distance
    )

    assert cat.current_layer == "quantum_layer"
    assert not any(item is cat for item in bar.entities)

    cat.mind.current_intention = CatIntentionCandidate(
        type="visit_bar",
        target=None,
        score=0.8,
        reasons=["controlled_admission_contract"],
    )

    started = u.cats_layer.execute_cat_intention(
        cat, step_size=1.0,
    )

    assert started.executed

    route = space.find_cat_route(cat.name)

    wrappers = [
        entity for entity in u.entities
        if getattr(entity, "cat_data", None) is cat
    ]

    assert len(wrappers) == 1
    assert wrappers[0].time_position is None

    return u, scene, cat, wrappers[0], route


def advance_day0_admission_probe(u, cat):

    from cats.cat_autonomy_result_state import (
        CatsTickCompletedEvent,
    )

    assert u.tick().ok
    assert u.tick().ok

    reports = [
        item for item in u.cats_layer.events
        if isinstance(item, CatsTickCompletedEvent)
    ]

    assert reports

    report = reports[-1]

    assert report.ok, repr(report.errors)

    return next(
        item.result
        for item in report.cats
        if item.cat == cat.name
    )


def test_88_day0_cat_uses_canonical_bar_admission():

    from meeting_place.cat_arrival_state import (
        CatBarArrivalResult,
    )

    u, scene, cat, wrapper, route = (
        make_day0_admission_probe()
    )

    bar = u.meeting_place

    memories_before = len(
        cat.memory.recall(event_type="bar_entry")
    )

    event = advance_day0_admission_probe(u, cat)

    assert event.mode == "bar_admission"
    assert isinstance(event.result, CatBarArrivalResult)
    assert event.result.entered
    assert not event.result.already_inside

    assert cat.current_layer == "meeting_place"
    assert cat.location == "meeting_place"

    assert sum(item is cat for item in bar.entities) == 1

    assert scene.canonical_cats.garfield.cat is cat

    assert bar.bartender.knows_guest(
        bar._get_entity_name(cat)
    )

    assert route.has_arrived
    assert not route.observation_active
    assert cat.navigation_offer is None

    entries = cat.memory.recall(event_type="bar_entry")

    assert len(entries) == memories_before + 1
    assert entries[-1].location == "meeting_place"

    assert isinstance(
        entries[-1].details,
        CatBarArrivalResult,
    )

    assert entries[-1].details.entered

    frozen_age = wrapper.age

    advance_day0_admission_probe(u, cat)

    assert wrapper.age == frozen_age
    assert sum(item is cat for item in bar.entities) == 1

    assert len(
        cat.memory.recall(event_type="bar_entry")
    ) == memories_before + 1

    assert len(
        scene.canonical_cats.matching_wrappers("garfield")
    ) == 1

    assert len(
        scene.canonical_cats.matching_births("garfield")
    ) == 1


def test_89_cat_cannot_enter_before_reaching_door():

    u, scene, cat, wrapper, route = (
        make_day0_admission_probe(distance=3.0)
    )

    bar = u.meeting_place

    event = advance_day0_admission_probe(u, cat)

    assert event.mode == "bar_navigation"
    assert not event.result.arrived

    assert route.current_step_index == 1

    assert cat.current_layer == "quantum_layer"
    assert not any(item is cat for item in bar.entities)

    assert cat.position != (
        u.quantum_space.bar_front_door.position
    )

    assert not cat.memory.recall(event_type="bar_entry")


def test_90_bar_entry_denial_preserves_source_presence():

    u, scene, cat, wrapper, route = (
        make_day0_admission_probe()
    )

    bar = u.meeting_place

    bar.bar_banned_humans.add(
        bar._get_entity_name(cat)
    )

    event = advance_day0_admission_probe(u, cat)

    assert event.mode == "bar_admission"
    assert not event.result.entered

    assert cat.current_layer == "quantum_layer"

    assert not any(item is cat for item in bar.entities)

    assert not cat.memory.recall(event_type="bar_entry")

    assert not route.observation_active
    assert cat.navigation_offer is None

    assert scene.canonical_cats.garfield.cat is cat


def test_91_cancelled_visit_does_not_authorize_entry():

    from cats.cat_mind import CatMind

    u, scene, cat, wrapper, route = (
        make_day0_admission_probe()
    )

    CatMind.clear_intention(
        cat,
        reason="cat_withdrew_visit_intention",
    )

    event = advance_day0_admission_probe(u, cat)

    assert event.mode != "bar_admission"

    assert not route.observation_active

    assert cat.current_layer == "quantum_layer"

    assert not any(
        item is cat for item in u.meeting_place.entities
    )

    assert not cat.memory.recall(event_type="bar_entry")



def make_day0_social_navigation_probe():

    from cats.cat_intention_state import (
        CatIntentionCandidate,
        CatApproachCatTarget,
    )
    from cats.cat_basic_intention_result_state import (
        CatApproachStartedEvent,
    )
    from core.entity.components import SpatialVector3

    u, scene, cat, wrapper, entry_route = (
        make_day0_admission_probe()
    )

    arrival = advance_day0_admission_probe(u, cat)

    assert arrival.result.entered

    target = scene.cat_d20

    # Controlled positions in an isolated test scene.
    target.position = SpatialVector3.zero()
    cat.position = target.position.translated(dx=3.0)

    cat.mind.current_intention = CatIntentionCandidate(
        type="approach_cat",
        target=CatApproachCatTarget(
            cat_name=target.name,
        ),
        score=0.8,
        reasons=["social_navigation_contract"],
    )

    started = u.cats_layer.execute_cat_intention(
        cat, step_size=1.0,
    )

    assert isinstance(started, CatApproachStartedEvent)

    route = u.quantum_space.find_cat_route(cat.name)

    assert route is not None
    assert route.route_id == started.route_id

    return u, scene, cat, target, route


def test_92_autonomous_social_approach_reaches_other_cat():

    from cats.cat_basic_intention_result_state import (
        CatApproachCompletedEvent,
    )
    from cats.cat_social_interaction_result_state import (
        CatSocialMeetingEvent,
    )

    u, scene, cat, target, route = (
        make_day0_social_navigation_probe()
    )

    cats = u.cats_layer

    decisions = cat.mind.decision_count
    needs = cat.needs.tick

    before = cat.social_memory.record(target.name)
    before_count = 0 if before is None else before.meet_count

    other_before = target.social_memory.record(cat.name)
    other_count = (
        0 if other_before is None else other_before.meet_count
    )

    for step in (1, 2):

        result = cats._tick_cat_autonomously(cat)

        assert result.mode == "social_navigation"
        assert route.current_step_index == step
        assert cat.position == target.position.translated(
            dx=3.0-step
        )

    result = cats._tick_cat_autonomously(cat)

    assert result.mode == "social_navigation"
    assert isinstance(
        result.result, CatApproachCompletedEvent
    )
    assert isinstance(
        result.result.social, CatSocialMeetingEvent
    )

    assert result.result.social.socialized

    assert route.current_step_index == 3
    assert route.has_arrived
    assert not route.observation_active

    assert cat.position == target.position
    assert cat.current_layer == target.current_layer

    assert cat.mind.current_intention is None
    assert getattr(cat, "active_route_id", None) is None

    assert cat.needs.tick == needs + 3
    assert cat.mind.decision_count == decisions

    assert (
        cat.social_memory.record(target.name).meet_count
        == before_count + 1
    )

    assert (
        target.social_memory.record(cat.name).meet_count
        == other_count + 1
    )

    memories = [
        m for m in cat.memory.records()
        if getattr(m.details, "route_id", None)
        == route.route_id
    ]

    assert [m.event_type for m in memories] == [
        "route_started",
        "route_step",
        "route_step",
        "route_step",
        "route_arrived",
    ]


def test_93_social_route_replans_when_target_moves():

    u, scene, cat, target, original_route = (
        make_day0_social_navigation_probe()
    )

    cats = u.cats_layer
    space = u.quantum_space

    assert cats._tick_cat_autonomously(
        cat
    ).mode == "social_navigation"

    target.move_to(
        target.position.translated(dy=3.0)
    )

    previous_position = cat.position

    result = cats._tick_cat_autonomously(cat)

    assert result.mode == "social_navigation"

    replacement = space.find_cat_route(cat.name)

    assert replacement is not None
    assert replacement is not original_route

    assert not original_route.observation_active
    assert original_route.current_step_index == 1

    assert replacement.start_position == previous_position
    assert replacement.route_steps[-1] == target.position
    assert replacement.current_step_index == 1

    assert cat.position == replacement.current_position
    assert cat.position != previous_position

    assert original_route in space.cat_routes

    assert len([
        route for route in space.cat_routes
        if route.cat_id == cat.name
        and route.observation_active
    ]) == 1


def test_94_cancelled_social_intention_releases_route():

    from cats.cat_mind import CatMind

    u, scene, cat, target, route = (
        make_day0_social_navigation_probe()
    )

    cats = u.cats_layer

    assert cats._tick_cat_autonomously(
        cat
    ).mode == "social_navigation"

    CatMind.clear_intention(
        cat,
        reason="cat_withdrew_social_intention",
    )

    result = cats._tick_cat_autonomously(cat)

    assert result.mode != "social_navigation"
    assert not route.observation_active
    assert route.current_step_index == 1

    assert route in u.quantum_space.cat_routes


def test_95_social_route_cannot_follow_cat_to_other_layer():

    u, scene, cat, target, route = (
        make_day0_social_navigation_probe()
    )

    cats = u.cats_layer

    assert cats._tick_cat_autonomously(
        cat
    ).mode == "social_navigation"

    before = cat.social_memory.record(target.name)
    before_count = 0 if before is None else before.meet_count

    # Isolated invalidation fixture, not a real bar exit.
    u.meeting_place.entities.remove(target)
    target.current_layer = "quantum_layer"
    target.location = "quantum_layer"

    result = cats._tick_cat_autonomously(cat)

    assert result.mode != "social_navigation"

    assert not route.observation_active
    assert route.current_step_index == 1

    after = cat.social_memory.record(target.name)

    assert (
        0 if after is None else after.meet_count
    ) == before_count

    assert cat.current_layer == "meeting_place"
