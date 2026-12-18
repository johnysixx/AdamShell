"""Canonical isotope classification of existing nuclear matter.

Publication is owned by the nuclear catalogue transaction.
No additional particles, nuclei, electrons or atoms are created.
"""

from dataclasses import dataclass

from genesis.nuclear_catalogue import (
    CanonicalNuclearCatalogue,
    NuclearCatalogueRecord,
)

from universe.primordial_isotope_population import (
    PrimordialIsotopePopulation,
)

from universe.physical_record_state import CosmicHistoryEvent


_KEY = "isotopes"

_EVENT = "primordial_isotopes_classified"


@dataclass(frozen=True, slots=True, eq=False)
class IsotopePublicationRecord:

    nuclear_catalogue: NuclearCatalogueRecord

    population: PrimordialIsotopePopulation

    event: CosmicHistoryEvent

    @property
    def physical_tick(self):

        return self.nuclear_catalogue.physical_tick

    @property
    def origin_receipt(self):

        return self.nuclear_catalogue.origin_receipt


class CanonicalIsotopePublication:

    __slots__ = (
        "_catalogue",
        "_universe",
        "_world",
        "_record",
    )

    def __init__(self, catalogue):

        self._catalogue = catalogue
        self._universe = catalogue._universe
        self._world = self._universe.world
        self._record = None

    @property
    def record(self):

        return self._record

    @classmethod
    def attach(cls, catalogue):

        if (
            cls is not CanonicalIsotopePublication
            or type(catalogue) is not CanonicalNuclearCatalogue
        ):

            raise TypeError(
                "Canonical nuclear catalogue required."
            )

        universe = catalogue._verify_owner()
        automatic = catalogue._automatic
        session = automatic._session

        if (
            session._stepping
            or automatic._in_progress
            or catalogue._in_progress
            or universe._reference_tick_in_progress
        ):

            raise RuntimeError(
                "Isotope configuration requires an idle session."
            )

        conditions = automatic.before_step()

        existing = catalogue.isotopes

        if existing is not None:

            existing._verify(
                catalogue._verify()
            )

            return existing

        if (
            conditions.physical_tick != 0
            or catalogue.record is not None
        ):

            raise RuntimeError(
                "Isotopes must attach at physical zero."
            )

        owner = cls(catalogue)

        try:

            catalogue._isotopes = owner

            owner._verify(None)

            return owner

        except BaseException:

            if catalogue._isotopes is owner:

                catalogue._isotopes = None

            raise

    def _verify_owner(self):

        universe = self._catalogue._verify_owner()

        if (
            universe is not self._universe
            or universe.world is not self._world
            or self._catalogue.isotopes is not self
        ):

            raise RuntimeError(
                "Canonical isotope ownership changed."
            )

        return universe

    def _events(self):

        history = self._world.get("cosmic_history")

        if not isinstance(history, list):

            raise RuntimeError(
                "Canonical isotope history missing."
            )

        return history, [
            event
            for event in history
            if getattr(event, "name", None) == _EVENT
        ]

    def _verify(self, catalogue_record):

        universe = self._verify_owner()

        history, events = self._events()

        if catalogue_record is not self._catalogue.record:

            raise RuntimeError(
                "Foreign isotope catalogue source."
            )

        if self._record is None:

            if (
                catalogue_record is not None
                or _KEY in self._world
                or events
            ):

                raise RuntimeError(
                    "Incomplete isotope publication."
                )

            return None

        record = self._record

        if (
            type(record) is not IsotopePublicationRecord
            or type(catalogue_record)
            is not NuclearCatalogueRecord
            or record.nuclear_catalogue is not catalogue_record
            or type(record.population)
            is not PrimordialIsotopePopulation
            or record.population.nuclear_catalogue
            is not catalogue_record
            or record.population.nuclear_population
            is not catalogue_record.population
            or record.origin_receipt
            is not universe.physical_origin_receipt
            or self._world.get(_KEY) is not record.population
            or not isinstance(record.event, CosmicHistoryEvent)
            or record.event.name != _EVENT
            or len(events) != 1
            or events[0] is not record.event
        ):

            raise RuntimeError(
                "Canonical isotope publication changed."
            )

        index = next(
            i for i, event in enumerate(history)
            if event is record.event
        )

        if (
            index == 0
            or history[index - 1]
            is not catalogue_record.event
        ):

            raise RuntimeError(
                "Isotope history lineage changed."
            )

        record.population.verify_conservation()

        return record

    def _authorize(self, catalogue_record):

        from genesis.automatic_nuclear_evolution import (
            require_nuclear_access,
        )

        universe = self._verify_owner()

        if (
            require_nuclear_access(universe)
            is not self._catalogue._automatic
            or not self._catalogue._in_progress
            or self._record is not None
            or type(catalogue_record)
            is not NuclearCatalogueRecord
            or self._catalogue._verify()
            is not catalogue_record
        ):

            raise RuntimeError(
                "Isotope publication requires active "
                "canonical nuclear transaction."
            )

    def _store(self, candidate):

        self._authorize(
            candidate.nuclear_catalogue
        )

        self._world["cosmic_history"].append(
            candidate.event
        )

        self._world[_KEY] = candidate.population

        self._record = candidate

    def _publish_for_catalogue(self, catalogue_record):

        self._authorize(catalogue_record)

        history, events = self._events()

        if _KEY in self._world or events:

            raise RuntimeError(
                "Existing isotope publication cannot be adopted."
            )

        if (
            not history
            or history[-1] is not catalogue_record.event
        ):

            raise RuntimeError(
                "Isotope publication must follow nuclear catalogue."
            )

        population = PrimordialIsotopePopulation.from_record(
            catalogue_record
        )

        candidate = IsotopePublicationRecord(
            nuclear_catalogue=catalogue_record,
            population=population,
            event=CosmicHistoryEvent(
                name=_EVENT,
                description=(
                    "Existing primordial nuclei classified "
                    "without additional physical matter."
                ),
            ),
        )

        self._store(candidate)

        if self._verify(catalogue_record) is not candidate:

            raise RuntimeError(
                "Incomplete isotope publication."
            )

        return candidate


def verified_isotope_population(universe, catalogue_record):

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

    owner = getattr(
        catalogue,
        "isotopes",
        None,
    )

    if owner is None:

        return None

    if (
        type(owner) is not CanonicalIsotopePublication
        or owner._catalogue is not catalogue
        or owner._universe is not universe
    ):

        raise RuntimeError(
            "Invalid canonical isotope authority."
        )

    return owner._verify(catalogue_record)
