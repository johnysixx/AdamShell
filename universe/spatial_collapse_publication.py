"""Canonical observations of modeled collapse eligibility.

No independent matter inventory, collapse execution or star creation.
"""

from dataclasses import dataclass

from universe.spatial_cloud_history import (
    CloudHistoryFrame, verify_cloud_history,
)
from universe.spatial_cloud_collapse import (
    CloudCollapsePolicy, CloudCollapseAssessment,
    assess_cloud_collapse,
)


def _check_inputs(history, policy):
    if type(policy) is not CloudCollapsePolicy:
        raise TypeError("Typed collapse policy required.")

    if (
        type(history) is not tuple
        or not history
        or type(history[-1]) is not CloudHistoryFrame
    ):
        raise RuntimeError("Collapse requires cloud history.")

    verify_cloud_history(history, history[-1].state)


@dataclass(frozen=True, slots=True, eq=False)
class CloudCollapseSnapshot:
    history: tuple
    policy: CloudCollapsePolicy
    assessments: tuple

    @property
    def clouds(self):
        return self.history[-1].state

    @property
    def physical_tick(self):
        return self.clouds.physical_tick

    @property
    def origin_receipt(self):
        return self.clouds.origin_receipt

    @property
    def eligible_ids(self):
        return tuple(sorted(
            item.cloud.cloud_id
            for item in self.assessments
            if item.eligible
        ))

    def verify(self):
        _check_inputs(self.history, self.policy)

        active = self.clouds.active

        if (
            type(self.assessments) is not tuple
            or len(self.assessments) != len(active)
        ):
            raise RuntimeError("Collapse assessment mismatch.")

        for cloud, item in zip(active, self.assessments):
            expected = assess_cloud_collapse(
                self.history, cloud.cloud_id, self.policy
            )

            if (
                type(item) is not CloudCollapseAssessment
                or item.cloud is not cloud
                or item.policy is not self.policy
                or type(item.qualifying_ticks) is not int
                or type(item.reason) is not str
                or item.qualifying_ticks != expected.qualifying_ticks
                or item.reason != expected.reason
            ):
                raise RuntimeError("Collapse assessment mismatch.")


def build_cloud_collapse(history, policy):
    _check_inputs(history, policy)

    assessments = tuple(
        assess_cloud_collapse(history, cloud.cloud_id, policy)
        for cloud in history[-1].state.active
    )

    return CloudCollapseSnapshot(history, policy, assessments)
