"""Conservative eligibility for modeled gravitational collapse.

No collapse execution, heating, energy conversion or star creation.
"""

from dataclasses import dataclass
from math import isfinite

from universe.spatial_cloud_lifecycle import CloudIdentity
from universe.spatial_cloud_history import (
    CloudHistoryFrame, verify_cloud_history,
)
from universe.spatial_cloud_stability import (
    CloudStabilityObservation, CloudStabilityRegime,
)
from universe.spatial_cloud_contraction import (
    CloudContractionObservation, CloudContractionRegime,
)


@dataclass(frozen=True, slots=True)
class CloudCollapsePolicy:
    gravity_coupling: float
    thermal_coefficient: float
    minimum_nucleons: int
    minimum_consecutive_ticks: int

    def __post_init__(self):
        for name in ("gravity_coupling", "thermal_coefficient"):
            value = getattr(self, name)

            if type(value) not in (int, float):
                raise TypeError("Numeric collapse coefficient required.")

            try:
                value = float(value)
            except OverflowError as error:
                raise ValueError("Invalid collapse coefficient.") from error

            if not isfinite(value) or value < 0:
                raise ValueError("Invalid collapse coefficient.")

            object.__setattr__(self, name, value)

        if (
            type(self.minimum_nucleons) is not int
            or self.minimum_nucleons <= 0
        ):
            raise ValueError("Positive nucleon threshold required.")

        if (
            type(self.minimum_consecutive_ticks) is not int
            or self.minimum_consecutive_ticks < 2
        ):
            raise ValueError("At least two consecutive ticks required.")


@dataclass(frozen=True, slots=True, eq=False)
class CloudCollapseAssessment:
    cloud: CloudIdentity
    policy: CloudCollapsePolicy
    qualifying_ticks: int
    reason: str

    @property
    def physical_tick(self):
        return self.cloud.physical_tick

    @property
    def eligible(self):
        return (
            self.qualifying_ticks
            >= self.policy.minimum_consecutive_ticks
        )

    @property
    def regime(self):
        if self.eligible:
            return "collapse_candidate"
        if self.qualifying_ticks:
            return "tracking"
        return "not_qualified"


def _cloud(frame, cloud_id):
    return next(
        (c for c in frame.state.active if c.cloud_id == cloud_id),
        None,
    )


def _stability(cloud, policy):
    return CloudStabilityObservation(
        cloud.candidate,
        policy.gravity_coupling,
        policy.thermal_coefficient,
    )


def _interval(before, after, policy):
    if before is None:
        return "new_identity"

    first = _stability(before, policy)
    latest = _stability(after, policy)

    if not first.spatially_resolved or not latest.spatially_resolved:
        return "unresolved"

    if before.addresses != after.addresses:
        return "boundary_changed"

    if min(
        before.population.total_nucleons,
        after.population.total_nucleons,
    ) < policy.minimum_nucleons:
        return "below_minimum"

    observation = CloudContractionObservation(before, after)

    if observation.nucleon_delta != 0:
        return "mass_changed"

    if any(
        item.regime is not CloudStabilityRegime.GRAVITY_DOMINANT
        for item in (first, latest)
    ):
        return "gravity_not_dominant"

    if observation.regime is not CloudContractionRegime.CONTRACTING:
        return "not_contracting"

    return "qualifying"


def assess_cloud_collapse(history, cloud_id, policy):
    if type(policy) is not CloudCollapsePolicy:
        raise TypeError("Typed collapse policy required.")

    if type(cloud_id) is not int or cloud_id <= 0:
        raise ValueError("Positive integer cloud identity required.")

    if type(history) is not tuple:
        raise RuntimeError("Invalid cloud history.")

    if not history:
        return None

    if type(history[-1]) is not CloudHistoryFrame:
        raise RuntimeError("Invalid cloud history frame.")

    verify_cloud_history(history, history[-1].state)

    current = _cloud(history[-1], cloud_id)

    if current is None:
        return None

    count = 0
    reason = "new_identity"

    for i in range(len(history)-1, 0, -1):
        after = _cloud(history[i], cloud_id)
        before = _cloud(history[i-1], cloud_id)

        if after is None:
            break

        outcome = _interval(before, after, policy)

        if count == 0:
            reason = outcome

        if outcome != "qualifying":
            break

        count += 1

    return CloudCollapseAssessment(
        current, policy, count, reason
    )
