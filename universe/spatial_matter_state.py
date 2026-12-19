"""Immutable comoving matter partition candidates.

Cell addresses are logical indices, not calibrated distances.
No matter, clock, force or world projection is created here.
"""

from dataclasses import dataclass

from universe.current_atomic_matter import (
    CurrentAtomicMatter,
    read_current_atomic_matter,
)


ISOTOPES = (
    "hydrogen_1", "hydrogen_2", "helium_4", "lithium_7",
)

SPECIES = (
    "atom_hydrogen_1",
    "atom_hydrogen_2",
    "atom_helium_4",
    "atom_lithium_7",
    "nucleus_hydrogen_1",
    "nucleus_hydrogen_2",
    "nucleus_helium_4",
    "nucleus_lithium_7",
    "free_proton",
    "free_neutron",
    "free_electron",
    "electron_antineutrino",
)

PROTON_WEIGHTS = (1, 1, 2, 3)
NEUTRON_WEIGHTS = (0, 1, 2, 4)


@dataclass(frozen=True, slots=True)
class SpatialMatterCounts:
    counts: tuple[int, ...]

    def __post_init__(self):
        if type(self.counts) is not tuple:
            raise TypeError("Immutable population tuple required.")

        if len(self.counts) != len(SPECIES):
            raise ValueError("Incomplete species inventory.")

        for count in self.counts:
            if type(count) is not int:
                raise TypeError("Exact integer population required.")
            if count < 0:
                raise ValueError("Negative population.")

    @classmethod
    def from_matter(cls, matter):
        if type(matter) is not CurrentAtomicMatter:
            raise TypeError("Typed current matter required.")

        matter.verify_conservation()

        atoms = tuple(
            matter.atom_count_for(name)
            for name in ISOTOPES
        )

        isotopes = matter.recombination_record.state.isotopes

        nuclei = tuple(
            isotopes.count_for(name) - atoms[index]
            for index, name in enumerate(ISOTOPES)
        )

        result = cls(atoms + nuclei + (
            matter.free_protons,
            matter.free_neutrons,
            matter.free_electrons,
            matter.produced_antineutrinos,
        ))

        for name in (
            "total_atoms",
            "total_protons",
            "total_neutrons",
            "total_electrons",
            "total_nucleons",
            "net_charge_units",
            "produced_antineutrinos",
        ):
            if getattr(result, name) != getattr(matter, name):
                raise RuntimeError("Matter inventory mismatch: " + name)

        return result

    def count_for(self, species):
        return self.counts[SPECIES.index(species)]

    @property
    def total_atoms(self):
        return sum(self.counts[:4])

    @property
    def total_protons(self):
        return self.counts[8] + sum(
            (self.counts[i] + self.counts[i + 4]) * weight
            for i, weight in enumerate(PROTON_WEIGHTS)
        )

    @property
    def total_neutrons(self):
        return self.counts[9] + sum(
            (self.counts[i] + self.counts[i + 4]) * weight
            for i, weight in enumerate(NEUTRON_WEIGHTS)
        )

    @property
    def total_electrons(self):
        return self.counts[10] + sum(
            self.counts[i] * weight
            for i, weight in enumerate(PROTON_WEIGHTS)
        )

    @property
    def total_nucleons(self):
        return self.total_protons + self.total_neutrons

    @property
    def net_charge_units(self):
        return self.total_protons - self.total_electrons

    @property
    def produced_antineutrinos(self):
        return self.counts[11]

    @property
    def tracked_lepton_number(self):
        return self.total_electrons - self.produced_antineutrinos


@dataclass(frozen=True, slots=True)
class SpatialMatterCell:
    address: tuple[int, int, int]
    population: SpatialMatterCounts

    def __post_init__(self):
        if type(self.address) is not tuple:
            raise TypeError("Immutable cell address required.")

        if len(self.address) != 3:
            raise ValueError("Three-dimensional address required.")

        if any(type(x) is not int for x in self.address):
            raise TypeError("Integer coordinates required.")

        if type(self.population) is not SpatialMatterCounts:
            raise TypeError("Typed cell population required.")


@dataclass(frozen=True, slots=True, eq=False)
class SpatialMatterPartition:
    matter: CurrentAtomicMatter
    cells: tuple[SpatialMatterCell, ...]

    def __post_init__(self):
        if type(self.matter) is not CurrentAtomicMatter:
            raise TypeError("Typed current matter required.")

        if type(self.cells) is not tuple:
            raise TypeError("Immutable cell collection required.")

        if not self.cells:
            raise ValueError("Empty spatial partition.")

        if any(type(c) is not SpatialMatterCell for c in self.cells):
            raise TypeError("Typed spatial cells required.")

        addresses = tuple(cell.address for cell in self.cells)

        if len(addresses) != len(set(addresses)):
            raise ValueError("Duplicate spatial address.")

        self.verify_conservation()

    @property
    def physical_tick(self):
        return self.matter.physical_tick

    @property
    def origin_receipt(self):
        return self.matter.origin_receipt

    @property
    def population(self):
        return SpatialMatterCounts(tuple(
            sum(cell.population.counts[i] for cell in self.cells)
            for i in range(len(SPECIES))
        ))

    def verify_conservation(self):
        expected = SpatialMatterCounts.from_matter(self.matter)

        if self.population != expected:
            raise ValueError("Spatial species conservation violated.")


def partition_current_atomic_matter(universe, cells):
    matter = read_current_atomic_matter(universe)

    if matter is None:
        raise RuntimeError("Canonical atomic matter unavailable.")

    return SpatialMatterPartition(matter, cells)
