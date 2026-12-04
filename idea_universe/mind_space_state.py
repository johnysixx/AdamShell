from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class MindSpaceState:
    """Initial undefined state of a protective idea-space."""

    status: str = field(
        default="undefined",
        init=False,
    )

    purpose: str = field(
        default="protection",
        init=False,
    )

    shape: None = field(
        default=None,
        init=False,
    )

    dimensions: None = field(
        default=None,
        init=False,
    )

    light: None = field(
        default=None,
        init=False,
    )

    matter: None = field(
        default=None,
        init=False,
    )

    objects: tuple[object, ...] = field(
        default=(),
        init=False,
    )

    entities: tuple[object, ...] = field(
        default=(),
        init=False,
    )

    creation_possible: bool = field(
        default=True,
        init=False,
    )
