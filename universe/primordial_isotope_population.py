"""Immutable isotope population derived from nuclear abundance.

Isotope counts are views of existing nuclei, not additional
matter. No independent mutable abundance counters exist.

This module produces pure historical candidates. Runtime
publication and authorization belong to a separate layer.
"""

from dataclasses import dataclass

from genesis.nuclear_catalogue import NuclearCatalogueRecord

from universe.primordial_isotope_definitions import (
    PrimordialIsotopeDefinitions,
)

from universe.primordial_nuclear_population import (
    NuclearPopulationState,
)


@dataclass(frozen=True, slots=True, eq=False)
class PrimordialIsotopePopulation:

    nuclear_catalogue: NuclearCatalogueRecord

    definitions: PrimordialIsotopeDefinitions

    def __post_init__(self):

        if type(self.nuclear_catalogue) is not (
            NuclearCatalogueRecord
        ):

            raise TypeError(
                "Typed nuclear catalogue record required."
            )

        if type(self.definitions) is not (
            PrimordialIsotopeDefinitions
        ):

            raise TypeError(
                "Typed primordial isotope definitions required."
            )

        if (
            self.definitions.nuclear_catalogue
            is not self.nuclear_catalogue
        ):

            raise ValueError(
                "Foreign isotope definition source."
            )

        if type(self.nuclear_population) is not (
            NuclearPopulationState
        ):

            raise TypeError(
                "Typed nuclear population required."
            )

        names = set()

        for entry in self.definitions.entries:

            if entry.name in names:

                raise ValueError(
                    "Duplicate isotope population identity."
                )

            names.add(entry.name)

            if (
                self.nuclear_catalogue.definition_for(
                    entry.nucleus.name
                )
                is not entry.nucleus
            ):

                raise ValueError(
                    "Isotope nucleus identity mismatch."
                )

            count = self.count_for(entry.name)

            if type(count) is not int:

                raise TypeError(
                    "Isotope count must be an integer."
                )

            if count < 0:

                raise ValueError(
                    "Negative isotope abundance."
                )

        self.verify_conservation()

    @classmethod
    def from_record(cls, record):

        return cls(
            nuclear_catalogue=record,
            definitions=(
                PrimordialIsotopeDefinitions.from_record(
                    record
                )
            ),
        )

    @property
    def entries(self):

        return self.definitions.entries

    @property
    def nuclear_population(self):

        return self.nuclear_catalogue.population

    @property
    def origin_receipt(self):

        return self.nuclear_catalogue.origin_receipt

    @property
    def physical_tick(self):

        return self.nuclear_catalogue.physical_tick

    @property
    def initial_population(self):

        return self.nuclear_population.initial_population

    @property
    def particle_record(self):

        return self.nuclear_population.particle_record

    @property
    def definition_count(self):

        return self.definitions.definition_count

    def definition_for(self, name):

        return self.definitions.definition_for(name)

    def count_for(self, name):

        entry = self.definition_for(name)

        return self.nuclear_catalogue.count_for(
            entry.nucleus.name
        )

    @property
    def total_isotopes(self):

        return sum(
            self.count_for(entry.name)
            for entry in self.entries
        )

    @property
    def positive_abundance_species(self):

        return tuple(
            entry.name
            for entry in self.entries
            if self.count_for(entry.name) > 0
        )

    @property
    def stable_isotopes(self):

        return sum(
            self.count_for(entry.name)
            for entry in self.entries
            if entry.stability == "stable"
        )

    @property
    def radioactive_isotopes(self):

        return sum(
            self.count_for(entry.name)
            for entry in self.entries
            if entry.stability == "radioactive"
        )

    @property
    def bound_protons(self):

        return sum(
            self.count_for(entry.name)
            * entry.isotope.protons
            for entry in self.entries
        )

    @property
    def bound_neutrons(self):

        return sum(
            self.count_for(entry.name)
            * entry.isotope.neutrons
            for entry in self.entries
        )

    @property
    def bound_nucleons(self):

        return (
            self.bound_protons
            + self.bound_neutrons
        )

    @property
    def free_protons(self):

        return self.nuclear_population.free_protons

    @property
    def free_neutrons(self):

        return self.nuclear_population.free_neutrons

    @property
    def free_nucleons(self):

        return self.free_protons + self.free_neutrons

    @property
    def total_protons(self):

        return self.free_protons + self.bound_protons

    @property
    def total_neutrons(self):

        return self.free_neutrons + self.bound_neutrons

    @property
    def total_nucleons(self):

        return self.free_nucleons + self.bound_nucleons

    @property
    def neutralization_electrons_required(self):

        # Required quantity only. No electrons are created.

        return self.bound_protons

    def verify_conservation(self):

        population = self.nuclear_population

        if (
            self.total_isotopes
            != self.nuclear_catalogue.total_nuclei
            or self.bound_protons
            != population.bound.bound_protons
            or self.bound_neutrons
            != population.bound.bound_neutrons
            or self.bound_nucleons
            != population.bound_nucleons
            or self.total_protons
            != self.initial_population.initial_protons
            or self.total_neutrons
            != self.initial_population.initial_neutrons
            or self.total_nucleons
            != self.initial_population.total_nucleons
            or self.stable_isotopes
            + self.radioactive_isotopes
            != self.total_isotopes
        ):

            raise RuntimeError(
                "Isotope population violates nuclear conservation."
            )

        return None
