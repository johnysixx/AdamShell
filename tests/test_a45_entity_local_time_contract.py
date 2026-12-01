"""A45.2 canonical presence and local-time contracts.

Registration ownership is not local-time authority.
Generic Entity probes use actual universe and bar operations.
Payment settlement and timeline return are separate contracts.
"""

from core.entity.entity import Entity
from universe.universe import Universe
from multiverse import UniverseRegistry
from idea_universe import IdeaUniverse
from meeting_place.meeting_place import MeetingPlace
from meeting_place.bar_clock import BarClock


def contains_identity(items, entity):
    return any(item is entity for item in items)


def memberships(items, entity):
    return sum(item is entity for item in items)


def make_root(label):
    root = Universe(
        universe_id="a45_local_time_" + label
    )
    root.universe_registry = UniverseRegistry()
    return root


def make_world(label):
    root = make_root(label)
    idea = IdeaUniverse(root)
    root.idea_universe = idea
    bar = MeetingPlace(root)

    assert root.meeting_place is bar
    assert isinstance(bar.bar_clock, BarClock)

    return root, idea, bar


def root_phase(root):
    results = root.tick_entities()

    assert isinstance(results, tuple)
    assert results
    assert all(
        getattr(result, "ok", False)
        for result in results
    )

    return results


def make_idea_entity(root, idea, name):
    entity = Entity(name)

    root.add_entity(entity)
    idea.add_entity(entity)

    assert entity.universe is root
    assert entity.origin_layer == "idea_universe"
    assert entity.current_layer == "idea_universe"
    assert contains_identity(idea.entities, entity)

    return entity


def admit_guest(root, bar, entity):
    owner = entity.universe
    age = entity.age
    active = entity.active

    assert owner is root
    assert entity.name in bar.bouncer.allowed_guests

    bar.add_entity(entity)

    assert contains_identity(bar.entities, entity)
    assert entity.current_layer == "meeting_place"
    assert entity.location == "meeting_place"
    assert entity.universe is owner
    assert entity.age == age
    assert entity.active is active

    return entity


def test_01_root_entity_ages_in_root_phase():
    root = make_root("root_control")
    entity = Entity("RootTimeControl")
    root.add_entity(entity)

    age = entity.age

    root_phase(root)

    assert entity.age == age + 1
    assert entity.active
    assert entity.universe is root
    assert memberships(root.entities, entity) == 1


def test_02_bar_admission_preserves_identity_and_age():
    root, idea, bar = make_world("admission")
    entity = Entity("serpent")

    root.add_entity(entity)

    assert not contains_identity(bar.entities, entity)

    root_phase(root)
    root_phase(root)

    assert entity.age == 2

    original = entity
    original_registry = root.entities

    result = admit_guest(root, bar, entity)

    assert result is original
    assert root.entities is original_registry
    assert memberships(root.entities, entity) == 1
    assert entity.age == 2
    assert entity.active
    assert entity.universe is root


def test_03_idea_presence_is_distinct_from_root_registration():
    root, idea, bar = make_world("idea_presence")

    entity = make_idea_entity(
        root, idea, "IdeaPresenceControl"
    )

    assert memberships(root.entities, entity) == 1
    assert memberships(idea.entities, entity) == 1

    assert entity.origin_layer == "idea_universe"
    assert entity.current_layer == "idea_universe"
    assert entity.universe is root
    assert entity.age == 0
    assert entity.active

    # Incidental membership in bar.entities is not
    # a canonical presence or time-authority contract.


def test_04_idea_tick_advances_idea_entity_age():
    root, idea, bar = make_world("idea_clock")

    entity = make_idea_entity(
        root, idea, "IdeaTimeEntity"
    )

    age_before = entity.age
    idea_before = idea.tick_count
    root_before = root.universe_tick
    bar_before = bar.bar_clock.tick_count

    idea.tick()

    assert idea.tick_count == idea_before + 1
    assert root.universe_tick == root_before
    assert bar.bar_clock.tick_count == bar_before

    assert entity.current_layer == "idea_universe"
    assert entity.universe is root
    assert entity.active

    assert entity.age == age_before + 1, (
        "A45_TIME_RED_IDEA_CLOCK"
    )


def test_05_root_phase_does_not_age_idea_entity():
    root, idea, bar = make_world("wrong_root")

    entity = make_idea_entity(
        root, idea, "WrongRootAuthorityEntity"
    )

    age_before = entity.age
    idea_before = idea.tick_count

    root_phase(root)

    assert idea.tick_count == idea_before
    assert entity.current_layer == "idea_universe"
    assert entity.universe is root
    assert entity.active

    assert entity.age == age_before, (
        "A45_TIME_RED_WRONG_ROOT_AUTHORITY"
    )


def test_06_root_phase_does_not_age_bar_guest():
    root, idea, bar = make_world("frozen_guest")

    entity = Entity("serpent")
    root.add_entity(entity)
    admit_guest(root, bar, entity)

    before = (
        entity.age,
        entity.energy,
        root.energy_pool,
    )

    bar_before = bar.bar_clock.tick_count

    root_phase(root)

    assert entity.active
    assert entity.current_layer == "meeting_place"
    assert contains_identity(bar.entities, entity)
    assert entity.universe is root
    assert memberships(root.entities, entity) == 1
    assert bar.bar_clock.tick_count == bar_before

    after = (
        entity.age,
        entity.energy,
        root.energy_pool,
    )

    assert after == before, (
        "A45_TIME_RED_BAR_GUEST_AGING"
    )


def test_07_bar_clock_advances_without_guest_aging():
    root, idea, bar = make_world("bar_clock")

    entity = Entity("serpent")
    root.add_entity(entity)
    admit_guest(root, bar, entity)

    age_before = entity.age
    bar_before = bar.bar_clock.tick_count
    root_before = root.universe_tick
    idea_before = idea.tick_count

    for _ in range(3):
        bar.tick()

    assert bar.bar_clock.tick_count == bar_before + 3
    assert root.universe_tick == root_before
    assert idea.tick_count == idea_before

    assert entity.age == age_before
    assert entity.active
    assert entity.current_layer == "meeting_place"


def test_08_cyclic_clock_preserves_elapsed_time():
    clock = BarClock()

    for _ in range(22):
        clock.tick()

    assert clock.time_text == "22:00"

    entry_hours = clock.elapsed_hours
    entry_seconds = clock.elapsed_seconds

    for _ in range(2):
        clock.tick()

    assert clock.time_text == "00:00"
    assert clock.tick_count == 24

    for _ in range(2):
        clock.tick()

    assert clock.time_text == "02:00"
    assert clock.elapsed_hours - entry_hours == 4

    assert (
        clock.elapsed_seconds - entry_seconds
        == 4 * BarClock.SECONDS_PER_HOUR
    )

    first_departure_tick = clock.tick_count

    for _ in range(24):
        clock.tick()

    assert clock.time_text == "02:00"
    assert clock.tick_count == first_departure_tick + 24


def test_09_idea_guest_does_not_age_in_idea_tick():
    root, idea, bar = make_world("idea_guest")

    entity = make_idea_entity(
        root, idea, "serpent"
    )

    idea.tick()

    age_before = entity.age
    origin_before = entity.origin_layer

    admit_guest(root, bar, entity)

    idea_before = idea.tick_count

    idea.tick()
    idea.tick()

    assert idea.tick_count == idea_before + 2
    assert entity.age == age_before
    assert entity.origin_layer == origin_before
    assert entity.current_layer == "meeting_place"
    assert entity.universe is root
    assert entity.active


def test_10_inactive_entities_do_not_age():
    root, idea, bar = make_world("inactive")

    root_entity = Entity("InactiveRoot")
    root.add_entity(root_entity)

    idea_entity = make_idea_entity(
        root, idea, "InactiveIdea"
    )

    root_entity.active = False
    idea_entity.active = False

    before = (
        root_entity.age,
        idea_entity.age,
    )

    idea_before = idea.tick_count

    idea.tick()
    root_phase(root)

    assert idea.tick_count == idea_before + 1

    assert (
        root_entity.age,
        idea_entity.age,
    ) == before

    assert not root_entity.active
    assert not idea_entity.active


def test_11_independent_time_authorities():
    root, idea, bar = make_world("combined")

    root_entity = Entity("CombinedRoot")
    root.add_entity(root_entity)

    idea_entity = make_idea_entity(
        root, idea, "CombinedIdea"
    )

    guest = Entity("serpent")
    root.add_entity(guest)
    admit_guest(root, bar, guest)

    entities = (
        root_entity,
        idea_entity,
        guest,
    )

    def ages():
        return tuple(
            entity.age
            for entity in entities
        )

    a, b, c = ages()

    idea_before = idea.tick_count
    root_before = root.universe_tick
    bar_before = bar.bar_clock.tick_count

    idea.tick()

    assert idea.tick_count == idea_before + 1
    assert root.universe_tick == root_before
    assert bar.bar_clock.tick_count == bar_before

    assert ages() == (a, b + 1, c), (
        "A45_TIME_RED_INDEPENDENT_AUTHORITIES"
    )

    root_phase(root)

    assert ages() == (a + 1, b + 1, c), (
        "A45_TIME_ROOT_PHASE_ISOLATION"
    )

    assert idea.tick_count == idea_before + 1
    assert bar.bar_clock.tick_count == bar_before

    bar.tick()

    assert bar.bar_clock.tick_count == bar_before + 1

    assert ages() == (a + 1, b + 1, c), (
        "A45_TIME_BAR_PHASE_ISOLATION"
    )

    assert all(entity.active for entity in entities)

    assert all(
        entity.universe is root
        for entity in entities
    )

    assert all(
        memberships(root.entities, entity) == 1
        for entity in entities
    )

    assert idea_entity.current_layer == "idea_universe"
    assert guest.current_layer == "meeting_place"
