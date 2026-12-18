import unittest
from dataclasses import FrozenInstanceError

from core.entity.entity import Entity
from idea_universe.idea_universe import IdeaUniverse
from idea_universe.mind_space_state import MindSpaceState
from multiverse import UniverseRegistry
from universe.universe import Universe


class MindSpaceTests(unittest.TestCase):

    def setUp(self):
        self.universe = Universe()
        self.universe.universe_registry = UniverseRegistry()
        self.idea_universe = IdeaUniverse(self.universe)

    def make_mind(self):
        from idea_universe.mind_space import MindSpace

        return MindSpace(self.idea_universe)

    def test_mind_has_canonical_initial_state(self):
        mind = self.make_mind()

        self.assertIsInstance(mind.state, MindSpaceState)
        self.assertEqual(mind.state.status, "undefined")
        self.assertEqual(mind.state.purpose, "cognition")
        self.assertIsNone(mind.state.shape)
        self.assertIsNone(mind.state.dimensions)
        self.assertIsNone(mind.state.light)
        self.assertIsNone(mind.state.matter)
        self.assertEqual(mind.state.objects, ())
        self.assertEqual(mind.state.entities, ())
        self.assertIs(mind.state.creation_possible, True)

    def test_mind_belongs_to_existing_idea_universe(self):
        mind = self.make_mind()

        self.assertIs(mind.idea_universe, self.idea_universe)

    def test_mind_preserves_state_identity(self):
        mind = self.make_mind()

        self.assertIs(mind.state, mind.state)

    def test_distinct_minds_have_distinct_states(self):
        first = self.make_mind()
        second = self.make_mind()

        self.assertIsNot(first, second)
        self.assertIsNot(first.state, second.state)
        self.assertEqual(first.state, second.state)
        self.assertNotEqual(first, second)

    def test_mind_is_not_an_entity(self):
        mind = self.make_mind()

        self.assertNotIsInstance(mind, Entity)

    def test_mind_requires_an_idea_universe(self):
        from idea_universe.mind_space import MindSpace

        for invalid in (
            None,
            self.universe,
            "idea_universe",
            {},
        ):
            with self.subTest(invalid=invalid):
                with self.assertRaises(TypeError):
                    MindSpace(invalid)

    def test_mind_cannot_be_reparented(self):
        mind = self.make_mind()

        with self.assertRaises(FrozenInstanceError):
            mind.idea_universe = None

    def test_initial_state_cannot_be_replaced(self):
        mind = self.make_mind()

        with self.assertRaises(FrozenInstanceError):
            mind.state = MindSpaceState()

    def test_state_cannot_be_injected_at_creation(self):
        from idea_universe.mind_space import MindSpace

        with self.assertRaises(TypeError):
            MindSpace(
                self.idea_universe,
                state=MindSpaceState(),
            )

    def test_creation_does_not_mutate_existing_world(self):
        idea = self.idea_universe

        entities = tuple(idea.entities)
        events = tuple(idea.events)
        stars = tuple(idea.starry_sky)
        ticks = idea.tick_count

        world_keys = set(self.universe.world)
        world_boundary = self.universe.world["idea_universe"]
        world_state = self.universe.world["idea_universe_state"]

        mind = self.make_mind()

        self.assertEqual(tuple(idea.entities), entities)
        self.assertEqual(tuple(idea.events), events)
        self.assertEqual(tuple(idea.starry_sky), stars)
        self.assertEqual(idea.tick_count, ticks)
        self.assertEqual(set(self.universe.world), world_keys)

        self.assertIs(
            self.universe.world["idea_universe"],
            world_boundary,
        )

        self.assertIs(
            self.universe.world["idea_universe_state"],
            world_state,
        )

        self.assertFalse(
            any(entity is mind for entity in idea.entities)
        )

        self.assertFalse(hasattr(mind, "tick"))


if __name__ == "__main__":
    unittest.main()
