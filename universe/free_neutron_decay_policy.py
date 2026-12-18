"""Deterministic model-time policy for free neutron decay."""

from dataclasses import dataclass

from universe.free_neutron_decay import FreeNeutronDecayState
from universe.primordial_cosmology_state import PrimordialCosmologyState


@dataclass(frozen=True, slots=True, eq=False)
class NeutronDecayDecision:
    conditions: PrimordialCosmologyState
    before: FreeNeutronDecayState
    after: FreeNeutronDecayState

    @property
    def physical_tick(self):
        return self.conditions.physical_tick

    @property
    def new_decays(self):
        return self.after.decayed_neutrons - self.before.decayed_neutrons


@dataclass(frozen=True, slots=True)
class FreeNeutronDecayPolicy:
    half_life_ticks: int

    def __post_init__(self):
        if type(self.half_life_ticks) is not int:
            raise TypeError("Half-life must be an integer.")
        if self.half_life_ticks <= 0:
            raise ValueError("Half-life must be positive.")

    def remaining(self, initial, elapsed):
        """Integer population approximation.

        Exact halving at full half-life boundaries.
        Linear interpolation between boundaries.
        Fractional survivors are rounded down.
        """
        for value in (initial, elapsed):
            if type(value) is not int:
                raise TypeError("Integer population and time required.")
            if value < 0:
                raise ValueError("Negative population or elapsed time.")

        half = self.half_life_ticks
        whole, remainder = divmod(elapsed, half)

        if whole >= initial.bit_length():
            return 0

        return (
            initial * (2 * half - remainder)
            // ((2 * half) << whole)
        )

    def evaluate(self, conditions, state):
        if type(conditions) is not PrimordialCosmologyState:
            raise TypeError("Typed cosmological conditions required.")

        if type(state) is not FreeNeutronDecayState:
            raise TypeError("Typed neutron decay state required.")

        record = state.recombination_record

        if conditions.origin_receipt is not state.origin_receipt:
            raise ValueError("Foreign decay origin.")

        elapsed = conditions.physical_tick - record.physical_tick

        if elapsed < 0:
            raise ValueError("Conditions precede recombination.")

        if elapsed == 0 and conditions is not record.decision.conditions:
            raise ValueError("Recombination conditions identity mismatch.")

        state.verify_conservation()

        initial = state.source.free_neutrons
        remaining = self.remaining(initial, elapsed)
        target = initial - remaining
        additional = target - state.decayed_neutrons

        if additional < 0:
            raise ValueError("Decay state is ahead of evaluated time.")

        candidate = state if additional == 0 else state.decay(additional)

        candidate.verify_conservation()

        if (
            candidate.free_neutrons != remaining
            or candidate.decayed_neutrons != target
            or candidate.source is not state.source
        ):
            raise RuntimeError("Invalid neutron decay candidate.")

        return NeutronDecayDecision(
            conditions=conditions,
            before=state,
            after=candidate,
        )
