import unittest
from dataclasses import FrozenInstanceError


class MindSpaceStateTests(unittest.TestCase):

    def make_state(self):
        from idea_universe.mind_space_state import MindSpaceState

        return MindSpaceState()

    def test_initial_state_is_undefined(self):
        state = self.make_state()

        self.assertEqual(state.status, "undefined")

    def test_initial_purpose_is_protection(self):
        state = self.make_state()

        self.assertEqual(state.purpose, "protection")

    def test_geometry_is_not_defined(self):
        state = self.make_state()

        self.assertIsNone(state.shape)
        self.assertIsNone(state.dimensions)

    def test_light_and_matter_are_not_created(self):
        state = self.make_state()

        self.assertIsNone(state.light)
        self.assertIsNone(state.matter)

    def test_initial_space_contains_no_objects(self):
        state = self.make_state()

        self.assertIsInstance(state.objects, tuple)
        self.assertEqual(state.objects, ())

    def test_initial_space_contains_no_entities(self):
        state = self.make_state()

        self.assertIsInstance(state.entities, tuple)
        self.assertEqual(state.entities, ())

    def test_creation_remains_possible(self):
        state = self.make_state()

        self.assertIs(state.creation_possible, True)

    def test_mind_state_is_not_an_entity(self):
        from core.entity.entity import Entity

        state = self.make_state()

        self.assertNotIsInstance(state, Entity)

    def test_state_is_immutable(self):
        state = self.make_state()

        with self.assertRaises(FrozenInstanceError):
            state.status = "created"

    def test_state_is_object_only(self):
        state = self.make_state()

        for method in ("get", "keys", "items", "values"):
            self.assertFalse(hasattr(state, method))

        with self.assertRaises(TypeError):
            _ = state["status"]


if __name__ == "__main__":
    unittest.main()
