from universe.physical_record_state import CosmicHistoryEvent
from universe.atom_state import AtomFormationState
from universe.atoms_process_state import (
    AtomsProcessState,
)
from universe.physical_formation_result_state import (
    AtomFormationResult,
)
from universe.chemical_objects import NeutralAtom
from universe.periodic_table import PeriodicTable


class Atoms:

    def __init__(self, universe):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(universe, 'atoms')

        self.universe = universe
        self.name = "atoms"
        self.type = "atomic_layer"
        self.state = AtomsProcessState.READY

        self.periodic_table = PeriodicTable(universe)
        self.atoms = {}

        self.atom_state = AtomFormationState()
        self.result = None

        self.public_state = self._build_public_state()

    @property
    def state(self):
        return self._state

    @state.setter
    def state(self, state):
        if not isinstance(
            state,
            AtomsProcessState,
        ):
            raise TypeError(
                "Atoms process state must use "
                "AtomsProcessState."
            )

        self._state = state

    def _build_public_state(self):
        return {
            "name": self.name,
            "type": self.type,
            "state": self.state.value,
            "atoms": {
                name: atom.to_dict()
                for name, atom in self.atoms.items()
            },
            "atom_state": self.atom_state.to_dict(),
        }

    def _refresh_public_state(self):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(self.universe, 'atoms')

        self.public_state = self._build_public_state()

    def form_reference_atoms(self):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(self.universe, 'atoms')

        return (
            self.universe
            .quantum_error_boundary.execute(
                operation=(
                    self._form_reference_atoms_unprotected
                ),
                source_component="atoms",
                source_operation="form_reference_atoms",
            )
        )

    def _form_reference_atoms_unprotected(self):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(self.universe, 'atoms')

        self.ensure_periodic_table()

        self.create_neutral_atom(1)
        self.create_neutral_atom(2)
        self.create_neutral_atom(55)
        self.create_neutral_atom(119)

        self.state = AtomsProcessState.FORMED

        self.atom_state.neutral_atoms_available = True
        self.atom_state.atom_count = len(self.atoms)

        self.record_history()
        self.write_to_world()

        print("REFERENCE ATOMS FORMED")
        print("HYDROGEN ATOM FORMED")
        print("HELIUM ATOM FORMED")
        print("CAESIUM ATOM FORMED")
        print("FUTURE ELEMENT 119 ATOM FORMED")

        self.result = AtomFormationResult(
            state=self.state,
            atoms=self.atoms,
            atom_state=self.atom_state,
        )

        return self.result

    def ensure_periodic_table(self):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(self.universe, 'atoms')

        if not self.periodic_table.elements:
            self.periodic_table.build_known_table()

        self.atom_state.periodic_table_available = True

    def create_neutral_atom(self, atomic_number):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(self.universe, 'atoms')

        element = self.periodic_table.get_element(atomic_number)

        atom = NeutralAtom(element=element)

        self.atoms[atom.name] = atom

        return atom

    def record_history(self):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(self.universe, 'atoms')

        history = self.universe.world.setdefault("cosmic_history", [])

        history.append(
            CosmicHistoryEvent(
                name="reference_atoms_formed",
                description=(
                    "Neutral reference atoms form when electrons bind to element nuclei according to atomic number."
                ),
            )
        )

    def write_to_world(self):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(self.universe, 'atoms')

        self._refresh_public_state()
        self.universe.world["atoms"] = self.public_state
