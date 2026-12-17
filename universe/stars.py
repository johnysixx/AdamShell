from universe.physical_record_state import CosmicHistoryEvent
from universe.cosmic_objects import StellarMaterialCloud
from universe.stellar_objects import PrimordialStar
from universe.stellar_state import StellarFormationState
from universe.stellar_formation_result_state import (
    StarFormationResult,
)
from universe.stars_process_state import (
    StarsProcessState,
)


class Stars:

    def __init__(self, universe, source_clouds=None):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(universe, 'stars')

        self.universe = universe
        self.source_clouds = source_clouds
        self.name = "stars"
        self.type = "stellar_layer"
        self.state = StarsProcessState.READY

        self.stars = []

        self.stellar_state = StellarFormationState()
        self.result = None

        self.public_state = self._build_public_state()

        self.universe.stars_layer = self

    @property
    def state(self):
        return self._state

    @state.setter
    def state(self, state):
        if not isinstance(
            state,
            StarsProcessState,
        ):
            raise TypeError(
                "Stars process state must use "
                "StarsProcessState."
            )

        self._state = state

    def _build_public_state(self):
        return {
            "name": self.name,
            "type": self.type,
            "state": self.state.value,
            "stars": [star.to_dict() for star in self.stars],
            "stellar_state": self.stellar_state.to_dict(),
        }

    def _refresh_public_state(self):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(self.universe, 'stars')

        self.public_state = self._build_public_state()

    def form_first_stars(self):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(self.universe, 'stars')

        return (
            self.universe
            .quantum_error_boundary.execute(
                operation=self._form_first_stars_unprotected,
                source_component="stars",
                source_operation="form_first_stars",
            )
        )

    def _form_first_stars_unprotected(self):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(self.universe, 'stars')

        if self.source_clouds is not None:
            germinal_clouds = self.source_clouds
        else:
            clouds_layer = getattr(
                self.universe,
                "cosmic_clouds_layer",
                None,
            )
            germinal_clouds = (
                clouds_layer.clouds
                if clouds_layer is not None
                else ()
            )

        for cloud in germinal_clouds:
            if not isinstance(cloud, StellarMaterialCloud):
                raise TypeError(
                    "germinal_clouds must contain "
                    "StellarMaterialCloud objects"
                )

        star_forming_clouds = [
            cloud for cloud in germinal_clouds
            if cloud.can_form_stars is True
        ]

        if not star_forming_clouds:
            self.state = StarsProcessState.FAILED

            print("STAR FORMATION FAILED: no germinal clouds ready")
            self.write_to_world()

            self.result = StarFormationResult(
                state=self.state,
                stars=tuple(
                    self.stars
                ),
                stellar_state=self.stellar_state,
            )

            return self.result

        self.state = StarsProcessState.FORMED

        self.stars.append(
            PrimordialStar(
                name="first_star",
                type="primordial_star",
                generation=1,
                state="ignited",
                source_cloud=star_forming_clouds[0],
                composition={
                    "hydrogen": "dominant",
                    "helium": "secondary",
                    "trace_lithium": "trace",
                },
                can_fuse_elements=True,
                can_create_heavy_elements=True,
            )
        )

        self.stars.append(
            PrimordialStar(
                name="deep_star",
                type="primordial_star",
                generation=1,
                state="young",
                source_cloud=star_forming_clouds[-1],
                composition={
                    "hydrogen": "dominant",
                    "helium": "secondary",
                },
                can_fuse_elements=True,
                can_create_heavy_elements=True,
            )
        )

        self.stellar_state.first_stars_formed = True
        self.stellar_state.stellar_fusion_possible = True
        self.stellar_state.heavy_elements_possible = True

        self.record_history()
        self.write_to_world()

        print("FIRST STARS FORMED")
        print("HYDROGEN IGNITES INSIDE PRIMORDIAL STARS")
        print("STELLAR FUSION BECOMES POSSIBLE")

        self.result = StarFormationResult(
            state=self.state,
            stars=tuple(
                self.stars
            ),
            stellar_state=self.stellar_state,
        )

        return self.result

    def record_history(self):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(self.universe, 'stars')

        history = self.universe.world.setdefault("cosmic_history", [])

        history.append(
            CosmicHistoryEvent(
                name="first_stars_formed",
                description=(
                    "The first stars ignite inside germinal cosmic clouds. Stellar fusion becomes possible."
                ),
            )
        )

    def write_to_world(self):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(self.universe, 'stars')

        self._refresh_public_state()
        self.universe.world["stars"] = self.public_state
