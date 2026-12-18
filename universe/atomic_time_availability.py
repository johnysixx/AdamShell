"""Read-only atomic time availability.

An SI reference definition is not a realized physical clock.
No conversion from model ticks to SI seconds is inferred.
"""

from dataclasses import dataclass
from enum import Enum

from universe.current_atomic_matter import (
    CurrentAtomicMatter,
    read_current_atomic_matter,
)


class AtomicTimeAvailabilityStatus(Enum):
    REFERENCE_ISOTOPE_ABSENT = "reference_isotope_absent"
    REFERENCE_ATOMS_ABSENT = "reference_atoms_absent"
    TRANSITION_NOT_MODELED = "transition_not_modeled"


CAESIUM_REFERENCE_ISOTOPE = "caesium_133"
CAESIUM_REFERENCE_FREQUENCY_HZ = 9_192_631_770


@dataclass(frozen=True, slots=True, eq=False)
class AtomicTimeAvailability:
    matter: CurrentAtomicMatter

    def __post_init__(self):
        if type(self.matter) is not CurrentAtomicMatter:
            raise TypeError("Typed current matter required.")

        self.matter.verify_conservation()

    @property
    def conditions(self):
        return self.matter.conditions

    @property
    def physical_tick(self):
        return self.matter.physical_tick

    @property
    def origin_receipt(self):
        return self.matter.origin_receipt

    @property
    def reference_frequency_hz(self):
        return CAESIUM_REFERENCE_FREQUENCY_HZ

    @property
    def reference_isotope_present(self):
        population = self.matter.recombination_record.state.isotopes

        return any(
            entry.name == CAESIUM_REFERENCE_ISOTOPE
            for entry in population.entries
        )

    @property
    def reference_atom_count(self):
        if not self.reference_isotope_present:
            return 0

        return self.matter.atom_count_for(
            CAESIUM_REFERENCE_ISOTOPE
        )

    @property
    def reference_material_available(self):
        return self.reference_atom_count > 0

    @property
    def status(self):
        if not self.reference_isotope_present:
            return AtomicTimeAvailabilityStatus.REFERENCE_ISOTOPE_ABSENT

        if not self.reference_material_available:
            return AtomicTimeAvailabilityStatus.REFERENCE_ATOMS_ABSENT

        return AtomicTimeAvailabilityStatus.TRANSITION_NOT_MODELED

    @property
    def clock_realized(self):
        return False

    @property
    def physical_time_calibrated(self):
        return False

    @property
    def seconds_per_tick(self):
        return None


def read_atomic_time_availability(universe):
    """Observe availability without creating clocks or matter.

    None means canonical recombination has not occurred.
    """

    matter = read_current_atomic_matter(universe)

    if matter is None:
        return None

    return AtomicTimeAvailability(matter)
