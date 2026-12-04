from dataclasses import dataclass, field

from core.entity.entity import Entity

from idea_universe.idea_universe import IdeaUniverse
from idea_universe.mind_space_state import MindSpaceState


@dataclass(frozen=True, slots=True, eq=False)
class MindSpace:
    """A cognitive place belonging to an existing Idea Universe."""

    idea_universe: IdeaUniverse = field(
        repr=False,
    )

    owner: Entity | None = field(
        default=None,
        repr=False,
        kw_only=True,
    )

    state: MindSpaceState = field(
        default_factory=MindSpaceState,
        init=False,
    )

    def __post_init__(self):
        if not isinstance(self.idea_universe, IdeaUniverse):
            raise TypeError(
                "MindSpace requires an existing IdeaUniverse."
            )

        if self.owner is None:
            return

        if not isinstance(self.owner, Entity):
            raise TypeError(
                "MindSpace owner requires an Entity."
            )

        root = self.idea_universe.universe

        if getattr(root, "idea_universe", None) is not self.idea_universe:
            raise ValueError(
                "MindSpace requires the canonical IdeaUniverse."
            )

        if (
            getattr(self.owner, "universe", None) is not root
            or not any(
                item is self.owner for item in root.entities
            )
        ):
            raise ValueError(
                "MindSpace owner must be registered in the same Universe."
            )

        if (
            getattr(self.owner, "origin_layer", None)
                != "physical_universe"
            or getattr(self.owner, "current_layer", None)
                != "physical_universe"
        ):
            raise ValueError(
                "Initial MindSpace binding requires a physical entity."
            )

        if not root.physical_universe_started:
            raise RuntimeError(
                "Physical Universe has not started."
            )
