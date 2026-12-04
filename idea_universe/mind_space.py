from dataclasses import dataclass, field

from idea_universe.idea_universe import IdeaUniverse
from idea_universe.mind_space_state import MindSpaceState


@dataclass(frozen=True, slots=True, eq=False)
class MindSpace:
    """A cognitive place belonging to an existing Idea Universe."""

    idea_universe: IdeaUniverse = field(
        repr=False,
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
