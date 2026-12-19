"""Read-only view of current managed atomic matter.

Historical recombination populations remain immutable.
The latest verified decay population takes precedence.
"""

from dataclasses import dataclass

from genesis.automatic_nuclear_evolution import AutomaticNuclearEvolution
from genesis.automatic_recombination import (
    RecombinationPublicationRecord,
    verified_recombination,
)
from genesis.automatic_neutron_decay import (
    NeutronDecayPublication,
    verified_neutron_decay,
)
from universe.primordial_cosmology_state import PrimordialCosmologyState
from universe.primordial_charge_balance import PrimordialChargeBalance
from universe.free_neutron_decay import FreeNeutronDecayState


@dataclass(frozen=True, slots=True, eq=False)
class CurrentAtomicMatter:
    conditions: PrimordialCosmologyState
    recombination_record: RecombinationPublicationRecord
    decay_record: NeutronDecayPublication | None = None

    def __post_init__(self):
        if type(self.conditions) is not PrimordialCosmologyState:
            raise TypeError("Typed cosmological conditions required.")

        record = self.recombination_record

        if type(record) is not RecombinationPublicationRecord:
            raise TypeError("Typed recombination record required.")

        if type(record.state) is not PrimordialChargeBalance:
            raise TypeError("Typed recombination population required.")

        if (
            record.origin_receipt is not self.conditions.origin_receipt
            or record.physical_tick > self.physical_tick
        ):
            raise ValueError("Invalid matter observation origin or time.")

        if self.decay_record is not None:
            decay = self.decay_record

            if type(decay) is not NeutronDecayPublication:
                raise TypeError("Typed decay record required.")

            if (
                type(decay.state) is not FreeNeutronDecayState
                or decay.state.recombination_record is not record
                or decay.physical_tick < record.physical_tick
                or decay.physical_tick > self.physical_tick
                or decay.decision.conditions.origin_receipt
                is not self.conditions.origin_receipt
            ):
                raise ValueError("Foreign or invalid decay source.")

        self.verify_conservation()

    @property
    def physical_tick(self):
        return self.conditions.physical_tick

    @property
    def origin_receipt(self):
        return self.conditions.origin_receipt

    @property
    def state(self):
        if self.decay_record is not None:
            return self.decay_record.state
        return self.recombination_record.state

    @property
    def total_protons(self):
        if self.decay_record is not None:
            return self.state.total_protons
        return self.state.isotopes.total_protons

    @property
    def total_neutrons(self):
        if self.decay_record is not None:
            return self.state.total_neutrons
        return self.state.isotopes.total_neutrons

    @property
    def total_electrons(self):
        return self.state.total_electrons

    @property
    def total_nucleons(self):
        return self.state.total_nucleons

    @property
    def free_protons(self):
        return self.state.free_protons

    @property
    def free_neutrons(self):
        return self.state.free_neutrons

    @property
    def free_electrons(self):
        return self.state.free_electrons

    @property
    def bound_electrons(self):
        return self.state.bound_electrons

    @property
    def total_atoms(self):
        return self.state.total_atoms

    @property
    def produced_antineutrinos(self):
        if self.decay_record is None:
            return 0
        return self.state.produced_antineutrinos

    @property
    def net_charge_units(self):
        return self.state.net_charge_units

    def atom_count_for(self, name):
        return self.recombination_record.state.atom_count_for(name)

    def verify_conservation(self):
        self.state.verify_conservation()

        if (
            self.total_protons + self.total_neutrons != self.total_nucleons
            or self.total_protons - self.total_electrons != self.net_charge_units
            or self.free_electrons + self.bound_electrons != self.total_electrons
        ):
            raise RuntimeError("Current matter conservation violation.")


def read_current_atomic_matter(universe):
    """Observe current matter through the healthy idle runtime.

    None means that canonical neutral atoms have not formed.
    Returned views are snapshots, not live mutable handles.
    """

    automatic = getattr(
        universe, "_g03_automatic_nuclear_evolution", None
    )

    if type(automatic) is not AutomaticNuclearEvolution:
        raise RuntimeError("Canonical automatic owner required.")

    if automatic._verify_ownership() is not universe:
        raise RuntimeError("Foreign automatic owner.")

    if (
        automatic._session._stepping
        or automatic._in_progress
        or universe._reference_tick_in_progress
    ):
        raise RuntimeError("Matter observation requires an idle session.")

    return _read_verified_matter(universe, automatic)


def _require_completed_nuclear_access(universe, automatic):
    from genesis.primordial_evolution_access import require_post_access

    if type(automatic) is not AutomaticNuclearEvolution:
        raise RuntimeError("Canonical automatic owner required.")

    if automatic._verify_ownership() is not universe:
        raise RuntimeError("Foreign automatic owner.")

    require_post_access(universe, "nuclear")

    if automatic._in_progress:
        raise RuntimeError("Nuclear evolution is still in progress.")

    if universe._reference_tick_in_progress:
        raise RuntimeError("Reference tick is still in progress.")


def read_post_nuclear_atomic_matter(universe, automatic):
    """Internal observation after completed nuclear evolution.

    The live nuclear phase and current clock binding are required.
    No publication, mutation or independent clock is authorized.
    """

    _require_completed_nuclear_access(universe, automatic)

    result = _read_verified_matter(universe, automatic)

    _require_completed_nuclear_access(universe, automatic)

    return result


def _read_verified_matter(universe, automatic):
    conditions = automatic.before_step()
    recombination = verified_recombination(universe)
    decay, _ = verified_neutron_decay(universe)

    if recombination is None:
        if decay is not None:
            raise RuntimeError("Decay without recombination.")
        return None

    if automatic.neutron_decay is not None and decay is None:
        raise RuntimeError("Missing canonical decay population.")

    result = CurrentAtomicMatter(
        conditions=conditions,
        recombination_record=recombination,
        decay_record=decay,
    )

    if (
        automatic.before_step() is not conditions
        or verified_recombination(universe) is not recombination
        or verified_neutron_decay(universe)[0] is not decay
    ):
        raise RuntimeError("Matter changed during observation.")

    return result
