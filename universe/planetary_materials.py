from universe.physical_record_state import CosmicHistoryEvent
from universe.planet_state import PlanetFormationState
from universe.planetary_material_objects import (
    PlanetaryMaterial,
)
from universe.planetary_material_state import (
    PlanetaryMaterialState,
)
from universe.planetary_materials_process_state import (
    PlanetaryMaterialsProcessState,
)
from universe.planetary_material_result_state import (
    PlanetaryMaterializationResult,
)


class PlanetaryMaterials:

    def __init__(self, universe):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(universe, 'planetary_material_layer')

        self.universe = universe
        self.name = "planetary_materials"
        self.type = "planetary_material_layer"
        self.state = PlanetaryMaterialsProcessState.READY

        self.available_materials = {}

        self.material_state = PlanetaryMaterialState()
        self.result = None

        self.public_state = self._build_public_state()

        self.universe.planetary_materials_layer = self

    @property
    def state(self):
        return self._state

    @state.setter
    def state(self, state):
        if not isinstance(
            state,
            PlanetaryMaterialsProcessState,
        ):
            raise TypeError(
                "Planetary materials process state must use "
                "PlanetaryMaterialsProcessState."
            )

        self._state = state

    def _build_public_state(self):
        return {
            "name": self.name,
            "type": self.type,
            "state": self.state.value,
            "available_materials": {
                name: material.to_dict()
                for name, material in self.available_materials.items()
            },
            "material_state": self.material_state.to_dict(),
        }

    def _refresh_public_state(self):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(self.universe, 'planetary_material_layer')

        self.public_state = self._build_public_state()

    def materialize(self):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(self.universe, 'planetary_material_layer')

        return (
            self.universe
            .quantum_error_boundary.execute(
                operation=self._materialize_unprotected,
                source_component="planetary_materials",
                source_operation="materialize",
            )
        )

    def _materialize_unprotected(self):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(self.universe, 'planetary_material_layer')

        planets_layer = getattr(
            self.universe,
            "planets_layer",
            None,
        )

        planetary_state = (
            planets_layer.planetary_state
            if planets_layer is not None
            else PlanetFormationState()
        )

        possible_materials = (
            planets_layer.planetary_materials
            if planets_layer is not None
            else {}
        )

        if not planetary_state.earth_formed:
            self.state = PlanetaryMaterialsProcessState.FAILED

            print("PLANETARY MATERIALIZATION FAILED: Earth has not formed yet")
            self.write_to_world()

            self.result = PlanetaryMaterializationResult(
                state=self.state,
                available_materials=(
                    self.available_materials
                ),
                material_state=self.material_state,
            )

            return self.result

        self.state = (
            PlanetaryMaterialsProcessState.MATERIALIZED
        )

        if planetary_state.water_possible:
            self.make_available("water", possible_materials)

        if planetary_state.ice_possible:
            self.make_available("ice", possible_materials)

        if planetary_state.minerals_possible:
            self.make_available("minerals", possible_materials)

        if planetary_state.organic_molecules_possible:
            self.make_available("organic_molecules", possible_materials)

        self.material_state.water_available = (
            "water" in self.available_materials
        )
        self.material_state.ice_available = (
            "ice" in self.available_materials
        )
        self.material_state.minerals_available = (
            "minerals" in self.available_materials
        )
        self.material_state.organic_molecules_available = (
            "organic_molecules" in self.available_materials
        )

        self.record_history()
        self.write_to_world()

        print("PLANETARY MATERIALS MATERIALIZED")
        print("WATER AVAILABLE")
        print("ICE AVAILABLE")
        print("MINERALS AVAILABLE")
        print("ORGANIC MOLECULES AVAILABLE")

        self.result = PlanetaryMaterializationResult(
            state=self.state,
            available_materials=(
                self.available_materials
            ),
            material_state=self.material_state,
        )

        return self.result

    def make_available(self, material_name, possible_materials):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(self.universe, 'planetary_material_layer')

        material = possible_materials.get(material_name)

        if material is None:
            return

        if not isinstance(material, PlanetaryMaterial):
            raise TypeError(
                "planetary material registry values must be "
                "PlanetaryMaterial objects"
            )

        self.available_materials[material_name] = (
            material.make_available(
                origin="earth_planetary_materialization"
            )
        )

    def record_history(self):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(self.universe, 'planetary_material_layer')

        history = self.universe.world.setdefault("cosmic_history", [])

        history.append(
            CosmicHistoryEvent(
                name="planetary_materials_materialized",
                description=(
                    "Earth makes water, ice, minerals, and organic molecules available as planetary materials."
                ),
            )
        )

    def write_to_world(self):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(self.universe, 'planetary_material_layer')

        self._refresh_public_state()
        self.universe.world["planetary_material_layer"] = self.public_state
