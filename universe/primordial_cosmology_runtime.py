"""Canonical ownership of normalized cosmological states.

Attachment requires a verified managed physical origin
at physical coordinate zero.

Synchronization consumes one completed physical clock
increment. This explicit boundary does not advance clocks
and does not automatically integrate with the scheduler.

Rollback covers the cosmological publication itself,
not an already completed universe reference step.
"""

from genesis.physical_continuation import (
    require_day0_continuation,
)

from universe.physical_origin_transaction import (
    PhysicalOriginReceipt,
)

from universe.physics_state import (
    UniverseTimeState,
)

from universe.spacetime import (
    UniverseSpacetimeState,
)

from universe.primordial_cosmology_state import (
    PrimordialCosmologyState,
)

from universe.radiation_expansion_policy import (
    RadiationExpansionPolicy,
)


_STATE_KEY = "primordial_cosmology"


def _physical_binding(universe):

    if getattr(
        universe,
        "_reference_tick_in_progress",
        False,
    ):

        raise RuntimeError(
            "Cosmology requires a completed "
            "reference boundary."
        )

    if getattr(
        universe,
        "_g01_physical_origin_in_progress",
        False,
    ):

        raise RuntimeError(
            "Physical origin is in progress."
        )

    receipt = getattr(
        universe,
        "physical_origin_receipt",
        None,
    )

    if (
        not universe.physical_universe_started
        or not isinstance(
            receipt,
            PhysicalOriginReceipt,
        )
    ):

        raise RuntimeError(
            "Cosmology requires a verified managed "
            "physical origin."
        )

    require_day0_continuation(
        universe,
        "Invalid managed physical origin ownership.",
    )

    spacetime = universe.spacetime

    time = universe.physics.get("time")

    if (
        not isinstance(
            spacetime,
            UniverseSpacetimeState,
        )
        or not isinstance(
            time,
            UniverseTimeState,
        )
    ):

        raise RuntimeError(
            "Canonical physical clocks are missing."
        )

    tick = time.tick

    axis_tick = spacetime.time_axis.tick

    if (
        type(tick) is not int
        or type(axis_tick) is not int
        or tick < 0
        or tick != axis_tick
    ):

        raise RuntimeError(
            "Canonical physical clocks disagree."
        )

    return receipt, spacetime, time, tick


class PrimordialCosmologyRuntime:

    __slots__ = (
        "_universe",
        "_world",
        "_receipt",
        "_spacetime",
        "_time",
        "_time_axis",
        "_policy",
        "_state",
        "_in_progress",
    )

    def __init__(
        self,
        universe,
        policy,
        receipt,
        spacetime,
        time,
    ):

        self._universe = universe

        self._world = universe.world

        self._receipt = receipt

        self._spacetime = spacetime

        self._time = time

        self._time_axis = spacetime.time_axis

        self._policy = policy

        self._state = (
            PrimordialCosmologyState.initial(
                receipt
            )
        )

        self._in_progress = False

    @property
    def state(self):

        return self._state

    @property
    def policy(self):

        return self._policy

    @classmethod
    def attach(cls, universe, policy):

        if not isinstance(
            policy,
            RadiationExpansionPolicy,
        ):

            raise TypeError(
                "Cosmology requires "
                "RadiationExpansionPolicy."
            )

        receipt, spacetime, time, tick = (
            _physical_binding(universe)
        )

        if hasattr(universe, _STATE_KEY):

            existing = getattr(
                universe,
                _STATE_KEY,
            )

            if (
                type(existing) is not cls
                or existing._universe is not universe
                or existing._in_progress
            ):

                raise RuntimeError(
                    "Invalid existing cosmology owner."
                )

            existing._verify_binding()

            if existing.policy != policy:

                raise ValueError(
                    "Cosmological policy cannot be replaced."
                )

            return existing

        if _STATE_KEY in universe.world:

            raise RuntimeError(
                "Unowned cosmology publication exists."
            )

        if tick != 0:

            raise RuntimeError(
                "Cosmology must attach at physical zero."
            )

        from universe.physical_epoch_boundary import (
            require_clear_primordial_epoch,
        )

        require_clear_primordial_epoch(universe)

        owner = cls(
            universe,
            policy,
            receipt,
            spacetime,
            time,
        )

        world = universe.world

        owner._in_progress = True

        try:

            setattr(
                universe,
                _STATE_KEY,
                owner,
            )

            owner._publish_state(
                owner.state
            )

            if owner._verify_binding() != 0:

                raise RuntimeError(
                    "Physical coordinate changed "
                    "during cosmology attachment."
                )

            return owner

        except BaseException:

            world.pop(
                _STATE_KEY,
                None,
            )

            if hasattr(
                universe,
                _STATE_KEY,
            ):

                delattr(
                    universe,
                    _STATE_KEY,
                )

            raise

        finally:

            owner._in_progress = False

    def _verify_binding(self):

        universe = self._universe

        receipt, spacetime, time, tick = (
            _physical_binding(universe)
        )

        if (
            getattr(
                universe,
                _STATE_KEY,
                None,
            ) is not self
            or universe.world is not self._world
            or receipt is not self._receipt
            or spacetime is not self._spacetime
            or time is not self._time
            or spacetime.time_axis is not self._time_axis
        ):

            raise RuntimeError(
                "Canonical cosmology ownership changed."
            )

        state = self._state

        if (
            not isinstance(
                state,
                PrimordialCosmologyState,
            )
            or state.origin_receipt is not receipt
            or self._world.get(_STATE_KEY) is not state
        ):

            raise RuntimeError(
                "Canonical cosmology publication changed."
            )

        return tick

    def _publish_state(self, state):

        self._world[_STATE_KEY] = state

        self._state = state

    def synchronize(self):
        """Consume exactly one physical clock increment.

        Calling twice at the same coordinate returns
        the existing object. Skipped coordinates and
        clock divergence are rejected rather than
        silently reconstructed.
        """

        from genesis.primordial_evolution_access import (
            require_post_access,
        )

        require_post_access(self._universe, 'cosmology')


        if self._in_progress:

            raise RuntimeError(
                "Cosmology synchronization "
                "already in progress."
            )

        tick = self._verify_binding()

        before = self._state

        if tick == before.physical_tick:

            return before

        if tick != before.physical_tick + 1:

            raise RuntimeError(
                "Cosmology requires exactly one "
                "physical clock increment."
            )

        self._in_progress = True

        try:

            candidate = self._policy.advance(
                before
            )

            if (
                not isinstance(
                    candidate,
                    PrimordialCosmologyState,
                )
                or candidate.physical_tick != tick
                or candidate.origin_receipt
                is not self._receipt
            ):

                raise RuntimeError(
                    "Invalid cosmological transition."
                )

            if self._verify_binding() != tick:

                raise RuntimeError(
                    "Physical coordinate changed "
                    "during cosmological calculation."
                )

            self._publish_state(
                candidate
            )

            if (
                self._verify_binding() != tick
                or self._state is not candidate
            ):

                raise RuntimeError(
                    "Incomplete cosmology publication."
                )

            return candidate

        except BaseException:

            self._state = before

            self._world[_STATE_KEY] = before

            raise

        finally:

            self._in_progress = False
