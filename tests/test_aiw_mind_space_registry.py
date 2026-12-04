import unittest
from unittest.mock import patch

from core.entity.entity import Entity
from idea_universe.idea_universe import IdeaUniverse
from idea_universe.mind_space import MindSpace
from idea_universe.mind_space_state import MindSpaceState
from multiverse import UniverseRegistry
from universe.universe import Universe


class MindSpaceRegistryTests(unittest.TestCase):

    def make_universe(self):
        universe = Universe()
        universe.universe_registry = UniverseRegistry()

        return universe, IdeaUniverse(universe)

    def setUp(self):
        self.universe, self.idea = self.make_universe()

    def test_initial_registry_is_empty(self):
        self.assertIsInstance(self.idea.mind_spaces, tuple)
        self.assertEqual(self.idea.mind_spaces, ())

    def test_create_returns_canonical_mind_space(self):
        mind = self.idea.create_mind_space()

        self.assertIsInstance(mind, MindSpace)
        self.assertIs(mind.idea_universe, self.idea)
        self.assertIs(self.idea.mind_spaces[0], mind)

    def test_created_mind_has_undefined_state(self):
        mind = self.idea.create_mind_space()

        self.assertIsInstance(mind.state, MindSpaceState)
        self.assertEqual(mind.state.status, "undefined")
        self.assertEqual(mind.state.purpose, "cognition")
        self.assertEqual(mind.state.objects, ())
        self.assertEqual(mind.state.entities, ())

    def test_multiple_minds_have_distinct_identity(self):
        first = self.idea.create_mind_space()
        second = self.idea.create_mind_space()

        self.assertIsNot(first, second)
        self.assertIsNot(first.state, second.state)
        self.assertEqual(len(self.idea.mind_spaces), 2)
        self.assertIs(self.idea.mind_spaces[0], first)
        self.assertIs(self.idea.mind_spaces[1], second)

    def test_registry_snapshot_is_immutable(self):
        first = self.idea.create_mind_space()
        snapshot = self.idea.mind_spaces

        second = self.idea.create_mind_space()

        self.assertEqual(snapshot, (first,))
        self.assertEqual(
            self.idea.mind_spaces,
            (first, second),
        )

        with self.assertRaises(TypeError):
            snapshot[0] = second

    def test_registry_cannot_be_replaced(self):
        with self.assertRaises(AttributeError):
            self.idea.mind_spaces = ()

    def test_registries_are_universe_local(self):
        _, other = self.make_universe()

        first = self.idea.create_mind_space()
        second = other.create_mind_space()

        self.assertEqual(self.idea.mind_spaces, (first,))
        self.assertEqual(other.mind_spaces, (second,))
        self.assertIsNot(first.idea_universe, second.idea_universe)

    def test_mind_is_not_registered_as_entity(self):
        before = tuple(self.idea.entities)

        mind = self.idea.create_mind_space()

        self.assertNotIsInstance(mind, Entity)
        self.assertEqual(tuple(self.idea.entities), before)
        self.assertFalse(
            any(item is mind for item in self.idea.entities)
        )

    def test_creation_does_not_advance_time(self):
        before = self.idea.tick_count

        self.idea.create_mind_space()

        self.assertEqual(self.idea.tick_count, before)

    def test_creation_preserves_existing_world_boundary(self):
        world = self.universe.world

        keys = set(world)
        boundary = world["idea_universe"]
        state = world["idea_universe_state"]

        events = tuple(self.idea.events)
        stars = tuple(self.idea.starry_sky)

        self.idea.create_mind_space()

        self.assertEqual(set(world), keys)
        self.assertIs(world["idea_universe"], boundary)
        self.assertIs(world["idea_universe_state"], state)
        self.assertEqual(tuple(self.idea.events), events)
        self.assertEqual(tuple(self.idea.starry_sky), stars)

    def test_failed_creation_leaves_registry_unchanged(self):
        first = self.idea.create_mind_space()
        before = self.idea.mind_spaces

        with patch(
            "idea_universe.mind_space.MindSpace",
            side_effect=RuntimeError("creation failed"),
        ):
            with self.assertRaisesRegex(
                RuntimeError,
                "creation failed",
            ):
                self.idea.create_mind_space()

        self.assertIs(self.idea.mind_spaces, before)
        self.assertEqual(self.idea.mind_spaces, (first,))

    def test_detached_mind_is_not_implicitly_registered(self):
        detached = MindSpace(self.idea)

        self.assertEqual(self.idea.mind_spaces, ())
        self.assertIs(detached.idea_universe, self.idea)

        registered = self.idea.create_mind_space()

        self.assertEqual(
            self.idea.mind_spaces,
            (registered,),
        )
        self.assertIsNot(detached, registered)


if __name__ == "__main__":
    unittest.main()
