"""Production entry point for the shared prefysical Day0 runtime.

The session creates one fresh in-memory universe.
It never imports test fixtures. An existing session may continue after a verified managed physical origin.
"""

import random

from genesis.physical_continuation import (
    require_day0_continuation,
)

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

    def request_physical_origin(self, bar):
        """Explicit technical entry point for a bar event.

        This does not select or invent the narrative
        event. Funding and physical activation remain
        separate atomic operations.
        """
        from math import isfinite

        universe = self.universe

        if (
            self._failure is not None
            or self.runtime.failed_reference_tick
            is not None
        ):
            raise RuntimeError(
                "Failed session cannot authorize origin."
            )

        if (
            self._stepping
            or getattr(
                universe,
                "_reference_tick_in_progress",
                False,
            )
        ):
            raise RuntimeError(
                "Physical origin requires a completed "
                "reference boundary."
            )

        if (
            universe.meeting_place is not bar
            or getattr(bar, "universe", None)
            is not universe
        ):
            raise ValueError(
                "Foreign bar cannot authorize origin."
            )

        gate = getattr(
            universe,
            "_g01_managed_origin_gate",
            None,
        )

        if (
            gate is None
            or not getattr(
                universe,
                "_g01_bar_origin_enabled",
                False,
            )
            or gate.universe is not universe
        ):
            raise RuntimeError(
                "Managed bar origin is not enabled."
            )

        if (
            universe.world.get("energy_gate")
            is not gate.public_state
        ):
            raise RuntimeError(
                "Canonical energy gate publication changed."
            )

        birth_ledger = getattr(
            universe,
            "pre_cosmic_birth_energy",
            None,
        )

        if (
            birth_ledger is None
            or birth_ledger.settlement is None
            or getattr(
                universe,
                "pre_cosmic_quantum_entropy",
                None,
            ) is None
        ):
            raise RuntimeError(
                "Prefysical energy sources are not installed."
            )

        if (
            getattr(
                self,
                "_bar_origin_request_in_progress",
                False,
            )
            or getattr(
                universe,
                "_g01_physical_origin_in_progress",
                False,
            )
            or getattr(
                universe,
                "_g01_energy_transfer_in_progress",
                False,
            )
        ):
            raise RuntimeError(
                "Physical origin request already in progress."
            )

        self._bar_origin_request_in_progress = True

        try:
            if getattr(
                universe,
                "physical_origin_receipt",
                None,
            ) is not None:

                return gate.activate_physical_origin()

            gate._verify_managed_energy_provenance()

            threshold = gate.threshold_j

            funded = gate.idea_energy_j

            available = bar.energy_reservoir.energy_j

            if (
                not isfinite(threshold)
                or threshold <= 0.0
                or not isfinite(funded)
                or funded < 0.0
                or not isfinite(available)
                or available < 0.0
            ):
                raise ValueError(
                    "Invalid physical origin energy balance."
                )

            missing = max(
                0.0,
                threshold - funded,
            )

            if available < missing:

                return None

            if missing > 0.0:

                gate.transfer_from_bar(
                    bar,
                    missing,
                )

            receipt = gate.activate_physical_origin()

            if receipt is None:

                raise RuntimeError(
                    "Funded physical origin was not activated."
                )

            return receipt

        finally:

            self._bar_origin_request_in_progress = False

    @property
    def primordial_evolution(self):

        return getattr(
            self,
            "_primordial_evolution",
            None,
        )

    def enable_primordial_evolution(
        self,
        *,
        expansion_per_tick,
        temperature_threshold,
    ):
        """Enable automatic evolution at physical zero."""

        from genesis.primordial_evolution import (
            PrimordialEvolution,
        )

        return PrimordialEvolution.attach(
            self,
            expansion_per_tick=expansion_per_tick,
            temperature_threshold=temperature_threshold,
        )

    @property
    def automatic_nuclear_evolution(self):

        return getattr(
            self,
            "_g03_automatic_nuclear_evolution",
            None,
        )

    def enable_automatic_nuclear_evolution(
        self,
        *,
        protons,
        neutrons,
        policy,
        batch,
    ):

        from genesis.automatic_nuclear_evolution import (
            AutomaticNuclearEvolution,
        )

        return AutomaticNuclearEvolution.attach(
            self,
            protons=protons,
            neutrons=neutrons,
            policy=policy,
            batch=batch,
        )

    @property
    def automatic_spatial_matter(self):
        return getattr(self, "_g04_automatic_spatial_matter", None)

    def _spatial_runtime_binding(self):
        universe = self.universe
        key = "_g04_canonical_spatial_matter"
        mode = "_g04_automatic_spatial_matter"

        owner = getattr(self, key, None)
        automatic = self.automatic_spatial_matter

        if owner is not getattr(universe, key, None):
            raise RuntimeError("Spatial ownership changed.")

        if owner is None:
            if (
                hasattr(self, key)
                or hasattr(universe, key)
                or "spatial_matter" in universe.world
                or "spatial_clouds" in universe.world
                or "spatial_cloud_history" in universe.world
                or "spatial_cloud_collapse" in universe.world
            ):
                raise RuntimeError("Unexpected spatial projection.")

        else:
            from genesis.canonical_spatial_matter import CanonicalSpatialMatter

            if type(owner) is not CanonicalSpatialMatter:
                raise RuntimeError("Invalid spatial owner.")

            owner._verify()

        if hasattr(self, mode) or hasattr(universe, mode):
            if (
                automatic is None
                or automatic is not owner
                or getattr(universe, mode, None) is not automatic
            ):
                raise RuntimeError("Automatic spatial ownership changed.")

        return automatic

    def enable_automatic_spatial_matter(self, *, layout):
        from genesis.canonical_spatial_matter import CanonicalSpatialMatter

        universe = self.universe
        existing = self._spatial_runtime_binding()

        if existing is not None:
            return CanonicalSpatialMatter.attach(self, layout=layout)

        key = "_g04_canonical_spatial_matter"
        mode = "_g04_automatic_spatial_matter"

        if hasattr(self, key):
            raise RuntimeError("Manual spatial owner cannot be adopted.")

        owner = CanonicalSpatialMatter.attach(self, layout=layout)

        try:
            setattr(self, mode, owner)
            setattr(universe, mode, owner)

            if self._spatial_runtime_binding() is not owner:
                raise RuntimeError("Automatic spatial attachment failed.")

            return owner

        except BaseException:
            for target in (self, universe):
                for name in (mode, key):
                    if getattr(target, name, None) is owner:
                        delattr(target, name)
            raise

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

            require_day0_continuation(
                universe,
                "Day0 requires a verified physical origin.",
            )

            physical_started = (
                universe.physical_universe_started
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

            evolution = self.primordial_evolution

            previous_cosmology = None

            if evolution is not None:

                previous_cosmology = evolution.before_step()

            nuclear = self.automatic_nuclear_evolution

            if nuclear is not getattr(
                universe,
                "_g03_automatic_nuclear_evolution",
                None,
            ):

                raise RuntimeError(
                    "Automatic nuclear ownership changed."
                )

            if nuclear is not None:

                nuclear.before_step()

            spatial = self._spatial_runtime_binding()

            if spatial is not None:
                if spatial._last_tick != universe.physics["time"].tick:
                    raise RuntimeError("Spatial clock offset changed.")

            previous = self.reference_tick

            if evolution is not None:

                self._g02_evolution_stage = "reference"

            try:

                report = universe.tick()

            finally:

                self._g02_evolution_stage = None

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

            if (
                universe.physical_universe_started
                is not physical_started
            ):

                raise RuntimeError(
                    "Physical origin changed during reference step."
                )

            require_day0_continuation(
                universe,
                "Physical origin integrity changed.",
            )

            collector = getattr(
                universe,
                "pre_cosmic_quantum_entropy",
                None,
            )

            if collector is not None:

                collector.collect()

            if self.primordial_evolution is not evolution:

                raise RuntimeError(
                    "Primordial evolution binding changed."
                )

            if evolution is not None:

                self._g02_evolution_stage = "after"

                try:

                    evolution.after_step(
                        previous_cosmology
                    )

                finally:

                    self._g02_evolution_stage = None

            if (
                self.automatic_nuclear_evolution is not nuclear
                or getattr(
                    universe,
                    "_g03_automatic_nuclear_evolution",
                    None,
                ) is not nuclear
            ):

                raise RuntimeError(
                    "Automatic nuclear ownership changed."
                )

            if nuclear is not None:

                self._g02_evolution_stage = "nuclear"

                try:

                    nuclear.after_step()

                    if self._spatial_runtime_binding() is not spatial:
                        raise RuntimeError("Spatial runtime binding changed.")

                    if spatial is not None:
                        spatial._advance()

                finally:

                    self._g02_evolution_stage = None

            if self._spatial_runtime_binding() is not spatial:
                raise RuntimeError("Spatial runtime binding changed.")

            return report

        except BaseException as error:

            self._failure = (
                f"{type(error).__name__}: {error}"
            )

            raise

        finally:

            self._stepping = False


def create_day0_live_session(
    *,
    capture_birth_energy=False,
    capture_quantum_entropy=False,
    managed_physical_origin=False,
):

    # Reproducible startup parameters taken from
    # the verified shared Day0 scenario.

    if type(managed_physical_origin) is not bool:
        raise TypeError(
            "Managed physical origin flag must be boolean."
        )

    if managed_physical_origin and (
        capture_birth_energy is not True
        or capture_quantum_entropy is not True
    ):
        raise ValueError(
            "Managed physical origin requires both "
            "prefysical energy capture policies."
        )

    if type(capture_quantum_entropy) is not bool:
        raise TypeError(
            "Quantum entropy capture flag must be boolean."
        )

    if type(capture_birth_energy) is not bool:
        raise TypeError(
            "Birth capture flag must be boolean."
        )

    universe = Universe()

    birth_energy = None

    if capture_birth_energy:

        from genesis.pre_cosmic_birth_energy import (
            PreCosmicBirthEnergyLedger,
        )

        birth_energy = (
            PreCosmicBirthEnergyLedger(universe)
        )

        universe.pre_cosmic_birth_energy = birth_energy

    registry = UniverseRegistry()

    bootstrap = UniverseBootstrap(
        universe_registry=registry,
        universe=universe,
    )

    library = bootstrap.begin_library_origin()

    if birth_energy is not None:
        birth_energy.record("god_emergence")

    # Independent Idea Universe.

    idea = IdeaUniverse(universe)

    universe.idea_universe = idea

    if birth_energy is not None:
        birth_energy.record("idea_universe_birth")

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

        if birth_energy is not None:

            if key == "lilith":

                birth_energy.record(
                    "lilith_birth"
                )

            elif key == "pazuzu_masculine_principle":

                birth_energy.record(
                    "pazuzu_masculine_principle_birth"
                )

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

    if birth_energy is not None:
        birth_energy.settle(bar)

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

    if capture_quantum_entropy:

        from genesis.pre_cosmic_quantum_entropy import (
            PreCosmicQuantumEntropyCollector,
        )

        universe.pre_cosmic_quantum_entropy = (
            PreCosmicQuantumEntropyCollector(
                universe
            )
        )

    if managed_physical_origin:

        from universe.energy_gate import EnergyGate

        EnergyGate(
            universe,
            managed_origin=True,
        )

        universe._g01_bar_origin_enabled = True

    return Day0LiveSession(
        scene=scene,
        runtime=runtime,
    )
