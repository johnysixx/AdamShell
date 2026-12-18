"""Canonical one-shot primordial recombination.

Neutral atoms are represented by the conserved charge balance.
The atom and balance projections refer to the same object.

Initial nucleon, electron and isotope records remain historical
sources. They are not additional independently counted matter.

This is an explicit normalized model, without calibrated
reaction rates, binding energies or photon production.
"""

from dataclasses import dataclass

from universe.physical_record_state import CosmicHistoryEvent

from universe.primordial_charge_balance import (
    NeutralAtomCounts,
    PrimordialChargeBalance,
)

from universe.primordial_recombination_policy import (
    PrimordialRecombinationPolicy,
    RecombinationDecision,
    RecombinationStatus,
)


_ATOMS = "atoms"

_BALANCE = "primordial_charge_balance"

_EVENT = "primordial_neutral_atoms_formed"


@dataclass(frozen=True, slots=True, eq=False)
class RecombinationPublicationRecord:

    isotope_record: object

    decision: RecombinationDecision

    event: CosmicHistoryEvent

    @property
    def state(self):

        return self.decision.candidate

    @property
    def physical_tick(self):

        return self.decision.physical_tick

    @property
    def origin_receipt(self):

        return self.decision.origin_receipt


class AutomaticRecombination:

    __slots__ = (
        "_automatic",
        "_universe",
        "_world",
        "_policy",
        "_batch",
        "_record",
        "_in_progress",
    )

    def __init__(self, automatic, policy, batch):

        self._automatic = automatic
        self._universe = automatic._session.universe
        self._world = self._universe.world
        self._policy = policy
        self._batch = batch
        self._record = None
        self._in_progress = False

    @property
    def record(self):

        return self._record

    @property
    def policy(self):

        return self._policy

    @property
    def batch(self):

        return self._batch

    @classmethod
    def attach(cls, automatic, *, policy, batch):

        from genesis.automatic_nuclear_evolution import (
            AutomaticNuclearEvolution,
        )

        if (
            cls is not AutomaticRecombination
            or type(automatic) is not AutomaticNuclearEvolution
        ):

            raise TypeError(
                "Canonical automatic nuclear owner required."
            )

        if type(policy) is not PrimordialRecombinationPolicy:

            raise TypeError(
                "Typed recombination policy required."
            )

        if type(batch) is not NeutralAtomCounts:

            raise TypeError(
                "Typed neutral atom allocation required."
            )

        if batch.total_atoms == 0:

            raise ValueError(
                "Recombination allocation cannot be empty."
            )

        universe = automatic._verify_ownership()

        if (
            automatic._session._stepping
            or automatic._in_progress
            or universe._reference_tick_in_progress
        ):

            raise RuntimeError(
                "Recombination requires an idle session."
            )

        conditions = automatic.before_step()

        existing = automatic.recombination

        if existing is not None:

            existing._verify()

            if (
                existing.policy != policy
                or existing.batch != batch
            ):

                raise ValueError(
                    "Recombination configuration cannot be replaced."
                )

            return existing

        if conditions.physical_tick != 0:

            raise RuntimeError(
                "Recombination must be configured at physical zero."
            )

        if automatic.configured_electron_count is None:

            raise RuntimeError(
                "Automatic electrons must be configured first."
            )

        if (
            automatic.catalogue is None
            or automatic.catalogue.isotopes is None
        ):

            raise RuntimeError(
                "Canonical isotopes must be configured first."
            )

        owner = cls(automatic, policy, batch)

        try:

            automatic._recombination = owner

            owner._verify()

            return owner

        except BaseException:

            if automatic._recombination is owner:

                automatic._recombination = None

            raise

    def _verify_owner(self):

        automatic = self._automatic

        universe = automatic._verify_ownership()

        if (
            universe is not self._universe
            or universe.world is not self._world
            or automatic.recombination is not self
            or type(self._policy)
            is not PrimordialRecombinationPolicy
            or type(self._batch) is not NeutralAtomCounts
            or self._batch.total_atoms == 0
            or automatic.configured_electron_count is None
            or automatic.catalogue is None
            or automatic.catalogue.isotopes is None
        ):

            raise RuntimeError(
                "Canonical recombination ownership changed."
            )

        return universe

    def _source(self):

        from genesis.isotope_publication import (
            IsotopePublicationRecord,
        )

        self._verify_owner()

        automatic = self._automatic

        catalogue = automatic.catalogue

        catalogue_record = catalogue._verify()

        isotope_record = catalogue.isotopes._verify(
            catalogue_record
        )

        electrons = automatic._verify_electron_population()

        if isotope_record is None:

            return None

        if (
            type(isotope_record) is not IsotopePublicationRecord
            or electrons is None
            or electrons is not automatic.electron_population
            or isotope_record.population.initial_population
            is not electrons.nucleon_population
            or isotope_record.population.particle_record
            is not electrons.particle_record
        ):

            raise RuntimeError(
                "Canonical recombination sources changed."
            )

        return isotope_record, electrons

    def _events(self):

        history = self._world.get("cosmic_history")

        if not isinstance(history, list):

            raise RuntimeError(
                "Recombination history missing."
            )

        return history, [
            event
            for event in history
            if getattr(event, "name", None) == _EVENT
        ]

    def _verify(self):

        universe = self._verify_owner()

        history, events = self._events()

        world = self._world

        if self._record is None:

            if _ATOMS in world or _BALANCE in world or events:

                raise RuntimeError(
                    "Unexpected recombination publication."
                )

            return None

        record = self._record

        if type(record) is not RecombinationPublicationRecord:

            raise RuntimeError(
                "Invalid recombination record."
            )

        source = self._source()

        if source is None:

            raise RuntimeError(
                "Recombination source is missing."
            )

        isotope_record, electrons = source

        decision = record.decision

        if (
            type(decision) is not RecombinationDecision
            or decision.status is not RecombinationStatus.READY
            or decision.batch is not self._batch
            or type(decision.balance) is not PrimordialChargeBalance
            or type(decision.candidate) is not PrimordialChargeBalance
            or record.isotope_record is not isotope_record
        ):

            raise RuntimeError(
                "Canonical recombination decision changed."
            )

        initial = decision.balance

        state = decision.candidate

        conditions = self._automatic._evolution.cosmology.state

        if (
            initial.isotopes is not isotope_record.population
            or initial.electrons is not electrons
            or initial.total_atoms != 0
            or state.isotopes is not initial.isotopes
            or state.electrons is not electrons
            or state.neutralized != self._batch
            or record.origin_receipt
            is not universe.physical_origin_receipt
            or record.physical_tick > conditions.physical_tick
            or (
                record.physical_tick == conditions.physical_tick
                and decision.conditions is not conditions
            )
            or record.physical_tick
            < isotope_record.physical_tick
            + self._policy.min_ticks_after_isotopes
            or decision.conditions.temperature_ratio
            > self._policy.maximum_temperature_ratio
            or world.get(_ATOMS) is not state
            or world.get(_BALANCE) is not state
            or not isinstance(record.event, CosmicHistoryEvent)
            or record.event.name != _EVENT
            or len(events) != 1
            or events[0] is not record.event
        ):

            raise RuntimeError(
                "Canonical recombination publication changed."
            )

        index = next(
            i for i, event in enumerate(history)
            if event is record.event
        )

        if (
            index == 0
            or history[index - 1] is not isotope_record.event
        ):

            raise RuntimeError(
                "Recombination history lineage changed."
            )

        initial.verify_conservation()
        state.verify_conservation()

        if (
            state.net_charge_units != initial.net_charge_units
            or state.total_electrons != initial.total_electrons
            or state.total_nucleons != initial.total_nucleons
            or state.total_atoms != self._batch.total_atoms
            or state.bound_electrons
            != self._batch.required_electrons
        ):

            raise RuntimeError(
                "Recombination violates conservation."
            )

        return record

    def _authorize(self):

        from genesis.automatic_nuclear_evolution import (
            require_nuclear_access,
        )

        universe = self._verify_owner()

        if (
            require_nuclear_access(universe) is not self._automatic
            or not self._automatic._in_progress
            or not self._in_progress
            or self._record is not None
        ):

            raise RuntimeError(
                "Recombination publication is not authorized."
            )

    def _store(self, candidate):

        self._authorize()

        self._world["cosmic_history"].append(
            candidate.event
        )

        # Both keys identify the same conserved population.

        self._world[_ATOMS] = candidate.state
        self._world[_BALANCE] = candidate.state

        self._record = candidate

    def _advance(self):

        from genesis.automatic_nuclear_evolution import (
            require_nuclear_access,
        )

        universe = self._verify_owner()

        if (
            require_nuclear_access(universe) is not self._automatic
            or not self._automatic._in_progress
            or self._in_progress
        ):

            raise RuntimeError(
                "Recombination requires active physical evolution."
            )

        existing = self._verify()

        if existing is not None:

            return existing

        source = self._source()

        if source is None:

            return None

        isotope_record, electrons = source

        conditions = self._automatic._evolution.cosmology.state

        world = self._world

        history, events = self._events()

        before = world.copy()

        history_before = tuple(history)

        self._in_progress = True

        try:

            initial = PrimordialChargeBalance.initial(
                isotope_record.population,
                electrons,
            )

            decision = self._policy.evaluate(
                conditions,
                initial,
                self._batch,
            )

            if (
                type(decision) is not RecombinationDecision
                or decision.conditions is not conditions
                or decision.balance is not initial
                or decision.batch is not self._batch
            ):

                raise RuntimeError(
                    "Invalid live recombination decision."
                )

            if not decision.ready:

                if decision.candidate is not None:

                    raise RuntimeError(
                        "Blocked decision contains an allocation."
                    )

                self._verify()

                return None

            if (
                self._source() != source
                or self._automatic._evolution.cosmology.state
                is not conditions
                or not history
                or history[-1] is not isotope_record.event
            ):

                raise RuntimeError(
                    "Recombination source changed during evaluation."
                )

            candidate = RecombinationPublicationRecord(
                isotope_record=isotope_record,
                decision=decision,
                event=CosmicHistoryEvent(
                    name=_EVENT,
                    description=(
                        "Primordial neutral atoms formed "
                        "from existing nuclei and electrons."
                    ),
                ),
            )

            self._store(candidate)

            if (
                self._verify() is not candidate
                or world.get("cosmic_history") is not history
                or len(history) != len(history_before) + 1
                or any(
                    actual is not prior
                    for actual, prior in zip(
                        history,
                        history_before,
                    )
                )
                or history[-1] is not candidate.event
            ):

                raise RuntimeError(
                    "Incomplete recombination transaction."
                )

            return candidate

        except BaseException:

            self._record = None

            history[:] = history_before

            world.clear()
            world.update(before)

            if universe.world is not world:

                universe.world = world

            raise

        finally:

            self._in_progress = False


def verified_recombination(universe):

    automatic = getattr(
        universe,
        "_g03_automatic_nuclear_evolution",
        None,
    )

    owner = getattr(
        automatic,
        "recombination",
        None,
    )

    if owner is None:

        return None

    if (
        type(owner) is not AutomaticRecombination
        or owner._automatic is not automatic
        or owner._universe is not universe
    ):

        raise RuntimeError(
            "Invalid canonical recombination authority."
        )

    return owner._verify()
