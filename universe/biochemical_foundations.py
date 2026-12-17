from universe.physical_record_state import CosmicHistoryEvent
from universe.biochemical_objects import (
    BiochemicalCompound,
)
from universe.biochemical_state import (
    BiochemicalFoundationState,
)
from universe.biochemical_foundations_process_state import (
    BiochemicalFoundationsProcessState,
)
from universe.biochemical_foundation_result_state import (
    BiochemicalFoundationResult,
)
from universe.planetary_material_objects import (
    AvailablePlanetaryMaterial,
)


class BiochemicalFoundations:

    def __init__(self, universe):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(universe, 'biochemical_foundations')

        self.universe = universe
        self.name = "biochemical_foundations"
        self.type = "biochemical_foundation_layer"
        self.state = (
            BiochemicalFoundationsProcessState.READY
        )

        self.compounds = {}

        self.biochemical_state = BiochemicalFoundationState()
        self.result = None
        self.public_state = self._build_public_state()

        self.universe.biochemical_foundations_layer = self

    @property
    def state(self):
        return self._state

    @state.setter
    def state(self, state):
        if not isinstance(
            state,
            BiochemicalFoundationsProcessState,
        ):
            raise TypeError(
                "Biochemical foundations process state "
                "must use "
                "BiochemicalFoundationsProcessState."
            )

        self._state = state

    def _build_public_state(self):
        return {
            "name": self.name,
            "type": self.type,
            "state": self.state.value,
            "compounds": {
                name: compound.to_dict()
                for name, compound in self.compounds.items()
            },
            "biochemical_state": self.biochemical_state.to_dict(),
        }

    def _refresh_public_state(self):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(self.universe, 'biochemical_foundations')

        self.public_state = self._build_public_state()

    def form_biochemical_foundations(self):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(self.universe, 'biochemical_foundations')

        return (
            self.universe
            .quantum_error_boundary.execute(
                operation=(
                    self._form_biochemical_foundations_unprotected
                ),
                source_component="biochemical_foundations",
                source_operation="form_biochemical_foundations",
            )
        )

    def _form_biochemical_foundations_unprotected(self):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(self.universe, 'biochemical_foundations')

        materials_layer = getattr(
            self.universe,
            "planetary_materials_layer",
            None,
        )

        materials = (
            materials_layer.available_materials
            if materials_layer is not None
            else {}
        )

        if "water" not in materials or "organic_molecules" not in materials:
            self.state = (
                BiochemicalFoundationsProcessState.FAILED
            )

            print("BIOCHEMICAL FOUNDATION FAILED: missing water or organic molecules")
            self.write_to_world()

            self.result = BiochemicalFoundationResult(
                state=self.state,
                compounds=self.compounds,
                biochemical_state=self.biochemical_state,
            )

            return self.result

        for material_name in ("water", "organic_molecules"):
            material = materials[material_name]
            if not isinstance(material, AvailablePlanetaryMaterial):
                raise TypeError(
                    "available planetary material registry values must be "
                    "AvailablePlanetaryMaterial objects"
                )

        self.state = (
            BiochemicalFoundationsProcessState.FORMED
        )

        self.add_compound(
            name="sugars",
            compound_type="biochemical_compound",
            requires=["water", "organic_molecules", "carbon", "hydrogen", "oxygen"],
            future_use=["plant_energy", "fruit_sweetness", "fermentation"]
        )

        self.add_compound(
            name="amino_acids",
            compound_type="biochemical_compound",
            requires=["water", "organic_molecules", "carbon", "hydrogen", "oxygen", "nitrogen"],
            future_use=["proteins", "life", "milk_proteins"]
        )

        self.add_compound(
            name="lipids",
            compound_type="biochemical_compound",
            requires=["water", "organic_molecules", "carbon", "hydrogen", "oxygen"],
            future_use=["cell_membranes", "milk_fat"]
        )

        self.add_compound(
            name="fermentation_substrate",
            compound_type="biochemical_process_material",
            requires=["sugars", "water", "time"],
            future_use=["fermentation", "alcohol_base", "bar_drinks"]
        )

        self.biochemical_state.water_based_chemistry_possible = True
        self.biochemical_state.carbon_chemistry_possible = True
        self.biochemical_state.sugars_possible = True
        self.biochemical_state.amino_acids_possible = True
        self.biochemical_state.lipids_possible = True
        self.biochemical_state.fermentation_substrate_possible = True

        self.record_history()
        self.write_to_world()

        print("BIOCHEMICAL FOUNDATIONS FORMED")
        print("SUGARS BECOME POSSIBLE")
        print("AMINO ACIDS BECOME POSSIBLE")
        print("LIPIDS BECOME POSSIBLE")
        print("FERMENTATION SUBSTRATE BECOMES POSSIBLE")

        self.result = BiochemicalFoundationResult(
            state=self.state,
            compounds=self.compounds,
            biochemical_state=self.biochemical_state,
        )

        return self.result

    def add_compound(self, name, compound_type, requires, future_use):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(self.universe, 'biochemical_foundations')

        compound = BiochemicalCompound(
            name=name,
            compound_type=compound_type,
            requires=tuple(requires),
            future_use=tuple(future_use),
        )
        self.compounds[name] = compound
        return compound

    def record_history(self):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(self.universe, 'biochemical_foundations')

        history = self.universe.world.setdefault("cosmic_history", [])

        history.append(
            CosmicHistoryEvent(
                name="biochemical_foundations_formed",
                description=(
                    "Water and organic molecules allow sugars, amino acids, lipids, and fermentation substrates to become possible."
                ),
            )
        )

    def write_to_world(self):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(self.universe, 'biochemical_foundations')

        self._refresh_public_state()
        self.universe.world["biochemical_foundations"] = self.public_state
