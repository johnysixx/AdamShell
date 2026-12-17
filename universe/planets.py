from universe.physical_record_state import CosmicHistoryEvent
from universe.planet_objects import EarthPlanet, Planet
from universe.planetary_material_objects import PlanetaryMaterial
from universe.planet_state import PlanetFormationState
from universe.planets_process_state import (
    PlanetsProcessState,
)
from universe.planet_formation_result_state import (
    PlanetFormationResult,
)
from universe.stellar_system_objects import StellarSystem


class Planets:

    def __init__(self, universe):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(universe, 'planets')

        self.universe = universe
        self.name = "planets"
        self.type = "planetary_layer"
        self.state = PlanetsProcessState.READY

        self.planets = []

        self.planetary_materials = {
            "water": PlanetaryMaterial(
                name="water",
                requires=("hydrogen", "oxygen"),
            ),
            "ice": PlanetaryMaterial(
                name="ice",
                requires=("water", "cold"),
            ),
            "minerals": PlanetaryMaterial(
                name="minerals",
                requires=(
                    "silicon",
                    "iron",
                    "magnesium",
                    "calcium",
                ),
            ),
            "organic_molecules": PlanetaryMaterial(
                name="organic_molecules",
                requires=(
                    "carbon",
                    "hydrogen",
                    "oxygen",
                    "nitrogen",
                ),
            ),
        }

        self.planetary_state = PlanetFormationState()
        self.result = None

        self.public_state = self._build_public_state()

        self.universe.planets_layer = self

    @property
    def state(self):
        return self._state

    @state.setter
    def state(self, state):
        if not isinstance(
            state,
            PlanetsProcessState,
        ):
            raise TypeError(
                "Planets process state must use "
                "PlanetsProcessState."
            )

        self._state = state

    def _build_public_state(self):
        return {
            "name": self.name,
            "type": self.type,
            "state": self.state.value,
            "planets": [
                planet.to_dict()
                for planet in self.planets
            ],
            "planetary_materials": {
                name: material.to_dict()
                for name, material in self.planetary_materials.items()
            },
            "planetary_state": self.planetary_state.to_dict(),
        }

    def _refresh_public_state(self):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(self.universe, 'planets')

        self.public_state = self._build_public_state()

    def form_planets(self):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(self.universe, 'planets')

        return (
            self.universe
            .quantum_error_boundary.execute(
                operation=self._form_planets_unprotected,
                source_component="planets",
                source_operation="form_planets",
            )
        )

    def _form_planets_unprotected(self):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(self.universe, 'planets')

        systems_layer = getattr(
            self.universe,
            "stellar_systems_layer",
            None,
        )

        solar_system = (
            systems_layer.systems[0]
            if (
                systems_layer is not None
                and systems_layer.systems
            )
            else None
        )

        if solar_system is None:
            self.state = PlanetsProcessState.FAILED

            print("PLANET FORMATION FAILED: no solar system available")
            self.write_to_world()

            self.result = PlanetFormationResult(
                state=self.state,
                planets=tuple(
                    self.planets
                ),
                planetary_materials=(
                    self.planetary_materials
                ),
                planetary_state=self.planetary_state,
            )

            return self.result

        if not isinstance(solar_system, StellarSystem):
            raise TypeError(
                "solar_system must be a StellarSystem object"
            )

        disk = solar_system.protoplanetary_disk

        if not disk.can_form_planets:
            self.state = PlanetsProcessState.FAILED

            print("PLANET FORMATION FAILED: protoplanetary disk cannot form planets")
            self.write_to_world()

            self.result = PlanetFormationResult(
                state=self.state,
                planets=tuple(
                    self.planets
                ),
                planetary_materials=(
                    self.planetary_materials
                ),
                planetary_state=self.planetary_state,
            )

            return self.result

        available_elements = disk.available_elements

        self.state = PlanetsProcessState.FORMED

        self.planets.append(
            Planet(
                name="mercury",
                type="rocky_planet",
                state="formed",
                orbit=1,
            )
        )

        self.planets.append(
            Planet(
                name="venus",
                type="rocky_planet",
                state="formed",
                orbit=2,
            )
        )

        earth = EarthPlanet(
            name="earth",
            type="rocky_planet",
            state="formed",
            orbit=3,
            has_iron_core="iron" in available_elements,
            has_rocky_crust=(
                "silicon" in available_elements
                and "iron" in available_elements
            ),
            water_possible=(
                "hydrogen" in available_elements
                and "oxygen" in available_elements
            ),
            organic_molecules_possible=(
                "carbon" in available_elements
                and "hydrogen" in available_elements
                and "oxygen" in available_elements
                and "nitrogen" in available_elements
            ),
        )

        self.planets.append(earth)

        self.planets.append(
            Planet(
                name="mars",
                type="rocky_planet",
                state="formed",
                orbit=4,
            )
        )

        self.planets.append(
            Planet(
                name="jupiter",
                type="gas_giant",
                state="formed",
                orbit=5,
            )
        )

        self.planets.append(
            Planet(
                name="saturn",
                type="gas_giant",
                state="formed",
                orbit=6,
            )
        )

        self.planets.append(
            Planet(
                name="uranus",
                type="ice_giant",
                state="formed",
                orbit=7,
            )
        )

        self.planets.append(
            Planet(
                name="neptune",
                type="ice_giant",
                state="formed",
                orbit=8,
            )
        )

        self.planetary_state.planets_formed = True
        self.planetary_state.earth_formed = True
        self.planetary_state.water_possible = (
            earth.water_possible
        )
        self.planetary_state.ice_possible = (
            earth.water_possible
        )
        self.planetary_state.minerals_possible = (
            earth.has_rocky_crust
        )
        self.planetary_state.organic_molecules_possible = (
            earth.organic_molecules_possible
        )

        self.record_history()
        self.write_to_world()

        print("PLANETS FORMED")
        print("EARTH FORMED")
        print("WATER, ICE, MINERALS AND ORGANIC MOLECULES BECOME POSSIBLE")

        self.result = PlanetFormationResult(
            state=self.state,
            planets=tuple(
                self.planets
            ),
            planetary_materials=(
                self.planetary_materials
            ),
            planetary_state=self.planetary_state,
        )

        return self.result

    def record_history(self):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(self.universe, 'planets')

        history = self.universe.world.setdefault("cosmic_history", [])

        history.append(
            CosmicHistoryEvent(
                name="planets_formed",
                description=(
                    "Planets form from the solar protoplanetary disk. Earth appears as a rocky world with the potential for water and organic molecules."
                ),
            )
        )

    def write_to_world(self):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(self.universe, 'planets')

        self._refresh_public_state()
        self.universe.world["planets"] = self.public_state

    def find_planet(self, name):
        for planet in self.planets:
            if planet.name == name:
                return planet

        return None
