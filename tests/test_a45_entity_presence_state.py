"""A45.2C immutable derived presence state contracts."""

from dataclasses import FrozenInstanceError

import pytest

from core.entity.entity import Entity

from core.entity.components import (
    SpatialVector3,
)

from core.entity.entity_presence_state import (
    EntityPresenceState,
    LocalTimeAuthority,
)

from core.entity.world_existence_state import (
    WorldExistenceState,
)

from universe.universe import Universe
from multiverse import UniverseRegistry
from idea_universe import IdeaUniverse
from meeting_place.meeting_place import MeetingPlace


def make_world(label):
    root = Universe(
        universe_id="a45_presence_" + label
    )

    root.universe_registry = UniverseRegistry()

    idea = IdeaUniverse(root)
    root.idea_universe = idea

    bar = MeetingPlace(root)

    return root, idea, bar


def contains_identity(items, entity):
    return any(item is entity for item in items)


def test_01_unresolved_presence_does_not_infer_owner():
    root = Universe()
    entity = Entity("UnresolvedPresence")

    root.add_entity(entity)

    # Explicitly unplaced legacy fixture.
    entity.current_layer = None

    state = entity.presence_state

    assert isinstance(state, EntityPresenceState)
    assert state.current_layer is None
    assert state.time_authority is LocalTimeAuthority.UNRESOLVED

    assert entity.universe is root
    assert not state.in_meeting_place


def test_02_explicit_universe_authorities():
    entity = Entity("ExplicitPresence")

    for layer, authority in (
        (
            "root_universe",
            LocalTimeAuthority.ROOT_UNIVERSE,
        ),
        (
            "idea_universe",
            LocalTimeAuthority.IDEA_UNIVERSE,
        ),
        (
            "physical_universe",
            LocalTimeAuthority.PHYSICAL_UNIVERSE,
        ),
    ):
        entity.current_layer = layer

        state = entity.presence_state

        assert state.current_layer == layer
        assert state.time_authority is authority
        assert not state.in_meeting_place


def test_03_real_idea_registration_resolves_idea_presence():
    root, idea, bar = make_world("idea")
    entity = Entity("IdeaPresenceProbe")

    root.add_entity(entity)
    idea.add_entity(entity)

    assert contains_identity(root.entities, entity)
    assert contains_identity(idea.entities, entity)
    assert entity.universe is root

    state = entity.presence_state

    assert state.current_layer == "idea_universe"
    assert state.origin_layer == "idea_universe"
    assert state.time_authority is LocalTimeAuthority.IDEA_UNIVERSE
    assert not state.in_meeting_place

    # Existing incidental membership in bar.entities
    # must not determine time authority.


def test_04_real_bar_entry_refreshes_presence_snapshot():
    root, idea, bar = make_world("bar")
    entity = Entity("serpent")

    root.add_entity(entity)
    idea.add_entity(entity)

    before = entity.presence_state
    age_before = entity.age
    owner_before = entity.universe

    bar.add_entity(entity)

    assert contains_identity(bar.entities, entity)
    assert entity.current_layer == "meeting_place"
    assert entity.location == "meeting_place"

    after = entity.presence_state

    assert after is not before

    assert before.current_layer == "idea_universe"
    assert before.time_authority is LocalTimeAuthority.IDEA_UNIVERSE

    assert after.current_layer == "meeting_place"
    assert after.time_authority is LocalTimeAuthority.BAR_GUEST_FROZEN
    assert after.in_meeting_place

    assert after.origin_layer == before.origin_layer
    assert entity.age == age_before
    assert entity.universe is owner_before
    assert entity.active


def test_05_unknown_layer_is_preserved_without_guessing():
    entity = Entity("QuantumPresence")

    entity.current_layer = "quantum_layer"

    state = entity.presence_state

    assert state.current_layer == "quantum_layer"
    assert state.time_authority is LocalTimeAuthority.UNRESOLVED
    assert not state.in_meeting_place


def test_06_spatial_layer_is_not_implicit_bar_admission():
    entity = Entity("SpatialPresence")

    entity.current_layer = None

    entity.move_to(
        position=SpatialVector3(
            x=1.0,
            y=2.0,
            z=3.0,
        ),
        layer="meeting_place",
        zone="test_zone",
    )

    assert entity.spatial.layer == "meeting_place"

    state = entity.presence_state

    assert state.current_layer is None
    assert state.time_authority is LocalTimeAuthority.UNRESOLVED
    assert not state.in_meeting_place


def test_07_origin_does_not_override_current_presence():
    entity = Entity("OriginPresence")

    entity.origin_layer = "idea_universe"
    entity.current_layer = "root_universe"

    state = entity.presence_state

    assert state.origin_layer == "idea_universe"
    assert state.current_layer == "root_universe"
    assert state.time_authority is LocalTimeAuthority.ROOT_UNIVERSE

    entity.current_layer = "physical_universe"

    updated = entity.presence_state

    assert updated.origin_layer == "idea_universe"
    assert updated.time_authority is LocalTimeAuthority.PHYSICAL_UNIVERSE

    assert state.time_authority is LocalTimeAuthority.ROOT_UNIVERSE


def test_08_presence_state_is_immutable_and_object_only():
    state = EntityPresenceState(
        current_layer="idea_universe",
        origin_layer="idea_universe",
    )

    with pytest.raises(FrozenInstanceError):
        state.current_layer = "meeting_place"

    with pytest.raises(FrozenInstanceError):
        state.origin_layer = "root_universe"

    for name in (
        "get",
        "keys",
        "items",
        "values",
        "update",
        "__getitem__",
        "__setitem__",
    ):
        assert not hasattr(state, name)

    assert not hasattr(state, "__dict__")

    entity = Entity("ReadOnlyPresence")

    with pytest.raises(AttributeError):
        entity.presence_state = state


def test_09_invalid_presence_input_is_rejected():
    with pytest.raises(TypeError):
        EntityPresenceState(current_layer=123)

    with pytest.raises(TypeError):
        EntityPresenceState(origin_layer={})

    with pytest.raises(ValueError):
        EntityPresenceState(current_layer="")

    with pytest.raises(ValueError):
        EntityPresenceState(origin_layer="   ")

    with pytest.raises(TypeError):
        EntityPresenceState.from_entity({
            "current_layer": "meeting_place",
        })


def test_10_multiworld_existence_and_presence_are_distinct():
    entity = Entity("MultiworldPresence")

    existence = WorldExistenceState.of(
        idea_universe=100.0,
        root_universe=40.0,
        eden=15.0,
    )

    entity.existence_by_world = existence
    entity.native_world = "idea_universe"

    entity.current_layer = "root_universe"
    entity.origin_layer = "idea_universe"

    before = dict(vars(entity))

    state = entity.presence_state

    assert state.time_authority is LocalTimeAuthority.ROOT_UNIVERSE
    assert entity.existence_by_world is existence
    assert entity.native_world == "idea_universe"

    assert existence.percent_in("idea_universe") == 100.0
    assert existence.percent_in("root_universe") == 40.0
    assert existence.percent_in("eden") == 15.0

    # Reading presence must not write new runtime state.
    assert set(vars(entity)) == set(before)

    assert all(
        vars(entity)[name] is value
        for name, value in before.items()
    )
