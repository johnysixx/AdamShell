from dataclasses import FrozenInstanceError

import pytest

from core.entity.entity import Entity
from core.entity.entity_presence_state import LocalTimeAuthority
from idea_universe.idea_universe import IdeaUniverse
from idea_universe.mind_space import MindSpace
from meeting_place.meeting_place import MeetingPlace
from multiverse import UniverseRegistry
from universe.universe import Universe


def make_world(physical=True, bar=False):
    root = Universe()
    root.universe_registry = UniverseRegistry()

    idea = IdeaUniverse(root)
    root.idea_universe = idea

    if physical:
        root.start_big_bang()
        root.bind_spacetime()

    if bar:
        MeetingPlace(root)

    return root, idea


@pytest.fixture
def world():
    return make_world()


def test_canonical_adam_birth(world):
    root, idea = world

    birth = root.birth_adam()

    from genesis.adam_birth import AdamBirth

    assert isinstance(birth, AdamBirth)
    assert root.adam_birth is birth

    adam = birth.adam
    mind = birth.mind

    assert type(adam) is Entity
    assert adam.name == "Adam"
    assert adam.age == 0
    assert adam.active is True
    assert adam.universe is root
    assert adam.origin_layer == "physical_universe"
    assert adam.current_layer == "physical_universe"

    assert adam.presence_state.time_authority is (
        LocalTimeAuthority.PHYSICAL_UNIVERSE
    )

    assert isinstance(mind, MindSpace)
    assert mind.owner is adam
    assert mind.idea_universe is idea
    assert idea.mind_space_for(adam) is mind
    assert idea.mind_spaces == (mind,)

    assert mind.state.status == "undefined"
    assert mind.state.purpose == "cognition"
    assert mind.state.objects == ()
    assert mind.state.entities == ()
    assert mind.state.light is None
    assert mind.state.shape is None
    assert mind.state.dimensions is None
    assert mind.state.matter is None

    assert sum(item is adam for item in root.entities) == 1
    assert not any(item is adam for item in idea.entities)
    assert not any(item is mind for item in root.entities)
    assert not any(item is mind for item in idea.entities)


def test_birth_is_not_automatic(world):
    root, idea = world

    assert root.adam_birth is None
    assert idea.mind_spaces == ()
    assert not any(
        item.name == "Adam" for item in root.entities
    )


def test_repeated_birth_returns_original_event(world):
    root, idea = world

    first = root.birth_adam()
    second = root.birth_adam()

    assert first is second
    assert first.adam is second.adam
    assert first.mind is second.mind
    assert idea.mind_spaces == (first.mind,)

    assert sum(
        item is first.adam for item in root.entities
    ) == 1


def test_birth_event_is_immutable(world):
    root, _ = world

    birth = root.birth_adam()

    with pytest.raises(FrozenInstanceError):
        birth.adam = Entity("Other")


def test_birth_requires_physical_universe():
    root, idea = make_world(physical=False)

    with pytest.raises(RuntimeError):
        root.birth_adam()

    assert root.adam_birth is None
    assert idea.mind_spaces == ()
    assert root.entities == []


def test_birth_requires_idea_universe():
    root = Universe()

    root.start_big_bang()
    root.bind_spacetime()

    with pytest.raises(RuntimeError):
        root.birth_adam()

    assert root.adam_birth is None
    assert root.entities == []


def test_foreign_idea_universe_is_rejected(world):
    root, original_idea = world
    other_root, other_idea = make_world()

    root.idea_universe = other_idea

    with pytest.raises(ValueError):
        root.birth_adam()

    assert root.adam_birth is None
    assert original_idea.mind_spaces == ()
    assert other_idea.mind_spaces == ()
    assert root.entities == []
    assert other_root.entities == []


def test_birth_is_root_local(world):
    root, idea = world
    other_root, other_idea = make_world()

    first = root.birth_adam()
    second = other_root.birth_adam()

    assert first is not second
    assert first.adam is not second.adam
    assert first.mind is not second.mind
    assert idea.mind_spaces == (first.mind,)
    assert other_idea.mind_spaces == (second.mind,)


def test_existing_adam_is_not_silently_adopted(world):
    root, idea = world

    existing = Entity("Adam")
    root.add_entity(existing)

    with pytest.raises(ValueError):
        root.birth_adam()

    assert root.adam_birth is None
    assert root.entities == [existing]
    assert idea.mind_spaces == ()


def test_birth_preserves_existing_minds(world):
    root, idea = world

    existing = idea.create_mind_space()

    birth = root.birth_adam()

    assert idea.mind_spaces == (
        existing,
        birth.mind,
    )

    assert existing.owner is None


@pytest.mark.parametrize(
    "stage",
    ("registration", "before_mind", "after_mind"),
)
def test_failed_birth_rolls_back_and_retries(
    monkeypatch,
    stage,
):
    root, idea = make_world(bar=True)

    existing = Entity("Control")
    root.add_entity(existing)

    existing_mind = idea.create_mind_space()

    entities = root.entities
    entities_before = tuple(entities)

    minds_before = idea.mind_spaces
    shelf = root.meeting_place.glass_shelf

    shared = shelf.shared_glasses
    reserved = shelf.reserved_glasses
    personal = shelf.personal_glasses

    shared_before = tuple(shared)
    reserved_before = tuple(reserved)
    personal_before = dict(personal)

    candidates = []

    add_entity = root.add_entity
    create_mind = idea.create_mind_space_for

    def fail_registration(entity):
        candidates.append(entity)

        add_entity(entity)

        raise RuntimeError("AIW_BIRTH_FAILURE")

    def fail_mind(entity):
        candidates.append(entity)

        if stage == "after_mind":
            create_mind(entity)

        raise RuntimeError("AIW_BIRTH_FAILURE")

    with monkeypatch.context() as patch:
        if stage == "registration":
            patch.setattr(
                root,
                "add_entity",
                fail_registration,
            )
        else:
            patch.setattr(
                idea,
                "create_mind_space_for",
                fail_mind,
            )

        with pytest.raises(
            RuntimeError,
            match="AIW_BIRTH_FAILURE",
        ):
            root.birth_adam()

    assert len(candidates) == 1
    assert root.adam_birth is None

    assert root.entities is entities
    assert tuple(root.entities) == entities_before

    assert idea.mind_spaces is minds_before
    assert idea.mind_spaces == (existing_mind,)

    assert shelf.shared_glasses is shared
    assert shelf.reserved_glasses is reserved
    assert shelf.personal_glasses is personal

    assert tuple(shared) == shared_before
    assert tuple(reserved) == reserved_before
    assert personal == personal_before

    failed_adam = candidates[0]

    assert not hasattr(failed_adam, "universe")
    assert not hasattr(failed_adam, "bar_policy")

    retry = root.birth_adam()

    assert retry.adam is not failed_adam
    assert root.birth_adam() is retry

    assert root.entities == [
        existing,
        retry.adam,
    ]

    assert idea.mind_spaces == (
        existing_mind,
        retry.mind,
    )


def test_birth_does_not_advance_time(world):
    root, idea = world

    before = (
        root.universe_tick,
        root.local_time_schedule,
        idea.tick_count,
    )

    birth = root.birth_adam()

    assert birth.adam.age == 0

    assert before == (
        root.universe_tick,
        root.local_time_schedule,
        idea.tick_count,
    )


def test_birth_rejects_reentrant_creation(
    world,
    monkeypatch,
):
    root, idea = world

    create_mind = idea.create_mind_space_for

    def recursive_birth(entity):
        with pytest.raises(
            RuntimeError,
            match="already in progress",
        ):
            root.birth_adam()

        return create_mind(entity)

    monkeypatch.setattr(
        idea,
        "create_mind_space_for",
        recursive_birth,
    )

    birth = root.birth_adam()

    assert root.adam_birth is birth
    assert root.entities == [birth.adam]
    assert idea.mind_spaces == (birth.mind,)
