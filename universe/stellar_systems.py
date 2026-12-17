from universe.physical_record_state import CosmicHistoryEvent
from universe.cosmic_objects import StellarMaterialCloud
from universe.stellar_system_objects import (
    ProtoplanetaryDisk,
    SecondGenerationStar,
    StellarSystem,
)
from universe.stellar_system_state import (
    StellarSystemFormationState,
)
from universe.stellar_systems_process_state import (
    StellarSystemsProcessState,
)
from universe.stellar_system_formation_result_state import (
    StellarSystemFormationResult,
)


class StellarSystems:

    def __init__(self, universe):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(universe, 'stellar_systems')

        self.universe = universe
        self.name = "stellar_systems"
        self.type = "stellar_system_layer"
        self.state = StellarSystemsProcessState.READY

        self.systems = []

        self.system_state = StellarSystemFormationState()
        self.result = None

        self.public_state = self._build_public_state()

        self.universe.stellar_systems_layer = self

    @property
    def state(self):
        return self._state

    @state.setter
    def state(self, state):
        if not isinstance(
            state,
            StellarSystemsProcessState,
        ):
            raise TypeError(
                "Stellar systems process state must use "
                "StellarSystemsProcessState."
            )

        self._state = state

    def _build_public_state(self):
        return {
            "name": self.name,
            "type": self.type,
            "state": self.state.value,
            "systems": [
                system.to_dict()
                for system in self.systems
            ],
            "system_state": self.system_state.to_dict(),
        }

    def _refresh_public_state(self):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(self.universe, 'stellar_systems')

        self.public_state = self._build_public_state()

    def form_stellar_systems(self):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(self.universe, 'stellar_systems')

        return (
            self.universe
            .quantum_error_boundary.execute(
                operation=(
                    self._form_stellar_systems_unprotected
                ),
                source_component="stellar_systems",
                source_operation="form_stellar_systems",
            )
        )

    def _form_stellar_systems_unprotected(self):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(self.universe, 'stellar_systems')

        supernova_layer = getattr(
            self.universe,
            "supernova_enrichment_layer",
            None,
        )

        enriched_clouds = (
            supernova_layer.enriched_clouds
            if supernova_layer is not None
            else ()
        )

        for cloud in enriched_clouds:
            if not isinstance(cloud, StellarMaterialCloud):
                raise TypeError(
                    "enriched_clouds must contain "
                    "StellarMaterialCloud objects"
                )

        system_forming_clouds = [
            cloud for cloud in enriched_clouds
            if cloud.can_form_stellar_systems is True
        ]

        if not system_forming_clouds:
            self.state = StellarSystemsProcessState.FAILED

            print("STELLAR SYSTEM FORMATION FAILED: no enriched clouds available")
            self.write_to_world()

            self.result = StellarSystemFormationResult(
                state=self.state,
                systems=tuple(
                    self.systems
                ),
                system_state=self.system_state,
            )

            return self.result

        source_cloud = system_forming_clouds[0]
        composition = source_cloud.composition
        available_elements = tuple(composition.keys())

        self.state = StellarSystemsProcessState.FORMED

        solar_disk = ProtoplanetaryDisk(
            name="solar_protoplanetary_disk",
            type="protoplanetary_disk",
            state="rotating",
            available_elements=available_elements,
            can_form_planets=True,
            can_form_water=(
                "hydrogen" in composition
                and "oxygen" in composition
            ),
            can_form_iron_cores="iron" in composition,
            can_form_rocky_worlds=(
                "silicon" in composition
                and "iron" in composition
            ),
        )
        solar_system = StellarSystem(
            name="solar_system",
            type="stellar_system",
            state="forming",
            generation=2,
            source_cloud=source_cloud,
            star=SecondGenerationStar(
                name="sun",
                type="main_sequence_star",
                state="ignited",
                generation=2,
            ),
            protoplanetary_disk=solar_disk,
        )

        deep_system = StellarSystem(
            name="deep_system",
            type="stellar_system",
            state="forming",
            generation=2,
            source_cloud=source_cloud,
            star=SecondGenerationStar(
                name="deep_star_second_generation",
                type="main_sequence_star",
                state="young",
                generation=2,
            ),
            protoplanetary_disk=ProtoplanetaryDisk(
                name="deep_protoplanetary_disk",
                type="protoplanetary_disk",
                state="rotating",
                available_elements=available_elements,
                can_form_planets=True,
                can_form_water=(
                    "hydrogen" in composition
                    and "oxygen" in composition
                ),
                can_form_iron_cores="iron" in composition,
                can_form_rocky_worlds=(
                    "silicon" in composition
                    and "iron" in composition
                ),
            ),
        )

        self.systems.append(solar_system)
        self.systems.append(deep_system)

        self.system_state.stellar_systems_formed = True
        self.system_state.solar_system_formed = True
        self.system_state.planet_formation_possible = True
        self.system_state.water_formation_possible = (
            solar_disk.can_form_water
        )
        self.system_state.rocky_worlds_possible = (
            solar_disk.can_form_rocky_worlds
        )

        self.record_history()
        self.write_to_world()

        print("STELLAR SYSTEMS FORMED")
        print("SOLAR SYSTEM BEGINS TO FORM")
        print("PROTOPLANETARY DISKS CREATED")
        print("PLANET FORMATION BECOMES POSSIBLE")

        self.result = StellarSystemFormationResult(
            state=self.state,
            systems=tuple(
                self.systems
            ),
            system_state=self.system_state,
        )

        return self.result

    def record_history(self):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(self.universe, 'stellar_systems')

        history = self.universe.world.setdefault("cosmic_history", [])

        history.append(
            CosmicHistoryEvent(
                name="stellar_systems_formed",
                description=(
                    "Enriched clouds collapse into second-generation stellar systems, including the solar system."
                ),
            )
        )

    def write_to_world(self):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(self.universe, 'stellar_systems')

        self._refresh_public_state()
        self.universe.world["stellar_systems"] = self.public_state
