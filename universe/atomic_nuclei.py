from universe.physical_record_state import CosmicHistoryEvent
from universe.nuclear_objects import AtomicNucleus
from universe.nuclear_state import (
    NuclearFormationState,
)
from universe.atomic_nuclei_process_state import (
    AtomicNucleiProcessState,
)
from universe.physical_formation_result_state import (
    AtomicNucleiFormationResult,
)


class AtomicNuclei:

    def __init__(self, universe):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(universe, 'atomic_nuclei')

        self.universe = universe
        self.name = "atomic_nuclei"
        self.type = "nuclear_layer"
        self.state = AtomicNucleiProcessState.READY

        self.nuclei = {}

        self.nuclear_state = NuclearFormationState()
        self.result = None

        self.public_state = self._build_public_state()

    @property
    def state(self):
        return self._state

    @state.setter
    def state(self, state):
        if not isinstance(
            state,
            AtomicNucleiProcessState,
        ):
            raise TypeError(
                "Atomic nuclei process state must use "
                "AtomicNucleiProcessState."
            )

        self._state = state

    def _build_public_state(self):
        return {
            "name": self.name,
            "type": self.type,
            "state": self.state.value,
            "nuclei": {
                name: nucleus.to_dict()
                for name, nucleus in self.nuclei.items()
            },
            "nuclear_state": (
                self.nuclear_state.to_dict()
            ),
        }

    def _refresh_public_state(self):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(self.universe, 'atomic_nuclei')

        self.public_state = self._build_public_state()

    def form_light_nuclei(self):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(self.universe, 'atomic_nuclei')

        return (
            self.universe
            .quantum_error_boundary.execute(
                operation=(
                    self._form_light_nuclei_unprotected
                ),
                source_component="atomic_nuclei",
                source_operation="form_light_nuclei",
            )
        )

    def _form_light_nuclei_unprotected(self):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(self.universe, 'atomic_nuclei')

        self.state = AtomicNucleiProcessState.FORMED

        self.add_nucleus(
            name="hydrogen_nucleus",
            protons=1,
            neutrons=0,
            element_name="hydrogen"
        )

        self.add_nucleus(
            name="deuterium_nucleus",
            protons=1,
            neutrons=1,
            element_name="hydrogen"
        )

        self.add_nucleus(
            name="helium_nucleus",
            protons=2,
            neutrons=2,
            element_name="helium"
        )

        self.add_nucleus(
            name="trace_lithium_nucleus",
            protons=3,
            neutrons=4,
            element_name="lithium"
        )

        self.nuclear_state.nucleons_available = True
        self.nuclear_state.hydrogen_nucleus_formed = True
        self.nuclear_state.helium_nucleus_formed = True
        self.nuclear_state.light_nuclei_formed = True
        (
            self.nuclear_state
            .nuclear_composition_recorded
        ) = True

        self.record_history()
        self.write_to_world()

        print("ATOMIC NUCLEI FORMED")
        print("HYDROGEN NUCLEUS FORMED")
        print("HELIUM NUCLEUS FORMED")
        print("LIGHT NUCLEI COMPOSITION RECORDED")

        self.result = AtomicNucleiFormationResult(
            state=self.state,
            nuclei=self.nuclei,
            nuclear_state=self.nuclear_state,
        )

        return self.result

    def add_nucleus(self, name, protons, neutrons, element_name):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(self.universe, 'atomic_nuclei')

        self.nuclei[name] = AtomicNucleus(
            name=name,
            element_name=element_name,
            protons=protons,
            neutrons=neutrons,
        )

    def record_history(self):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(self.universe, 'atomic_nuclei')

        history = self.universe.world.setdefault("cosmic_history", [])

        history.append(
            CosmicHistoryEvent(
                name="light_atomic_nuclei_formed",
                description=(
                    "Protons and neutrons combine into the first light atomic nuclei: hydrogen, deuterium, helium, and trace lithium."
                ),
            )
        )

    def write_to_world(self):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(self.universe, 'atomic_nuclei')

        self._refresh_public_state()
        self.universe.world["atomic_nuclei"] = self.public_state
