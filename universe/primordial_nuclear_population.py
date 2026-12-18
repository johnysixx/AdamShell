"""Immutable accounting for primordial nuclear allocation.

This module calculates proposed allocations of an explicit
initial nucleon population.

It does not publish physical reactions, create energy,
change cosmological time, or authorize later epochs.
"""

from dataclasses import dataclass

from universe.primordial_nucleon_population import (
    PrimordialNucleonPopulation,
)


@dataclass(frozen=True, slots=True)
class LightNucleusCounts:

    hydrogen1: int = 0
    deuterium: int = 0
    helium4: int = 0
    lithium7: int = 0

    def __post_init__(self):

        for name in (
            "hydrogen1",
            "deuterium",
            "helium4",
            "lithium7",
        ):

            count = getattr(self, name)

            if type(count) is not int:

                raise TypeError(
                    name + " must be an integer count."
                )

            if count < 0:

                raise ValueError(
                    name + " cannot be negative."
                )

    @property
    def total_nuclei(self):

        return (
            self.hydrogen1
            + self.deuterium
            + self.helium4
            + self.lithium7
        )

    @property
    def bound_protons(self):

        return (
            self.hydrogen1
            + self.deuterium
            + 2 * self.helium4
            + 3 * self.lithium7
        )

    @property
    def bound_neutrons(self):

        return (
            self.deuterium
            + 2 * self.helium4
            + 4 * self.lithium7
        )

    @property
    def bound_nucleons(self):

        return (
            self.bound_protons
            + self.bound_neutrons
        )


@dataclass(frozen=True, slots=True, eq=False)
class NuclearPopulationState:

    initial_population: PrimordialNucleonPopulation

    bound: LightNucleusCounts

    def __post_init__(self):

        if type(self.initial_population) is not (
            PrimordialNucleonPopulation
        ):

            raise TypeError(
                "Initial nucleon population required."
            )

        if type(self.bound) is not LightNucleusCounts:

            raise TypeError(
                "Typed light nucleus counts required."
            )

        if (
            self.bound.bound_protons
            > self.initial_population.initial_protons
        ):

            raise ValueError(
                "Insufficient free protons."
            )

        if (
            self.bound.bound_neutrons
            > self.initial_population.initial_neutrons
        ):

            raise ValueError(
                "Insufficient free neutrons."
            )

    @classmethod
    def initial(cls, population):

        return cls(
            initial_population=population,
            bound=LightNucleusCounts(),
        )

    @property
    def particle_record(self):

        return self.initial_population.particle_record

    @property
    def origin_receipt(self):

        return self.initial_population.origin_receipt

    @property
    def universe_id(self):

        return self.initial_population.universe_id

    @property
    def free_protons(self):

        return (
            self.initial_population.initial_protons
            - self.bound.bound_protons
        )

    @property
    def free_neutrons(self):

        return (
            self.initial_population.initial_neutrons
            - self.bound.bound_neutrons
        )

    @property
    def free_nucleons(self):

        return self.free_protons + self.free_neutrons

    @property
    def bound_nucleons(self):

        return self.bound.bound_nucleons

    @property
    def total_protons(self):

        return (
            self.free_protons
            + self.bound.bound_protons
        )

    @property
    def total_neutrons(self):

        return (
            self.free_neutrons
            + self.bound.bound_neutrons
        )

    @property
    def total_nucleons(self):

        return (
            self.free_nucleons
            + self.bound_nucleons
        )

    def allocate(self, batch):

        """Return a new candidate with additional bound nuclei."""

        if type(batch) is not LightNucleusCounts:

            raise TypeError(
                "Typed nuclear allocation batch required."
            )

        if batch.total_nuclei == 0:

            raise ValueError(
                "Nuclear allocation batch cannot be empty."
            )

        if batch.bound_protons > self.free_protons:

            raise ValueError(
                "Insufficient free protons."
            )

        if batch.bound_neutrons > self.free_neutrons:

            raise ValueError(
                "Insufficient free neutrons."
            )

        combined = LightNucleusCounts(
            hydrogen1=(
                self.bound.hydrogen1 + batch.hydrogen1
            ),
            deuterium=(
                self.bound.deuterium + batch.deuterium
            ),
            helium4=(
                self.bound.helium4 + batch.helium4
            ),
            lithium7=(
                self.bound.lithium7 + batch.lithium7
            ),
        )

        candidate = NuclearPopulationState(
            initial_population=self.initial_population,
            bound=combined,
        )

        if (
            candidate.total_protons != self.total_protons
            or candidate.total_neutrons != self.total_neutrons
            or candidate.total_nucleons != self.total_nucleons
            or candidate.particle_record is not self.particle_record
            or candidate.origin_receipt is not self.origin_receipt
        ):

            raise RuntimeError(
                "Nucleon conservation violation."
            )

        return candidate
