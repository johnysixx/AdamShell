import pytest

from core.entity.entity import Entity
from core.entity.entity_presence_state import LocalTimeAuthority
from idea_universe.idea_universe import IdeaUniverse
from idea_universe.mind_space import MindSpace
from multiverse import UniverseRegistry
from universe.universe import Universe


def make_world(physical=True):
    root = Universe()
    root.universe_registry = UniverseRegistry()

    idea = IdeaUniverse(root)
    root.idea_universe = idea

    if physical:
        root.start_big_bang()
        root.bind_spacetime()

    return root, idea


def make_physical_entity(root, name="Adam"):
    entity = Entity(name)
    entity.origin_layer = "physical_universe"
    entity.current_layer = "physical_universe"

    root.add_entity(entity)

    return entity


@pytest.fixture
def world():
    return make_world()


def test_physical_entity_receives_canonical_mind(world):
    root, idea = world
    adam = make_physical_entity(root)

    mind = idea.create_mind_space_for(adam)

    assert isinstance(mind, MindSpace)
    assert mind.owner is adam
    assert mind.idea_universe is idea
    assert idea.mind_space_for(adam) is mind
    assert idea.mind_spaces == (mind,)
    assert mind.state.status == "undefined"
    assert mind.state.purpose == "cognition"


def test_repeated_creation_preserves_identity(world):
    root, idea = world
    adam = make_physical_entity(root)

    first = idea.create_mind_space_for(adam)
    second = idea.create_mind_space_for(adam)

    assert first is second
    assert idea.mind_spaces == (first,)


def test_same_name_does_not_mean_same_entity(world):
    root, idea = world

    first = make_physical_entity(root)
    second = make_physical_entity(root)

    first_mind = idea.create_mind_space_for(first)
    second_mind = idea.create_mind_space_for(second)

    assert first is not second
    assert first_mind is not second_mind
    assert first_mind.owner is first
    assert second_mind.owner is second


def test_binding_preserves_physical_presence(world):
    root, idea = world
    adam = make_physical_entity(root)

    before = (
        adam.age,
        adam.energy,
        adam.origin_layer,
        adam.current_layer,
        adam.time_position,
    )

    mind = idea.create_mind_space_for(adam)

    assert adam.universe is root
    assert adam.presence_state.time_authority is (
        LocalTimeAuthority.PHYSICAL_UNIVERSE
    )

    assert before == (
        adam.age,
        adam.energy,
        adam.origin_layer,
        adam.current_layer,
        adam.time_position,
    )

    assert sum(item is adam for item in root.entities) == 1
    assert not any(item is adam for item in idea.entities)
    assert not any(item is mind for item in idea.entities)
    assert mind.state.entities == ()
    assert mind.state.objects == ()


def test_unregistered_entity_is_rejected(world):
    root, idea = world

    adam = Entity("Adam")
    adam.origin_layer = "physical_universe"
    adam.current_layer = "physical_universe"

    with pytest.raises(ValueError):
        idea.create_mind_space_for(adam)

    assert idea.mind_spaces == ()


def test_idea_entity_is_rejected(world):
    root, idea = world

    entity = Entity("IdeaEntity")
    root.add_entity(entity)
    idea.add_entity(entity)

    with pytest.raises(ValueError):
        idea.create_mind_space_for(entity)

    assert idea.mind_spaces == ()


def test_foreign_universe_entity_is_rejected(world):
    root, idea = world

    other_root, other_idea = make_world()
    adam = make_physical_entity(other_root)

    with pytest.raises(ValueError):
        idea.create_mind_space_for(adam)

    assert idea.mind_spaces == ()
    assert other_idea.mind_spaces == ()


def test_invalid_owner_is_rejected(world):
    _, idea = world

    for invalid in (None, {}, "Adam", 1):
        with pytest.raises(TypeError):
            idea.create_mind_space_for(invalid)

    assert idea.mind_spaces == ()


def test_anonymous_mind_is_not_an_owner_binding(world):
    root, idea = world
    adam = make_physical_entity(root)

    anonymous = idea.create_mind_space()

    assert anonymous.owner is None
    assert idea.mind_space_for(adam) is None

    owned = idea.create_mind_space_for(adam)

    assert owned is not anonymous
    assert idea.mind_spaces == (anonymous, owned)


def test_binding_requires_started_physical_world():
    root, idea = make_world(physical=False)
    adam = make_physical_entity(root)

    with pytest.raises(RuntimeError):
        idea.create_mind_space_for(adam)

    assert idea.mind_spaces == ()


def test_owner_cannot_be_replaced(world):
    from dataclasses import FrozenInstanceError

    root, idea = world

    adam = make_physical_entity(root)
    other = make_physical_entity(root, "Other")

    mind = idea.create_mind_space_for(adam)

    with pytest.raises(FrozenInstanceError):
        mind.owner = other

    assert mind.owner is adam


def test_idea_tick_does_not_age_physical_adam(world):
    root, idea = world
    adam = make_physical_entity(root)

    mind = idea.create_mind_space_for(adam)
    before = adam.age

    idea.tick()

    assert adam.age == before
    assert mind.state.status == "undefined"

    results = root.tick_entities(
        _local_authority=LocalTimeAuthority.PHYSICAL_UNIVERSE,
    )

    assert results
    assert all(result.ok for result in results)
    assert adam.age == before + 1
    assert idea.mind_space_for(adam) is mind


def test_existing_binding_survives_presence_change(world):
    root, idea = world
    adam = make_physical_entity(root)

    mind = idea.create_mind_space_for(adam)

    # Presence classification probe, not a travel operation.
    adam.current_layer = "root_universe"

    assert idea.mind_space_for(adam) is mind
    assert idea.create_mind_space_for(adam) is mind
    assert mind.owner is adam
    assert len(idea.mind_spaces) == 1
