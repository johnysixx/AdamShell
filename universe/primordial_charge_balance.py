"""Exact charge accounting for primordial nucleons and electrons.

This is a pure, immutable candidate model.

Neutralization does not create nuclei or electrons.
Free protons remain outside the neutralized nuclear inventory.

Only explicitly represented protons, neutrons and electrons
participate in this charge balance. Other particle definitions
do not represent additional counted charge carriers.

No runtime publication, recombination kinetics, energy
calibration, or mandatory global neutrality is introduced.
"""

from dataclasses import dataclass

from universe.primordial_electron_population import (
    PrimordialElectronPopulation,
)

from universe.primordial_isotope_population import (
    PrimordialIsotopePopulation,
)


_SPECIES = (
    ("hydrogen1", "hydrogen_1"),
    ("deuterium", "hydrogen_2"),
    ("helium4", "helium_4"),
    ("lithium7", "lithium_7"),
)


@dataclass(frozen=True, slots=True)
class NeutralAtomCounts:

    hydrogen1: int = 0

    deuterium: int = 0

    helium4: int = 0

    lithium7: int = 0

    def __post_init__(self):

        for field, name in _SPECIES:

            value = getattr(self, field)

            if type(value) is not int:

                raise TypeError(
                    "Neutral atom count must be an integer."
                )

            if value < 0:

                raise ValueError(
                    "Neutral atom count cannot be negative."
                )

    @property
    def total_atoms(self):

        return (
            self.hydrogen1
            + self.deuterium
            + self.helium4
            + self.lithium7
        )

    @property
    def required_electrons(self):

        return (
            self.hydrogen1
            + self.deuterium
            + 2 * self.helium4
            + 3 * self.lithium7
        )


@dataclass(frozen=True, slots=True, eq=False)
class PrimordialChargeBalance:

    isotopes: PrimordialIsotopePopulation

    electrons: PrimordialElectronPopulation

    neutralized: NeutralAtomCounts

    def __post_init__(self):

        if type(self.isotopes) is not (
            PrimordialIsotopePopulation
        ):

            raise TypeError(
                "Typed isotope population required."
            )

        if type(self.electrons) is not (
            PrimordialElectronPopulation
        ):

            raise TypeError(
                "Typed electron population required."
            )

        if type(self.neutralized) is not NeutralAtomCounts:

            raise TypeError(
                "Typed neutral atom counts required."
            )

        if (
            self.isotopes.initial_population
            is not self.electrons.nucleon_population
            or self.isotopes.particle_record
            is not self.electrons.particle_record
            or self.isotopes.origin_receipt
            is not self.electrons.origin_receipt
        ):

            raise ValueError(
                "Foreign electron population source."
            )

        if (
            self.electrons.physical_tick
            > self.isotopes.physical_tick
        ):

            raise ValueError(
                "Electron population follows isotope formation."
            )

        for field, name in _SPECIES:

            count = getattr(
                self.neutralized,
                field,
            )

            if count > self.isotopes.count_for(name):

                raise ValueError(
                    "Insufficient isotope abundance: " + name
                )

        if (
            self.bound_electrons
            > self.electrons.initial_electrons
        ):

            raise ValueError(
                "Insufficient free electrons."
            )

        self.verify_conservation()

    @classmethod
    def initial(cls, isotopes, electrons):

        return cls(
            isotopes=isotopes,
            electrons=electrons,
            neutralized=NeutralAtomCounts(),
        )

    @property
    def origin_receipt(self):

        return self.isotopes.origin_receipt

    @property
    def particle_record(self):

        return self.isotopes.particle_record

    @property
    def physical_tick(self):

        # Source epoch, not a new recombination event time.

        return self.isotopes.physical_tick

    def atom_count_for(self, name):

        for field, isotope_name in _SPECIES:

            if name == isotope_name:

                return getattr(
                    self.neutralized,
                    field,
                )

        raise KeyError(name)

    def unneutralized_count_for(self, name):

        return (
            self.isotopes.count_for(name)
            - self.atom_count_for(name)
        )

    @property
    def total_atoms(self):

        return self.neutralized.total_atoms

    @property
    def unneutralized_nuclei(self):

        return sum(
            self.unneutralized_count_for(name)
            for field, name in _SPECIES
        )

    @property
    def bound_electrons(self):

        return self.neutralized.required_electrons

    @property
    def free_electrons(self):

        return (
            self.electrons.initial_electrons
            - self.bound_electrons
        )

    @property
    def total_electrons(self):

        return (
            self.free_electrons
            + self.bound_electrons
        )

    @property
    def neutral_atom_protons(self):

        return sum(
            self.atom_count_for(name)
            * self.isotopes.definition_for(
                name
            ).isotope.protons
            for field, name in _SPECIES
        )

    @property
    def unneutralized_nuclear_charge_units(self):

        return sum(
            self.unneutralized_count_for(name)
            * self.isotopes.definition_for(
                name
            ).isotope.protons
            for field, name in _SPECIES
        )

    @property
    def free_protons(self):

        return self.isotopes.free_protons

    @property
    def free_neutrons(self):

        return self.isotopes.free_neutrons

    @property
    def neutral_atom_charge_units(self):

        return (
            self.neutral_atom_protons
            - self.bound_electrons
        )

    @property
    def initial_charge_units(self):

        return (
            self.electrons.nucleon_population.initial_protons
            - self.electrons.initial_electrons
        )

    @property
    def net_charge_units(self):

        return (
            self.free_protons
            + self.unneutralized_nuclear_charge_units
            + self.neutral_atom_charge_units
            - self.free_electrons
        )

    @property
    def total_nucleons(self):

        return self.isotopes.total_nucleons

    def verify_conservation(self):

        self.isotopes.verify_conservation()

        if (
            self.free_electrons < 0
            or self.bound_electrons < 0
            or self.total_electrons
            != self.electrons.initial_electrons
            or self.total_atoms
            + self.unneutralized_nuclei
            != self.isotopes.total_isotopes
            or self.neutral_atom_protons
            + self.unneutralized_nuclear_charge_units
            != self.isotopes.bound_protons
            or self.neutral_atom_protons
            + self.unneutralized_nuclear_charge_units
            + self.free_protons
            != self.electrons.nucleon_population.initial_protons
            or self.neutral_atom_charge_units != 0
            or self.net_charge_units
            != self.initial_charge_units
            or self.total_nucleons
            != self.electrons.nucleon_population.total_nucleons
        ):

            raise RuntimeError(
                "Primordial electric charge is not conserved."
            )

        return None

    def allocate(self, batch):

        if type(batch) is not NeutralAtomCounts:

            raise TypeError(
                "Typed neutral atom allocation required."
            )

        if batch.total_atoms == 0:

            raise ValueError(
                "Neutral atom allocation cannot be empty."
            )

        if batch.required_electrons > self.free_electrons:

            raise ValueError(
                "Insufficient free electrons."
            )

        for field, name in _SPECIES:

            if (
                getattr(batch, field)
                > self.unneutralized_count_for(name)
            ):

                raise ValueError(
                    "Insufficient isotope abundance: " + name
                )

        combined = NeutralAtomCounts(
            hydrogen1=(
                self.neutralized.hydrogen1
                + batch.hydrogen1
            ),
            deuterium=(
                self.neutralized.deuterium
                + batch.deuterium
            ),
            helium4=(
                self.neutralized.helium4
                + batch.helium4
            ),
            lithium7=(
                self.neutralized.lithium7
                + batch.lithium7
            ),
        )

        candidate = PrimordialChargeBalance(
            isotopes=self.isotopes,
            electrons=self.electrons,
            neutralized=combined,
        )

        if (
            candidate.initial_charge_units
            != self.initial_charge_units
            or candidate.net_charge_units
            != self.net_charge_units
            or candidate.total_electrons
            != self.total_electrons
            or candidate.total_nucleons
            != self.total_nucleons
            or candidate.bound_electrons
            != self.bound_electrons + batch.required_electrons
            or candidate.total_atoms
            != self.total_atoms + batch.total_atoms
        ):

            raise RuntimeError(
                "Invalid neutralization candidate."
            )

        return candidate
