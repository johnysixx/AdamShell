from universe.atomic_time_state import AtomicTimeState
from universe.physical_record_state import (
    AtomicTimeStandard,
    CosmicHistoryEvent,
)
from universe.atomic_time_process_state import (
    AtomicTimeProcessState,
)
from universe.physical_time_result_state import (
    AtomicTimeDefinitionResult,
)
from universe.isotopes import Isotopes


class AtomicTime:

    def __init__(self, universe):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(universe, 'atomic_time')

        self.universe = universe
        self.name = "atomic_time"
        self.type = "precision_time_layer"
        self.state = AtomicTimeProcessState.READY

        self.isotopes_layer = Isotopes(universe)

        self.time_standards = {}

        self.atomic_time_state = AtomicTimeState()
        self.result = None

        self.public_state = self._build_public_state()

    @property
    def state(self):
        return self._state

    @state.setter
    def state(self, state):
        if not isinstance(
            state,
            AtomicTimeProcessState,
        ):
            raise TypeError(
                "Atomic time process state must use "
                "AtomicTimeProcessState."
            )

        self._state = state

    def _build_public_state(self):
        return {
            "name": self.name,
            "type": self.type,
            "state": self.state.value,
            "time_standards": {
                name: standard.to_dict()
                for name, standard
                in self.time_standards.items()
            },
            "atomic_time_state": self.atomic_time_state.to_dict(),
        }

    def _refresh_public_state(self):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(self.universe, 'atomic_time')

        self.public_state = self._build_public_state()

    def define_si_second(self):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(self.universe, 'atomic_time')

        return (
            self.universe
            .quantum_error_boundary.execute(
                operation=(
                    self._define_si_second_unprotected
                ),
                source_component="atomic_time",
                source_operation="define_si_second",
            )
        )

    def _define_si_second_unprotected(self):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(self.universe, 'atomic_time')

        self.ensure_isotopes()

        isotopes = self.isotopes_layer.isotopes

        if "caesium_133" not in isotopes:
            self.state = AtomicTimeProcessState.FAILED
            print("ATOMIC TIME FAILED: caesium-133 is missing")
            self.write_to_world()

            self.result = AtomicTimeDefinitionResult(
                state=self.state,
                time_standards=self.time_standards,
                atomic_time_state=(
                    self.atomic_time_state
                ),
            )

            return self.result

        caesium_133 = isotopes["caesium_133"]

        self.time_standards[
            "si_second"
        ] = AtomicTimeStandard(
            name="si_second",
            type="atomic_time_standard",
            state="defined",
            based_on="caesium_133",
            isotope=caesium_133,
            transition=(
                "unperturbed_ground_state_"
                "hyperfine_transition"
            ),
            frequency_hz=9_192_631_770,
            frequency_unit="Hz",
            meaning=(
                "one second is defined through the "
                "caesium-133 transition frequency"
            ),
            future_use=(
                "clocks",
                "calendars",
                "simulation_time",
                "cosmic_history",
            ),
        )

        self.state = AtomicTimeProcessState.DEFINED

        self.atomic_time_state.caesium_133_available = True
        self.atomic_time_state.si_second_defined = True
        self.atomic_time_state.precision_time_available = True

        self.record_history()
        self.write_to_world()

        print("ATOMIC TIME DEFINED")
        print("CAESIUM-133 TIME STANDARD AVAILABLE")
        print("SI SECOND DEFINED")
        print("PRECISION TIME AVAILABLE")

        self.result = AtomicTimeDefinitionResult(
            state=self.state,
            time_standards=self.time_standards,
            atomic_time_state=self.atomic_time_state,
        )

        return self.result

    def ensure_isotopes(self):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(self.universe, 'atomic_time')

        if not self.isotopes_layer.isotopes:
            self.isotopes_layer.form_reference_isotopes()

        self.atomic_time_state.isotopes_available = True

    def record_history(self):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(self.universe, 'atomic_time')

        history = self.universe.world.setdefault("cosmic_history", [])

        history.append(
            CosmicHistoryEvent(
                name="atomic_time_defined",
                description=(
                    "The SI second is defined using the "
                    "caesium-133 atomic transition frequency."
                ),
            )
        )

    def write_to_world(self):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(self.universe, 'atomic_time')

        self._refresh_public_state()
        self.universe.world["atomic_time"] = self.public_state
