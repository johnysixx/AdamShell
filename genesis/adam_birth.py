from dataclasses import dataclass

from core.entity.entity import Entity
from idea_universe.idea_universe import IdeaUniverse
from idea_universe.mind_space import MindSpace
from universe.universe_phase_transaction import (
    PhaseObjectSnapshot,
    UniversePhaseTransaction,
)


@dataclass(frozen=True, slots=True, eq=False)
class AdamBirth:
    """Canonical completed birth of physical Adam."""

    adam: Entity
    mind: MindSpace


def birth_adam(universe):
    """Create one canonical Adam and his mind in memory."""

    if universe._adam_birth_in_progress:
        raise RuntimeError(
            "Adam birth is already in progress."
        )

    existing = universe.adam_birth

    if existing is not None:
        return existing

    if not universe.physical_universe_started:
        raise RuntimeError(
            "Physical Universe has not started."
        )

    idea = getattr(universe, "idea_universe", None)

    if not isinstance(idea, IdeaUniverse):
        raise RuntimeError(
            "Adam birth requires an existing IdeaUniverse."
        )

    if idea.universe is not universe:
        raise ValueError(
            "Adam birth requires the local IdeaUniverse."
        )

    if any(
        getattr(entity, "name", None) == "Adam"
        for entity in (*universe.entities, *idea.entities)
    ):
        raise ValueError(
            "An entity named Adam already exists."
        )

    universe._adam_birth_in_progress = True

    try:
        adam = universe.factory.create("Adam", universe)

        adam.origin_layer = "physical_universe"
        adam.current_layer = "physical_universe"

        # The candidate is not yet in the canonical registry.
        # Capture its state separately for failure recovery.
        candidate = PhaseObjectSnapshot(
            universe,
            (adam,),
        )

        def publish():
            universe.add_entity(adam)

            mind = idea.create_mind_space_for(adam)

            if (
                mind.owner is not adam
                or idea.mind_space_for(adam) is not mind
            ):
                raise RuntimeError(
                    "Adam mind binding is inconsistent."
                )

            return AdamBirth(
                adam=adam,
                mind=mind,
            )

        try:
            result = UniversePhaseTransaction.execute(
                universe,
                "idea_universe",
                publish,
            )

        except BaseException:
            candidate.restore()
            raise

        # Publish the birth record only after both domain
        # registrations have completed successfully.
        universe._adam_birth = result

        return result

    finally:
        universe._adam_birth_in_progress = False
