"""Single-threaded automatic evolution access boundary.

Manual and legacy worlds retain their original APIs.

The authority is an internal runtime protocol, not a
security boundary against arbitrary Python reflection
or direct modification of private fields.
"""


def _authority(universe, phase):

    owner = getattr(
        universe,
        "_g02_automatic_evolution",
        None,
    )

    if owner is None:

        return None

    owner._verify_ownership()

    session = owner.session

    if (
        session.failure is not None
        or session.runtime.failed_reference_tick
        is not None
    ):

        raise RuntimeError(
            "Automatic evolution stopped after failure."
        )

    if (
        not session._stepping
        or getattr(
            session,
            "_g02_evolution_stage",
            None,
        ) != phase
    ):

        raise RuntimeError(
            "Automatic evolution requires authorized "
            + phase
            + " phase."
        )

    return owner


def require_reference_access(universe):

    owner = _authority(
        universe, "reference"
    )

    if owner is None:

        return

    if (
        universe._local_time_schedule is None
        or universe._reference_tick_in_progress
    ):

        raise RuntimeError(
            "Automatic evolution requires an idle "
            "reference scheduler."
        )

    expected = (
        owner.origin_reference_tick
        + owner.cosmology.state.physical_tick
    )

    if owner.session.reference_tick != expected:

        raise RuntimeError(
            "Automatic evolution reference offset changed."
        )


def require_physical_clock_access(universe):

    owner = _authority(
        universe, "reference"
    )

    if owner is None:

        return

    previous = owner.cosmology.state

    if (
        not universe._reference_tick_in_progress
        or owner.session.reference_tick
        != owner.origin_reference_tick
        + previous.physical_tick + 1
        or universe.physics["time"]
        is not owner.cosmology._time
        or universe.spacetime
        is not owner.cosmology._spacetime
        or universe.spacetime.time_axis
        is not owner.cosmology._time_axis
        or universe.physics["time"].tick
        != previous.physical_tick
        or universe.spacetime.time_axis.tick
        != previous.physical_tick
    ):

        raise RuntimeError(
            "Automatic evolution physical clock "
            "advance is not authorized."
        )


def require_post_access(universe, phase):

    owner = _authority(
        universe, phase
    )

    if owner is None:

        return

    physical = universe.physics["time"].tick

    if (
        universe._reference_tick_in_progress
        or physical != universe.spacetime.time_axis.tick
        or physical
        != owner.session.reference_tick
        - owner.origin_reference_tick
    ):

        raise RuntimeError(
            "Automatic evolution completed "
            "reference offset changed."
        )
