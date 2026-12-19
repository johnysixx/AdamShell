"""Immutable history of canonical spatial cloud observations.

History retains references to immutable spatial snapshots.
It is not a second matter inventory or independent clock.
"""

from dataclasses import dataclass

from universe.spatial_cloud_lifecycle import (
    CloudLifecycleState, initialize_cloud_lifecycle,
)
from universe.spatial_cloud_topology import (
    CloudTopologyEvent, advance_cloud_topology,
)


@dataclass(frozen=True, slots=True, eq=False)
class CloudHistoryFrame:
    state: CloudLifecycleState
    events: tuple

    @property
    def physical_tick(self):
        return self.state.physical_tick


def initial_cloud_events(state):
    return tuple(
        CloudTopologyEvent("birth", (), (cloud.cloud_id,))
        for cloud in state.active
    )


def _identity_signature(state):
    return (
        tuple(
            (c.cloud_id, c.birth_tick, c.addresses)
            for c in state.active
        ),
        state.next_cloud_id,
        state.created_ids,
        state.retired_ids,
    )


def _verify_event(event):
    if (
        type(event) is not CloudTopologyEvent
        or type(event.kind) is not str
    ):
        raise RuntimeError("Invalid cloud history event.")

    for ids in (event.previous_ids, event.current_ids):
        if type(ids) is not tuple or any(
            type(i) is not int or i <= 0 for i in ids
        ):
            raise RuntimeError("Invalid cloud history event.")


def verify_cloud_history(history, current):
    if type(history) is not tuple:
        raise RuntimeError("Invalid cloud history.")

    if current is None:
        if history:
            raise RuntimeError("Unexpected cloud history.")
        return

    if (
        not history
        or type(history[-1]) is not CloudHistoryFrame
        or history[-1].state is not current
    ):
        raise RuntimeError("Cloud history head mismatch.")

    previous = None

    for frame in history:
        if (
            type(frame) is not CloudHistoryFrame
            or type(frame.state) is not CloudLifecycleState
            or type(frame.events) is not tuple
        ):
            raise RuntimeError("Invalid cloud history frame.")

        state = frame.state
        state.verify()

        if state.policy is not current.policy:
            raise RuntimeError("Cloud history policy mismatch.")

        if previous is None:
            origin = state.density.partition.matter.recombination_record

            if state.physical_tick != origin.physical_tick:
                raise RuntimeError("Cloud history origin mismatch.")

            expected = initialize_cloud_lifecycle(
                state.density, state.policy
            )
            events = initial_cloud_events(expected)
        else:
            transition = advance_cloud_topology(
                previous, state.density
            )
            expected = transition.after
            events = transition.events

        if _identity_signature(state) != _identity_signature(expected):
            raise RuntimeError("Cloud history identity mismatch.")

        for event in frame.events:
            _verify_event(event)

        if frame.events != events:
            raise RuntimeError("Cloud history event mismatch.")

        previous = state
