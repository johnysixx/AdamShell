"""Immutable isotope definitions derived from existing nuclei.

This is a pure reference projection of a nuclear catalogue
record. It creates no additional physical population,
performs no decay, and publishes nothing into the universe.

Current runtime ownership must be verified by the later
publication authority before any candidate is adopted.
"""

from dataclasses import dataclass

from genesis.nuclear_catalogue import (
    NuclearCatalogueRecord,
)

from universe.chemical_objects import (
    ChemicalElement,
    Isotope,
)

from universe.nuclear_objects import AtomicNucleus


_SPECIES = (
    ("hydrogen_nucleus", "hydrogen", "H", 1, 0),
    ("deuterium_nucleus", "hydrogen", "H", 1, 1),
    ("helium_nucleus", "helium", "He", 2, 2),
    ("trace_lithium_nucleus", "lithium", "Li", 3, 4),
)


def _species_for(name):

    for specification in _SPECIES:

        if specification[0] == name:

            return specification

    raise ValueError(
        "Unsupported primordial nucleus: " + str(name)
    )


@dataclass(frozen=True, slots=True, eq=False)
class PrimordialIsotopeDefinition:

    nucleus: AtomicNucleus

    isotope: Isotope

    def __post_init__(self):

        if type(self.nucleus) is not AtomicNucleus:

            raise TypeError(
                "Typed atomic nucleus required."
            )

        if type(self.isotope) is not Isotope:

            raise TypeError(
                "Typed isotope required."
            )

        element = self.isotope.element

        if type(element) is not ChemicalElement:

            raise TypeError(
                "Typed chemical element required."
            )

        if type(self.isotope.mass_number) is not int:

            raise TypeError(
                "Isotope mass number must be an integer."
            )

        if type(element.atomic_number) is not int:

            raise TypeError(
                "Atomic number must be an integer."
            )

        if type(self.isotope.stability) is not str:

            raise TypeError(
                "Isotope stability must be a string."
            )

        if self.isotope.stability != "stable":

            raise ValueError(
                "Invalid primordial isotope stability."
            )

        name, element_name, symbol, p, n = (
            _species_for(self.nucleus.name)
        )

        if (
            type(self.nucleus.protons) is not int
            or type(self.nucleus.neutrons) is not int
            or self.nucleus.element_name != element_name
            or self.nucleus.protons != p
            or self.nucleus.neutrons != n
            or element.name != element_name
            or element.symbol != symbol
            or element.atomic_number != p
            or self.isotope.mass_number != p + n
            or self.isotope.protons != p
            or self.isotope.neutrons != n
        ):

            raise ValueError(
                "Isotope does not match canonical nucleus."
            )

    @property
    def name(self):

        return self.isotope.name

    @property
    def atomic_number(self):

        return self.isotope.atomic_number

    @property
    def mass_number(self):

        return self.isotope.mass_number

    @property
    def stability(self):

        return self.isotope.stability


@dataclass(frozen=True, slots=True, eq=False)
class PrimordialIsotopeDefinitions:

    nuclear_catalogue: NuclearCatalogueRecord

    entries: tuple[PrimordialIsotopeDefinition, ...]

    def __post_init__(self):

        if type(self.nuclear_catalogue) is not (
            NuclearCatalogueRecord
        ):

            raise TypeError(
                "Typed nuclear catalogue record required."
            )

        if type(self.entries) is not tuple:

            raise TypeError(
                "Immutable isotope definition tuple required."
            )

        expected = tuple(
            name
            for name, element, symbol, p, n in _SPECIES
        )

        source = self.nuclear_catalogue.result.nuclei

        if set(source) != set(expected):

            raise ValueError(
                "Unexpected primordial nucleus inventory."
            )

        if len(self.entries) != len(expected):

            raise ValueError(
                "Incomplete primordial isotope inventory."
            )

        seen_elements = {}

        for name, entry in zip(
            expected,
            self.entries,
        ):

            if type(entry) is not PrimordialIsotopeDefinition:

                raise TypeError(
                    "Typed isotope definition required."
                )

            if (
                entry.nucleus.name != name
                or entry.nucleus is not source[name]
            ):

                raise ValueError(
                    "Isotope nucleus identity mismatch."
                )

            element = entry.isotope.element

            prior = seen_elements.setdefault(
                element.atomic_number,
                element,
            )

            if prior is not element:

                raise ValueError(
                    "Element identity mismatch between isotopes."
                )

    @classmethod
    def from_record(cls, record):

        if type(record) is not NuclearCatalogueRecord:

            raise TypeError(
                "Typed nuclear catalogue record required."
            )

        source = record.result.nuclei

        expected = {
            name
            for name, element, symbol, p, n in _SPECIES
        }

        if set(source) != expected:

            raise ValueError(
                "Unexpected primordial nucleus inventory."
            )

        elements = {}
        entries = []

        for name, element_name, symbol, p, n in _SPECIES:

            element = elements.get(p)

            if element is None:

                # Reference identity and classification only.
                # This does not create element abundance.

                element = ChemicalElement(
                    name=element_name,
                    symbol=symbol,
                    atomic_number=p,
                    official=True,
                    discovered=True,
                    state="recognized",
                    future_use=(
                        "atoms",
                        "isotopes",
                        "molecules",
                        "materials",
                    ),
                )

                elements[p] = element

            isotope = Isotope(
                element=element,
                mass_number=p + n,
                stability="stable",
                future_use=("atoms",),
            )

            entries.append(
                PrimordialIsotopeDefinition(
                    nucleus=source[name],
                    isotope=isotope,
                )
            )

        return cls(
            nuclear_catalogue=record,
            entries=tuple(entries),
        )

    @property
    def definition_count(self):

        return len(self.entries)

    @property
    def physical_tick(self):

        return self.nuclear_catalogue.physical_tick

    @property
    def origin_receipt(self):

        return self.nuclear_catalogue.origin_receipt

    def definition_for(self, name):

        for entry in self.entries:

            if entry.name == name:

                return entry

        raise KeyError(name)
