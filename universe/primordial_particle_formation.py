"""Causal activation of the existing particle catalogue.

This is an opt-in model boundary, not a quantitative
particle abundance or thermal reaction simulation.

The explicit temperature threshold is dimensionless.
No absolute particle formation temperature is assumed.
"""

from dataclasses import dataclass
from math import isfinite

from universe.particles import Particles

from universe.physical_record_state import (
    CosmicHistoryEvent,
)

from universe.physical_formation_result_state import (
    ParticleFormationResult,
)

from universe.primordial_cosmology_state import (
    PrimordialCosmologyState,
)

from universe.primordial_cosmology_runtime import (
    PrimordialCosmologyRuntime,
)


_OWNER_KEY = "primordial_particle_formation"


def _validated_threshold(value):

    if type(value) not in (int, float):

        raise TypeError(
            "Temperature threshold must be numeric."
        )

    try:

        value = float(value)

    except OverflowError as error:

        raise ValueError(
            "Temperature threshold is not finite."
        ) from error

    if not isfinite(value) or not 0.0 < value < 1.0:

        raise ValueError(
            "Temperature threshold must be "
            "strictly between zero and one."
        )

    return value


@dataclass(frozen=True, slots=True)
class PrimordialParticleFormationRecord:

    conditions: PrimordialCosmologyState

    result: ParticleFormationResult

    event: CosmicHistoryEvent

    @property
    def physical_tick(self):

        return self.conditions.physical_tick


class PrimordialParticleFormation:

    __slots__ = (
        "_universe",
        "_runtime",
        "_threshold",
        "_process",
        "_record",
        "_active_conditions",
    )

    def __init__(
        self,
        universe,
        runtime,
        threshold,
    ):

        self._universe = universe

        self._runtime = runtime

        self._threshold = threshold

        self._process = Particles(universe)

        self._record = None

        self._active_conditions = None

    @property
    def temperature_threshold(self):

        return self._threshold

    @property
    def process(self):

        return self._process

    @property
    def record(self):

        return self._record

    @classmethod
    def attach(
        cls,
        runtime,
        *,
        temperature_threshold,
    ):

        threshold = _validated_threshold(
            temperature_threshold
        )

        if type(runtime) is not PrimordialCosmologyRuntime:

            raise TypeError(
                "Particle formation requires "
                "canonical cosmology runtime."
            )

        universe = runtime._universe

        tick = runtime._verify_binding()

        if tick != runtime.state.physical_tick:

            raise RuntimeError(
                "Cosmology is not synchronized."
            )

        if hasattr(universe, _OWNER_KEY):

            owner = getattr(
                universe,
                _OWNER_KEY,
            )

            if (
                type(owner) is not cls
                or owner._runtime is not runtime
                or owner._active_conditions is not None
            ):

                raise RuntimeError(
                    "Invalid existing particle owner."
                )

            owner._binding()

            if owner.temperature_threshold != threshold:

                raise ValueError(
                    "Particle formation threshold "
                    "cannot be replaced."
                )

            return owner

        if tick != 0:

            raise RuntimeError(
                "Particle owner must attach "
                "at physical zero."
            )

        history = universe.world.get(
            "cosmic_history"
        )

        if (
            not isinstance(history, list)
            or "particles" in universe.world
            or any(
                event.name == "particles_formed"
                for event in history
            )
        ):

            raise RuntimeError(
                "Existing particle publication "
                "cannot be adopted."
            )

        owner = cls(
            universe,
            runtime,
            threshold,
        )

        setattr(
            universe,
            _OWNER_KEY,
            owner,
        )

        return owner

    def _binding(self):

        universe = self._universe

        runtime = self._runtime

        if (
            getattr(
                universe,
                _OWNER_KEY,
                None,
            ) is not self
            or getattr(
                universe,
                "primordial_cosmology",
                None,
            ) is not runtime
            or runtime._universe is not universe
            or self._process.universe is not universe
        ):

            raise RuntimeError(
                "Canonical particle ownership changed."
            )

        tick = runtime._verify_binding()

        state = runtime.state

        if tick != state.physical_tick:

            raise RuntimeError(
                "Cosmology is not synchronized."
            )

        return state

    def _authorize(self, process):


        from genesis.primordial_evolution_access import (
            require_post_access,
        )

        require_post_access(self._universe, 'particles')

        if (
            process is not self._process
            or self._active_conditions is None
            or self._record is not None
        ):

            raise RuntimeError(
                "Particle formation requires "
                "the canonical active owner."
            )

        conditions = self._binding()

        if (
            conditions is not self._active_conditions
            or conditions.physical_tick <= 0
            or conditions.temperature_ratio
            > self._threshold
        ):

            raise RuntimeError(
                "Particle formation conditions "
                "are not satisfied."
            )

    def _publish_formation_record(
        self,
        process,
        result,
        event,
    ):

        """Publish the causal record inside particle rollback."""

        self._authorize(process)

        if not process._formation_in_progress:

            raise RuntimeError(
                "Particle record requires an active transaction."
            )

        world = self._universe.world

        history = world.get("cosmic_history")

        if (
            not isinstance(result, ParticleFormationResult)
            or result is not process.result
            or world.get("particles") is not process.public_state
            or not isinstance(history, list)
            or not history
            or history[-1] is not event
            or not isinstance(event, CosmicHistoryEvent)
            or event.name != "particles_formed"
            or sum(
                item.name == "particles_formed"
                for item in history
            ) != 1
        ):

            raise RuntimeError(
                "Invalid particle publication for causal record."
            )

        conditions = self._active_conditions

        candidate = PrimordialParticleFormationRecord(
            conditions=conditions,
            result=result,
            event=event,
        )

        self._authorize(process)

        if (
            not isinstance(
                candidate,
                PrimordialParticleFormationRecord,
            )
            or candidate.conditions is not conditions
            or candidate.result is not result
            or candidate.event is not event
            or not process._formation_in_progress
            or process.result is not result
            or self._universe.world is not world
            or world.get("particles") is not process.public_state
            or world.get("cosmic_history") is not history
            or not history
            or history[-1] is not event
        ):

            raise RuntimeError(
                "Invalid canonical particle record candidate."
            )

        self._record = candidate

    def form_if_ready(self):


        from genesis.primordial_evolution_access import (
            require_post_access,
        )

        require_post_access(self._universe, 'particles')

        if self._active_conditions is not None:

            raise RuntimeError(
                "Particle formation already in progress."
            )

        state = self._binding()

        process = self._process

        world = self._universe.world

        history = world.get("cosmic_history")

        if not isinstance(history, list):

            raise RuntimeError(
                "Canonical cosmic history is missing."
            )

        if self._record is not None:

            record = self._record

            if (
                process.result is not record.result
                or world.get("particles")
                is not process.public_state
                or record.physical_tick
                > state.physical_tick
                or sum(
                    event is record.event
                    for event in history
                ) != 1
                or sum(
                    event.name == "particles_formed"
                    for event in history
                ) != 1
            ):

                raise RuntimeError(
                    "Completed particle publication "
                    "is not current."
                )

            return record.result

        if (
            process.result is not None
            or "particles" in world
            or any(
                event.name == "particles_formed"
                for event in history
            )
            or process.elementary_particles
            or process.composite_particles
            or process.fields
            or process.interactions
        ):

            raise RuntimeError(
                "Unowned particle formation state exists."
            )

        if (
            state.physical_tick == 0
            or state.temperature_ratio > self._threshold
        ):

            return None

        self._active_conditions = state

        try:

            # The existing particle transaction performs
            # rollback before the quantum error boundary
            # publishes its failure diagnostic.

            result = process.form_particles()

            if not isinstance(
                result,
                ParticleFormationResult,
            ):

                if getattr(
                    result,
                    "type",
                    None,
                ) != "quantum_error":

                    raise RuntimeError(
                        "Unexpected particle result."
                    )

                return result

            # The particle transaction now publishes both
            # the result and its causal record before returning.
            # No record construction is performed after commit.

            return result

        finally:

            self._active_conditions = None


def require_particle_formation_access(process):

    universe = process.universe

    owner = getattr(
        universe,
        _OWNER_KEY,
        None,
    )

    if type(owner) is not PrimordialParticleFormation:

        raise RuntimeError(
            "Particle formation in a cosmology world "
            "requires a canonical particle owner."
        )

    if owner._universe is not universe:

        raise RuntimeError(
            "Foreign particle formation owner."
        )

    owner._authorize(process)
