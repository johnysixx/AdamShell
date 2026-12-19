"""Canonical spatial matter owner at completed nuclear boundaries.

The session remains the sole physical clock authority.
Automatic session integration is deliberately separate.
"""

from genesis.automatic_nuclear_evolution import AutomaticNuclearEvolution
from universe.current_atomic_matter import (
    read_current_atomic_matter,
    read_post_nuclear_atomic_matter,
)
from universe.spatial_matter_state import SpatialMatterPartition
from universe.spatial_matter_distribution import distribute_spatial_matter
from universe.spatial_decay_allocation import advance_spatial_decay
from universe.expanding_spatial_geometry import ExpandingSpatialGeometry
from universe.spatial_matter_density import SpatialMatterDensity
from universe.spatial_cloud_detection import CosmicCloudDetectionPolicy
from universe.spatial_cloud_collapse import CloudCollapsePolicy
from universe.spatial_collapse_publication import (
    CloudCollapseSnapshot, build_cloud_collapse,
)
from universe.spatial_cloud_history import (
    CloudHistoryFrame, initial_cloud_events, verify_cloud_history,
)
from universe.spatial_cloud_lifecycle import (
    CloudLifecycleState, initialize_cloud_lifecycle,
)
from universe.spatial_cloud_topology import (
    CloudTopologyTransition, advance_cloud_topology,
)
from universe.spatial_matter_transport import (
    MatterTransportPolicy, validate_transport_decision,
)


_OWNER = "_g04_canonical_spatial_matter"
_KEY = "spatial_matter"
_CLOUD_KEY = "spatial_clouds"
_CLOUD_HISTORY_KEY = "spatial_cloud_history"
_COLLAPSE_KEY = "spatial_cloud_collapse"


def _normalize_layout(layout):
    if type(layout) is not tuple:
        raise TypeError("Immutable spatial layout required.")

    if not layout:
        raise ValueError("Empty spatial layout.")

    addresses = set()

    for entry in layout:
        if type(entry) is not tuple or len(entry) != 2:
            raise TypeError("Address and weight required.")

        address, weight = entry

        if (
            type(address) is not tuple
            or len(address) != 3
            or any(type(x) is not int for x in address)
            or type(weight) is not int
        ):
            raise TypeError("Invalid spatial layout entry.")

        if weight <= 0 or address in addresses:
            raise ValueError("Invalid weight or duplicate address.")

        addresses.add(address)

    return tuple(sorted(layout))


class CanonicalSpatialMatter:
    __slots__ = (
        "_session", "_universe", "_nuclear", "_world",
        "_layout", "_state", "_last_tick", "_busy",
        "_transport_policy", "_cloud_policy", "_cloud_state",
        "_cloud_history", "_collapse_policy", "_collapse_state",
    )

    @classmethod
    def attach(cls, session, *, layout):
        layout = _normalize_layout(layout)
        universe = session.universe
        nuclear = session.automatic_nuclear_evolution

        if type(nuclear) is not AutomaticNuclearEvolution:
            raise RuntimeError("Canonical nuclear owner required.")

        if nuclear._verify_ownership() is not universe:
            raise RuntimeError("Foreign nuclear owner.")

        if (
            session._stepping
            or universe._reference_tick_in_progress
            or nuclear._in_progress
        ):
            raise RuntimeError("Spatial attachment requires idle session.")

        existing = getattr(session, _OWNER, None)

        if existing is not None:
            if type(existing) is not cls:
                raise RuntimeError("Invalid spatial owner.")

            existing.read()

            if existing._layout != layout:
                raise ValueError("Spatial layout cannot be replaced.")

            return existing

        if (
            hasattr(session, _OWNER)
            or hasattr(universe, _OWNER)
            or _KEY in universe.world
        ):
            raise RuntimeError("Unexpected spatial ownership or projection.")

        conditions = nuclear.before_step()

        if conditions.physical_tick != 0:
            raise RuntimeError("Spatial owner requires physical zero.")

        owner = cls.__new__(cls)
        owner._session = session
        owner._universe = universe
        owner._nuclear = nuclear
        owner._world = universe.world
        owner._layout = layout
        owner._state = None
        owner._last_tick = 0
        owner._busy = False
        owner._transport_policy = None
        owner._cloud_policy = None
        owner._cloud_state = None
        owner._cloud_history = ()
        owner._collapse_policy = None
        owner._collapse_state = None

        try:
            setattr(session, _OWNER, owner)
            setattr(universe, _OWNER, owner)
            owner.read()
            return owner

        except BaseException:
            for target in (session, universe):
                if getattr(target, _OWNER, None) is owner:
                    delattr(target, _OWNER)
            raise

    @property
    def layout(self):
        return self._layout

    @property
    def transport_policy(self):
        return self._transport_policy

    def enable_transport(self, policy):
        if type(policy) is not MatterTransportPolicy:
            raise TypeError("Typed transport policy required.")

        self.read()

        if self._session.automatic_spatial_matter is not self:
            raise RuntimeError("Automatic spatial owner required.")

        if self._transport_policy is not None:
            if self._transport_policy != policy:
                raise ValueError("Transport policy cannot be replaced.")
            return self._transport_policy

        if self._last_tick != 0:
            raise RuntimeError("Transport requires physical zero.")

        self._transport_policy = policy
        return policy

    @property
    def cloud_policy(self):
        return self._cloud_policy

    def enable_clouds(self, policy):
        if type(policy) is not CosmicCloudDetectionPolicy:
            raise TypeError("Typed cloud policy required.")

        self.read()

        if (
            self._session.automatic_spatial_matter is not self
            or self._transport_policy is None
        ):
            raise RuntimeError("Automatic transport required.")

        if self._cloud_policy is not None:
            if self._cloud_policy != policy:
                raise ValueError("Cloud policy cannot be replaced.")
            return self._cloud_policy

        if self._last_tick != 0:
            raise RuntimeError("Cloud activation requires physical zero.")

        self._cloud_policy = policy
        return policy

    def read_clouds(self):
        self.read()
        return self._cloud_state

    def read_cloud_history(self):
        self.read()
        return self._cloud_history

    @property
    def collapse_policy(self):
        return self._collapse_policy

    def enable_collapse(self, policy):
        if type(policy) is not CloudCollapsePolicy:
            raise TypeError("Typed collapse policy required.")

        self.read()

        if self._cloud_policy is None or self._transport_policy is None:
            raise RuntimeError("Automatic clouds required.")

        if policy.gravity_coupling != self._transport_policy.gravity_coupling:
            raise ValueError("Collapse gravity coupling mismatch.")

        if self._collapse_policy is not None:
            if self._collapse_policy != policy:
                raise ValueError("Collapse policy cannot be replaced.")
            return self._collapse_policy

        if self._last_tick != 0:
            raise RuntimeError("Collapse activation requires physical zero.")

        self._collapse_policy = policy
        return policy

    def read_collapse(self):
        self.read()
        return self._collapse_state

    def _check_collapse_state(self, state, history):
        policy = self._collapse_policy

        if policy is not None:
            if (
                type(policy) is not CloudCollapsePolicy
                or self._cloud_policy is None
                or self._transport_policy is None
                or policy.gravity_coupling
                != self._transport_policy.gravity_coupling
                or self._session.automatic_spatial_matter is not self
            ):
                raise RuntimeError("Invalid collapse policy binding.")

        if policy is None or not history:
            if state is not None:
                raise RuntimeError("Unexpected collapse state.")
            return

        if (
            type(state) is not CloudCollapseSnapshot
            or state.policy is not policy
            or state.history is not history
        ):
            raise RuntimeError("Invalid collapse state.")

        state.verify()

    def _check_cloud_state(self, clouds, partition):
        if self._cloud_policy is None or partition is None:
            if clouds is not None:
                raise RuntimeError("Unexpected cloud state.")
            return

        if (
            type(clouds) is not CloudLifecycleState
            or clouds.policy is not self._cloud_policy
            or clouds.density.partition is not partition
            or clouds.density.geometry.reference_cell_edge
            != self._transport_policy.reference_cell_edge
        ):
            raise RuntimeError("Invalid cloud state.")

        clouds.verify()

    def _verify(self):
        session = self._session
        universe = self._universe

        if (
            session.universe is not universe
            or getattr(session, _OWNER, None) is not self
            or getattr(universe, _OWNER, None) is not self
            or session.automatic_nuclear_evolution is not self._nuclear
            or self._nuclear._verify_ownership() is not universe
            or universe.world is not self._world
        ):
            raise RuntimeError("Spatial ownership changed.")

        if self._transport_policy is not None:
            if (
                type(self._transport_policy) is not MatterTransportPolicy
                or self._session.automatic_spatial_matter is not self
            ):
                raise RuntimeError("Invalid transport policy binding.")

        state = self._state

        if state is None:
            if _KEY in self._world:
                raise RuntimeError("Unexpected spatial projection.")
        else:
            if (
                type(state) is not SpatialMatterPartition
                or self._world.get(_KEY) is not state
                or state.physical_tick != self._last_tick
                or tuple(c.address for c in state.cells)
                != tuple(address for address, _ in self._layout)
            ):
                raise RuntimeError("Spatial projection changed.")

            state.verify_conservation()

        if self._cloud_policy is not None:
            if (
                type(self._cloud_policy) is not CosmicCloudDetectionPolicy
                or type(self._transport_policy) is not MatterTransportPolicy
                or self._session.automatic_spatial_matter is not self
            ):
                raise RuntimeError("Invalid cloud policy binding.")

        self._check_cloud_state(self._cloud_state, state)

        if self._cloud_state is None:
            if _CLOUD_KEY in self._world:
                raise RuntimeError("Unexpected cloud projection.")
        elif self._world.get(_CLOUD_KEY) is not self._cloud_state:
            raise RuntimeError("Cloud projection changed.")

        verify_cloud_history(self._cloud_history, self._cloud_state)

        if not self._cloud_history:
            if _CLOUD_HISTORY_KEY in self._world:
                raise RuntimeError("Unexpected cloud history projection.")
        elif self._world.get(_CLOUD_HISTORY_KEY) is not self._cloud_history:
            raise RuntimeError("Cloud history projection changed.")

        self._check_collapse_state(
            self._collapse_state, self._cloud_history
        )

        if self._collapse_state is None:
            if _COLLAPSE_KEY in self._world:
                raise RuntimeError("Unexpected collapse projection.")
        elif self._world.get(_COLLAPSE_KEY) is not self._collapse_state:
            raise RuntimeError("Collapse projection changed.")

        return universe

    def read(self):
        universe = self._verify()

        if self._busy:
            raise RuntimeError("Spatial evolution in progress.")

        current = read_current_atomic_matter(universe)

        if universe.physics["time"].tick != self._last_tick:
            raise RuntimeError("Spatial clock offset changed.")

        if current is None:
            if self._state is not None:
                raise RuntimeError("Spatial matter source disappeared.")
            return None

        if self._state is None:
            raise RuntimeError("Missing canonical spatial population.")

        observed = self._state.matter

        if (
            observed.conditions is not current.conditions
            or observed.recombination_record is not current.recombination_record
            or observed.decay_record is not current.decay_record
        ):
            raise RuntimeError("Spatial matter source changed.")

        return self._state

    def _advance(self):
        universe = self._verify()

        if self._busy:
            raise RuntimeError("Spatial evolution in progress.")

        current = read_post_nuclear_atomic_matter(
            universe, self._nuclear
        )

        tick = universe.physics["time"].tick

        if tick != self._last_tick + 1:
            raise RuntimeError("Spatial evolution requires one physical tick.")

        prior = self._state
        prior_cloud = self._cloud_state
        prior_history = self._cloud_history
        prior_collapse = self._collapse_state
        previous_tick = self._last_tick
        self._busy = True

        try:
            if current is None:
                if prior is not None:
                    raise RuntimeError("Spatial matter source disappeared.")
                candidate = None
            elif prior is None:
                candidate = distribute_spatial_matter(
                    current, self._layout
                )
            else:
                candidate = advance_spatial_decay(prior, current)

                if self._transport_policy is not None:
                    decision = self._transport_policy.evaluate(candidate)
                    candidate = validate_transport_decision(
                        candidate, decision, self._transport_policy
                    )

            self._verify()

            if current is None:
                if candidate is not None:
                    raise RuntimeError("Invalid spatial candidate.")
            else:
                if (
                    type(candidate) is not SpatialMatterPartition
                    or candidate.matter is not current
                    or candidate.physical_tick != tick
                    or tuple(c.address for c in candidate.cells)
                    != tuple(address for address, _ in self._layout)
                ):
                    raise RuntimeError("Invalid spatial candidate.")

                candidate.verify_conservation()

            cloud_candidate = None
            cloud_events = ()

            if self._cloud_policy is not None and candidate is not None:
                geometry = ExpandingSpatialGeometry(
                    candidate,
                    self._transport_policy.reference_cell_edge,
                )
                density = SpatialMatterDensity(geometry)

                if prior_cloud is None:
                    cloud_candidate = initialize_cloud_lifecycle(
                        density, self._cloud_policy
                    )
                    cloud_events = initial_cloud_events(cloud_candidate)
                else:
                    transition = advance_cloud_topology(
                        prior_cloud, density
                    )

                    if (
                        type(transition) is not CloudTopologyTransition
                        or transition.before is not prior_cloud
                    ):
                        raise RuntimeError("Invalid cloud transition.")

                    cloud_candidate = transition.after
                    cloud_events = transition.events

            self._check_cloud_state(cloud_candidate, candidate)

            history_candidate = prior_history

            if cloud_candidate is not None:
                history_candidate += (
                    CloudHistoryFrame(cloud_candidate, cloud_events),
                )

            verify_cloud_history(history_candidate, cloud_candidate)

            collapse_candidate = None

            if self._collapse_policy is not None and history_candidate:
                collapse_candidate = build_cloud_collapse(
                    history_candidate, self._collapse_policy
                )

            self._check_collapse_state(
                collapse_candidate, history_candidate
            )
            self._verify()

            if candidate is not None:
                self._world[_KEY] = candidate

            if cloud_candidate is not None:
                self._world[_CLOUD_KEY] = cloud_candidate

            if history_candidate:
                self._world[_CLOUD_HISTORY_KEY] = history_candidate

            if collapse_candidate is not None:
                self._world[_COLLAPSE_KEY] = collapse_candidate

            self._collapse_state = collapse_candidate
            self._cloud_history = history_candidate
            self._cloud_state = cloud_candidate
            self._state = candidate
            self._last_tick = tick

            self._verify()
            return candidate

        except BaseException:
            self._state = prior
            self._last_tick = previous_tick

            if prior is None:
                self._world.pop(_KEY, None)
            else:
                self._world[_KEY] = prior

            self._collapse_state = prior_collapse

            if prior_collapse is None:
                self._world.pop(_COLLAPSE_KEY, None)
            else:
                self._world[_COLLAPSE_KEY] = prior_collapse

            self._cloud_history = prior_history

            if prior_history:
                self._world[_CLOUD_HISTORY_KEY] = prior_history
            else:
                self._world.pop(_CLOUD_HISTORY_KEY, None)

            self._cloud_state = prior_cloud

            if prior_cloud is None:
                self._world.pop(_CLOUD_KEY, None)
            else:
                self._world[_CLOUD_KEY] = prior_cloud

            raise

        finally:
            self._busy = False
