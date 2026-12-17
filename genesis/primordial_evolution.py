"""Opt-in automatic primordial evolution of a live session.

Evolution runs at the completed reference boundary.

The existing physical clocks remain authoritative.
A failed evolution stops the live session; an already
completed reference step is not rolled back.

No automatic origin event or default physical policy
is selected here.
"""

from dataclasses import dataclass

from universe.primordial_cosmology_runtime import (
    PrimordialCosmologyRuntime,
)

from universe.primordial_particle_formation import (
    PrimordialParticleFormation,
)

from universe.physical_formation_result_state import (
    ParticleFormationResult,
)

from universe.radiation_expansion_policy import (
    RadiationExpansionPolicy,
)


@dataclass(frozen=True, slots=True, eq=False)
class PrimordialEvolution:

    session: object

    cosmology: PrimordialCosmologyRuntime

    particles: PrimordialParticleFormation

    origin_reference_tick: int

    @classmethod
    def attach(
        cls,
        session,
        *,
        expansion_per_tick,
        temperature_threshold,
    ):

        universe = session.universe

        if (
            session.failure is not None
            or session.runtime.failed_reference_tick
            is not None
        ):

            raise RuntimeError(
                "Failed session cannot enable evolution."
            )

        if (
            session._stepping
            or getattr(
                universe,
                "_reference_tick_in_progress",
                False,
            )
            or getattr(
                session,
                "_g02_evolution_attaching",
                False,
            )
        ):

            raise RuntimeError(
                "Evolution requires an idle reference boundary."
            )

        policy = RadiationExpansionPolicy(
            expansion_per_tick=expansion_per_tick,
        )

        existing = session.primordial_evolution

        if existing is not None:

            if (
                type(existing) is not cls
                or existing.session is not session
            ):

                raise RuntimeError(
                    "Invalid automatic evolution owner."
                )

            existing.before_step()

            if existing.cosmology.policy != policy:

                raise ValueError(
                    "Expansion policy cannot be replaced."
                )

            owner = PrimordialParticleFormation.attach(
                existing.cosmology,
                temperature_threshold=temperature_threshold,
            )

            if owner is not existing.particles:

                raise RuntimeError(
                    "Particle owner changed."
                )

            return existing

        if not universe.physical_universe_started:

            raise RuntimeError(
                "Automatic evolution requires physical origin."
            )

        if (
            hasattr(universe, "primordial_cosmology")
            or hasattr(
                universe,
                "primordial_particle_formation",
            )
            or "primordial_cosmology" in universe.world
            or hasattr(
                universe,
                "_g02_automatic_evolution",
            )
        ):

            raise RuntimeError(
                "Existing manual evolution cannot "
                "be silently adopted."
            )

        world = universe.world

        session._g02_evolution_attaching = True

        try:

            cosmology = PrimordialCosmologyRuntime.attach(
                universe,
                policy,
            )

            particles = PrimordialParticleFormation.attach(
                cosmology,
                temperature_threshold=temperature_threshold,
            )

            owner = cls(
                session=session,
                cosmology=cosmology,
                particles=particles,
                origin_reference_tick=session.reference_tick,
            )

            session._primordial_evolution = owner

            universe._g02_automatic_evolution = owner

            state = owner.before_step()

            if state.physical_tick != 0:

                raise RuntimeError(
                    "Evolution must start at physical zero."
                )

            return owner

        except BaseException:

            # Both owner slots and the projection were
            # verified absent before this attempt.

            world.pop(
                "primordial_cosmology",
                None,
            )

            for attribute in (
                "primordial_cosmology",
                "primordial_particle_formation",
                "_g02_automatic_evolution",
            ):

                if hasattr(universe, attribute):

                    delattr(universe, attribute)

            if hasattr(
                session,
                "_primordial_evolution",
            ):

                delattr(
                    session,
                    "_primordial_evolution",
                )

            raise

        finally:

            session._g02_evolution_attaching = False

    def _verify_ownership(self):

        session = self.session

        universe = session.universe

        if (
            session.primordial_evolution is not self
            or getattr(
                universe,
                "_g02_automatic_evolution",
                None,
            ) is not self
            or self.cosmology._universe is not universe
            or self.particles._runtime is not self.cosmology
            or self.particles._universe is not universe
            or getattr(
                universe,
                "primordial_cosmology",
                None,
            ) is not self.cosmology
            or getattr(
                universe,
                "primordial_particle_formation",
                None,
            ) is not self.particles
            or universe._day0_concurrent_run
            is not session.runtime
        ):

            raise RuntimeError(
                "Automatic evolution ownership changed."
            )

    def before_step(self):

        self._verify_ownership()

        state = self.particles._binding()

        if state is not self.cosmology.state:

            raise RuntimeError(
                "Inconsistent cosmological state."
            )

        if (
            self.session.reference_tick
            != self.origin_reference_tick
            + state.physical_tick
        ):

            raise RuntimeError(
                "Automatic evolution reference offset changed."
            )

        return state

    def after_step(self, previous):

        self._verify_ownership()

        session = self.session

        if not session._stepping:

            raise RuntimeError(
                "Automatic evolution requires a live step."
            )

        if self.cosmology.state is not previous:

            raise RuntimeError(
                "Cosmology changed during reference step."
            )

        tick = self.cosmology._verify_binding()

        if tick != previous.physical_tick + 1:

            raise RuntimeError(
                "Automatic evolution requires exactly "
                "one physical clock increment."
            )

        from genesis.primordial_evolution_access import (
            require_post_access,
        )

        require_post_access(
            session.universe,
            "after",
        )

        session._g02_evolution_stage = "cosmology"

        try:

            current = self.cosmology.synchronize()

        finally:

            session._g02_evolution_stage = "after"

        if (
            current.physical_tick != tick
            or current.origin_receipt
            is not previous.origin_receipt
        ):

            raise RuntimeError(
                "Invalid automatic cosmology transition."
            )

        session._g02_evolution_stage = "particles"

        try:

            result = self.particles.form_if_ready()

        finally:

            session._g02_evolution_stage = "after"

        if result is not None and not isinstance(
            result,
            ParticleFormationResult,
        ):

            raise RuntimeError(
                "Particle evolution failed: "
                + str(getattr(result, "type", "unknown"))
            )

        self._verify_ownership()

        if self.particles._binding() is not current:

            raise RuntimeError(
                "Automatic evolution publication mismatch."
            )

        return current
