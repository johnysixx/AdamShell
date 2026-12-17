from universe.physical_record_state import CosmicHistoryEvent
from universe.cosmic_cloud_state import (
    CosmicCloudFormationState,
)
from universe.cosmic_clouds_process_state import (
    CosmicCloudsProcessState,
)
from universe.cosmic_objects import StellarMaterialCloud
from universe.stellar_formation_result_state import (
    CosmicCloudFormationResult,
)
from universe.primordial_objects import PrimordialElement


class CosmicClouds:

    def __init__(self, universe):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(universe, 'cosmic_clouds')

        self.universe = universe
        self.name = "cosmic_clouds"
        self.type = "cosmic_structure_layer"
        self.state = CosmicCloudsProcessState.READY

        self.clouds = []

        self.cosmic_cloud_state = (
            CosmicCloudFormationState()
        )
        self.result = None

        self.public_state = self._build_public_state()

        self.universe.cosmic_clouds_layer = self

    @property
    def state(self):
        return self._state

    @state.setter
    def state(self, state):
        if not isinstance(
            state,
            CosmicCloudsProcessState,
        ):
            raise TypeError(
                "Cosmic clouds process state must use "
                "CosmicCloudsProcessState."
            )

        self._state = state

    def _build_public_state(self):
        return {
            "name": self.name,
            "type": self.type,
            "state": self.state.value,
            "clouds": [
                cloud.to_dict()
                for cloud in self.clouds
            ],
            "cosmic_cloud_state": (
                self.cosmic_cloud_state.to_dict()
            ),
        }

    def _refresh_public_state(self):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(self.universe, 'cosmic_clouds')

        self.public_state = self._build_public_state()

    def form_germinal_clouds(self):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(self.universe, 'cosmic_clouds')

        return (
            self.universe
            .quantum_error_boundary.execute(
                operation=(
                    self._form_germinal_clouds_unprotected
                ),
                source_component="cosmic_clouds",
                source_operation="form_germinal_clouds",
            )
        )

    def _form_germinal_clouds_unprotected(self):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(self.universe, 'cosmic_clouds')

        big_bang = getattr(
            self.universe,
            "big_bang",
            None,
        )

        primordial_elements = (
            big_bang.primordial_elements
            if big_bang is not None
            else {}
        )

        if "hydrogen" not in primordial_elements:
            self.state = CosmicCloudsProcessState.FAILED

            print(
                "COSMIC CLOUD FORMATION FAILED: "
                "missing hydrogen or helium"
            )
            self.write_to_world()

            self.result = CosmicCloudFormationResult(
                state=self.state,
                clouds=tuple(
                    self.clouds
                ),
                cosmic_cloud_state=(
                    self.cosmic_cloud_state
                ),
            )

            return self.result

        hydrogen = primordial_elements["hydrogen"]

        if not isinstance(
            hydrogen,
            PrimordialElement,
        ):
            raise TypeError(
                "primordial hydrogen must be a "
                "PrimordialElement"
            )

        self.cosmic_cloud_state.hydrogen_available = True

        if "helium" not in primordial_elements:
            self.state = CosmicCloudsProcessState.FAILED

            print(
                "COSMIC CLOUD FORMATION FAILED: "
                "missing hydrogen or helium"
            )
            self.write_to_world()

            self.result = CosmicCloudFormationResult(
                state=self.state,
                clouds=tuple(
                    self.clouds
                ),
                cosmic_cloud_state=(
                    self.cosmic_cloud_state
                ),
            )

            return self.result

        helium = primordial_elements["helium"]

        if not isinstance(
            helium,
            PrimordialElement,
        ):
            raise TypeError(
                "primordial helium must be a "
                "PrimordialElement"
            )

        self.cosmic_cloud_state.helium_available = True
        self.state = CosmicCloudsProcessState.FORMED

        self.clouds.append(
            StellarMaterialCloud(
                name="first_germinal_cloud",
                type="germinal_cloud",
                state="condensing",
                composition={
                    "hydrogen": "dominant",
                    "helium": "secondary",
                    "trace_lithium": "trace",
                },
                can_form_stars=True,
            )
        )

        self.clouds.append(
            StellarMaterialCloud(
                name="deep_germinal_cloud",
                type="germinal_cloud",
                state="quiet",
                composition={
                    "hydrogen": "dominant",
                    "helium": "secondary",
                },
                can_form_stars=True,
            )
        )

        self.cosmic_cloud_state.germinal_clouds_formed = (
            True
        )
        self.cosmic_cloud_state.star_formation_possible = (
            True
        )

        self.record_history()
        self.write_to_world()

        print("GERMINAL COSMIC CLOUDS FORMED")
        print("HYDROGEN AND HELIUM BEGIN TO GATHER")
        print("STAR FORMATION POTENTIAL CREATED")

        self.result = CosmicCloudFormationResult(
            state=self.state,
            clouds=tuple(
                self.clouds
            ),
            cosmic_cloud_state=(
                self.cosmic_cloud_state
            ),
        )

        return self.result

    def record_history(self):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(self.universe, 'cosmic_clouds')

        history = self.universe.world.setdefault(
            "cosmic_history",
            [],
        )

        history.append(
            CosmicHistoryEvent(
                name="germinal_clouds_formed",
                description=(
                    "Hydrogen and helium gather into the first "
                    "germinal clouds, preparing the universe for "
                    "star formation."
                ),
            )
        )

    def write_to_world(self):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(self.universe, 'cosmic_clouds')

        self._refresh_public_state()

        self.universe.world["cosmic_clouds"] = (
            self.public_state
        )
