"""A45 canonical Universe registration contracts.

Registration ownership is distinct from current presence,
world-existence percentages and the source of local time.

These tests intentionally preserve equal display names,
existing world-existence state and prebound ownership.

No universal domain-ID migration, guest-time implementation
or time-based payment settlement is included in this contract.
"""

from types import SimpleNamespace

import pytest

from core.entity.entity import Entity

from core.entity.world_existence_state import (
    WorldExistenceState,
)

from universe.universe import Universe

from meeting_place.glass_shelf import GlassShelf

from meeting_place.bar_entity_policy import (
    BarEntityPolicy,
)


def make_universe(name="a45-registration"):

    return Universe(universe_id=name)


def attach_real_bar_dependencies(universe):

    policy = BarEntityPolicy()
    shelf = GlassShelf()

    universe.meeting_place = SimpleNamespace(
        bar_entity_policy=policy,
        glass_shelf=shelf,
    )

    return policy, shelf


def memberships(universe, entity):

    return sum(
        item is entity
        for item in universe.entities
    )


def attribute_identity(entity, attribute):

    if not hasattr(entity, attribute):
        return (False, None)

    return (
        True,
        id(getattr(entity, attribute)),
    )


def registration_state(universe, entity, shelf=None):

    entity_state = (
        id(universe.entities),

        tuple(
            id(item)
            for item in universe.entities
        ),

        attribute_identity(
            entity,
            "universe",
        ),

        attribute_identity(
            entity,
            "bar_policy",
        ),

        entity.age,
        entity.energy,
        entity.active,
        entity.state,
    )

    if shelf is None:
        return entity_state

    return entity_state + (
        id(shelf.personal_glasses),

        tuple(
            (key, id(value))
            for key, value
            in shelf.personal_glasses.items()
        ),

        id(shelf.reserved_glasses),

        tuple(
            id(item)
            for item in shelf.reserved_glasses
        ),

        id(shelf.shared_glasses),

        tuple(
            id(item)
            for item in shelf.shared_glasses
        ),
    )


def assert_scheduler_success(universe):

    results = universe.tick_entities()

    assert type(results) is tuple
    assert results

    assert all(
        getattr(result, "ok", False)
        for result in results
    )


class EqualEntity(Entity):

    def __eq__(self, other):

        if isinstance(other, EqualEntity):

            return self.name == other.name

        return NotImplemented

    __hash__ = None


def test_01_single_registration_and_tick():

    universe = make_universe()

    entity = Entity("SingleEntity")

    assert memberships(universe, entity) == 0
    assert entity.age == 0

    universe.add_entity(entity)

    assert memberships(universe, entity) == 1
    assert entity.universe is universe

    assert_scheduler_success(universe)

    assert entity.age == 1


def test_02_distinct_entities_may_share_name():

    universe = make_universe()

    first = Entity("EqualName")
    second = Entity("EqualName")

    assert first is not second

    universe.add_entity(first)
    universe.add_entity(second)

    assert len(universe.entities) == 2
    assert memberships(universe, first) == 1
    assert memberships(universe, second) == 1

    assert first.universe is universe
    assert second.universe is universe


def test_03_registration_uses_instance_identity():

    universe = make_universe()

    first = EqualEntity("EqualValue")
    second = EqualEntity("EqualValue")

    assert first is not second
    assert first == second

    universe.add_entity(first)
    universe.add_entity(second)

    assert len(universe.entities) == 2

    assert universe.entities[0] is first
    assert universe.entities[1] is second


def test_04_prebound_same_universe_allowed():

    universe = make_universe()

    entity = Entity("PreboundEntity")

    entity.universe = universe

    assert memberships(universe, entity) == 0

    universe.add_entity(entity)

    assert memberships(universe, entity) == 1
    assert entity.universe is universe


def test_05_multiworld_existence_preserved():

    universe = make_universe()

    entity = Entity("MultiworldEntity")

    existence = WorldExistenceState.of(
        idea_universe=100.0,
        root_universe=40.0,
        eden=15.0,
    )

    entity.existence_by_world = existence

    universe.add_entity(entity)

    assert entity.existence_by_world is existence

    assert existence.percent_in(
        "idea_universe"
    ) == 100.0

    assert existence.percent_in(
        "root_universe"
    ) == 40.0

    assert existence.percent_in(
        "eden"
    ) == 15.0

    assert memberships(universe, entity) == 1
    assert entity.universe is universe


def test_06_duplicate_registration_is_noop():

    universe = make_universe()

    policy, shelf = attach_real_bar_dependencies(
        universe
    )

    entity = Entity("DuplicateEntity")

    universe.add_entity(entity)

    assert memberships(universe, entity) == 1

    assert len(shelf.shared_glasses) == 1

    before = registration_state(
        universe,
        entity,
        shelf,
    )

    universe.add_entity(entity)

    after = registration_state(
        universe,
        entity,
        shelf,
    )

    assert after == before, (
        "A45_RED_DUPLICATE_REGISTRATION"
    )


def test_07_duplicate_registration_cannot_double_tick():

    universe = make_universe()

    entity = Entity("DuplicateTickEntity")

    universe.add_entity(entity)
    universe.add_entity(entity)

    assert_scheduler_success(universe)

    assert entity.age == 1, (
        "A45_RED_DUPLICATE_TICK"
    )


def test_08_foreign_owner_is_rejected():

    # Equal universe labels do not imply equal
    # owning Universe objects.
    first = make_universe("same-universe-label")
    second = make_universe("same-universe-label")

    assert first is not second
    assert first.id == second.id

    entity = Entity("OwnedEntity")

    first.add_entity(entity)

    first_before = registration_state(
        first,
        entity,
    )

    second_before = registration_state(
        second,
        entity,
    )

    rejected = False

    try:

        second.add_entity(entity)

    except ValueError:

        rejected = True

    assert (
        rejected
        and entity.universe is first
        and registration_state(
            first,
            entity,
        ) == first_before
        and registration_state(
            second,
            entity,
        ) == second_before
    ), "A45_RED_FOREIGN_OWNER"


def test_09_early_policy_failure_is_atomic(monkeypatch):

    universe = make_universe()

    policy, shelf = attach_real_bar_dependencies(
        universe
    )

    entity = Entity("EarlyFailureCat")

    # Exercise the actual cat-specific shared
    # glass creation before policy resolution.
    entity.type = "cat"

    shelf.appear_shared_glass("generic")

    before = registration_state(
        universe,
        entity,
        shelf,
    )

    reached = []

    def fail_resolution(**kwargs):

        reached.append(True)

        raise RuntimeError(
            "A45_INJECTED_RESOLUTION_FAILURE"
        )

    monkeypatch.setattr(
        policy,
        "resolve",
        fail_resolution,
    )

    with pytest.raises(
        RuntimeError,
        match="^A45_INJECTED_RESOLUTION_FAILURE$",
    ):

        universe.add_entity(entity)

    assert reached == [True]

    after = registration_state(
        universe,
        entity,
        shelf,
    )

    assert after == before, (
        "A45_RED_EARLY_ROLLBACK"
    )


def test_10_failed_registration_retry_is_unique(monkeypatch):

    universe = make_universe()

    policy, shelf = attach_real_bar_dependencies(
        universe
    )

    entity = Entity("RetryEntity")

    original_resolve = policy.resolve

    def fail_resolution(**kwargs):

        raise RuntimeError(
            "A45_INJECTED_RETRY_FAILURE"
        )

    monkeypatch.setattr(
        policy,
        "resolve",
        fail_resolution,
    )

    with pytest.raises(
        RuntimeError,
        match="^A45_INJECTED_RETRY_FAILURE$",
    ):

        universe.add_entity(entity)

    monkeypatch.setattr(
        policy,
        "resolve",
        original_resolve,
    )

    universe.add_entity(entity)

    assert (
        memberships(universe, entity) == 1
        and len(universe.entities) == 1
        and entity.universe is universe
        and len(shelf.shared_glasses) == 1
    ), "A45_RED_RETRY_DUPLICATE"


@pytest.mark.parametrize(
    "mode",
    (
        "shared",
        "personal",
        "reserved",
        "cat",
    ),
)
def test_11_late_glass_failure_is_atomic(
    monkeypatch,
    mode,
):

    universe = make_universe()

    policy, shelf = attach_real_bar_dependencies(
        universe
    )

    entity = Entity(
        "LateFailure_" + mode
    )

    if mode == "personal":

        entity.profile = {
            "entity_id": "late-personal",
            "entity_class": "god",
        }

    elif mode == "reserved":

        entity.profile = {
            "entity_id": "late-reserved",
            "entity_class": "common_idea_entity",
        }

    elif mode == "cat":

        entity.type = "cat"

    # Existing policy must be restored by identity,
    # not merely replaced with None.
    entity.bar_policy = object()

    # Preexisting shelf data must survive rollback.
    shelf.appear_shared_glass("generic")

    before = registration_state(
        universe,
        entity,
        shelf,
    )

    original_register = (
        shelf.register_policy_decision
    )

    reached = []

    def fail_after_real_mutation(decision):

        result = original_register(decision)

        reached.append((
            decision.glass_mode,
            result is not None,
        ))

        raise RuntimeError(
            "A45_INJECTED_LATE_GLASS_FAILURE"
        )

    monkeypatch.setattr(
        shelf,
        "register_policy_decision",
        fail_after_real_mutation,
    )

    with pytest.raises(
        RuntimeError,
        match="^A45_INJECTED_LATE_GLASS_FAILURE$",
    ):

        universe.add_entity(entity)

    expected_mode = {
        "shared": "shared",
        "personal": "personal_named",
        "reserved": "reserved_unnamed",
        "cat": "shared",
    }[mode]

    assert reached == [
        (expected_mode, True)
    ]

    after = registration_state(
        universe,
        entity,
        shelf,
    )

    assert after == before, (
        "A45_RED_LATE_ROLLBACK"
    )
