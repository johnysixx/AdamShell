"""Pure candidate accounting for free neutron beta decay."""

from dataclasses import dataclass

from genesis.automatic_recombination import RecombinationPublicationRecord
from universe.primordial_charge_balance import PrimordialChargeBalance
from universe.particle_objects import ElementaryParticle


ELECTRON_ANTINEUTRINO = ElementaryParticle(
    name="electron_antineutrino",
    type="elementary_particle",
    family="lepton",
    electric_charge="0",
    role="electron_antineutrino",
    state="available",
    origin="free_neutron_beta_decay_reference",
)


def validate_count(count):
    if type(count) is not int:
        raise TypeError("Decay count must be an integer.")
    if count < 0:
        raise ValueError("Negative decay count.")


@dataclass(frozen=True, slots=True, eq=False)
class FreeNeutronDecayState:
    recombination_record: RecombinationPublicationRecord
    decayed_neutrons: int = 0

    def __post_init__(self):
        if type(self.recombination_record) is not RecombinationPublicationRecord:
            raise TypeError("Typed recombination record required.")
        if type(self.source) is not PrimordialChargeBalance:
            raise TypeError("Typed charge balance required.")

        validate_count(self.decayed_neutrons)

        if self.decayed_neutrons > self.source.free_neutrons:
            raise ValueError("Insufficient free neutrons.")

        self.verify_conservation()

    @property
    def source(self):
        return self.recombination_record.state

    @property
    def origin_receipt(self):
        return self.recombination_record.origin_receipt

    @property
    def antineutrino_definition(self):
        return ELECTRON_ANTINEUTRINO

    @property
    def free_neutrons(self):
        return self.source.free_neutrons - self.decayed_neutrons

    @property
    def free_protons(self):
        return self.source.free_protons + self.decayed_neutrons

    @property
    def free_electrons(self):
        return self.source.free_electrons + self.decayed_neutrons

    @property
    def bound_electrons(self):
        return self.source.bound_electrons

    @property
    def produced_antineutrinos(self):
        return self.decayed_neutrons

    @property
    def total_protons(self):
        return self.source.isotopes.total_protons + self.decayed_neutrons

    @property
    def total_neutrons(self):
        return self.source.isotopes.total_neutrons - self.decayed_neutrons

    @property
    def total_electrons(self):
        return self.free_electrons + self.bound_electrons

    @property
    def total_nucleons(self):
        return self.total_protons + self.total_neutrons

    @property
    def total_atoms(self):
        return self.source.total_atoms

    @property
    def net_charge_units(self):
        return self.total_protons - self.total_electrons

    @property
    def tracked_lepton_number(self):
        return self.total_electrons - self.produced_antineutrinos

    def verify_conservation(self):
        self.source.verify_conservation()

        if (
            self.origin_receipt is not self.source.origin_receipt
            or self.free_neutrons < 0
            or self.total_nucleons != self.source.total_nucleons
            or self.net_charge_units != self.source.net_charge_units
            or self.tracked_lepton_number != self.source.total_electrons
            or self.total_atoms != self.source.total_atoms
        ):
            raise RuntimeError("Decay conservation violation.")

    def decay(self, count):
        validate_count(count)

        if count == 0:
            raise ValueError("Empty decay batch.")

        if count > self.free_neutrons:
            raise ValueError("Insufficient free neutrons.")

        return FreeNeutronDecayState(
            self.recombination_record,
            self.decayed_neutrons + count,
        )
