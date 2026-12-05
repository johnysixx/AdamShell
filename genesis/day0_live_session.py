"""Production entry point for the shared prefysical Day0 runtime.

The session creates one fresh in-memory universe.
It never imports test fixtures and never starts physical Genesis.
"""

import random

from genesis.day0_canonical_cats import (
    CanonicalCatGenesisDay0,
    CanonicalCatFirstBarShift,
)

from genesis.day0_concurrent_run import (
    Day0ConcurrentPolicy,
    Day0ConcurrentRun,
)

from idea_entities import IdeaEntities

from idea_entities.archetype_state import (
    ArchetypePrincipleState,
    IdeaEntityAccessProfile,
)

from idea_entities.prefysical_guardian_fire import (
    GuardianStockpilePolicy,
)

from idea_universe import IdeaUniverse

from meeting_place.meeting_place import MeetingPlace

from multiverse import UniverseRegistry

from universe.universe import Universe

from universe.bootstraps.universe_bootstrap import (
    UniverseBootstrap,
)


class Day0LiveSession:
    """Single-threaded control boundary for an existing runtime."""

    def __init__(self, *, scene, runtime):

        if not isinstance(runtime, Day0ConcurrentRun):

            raise TypeError(
                "Canonical concurrent runtime required."
            )

        if runtime.scene is not scene:

            raise RuntimeError(
                "Foreign Day0 runtime."
            )

        if runtime.universe is not scene.universe:

            raise RuntimeError(
                "Foreign universe."
            )

        if (
            scene.universe._day0_concurrent_run
            is not runtime
        ):

            raise RuntimeError(
                "Runtime is not installed."
            )

        self._scene = scene
        self._runtime = runtime

        self._stepping = False
        self._failure = None

    @property
    def scene(self):

        return self._scene

    @property
    def runtime(self):

        return self._runtime

    @property
    def universe(self):

        return self.scene.universe

    @property
    def reference_tick(self):

        return (
            self.universe
            .local_time_schedule
            .reference_tick
        )

    @property
    def failure(self):

        return self._failure

    def step(self):

        if self._failure is not None:

            raise RuntimeError(
                "Day0 session stopped after failure."
            )

        if self._stepping:

            raise RuntimeError(
                "Day0 step already in progress."
            )

        self._stepping = True

        try:

            universe = self.universe

            if universe.physical_universe_started:

                raise RuntimeError(
                    "Day0 must remain prefysical."
                )

            if (
                universe._day0_concurrent_run
                is not self.runtime
            ):

                raise RuntimeError(
                    "Original runtime binding changed."
                )

            if (
                self.runtime.failed_reference_tick
                is not None
            ):

                raise RuntimeError(
                    "Concurrent runtime already failed."
                )

            previous = self.reference_tick

            report = universe.tick()

            if not report.ok:

                raise RuntimeError(
                    "Reference tick reported a failure."
                )

            if (
                self.runtime.failed_reference_tick
                is not None
            ):

                raise RuntimeError(
                    "Concurrent runtime failed."
                )

            if self.reference_tick != previous + 1:

                raise RuntimeError(
                    "Unexpected reference clock advance."
                )

            if universe.physical_universe_started:

                raise RuntimeError(
                    "Unexpected physical universe."
                )

            return report

        except BaseException as error:

            self._failure = (
                f"{type(error).__name__}: {error}"
            )

            raise

        finally:

            self._stepping = False


def create_day0_live_session():

    # Reproducible startup parameters taken from
    # the verified shared Day0 scenario.

    universe = Universe()

    registry = UniverseRegistry()

    bootstrap = UniverseBootstrap(
        universe_registry=registry,
        universe=universe,
    )

    library = bootstrap.begin_library_origin()

    # Independent Idea Universe.

    idea = IdeaUniverse(universe)

    universe.idea_universe = idea

    ideas = IdeaEntities(universe)

    universe.idea_entities = ideas

    universe.d20_registry.register(
        ideas.serpent_d20
    )

    actors = {}

    for key, name, role in (
        (
            "serpent",
            "serpent",
            "primordial_idea_entity",
        ),
        (
            "lilith",
            "lilith",
            "archetype_principle",
        ),
        (
            "pazuzu_masculine_principle",
            "pazuzu",
            "archetype_principle",
        ),
    ):

        actor = ideas.create_idea_entity(
            name=name,
            role=role,
            active=True,
            existence_pct=100.0,
        )

        actor.energy_j = 100.0

        universe.world[key] = actor

        idea.add_entity(actor)

        actors[key] = actor

    actors["serpent"].access = (
        IdeaEntityAccessProfile(
            meeting_place=True,
            quantum_layer="via_meeting_place",
        )
    )

    actors["lilith"].access = (
        IdeaEntityAccessProfile(
            meeting_place=True,
            library="read",
            quantum_layer="via_meeting_place",
        )
    )

    actors["lilith"].principle = (
        ArchetypePrincipleState(
            name="feminine_principle",
            domain=(
                "woman",
                "creation",
                "feminine_archetype",
            ),
            origin="lilith",
        )
    )

    # Eternal Fire and canonical Garfield birth.

    fire_story = CanonicalCatGenesisDay0(
        universe,
        ideas,
    )

    ignition = fire_story.attempt_fire(
        rng=random.Random(5),
    )

    if ignition.result != "prefysical_fire_ignited":

        raise RuntimeError(
            "Day0 initial ignition failed."
        )

    fire_story.understand_fire()

    fire_story.return_first_fuel()

    ideas.write_to_world()

    # The bar begins without the Serpent vial.

    bar = MeetingPlace(
        universe,
        defer_dice_vial=True,
    )

    if bar.entities or not library.god_present:

        raise RuntimeError(
            "Unexpected initial story presence."
        )

    scene = CanonicalCatFirstBarShift(
        universe=universe,
        fire_story=fire_story,
        birth_rng=random.Random(2),
    )

    scene.advance_to_lilith_entry()

    # Activate the existing scheduler.
    # No reference tick is consumed by activation.

    policy = Day0ConcurrentPolicy(
        bar_reference_interval=1000,
        vial_rotation_probability=0.25,
        guardian_search_probability=0.5,
        stockpile_policy=GuardianStockpilePolicy(
            search_opportunities=3,
            fire_target_wood=1.0,
        ),
    )

    runtime = Day0ConcurrentRun(
        scene=scene,
        policy=policy,
        guardian_rng=random.Random(1),
        vial_scheduler_rng=random.Random(1),
        vial_roll_rng=random.Random(5),
    )

    if universe.physical_universe_started:

        raise RuntimeError(
            "Physical universe must not exist."
        )

    if scene.eden_garden_conversation is not None:

        raise RuntimeError(
            "Eden cannot precede the conversation."
        )

    return Day0LiveSession(
        scene=scene,
        runtime=runtime,
    )
