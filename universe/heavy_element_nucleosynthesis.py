from universe.physical_record_state import CosmicHistoryEvent
from universe.chemical_objects import ChemicalElement
from universe.cosmic_objects import StellarMaterialCloud
from universe.primordial_objects import PrimordialElement
from universe.heavy_element_nucleosynthesis_state import (
    HeavyElementNucleosynthesisState,
)
from universe.heavy_element_nucleosynthesis_process_state import (
    HeavyElementNucleosynthesisProcessState,
)
from universe.heavy_element_nucleosynthesis_result_state import (
    HeavyElementNucleosynthesisResult,
)


HEAVY_ELEMENT_SPECS = (
    ("cobalt", "Co", 27), ("nickel", "Ni", 28),
    ("copper", "Cu", 29), ("zinc", "Zn", 30),
    ("silver", "Ag", 47), ("tin", "Sn", 50),
    ("iodine", "I", 53), ("gold", "Au", 79),
    ("platinum", "Pt", 78), ("lead", "Pb", 82),
    ("uranium", "U", 92),
)


def _public_heavy_element_snapshot(element):
    if not isinstance(element, ChemicalElement):
        raise TypeError(
            "heavy_elements must contain ChemicalElement objects"
        )

    return {
        "name": element.name,
        "type": "element",
        "atomic_number": element.atomic_number,
        "state": element.state,
        "origin": element.origin,
        "requires": list(element.requires),
    }


class HeavyElementNucleosynthesis:

    def __init__(self, universe):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(universe, 'heavy_element_nucleosynthesis')

        self.universe = universe
        self.name = "heavy_element_nucleosynthesis"
        self.type = "post_iron_element_process"
        self.state = (
            HeavyElementNucleosynthesisProcessState.READY
        )

        self.heavy_elements = {}

        self.process_state = HeavyElementNucleosynthesisState()
        self.result = None

        self.public_state = self._build_public_state()

    @property
    def state(self):
        return self._state

    @state.setter
    def state(self, state):
        if not isinstance(
            state,
            HeavyElementNucleosynthesisProcessState,
        ):
            raise TypeError(
                "Heavy element nucleosynthesis process state "
                "must use "
                "HeavyElementNucleosynthesisProcessState."
            )

        self._state = state

    def _build_public_state(self):
        return {
            "name": self.name,
            "type": self.type,
            "state": self.state.value,
            "heavy_elements": {
                name: _public_heavy_element_snapshot(element)
                for name, element in self.heavy_elements.items()
            },
            "process_state": self.process_state.to_dict(),
        }

    def _refresh_public_state(self):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(self.universe, 'heavy_element_nucleosynthesis')

        self.public_state = self._build_public_state()

    def forge_heavy_elements(self):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(self.universe, 'heavy_element_nucleosynthesis')

        nucleosynthesis_layer = getattr(
            self.universe,
            "stellar_nucleosynthesis_layer",
            None,
        )
        supernova_layer = getattr(
            self.universe,
            "supernova_enrichment_layer",
            None,
        )

        elements_up_to_iron = (
            nucleosynthesis_layer.elements_up_to_iron
            if nucleosynthesis_layer is not None
            else {}
        )
        enriched_clouds = (
            supernova_layer.enriched_clouds
            if supernova_layer is not None
            else ()
        )

        if "iron" not in elements_up_to_iron:
            self.state = (
                HeavyElementNucleosynthesisProcessState.FAILED
            )

            print(
                "HEAVY ELEMENT NUCLEOSYNTHESIS FAILED: "
                "iron seed is missing"
            )
            self.write_to_world()

            self.result = HeavyElementNucleosynthesisResult(
                state=self.state,
                heavy_elements=self.heavy_elements,
                process_state=self.process_state,
            )

            return self.result

        for element in elements_up_to_iron.values():
            if not isinstance(
                element,
                (
                    PrimordialElement,
                    ChemicalElement,
                ),
            ):
                raise TypeError(
                    "elements_up_to_iron must contain "
                    "primordial or ChemicalElement objects"
                )

        if not isinstance(
            elements_up_to_iron["iron"],
            ChemicalElement,
        ):
            raise TypeError(
                "iron seed must be a ChemicalElement object"
            )

        if not enriched_clouds:
            self.state = (
                HeavyElementNucleosynthesisProcessState.FAILED
            )

            print(
                "HEAVY ELEMENT NUCLEOSYNTHESIS FAILED: "
                "no enriched clouds available"
            )
            self.write_to_world()

            self.result = HeavyElementNucleosynthesisResult(
                state=self.state,
                heavy_elements=self.heavy_elements,
                process_state=self.process_state,
            )

            return self.result

        self.state = (
            HeavyElementNucleosynthesisProcessState.FORGED
        )

        self.process_state.iron_seed_available = True
        self.process_state.supernova_enrichment_available = True
        self.process_state.neutron_capture_possible = True

        for name, symbol, atomic_number in HEAVY_ELEMENT_SPECS:
            self.add_heavy_element(
                name,
                symbol,
                atomic_number,
            )

        self.process_state.heavy_elements_forged = True

        self.update_enriched_clouds(enriched_clouds)
        self.record_history()
        self.write_to_world()

        print("HEAVY ELEMENT NUCLEOSYNTHESIS STARTED")
        print("IRON SEEDS CAPTURE NEUTRONS")
        print("HEAVY ELEMENTS FORGED BEYOND IRON")
        print("ENRICHED CLOUDS UPDATED WITH HEAVY ELEMENTS")

        self.result = HeavyElementNucleosynthesisResult(
            state=self.state,
            heavy_elements=self.heavy_elements,
            process_state=self.process_state,
        )

        return self.result

    def add_heavy_element(
        self,
        name,
        symbol,
        atomic_number,
    ):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(self.universe, 'heavy_element_nucleosynthesis')

        self.heavy_elements[name] = ChemicalElement(
            name=name,
            symbol=symbol,
            atomic_number=atomic_number,
            official=True,
            discovered=True,
            state="forged",
            origin="post_iron_nucleosynthesis",
            requires=(
                "iron_seed",
                "supernova_enrichment",
                "neutron_capture",
            ),
        )

    def update_enriched_clouds(self, enriched_clouds):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(self.universe, 'heavy_element_nucleosynthesis')

        for cloud in enriched_clouds:
            if not isinstance(cloud, StellarMaterialCloud):
                raise TypeError(
                    "enriched_clouds must contain "
                    "StellarMaterialCloud objects"
                )

            cloud.add_components(self.heavy_elements)
            cloud.mark_heavy_enrichment()

        self.process_state.enriched_clouds_updated = True

    def record_history(self):

        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(self.universe, 'heavy_element_nucleosynthesis')

        history = self.universe.world.setdefault("cosmic_history", [])

        history.append(
            CosmicHistoryEvent(
                name="heavy_elements_forged",
                description=(
                    "After the iron limit, neutron capture and explosive "
                    "stellar processes forge heavy elements and enrich "
                    "stellar clouds."
                ),
            )
        )

    def write_to_world(self):


        from universe.physical_epoch_boundary import (
            require_later_epoch_access,
        )

        require_later_epoch_access(self.universe, 'heavy_element_nucleosynthesis')

        self._refresh_public_state()

        self.universe.world["heavy_element_nucleosynthesis"] = (
            self.public_state
        )
        self.universe.world["heavy_elements"] = self.heavy_elements
