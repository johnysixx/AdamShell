from universe.big_bang_state import (
    BigBangCosmicState,
    BigBangRunResult,
)
from universe.big_bang_process_state import (
    BigBangProcessState,
)
from universe.primordial_objects import (
    PrimordialEnergy,
    PrimordialMatter,
    PrimordialElement,
)
from universe.physical_record_state import CosmicHistoryEvent


class BigBang:

    def __init__(self, universe):
        self.universe = universe
        self.name = "big_bang"
        self.type = "cosmic_origin_process"
        self.state = BigBangProcessState.READY

        self.phases = []

        self.primordial_components = {}
        self.primordial_elements = {}

        self.cosmic_state = BigBangCosmicState()

        self.result = None

        self.public_state = self._build_public_state()

    @property
    def state(self):
        return self._state

    @state.setter
    def state(self, state):
        if not isinstance(
            state,
            BigBangProcessState,
        ):
            raise TypeError(
                "Big Bang process state must use "
                "BigBangProcessState."
            )

        self._state = state

    def _build_public_state(self):
        return {
            "name": self.name,
            "type": self.type,
            "state": self.state.value,
            "phases": [
                phase.to_dict()
                for phase in self.phases
            ],
            "primordial_components": {
                name: component.to_dict()
                for name, component in self.primordial_components.items()
            },
            "primordial_elements": {
                name: component.to_dict()
                for name, component in self.primordial_elements.items()
            },
            "cosmic_state": self.cosmic_state.to_dict(),
        }

    def _refresh_public_state(self):
        self.public_state = self._build_public_state()

    def explode(self):
        return self.run_process()

    def _require_managed_process_access(self):
        universe = self.universe

        if getattr(
            universe,
            "_g01_managed_origin_gate",
            None,
        ) is None:
            return

        if getattr(
            universe,
            "_g01_physical_origin_in_progress",
            False,
        ):
            return

        raise RuntimeError(
            "Managed Big Bang must execute "
            "inside the origin transaction."
        )

    def run_process(self):
        universe = self.universe

        if getattr(
            universe,
            "_g01_managed_origin_gate",
            None,
        ) is not None:

            if (
                universe.big_bang is self
                and self.result is not None
                and getattr(
                    universe,
                    "physical_origin_receipt",
                    None,
                ) is not None
            ):
                return self.result

            self._require_managed_process_access()

        if self.result is not None:
            return self.result

        if self.state is not BigBangProcessState.READY:
            raise RuntimeError(
                "Big Bang process is not ready."
            )

        self.begin()
        self.expand_spacetime()
        self.form_primordial_plasma()
        self.form_light_elements()
        self.separate_light_from_darkness()
        self.complete()
        self.write_to_world()

        self.result = BigBangRunResult(
            state=self.state,
            phases=tuple(
                self.phases
            ),
            primordial_components=(
                self.primordial_components
            ),
            primordial_elements=(
                self.primordial_elements
            ),
            cosmic_state=self.cosmic_state,
        )

        return self.result

    def begin(self):
        self.state = BigBangProcessState.IN_PROGRESS
        self.record_phase(
            name="primordial_void",
            description="Before form, stars, worlds, or drink foundations, the universe begins as primordial potential."
        )

        print("💥 BIG BANG PROCESS STARTED")

    def expand_spacetime(self):
        self.cosmic_state.spacetime_expanded = True

        self.record_phase(
            name="spacetime_expansion",
            description="Space and time begin expanding from the primordial origin."
        )

        print("SPACETIME BEGINS TO EXPAND")

    def form_primordial_plasma(self):
        self.cosmic_state.primordial_plasma_formed = True

        self.primordial_components["energy"] = PrimordialEnergy(
            state="released",
        )

        self.primordial_components["matter"] = PrimordialMatter(
            state="forming",
        )

        self.record_phase(
            name="primordial_plasma",
            description="Energy and early matter exist as a hot primordial plasma."
        )

        print("PRIMORDIAL PLASMA FORMED")

    def form_light_elements(self):
        (
            self.cosmic_state
            .light_nuclei_conditions_prepared
        ) = True

        self.primordial_elements["hydrogen"] = PrimordialElement(
            name="hydrogen",
            state="formed",
            origin="big_bang_nucleosynthesis",
        )

        self.primordial_elements["helium"] = PrimordialElement(
            name="helium",
            state="formed",
            origin="big_bang_nucleosynthesis",
        )

        self.primordial_elements["trace_lithium"] = PrimordialElement(
            name="trace_lithium",
            state="trace",
            origin="big_bang_nucleosynthesis",
        )

        self.record_phase(
            name="light_nuclei_conditions_prepared",
            description="Conditions for light nuclei formation are prepared in the early universe."
        )

        print("LIGHT NUCLEI CONDITIONS PREPARED")

    def separate_light_from_darkness(self):
        (
            self.cosmic_state
            .light_separated_from_darkness
        ) = True

        self.record_phase(
            name="light_separated_from_darkness",
            description="Light becomes distinct from darkness. The Big Bang process reaches completion."
        )

        print("LIGHT SEPARATED FROM DARKNESS")

    def complete(self):
        self.state = BigBangProcessState.COMPLETED
        self.record_phase(
            name="big_bang_completed",
            description="The origin process is complete. The universe now contains spacetime, primordial plasma, and light elements."
        )

        print("BIG BANG PROCESS COMPLETED")

    def record_phase(self, name, description):
        phase = CosmicHistoryEvent(
            name=name,
            description=description,
        )

        self.phases.append(phase)
        self._refresh_public_state()

        return phase

    def write_to_world(self):
        self._require_managed_process_access()
        self.universe.world["big_bang"] = self.public_state
        self.universe.world["cosmic_history"] = list(self.phases)
