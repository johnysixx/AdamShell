from universe.decay_state import RadioactiveDecayState
from universe.physical_record_state import (
    CosmicHistoryEvent,
    RadioactiveDecayPattern,
)
from universe.radioactive_decay_process_state import (
    RadioactiveDecayProcessState,
)
from universe.physical_time_result_state import (
    RadioactiveDecayDefinitionResult,
)
from universe.isotopes import Isotopes


class RadioactiveDecay:

    def __init__(self, universe):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(universe, 'radioactive_decay')

        self.universe = universe
        self.name = "radioactive_decay"
        self.type = "decay_time_layer"
        self.state = RadioactiveDecayProcessState.READY

        self.isotopes_layer = Isotopes(universe)
        self.decay_patterns = {}

        self.decay_state = RadioactiveDecayState()
        self.result = None

        self.public_state = self._build_public_state()

    @property
    def state(self):
        return self._state

    @state.setter
    def state(self, state):
        if not isinstance(
            state,
            RadioactiveDecayProcessState,
        ):
            raise TypeError(
                "Radioactive decay process state must use "
                "RadioactiveDecayProcessState."
            )

        self._state = state

    def _build_public_state(self):
        return {
            "name": self.name,
            "type": self.type,
            "state": self.state.value,
            "decay_patterns": {
                name: pattern.to_dict()
                for name, pattern
                in self.decay_patterns.items()
            },
            "decay_state": self.decay_state.to_dict(),
        }

    def _refresh_public_state(self):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(self.universe, 'radioactive_decay')

        self.public_state = self._build_public_state()

    def define_reference_decay(self):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(self.universe, 'radioactive_decay')

        return (
            self.universe
            .quantum_error_boundary.execute(
                operation=(
                    self._define_reference_decay_unprotected
                ),
                source_component="radioactive_decay",
                source_operation="define_reference_decay",
            )
        )

    def _define_reference_decay_unprotected(self):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(self.universe, 'radioactive_decay')

        self.ensure_isotopes()

        self.create_decay_pattern(
            isotope_name="carbon_14",
            daughter_product="nitrogen_14",
            half_life_years=5730,
            time_scale="archaeological_and_biological_time",
            use="radiocarbon_dating"
        )

        self.create_decay_pattern(
            isotope_name="potassium_40",
            daughter_product="argon_40",
            half_life_years=1_250_000_000,
            time_scale="geological_time",
            use="potassium_argon_dating"
        )

        self.create_decay_pattern(
            isotope_name="thorium_232",
            daughter_product="lead_208",
            half_life_years=14_000_000_000,
            time_scale="geological_time",
            use="thorium_lead_dating"
        )

        self.create_decay_pattern(
            isotope_name="uranium_238",
            daughter_product="lead_206",
            half_life_years=4_500_000_000,
            time_scale="geological_time",
            use="uranium_lead_dating"
        )

        self.state = RadioactiveDecayProcessState.DEFINED

        self.decay_state.radioactive_decay_available = True
        self.decay_state.radiocarbon_time_available = True
        self.decay_state.geological_time_available = True
        self.decay_state.decay_pattern_count = len(
            self.decay_patterns
        )

        self.record_history()
        self.write_to_world()

        print("RADIOACTIVE DECAY PATTERNS RECORDED")
        print("CARBON-14 DECAY AVAILABLE")
        print("POTASSIUM-40 DECAY AVAILABLE")
        print("THORIUM-232 DECAY AVAILABLE")
        print("URANIUM-238 DECAY AVAILABLE")
        print("GEOLOGICAL TIMEKEEPERS AVAILABLE")

        self.result = RadioactiveDecayDefinitionResult(
            state=self.state,
            decay_patterns=self.decay_patterns,
            decay_state=self.decay_state,
        )

        return self.result

    def ensure_isotopes(self):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(self.universe, 'radioactive_decay')

        if not self.isotopes_layer.isotopes:
            self.isotopes_layer.form_reference_isotopes()

        self.decay_state.isotopes_available = True

    def create_decay_pattern(
        self,
        isotope_name,
        daughter_product,
        half_life_years,
        time_scale,
        use
    ):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(self.universe, 'radioactive_decay')

        known_isotopes = self.isotopes_layer.isotopes

        if isotope_name not in known_isotopes:
            raise ValueError(f"Missing isotope: {isotope_name}")

        isotope = known_isotopes[isotope_name]
        decay_name = f"{isotope_name}_decay"

        decay_pattern = RadioactiveDecayPattern(
            name=decay_name,
            type="radioactive_decay_pattern",
            state="available",
            parent_isotope=isotope_name,
            parent_element=isotope.element_name,
            parent_symbol=isotope.symbol,
            daughter_product=daughter_product,
            half_life_years=half_life_years,
            half_life_precision=(
                "reference_approximation"
            ),
            time_scale=time_scale,
            use=use,
            future_use=(
                "age_estimation",
                "cosmic_history",
                "geological_history",
            ),
        )

        self.decay_patterns[decay_name] = decay_pattern

        return decay_pattern

    def record_history(self):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(self.universe, 'radioactive_decay')

        history = self.universe.world.setdefault("cosmic_history", [])

        history.append(
            CosmicHistoryEvent(
                name=(
                    "radioactive_decay_patterns_recorded"
                ),
                description=(
                    "Radioactive isotopes provide decay "
                    "patterns that can be used as long-scale "
                    "timekeepers."
                ),
            )
        )

    def write_to_world(self):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(self.universe, 'radioactive_decay')

        self._refresh_public_state()
        self.universe.world["radioactive_decay"] = self.public_state
