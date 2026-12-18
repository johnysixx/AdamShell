"""Opt-in canonical catalogue for the nuclear population.

The existing AtomicNuclei process supplies species
definitions. Its four definitions do not represent four
additional physical nuclei.

Catalogue and population publication share an in-memory
rollback boundary. Later physical epochs remain closed.
"""

from dataclasses import dataclass

from universe.atomic_nuclei import AtomicNuclei

from universe.atomic_nuclei_process_state import (
    AtomicNucleiProcessState,
)

from universe.nuclear_objects import AtomicNucleus

from universe.physical_record_state import CosmicHistoryEvent

from universe.physical_formation_result_state import (
    AtomicNucleiFormationResult,
)

from universe.primordial_nuclear_formation import (
    PrimordialNuclearFormationRecord,
)


_KEY = "atomic_nuclei"
_EVENT = "light_atomic_nuclei_formed"

_SPECIES = (
    ("hydrogen_nucleus", "hydrogen1", "hydrogen", 1, 0),
    ("deuterium_nucleus", "deuterium", "hydrogen", 1, 1),
    ("helium_nucleus", "helium4", "helium", 2, 2),
    ("trace_lithium_nucleus", "lithium7", "lithium", 3, 4),
)


@dataclass(frozen=True, slots=True, eq=False)
class NuclearCatalogueRecord:

    nuclear_record: PrimordialNuclearFormationRecord

    result: AtomicNucleiFormationResult

    event: CosmicHistoryEvent

    @property
    def physical_tick(self):

        return self.nuclear_record.physical_tick

    @property
    def origin_receipt(self):

        return self.nuclear_record.origin_receipt

    @property
    def population(self):

        return self.nuclear_record.state

    @property
    def total_nuclei(self):

        return self.population.bound.total_nuclei

    def count_for(self, name):

        for key, field, element, protons, neutrons in _SPECIES:

            if name == key:

                return getattr(
                    self.population.bound,
                    field,
                )

        raise KeyError(name)

    def definition_for(self, name):

        return self.result.nuclei[name]


class CanonicalNuclearCatalogue:

    __slots__ = (
        "_automatic",
        "_universe",
        "_world",
        "_process",
        "_record",
        "_active_process",
        "_isotopes",
        "_in_progress",
    )

    def __init__(self, automatic):

        self._automatic = automatic
        self._universe = automatic._session.universe
        self._world = self._universe.world

        self._process = None
        self._record = None
        self._isotopes = None
        self._active_process = None
        self._in_progress = False

    @property
    def isotopes(self):

        return self._isotopes

    def enable_isotopes(self):

        from genesis.isotope_publication import (
            CanonicalIsotopePublication,
        )

        return CanonicalIsotopePublication.attach(self)

    @property
    def record(self):

        return self._record

    @property
    def process(self):

        return self._process

    @classmethod
    def attach(cls, automatic):

        from genesis.automatic_nuclear_evolution import (
            AutomaticNuclearEvolution,
        )

        if type(automatic) is not AutomaticNuclearEvolution:

            raise TypeError(
                "Canonical automatic nuclear owner required."
            )

        universe = automatic._verify_ownership()
        session = automatic._session

        if (
            session._stepping
            or automatic._in_progress
            or universe._reference_tick_in_progress
        ):

            raise RuntimeError(
                "Catalogue requires a healthy idle session."
            )

        conditions = automatic.before_step()

        existing = automatic.catalogue

        if existing is not None:

            existing._verify()

            return existing

        if conditions.physical_tick != 0:

            raise RuntimeError(
                "Catalogue must attach at physical zero."
            )

        if (
            automatic.initial_population is not None
            or automatic.formation is not None
            or automatic.record is not None
            or _KEY in universe.world
            or any(
                event.name == _EVENT
                for event in universe.world["cosmic_history"]
            )
        ):

            raise RuntimeError(
                "Existing catalogue cannot be adopted."
            )

        owner = cls(automatic)

        try:

            automatic._catalogue = owner

            owner._verify()

            return owner

        except BaseException:

            if automatic._catalogue is owner:

                automatic._catalogue = None

            raise

    def _verify_owner(self):

        automatic = self._automatic

        universe = automatic._verify_ownership()

        if (
            universe is not self._universe
            or universe.world is not self._world
            or automatic.catalogue is not self
        ):

            raise RuntimeError(
                "Canonical catalogue ownership changed."
            )

        return universe

    def _verify(self):

        universe = self._verify_owner()

        world = self._world

        history = world.get("cosmic_history")

        if not isinstance(history, list):

            raise RuntimeError(
                "Canonical catalogue history missing."
            )

        events = [
            event
            for event in history
            if getattr(event, "name", None) == _EVENT
        ]

        if self._record is None:

            if (
                self._process is not None
                or _KEY in world
                or events
                or (
                    self._automatic.record is not None
                    and not self._in_progress
                )
            ):

                raise RuntimeError(
                    "Incomplete canonical catalogue publication."
                )

            return None

        record = self._record
        process = self._process

        if (
            type(record) is not NuclearCatalogueRecord
            or type(process) is not AtomicNuclei
            or record.nuclear_record
            is not self._automatic.record
            or not isinstance(
                record.nuclear_record,
                PrimordialNuclearFormationRecord,
            )
            or process.universe is not universe
            or process.state is not AtomicNucleiProcessState.FORMED
            or record.result is not process.result
            or not isinstance(
                record.result,
                AtomicNucleiFormationResult,
            )
            or record.result.nuclear_state
            is not process.nuclear_state
            or world.get(_KEY) is not process.public_state
            or record.origin_receipt
            is not universe.physical_origin_receipt
            or not isinstance(record.event, CosmicHistoryEvent)
            or len(events) != 1
            or events[0] is not record.event
        ):

            raise RuntimeError(
                "Canonical catalogue publication changed."
            )

        index = next(
            i for i, event in enumerate(history)
            if event is record.event
        )

        if (
            index == 0
            or history[index - 1]
            is not record.nuclear_record.event
            or sum(
                event is record.nuclear_record.event
                for event in history
            ) != 1
        ):

            raise RuntimeError(
                "Catalogue history lineage changed."
            )

        expected = {
            name
            for name, field, element, p, n in _SPECIES
        }

        if (
            set(process.nuclei) != expected
            or set(record.result.nuclei) != expected
        ):

            raise RuntimeError(
                "Canonical nucleus definitions changed."
            )

        protons = 0
        neutrons = 0
        nuclei = 0

        for name, field, element, p, n in _SPECIES:

            definition = process.nuclei[name]

            if (
                not isinstance(definition, AtomicNucleus)
                or record.result.nuclei[name] is not definition
                or definition.name != name
                or definition.element_name != element
                or definition.protons != p
                or definition.neutrons != n
            ):

                raise RuntimeError(
                    "Invalid nucleus definition: " + name
                )

            quantity = record.count_for(name)

            nuclei += quantity
            protons += quantity * definition.protons
            neutrons += quantity * definition.neutrons

        if (
            nuclei != record.total_nuclei
            or protons
            != record.population.bound.bound_protons
            or neutrons
            != record.population.bound.bound_neutrons
            or record.population.total_nucleons
            != record.population.initial_population.total_nucleons
        ):

            raise RuntimeError(
                "Catalogue violates nucleon conservation."
            )

        return record

    def _authorize_process(self, process):

        from genesis.automatic_nuclear_evolution import (
            require_nuclear_access,
        )

        universe = self._verify_owner()

        if (
            require_nuclear_access(universe)
            is not self._automatic
            or not self._in_progress
            or self._active_process is not process
            or self._record is not None
            or self._automatic.record is None
        ):

            raise RuntimeError(
                "Catalogue process is not authorized."
            )

    def _store(self, process, record):

        self._authorize_process(process)

        self._process = process
        self._record = record

    def form_with_population(self, formation):

        from genesis.automatic_nuclear_evolution import (
            require_nuclear_access,
        )

        universe = self._verify_owner()

        if (
            require_nuclear_access(universe)
            is not self._automatic
            or formation is not self._automatic.formation
            or self._in_progress
        ):

            raise RuntimeError(
                "Catalogue requires active nuclear evolution."
            )

        existing = self._verify()

        if existing is not None:

            if formation.form_if_ready() is not existing.nuclear_record:

                raise RuntimeError(
                    "Canonical nuclear record changed."
                )

            return existing

        world = self._world
        history = world["cosmic_history"]

        world_before = world.copy()
        events_before = tuple(history)

        if formation.record is not None:

            raise RuntimeError(
                "Nuclear population cannot be adopted."
            )

        self._in_progress = True

        try:

            nuclear_record = formation.form_if_ready()

            if nuclear_record is None:

                self._verify()

                return None

            if (
                type(nuclear_record)
                is not PrimordialNuclearFormationRecord
                or nuclear_record is not formation.record
                or history[-1] is not nuclear_record.event
            ):

                raise RuntimeError(
                    "Invalid nuclear allocation result."
                )

            # Bind the exact process before its constructor.
            # No unrelated AtomicNuclei instance is authorized.

            process = AtomicNuclei.__new__(AtomicNuclei)

            self._active_process = process

            AtomicNuclei.__init__(
                process,
                universe,
            )

            # Use the existing atomic implementation directly.
            # The outer transaction owns failure propagation.

            result = process._form_light_nuclei_atomic()

            candidate = NuclearCatalogueRecord(
                nuclear_record=nuclear_record,
                result=result,
                event=history[-1],
            )

            self._store(
                process,
                candidate,
            )

            isotope_record = None

            expected_additions = 2

            if self._isotopes is not None:

                isotope_record = (
                    self._isotopes._publish_for_catalogue(
                        candidate
                    )
                )

                expected_additions += 1

                if (
                    self._isotopes._verify(candidate)
                    is not isotope_record
                ):

                    raise RuntimeError(
                        "Incomplete shared isotope transaction."
                    )

            if (
                self._verify() is not candidate
                or world.get("cosmic_history") is not history
                or len(history) != len(events_before) + expected_additions
                or any(
                    actual is not previous
                    for actual, previous in zip(
                        history,
                        events_before,
                    )
                )
                or history[len(events_before)]
                is not nuclear_record.event
                or history[len(events_before) + 1]
                is not candidate.event
                or (
                    isotope_record is not None
                    and history[-1] is not isotope_record.event
                )
            ):

                raise RuntimeError(
                    "Incomplete shared nuclear transaction."
                )

            return candidate

        except BaseException:

            formation._record = None

            self._process = None
            self._record = None

            if self._isotopes is not None:

                self._isotopes._record = None

            history[:] = events_before

            world.clear()
            world.update(world_before)

            if universe.world is not world:

                universe.world = world

            raise

        finally:

            self._active_process = None
            self._in_progress = False


def verified_catalogue(universe):

    automatic = getattr(
        universe,
        "_g03_automatic_nuclear_evolution",
        None,
    )

    catalogue = getattr(
        automatic,
        "catalogue",
        None,
    )

    if catalogue is None:

        return None

    if (
        type(catalogue) is not CanonicalNuclearCatalogue
        or catalogue._universe is not universe
        or catalogue._automatic is not automatic
    ):

        raise RuntimeError(
            "Invalid canonical catalogue authority."
        )

    return catalogue._verify()


def require_catalogue_access(universe, process):

    from universe.physical_epoch_boundary import (
        require_later_epoch_access,
    )

    automatic = getattr(
        universe,
        "_g03_automatic_nuclear_evolution",
        None,
    )

    catalogue = getattr(
        automatic,
        "catalogue",
        None,
    )

    if (
        type(catalogue) is CanonicalNuclearCatalogue
        and catalogue._universe is universe
        and catalogue._active_process is process
    ):

        catalogue._authorize_process(process)

        return

    # Legacy worlds remain available. All other managed
    # nuclear catalogue access retains the G02 denial.

    require_later_epoch_access(
        universe,
        "atomic_nuclei",
    )
