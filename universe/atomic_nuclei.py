from dataclasses import fields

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

        from genesis.nuclear_catalogue import (
            require_catalogue_access,
        )

        require_catalogue_access(universe, self)

        self.universe = universe
        self.name = "atomic_nuclei"
        self.type = "nuclear_layer"
        self.state = AtomicNucleiProcessState.READY

        self.nuclei = {}

        self.nuclear_state = NuclearFormationState()
        self.result = None
        self._formation_in_progress = False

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

        from genesis.nuclear_catalogue import (
            require_catalogue_access,
        )

        require_catalogue_access(self.universe, self)

        self.public_state = self._build_public_state()

    def form_light_nuclei(self):

        from genesis.nuclear_catalogue import (
            require_catalogue_access,
        )

        require_catalogue_access(self.universe, self)

        if self._formation_in_progress:
            raise RuntimeError(
                "Nuclear formation already in progress."
            )

        if self.result is not None:

            if (
                self.state is not AtomicNucleiProcessState.FORMED
                or self.universe.world.get("atomic_nuclei")
                is not self.public_state
            ):

                raise RuntimeError(
                    "Completed nuclear publication is not current."
                )

            return self.result

        return (
            self.universe
            .quantum_error_boundary.execute(
                operation=(
                    self._form_light_nuclei_atomic
                ),
                source_component="atomic_nuclei",
                source_operation="form_light_nuclei",
            )
        )

    def _form_light_nuclei_atomic(self):

        """Publish the complete nuclear catalogue or roll back."""

        from genesis.nuclear_catalogue import (
            require_catalogue_access,
        )

        require_catalogue_access(self.universe, self)

        if self._formation_in_progress:
            raise RuntimeError(
                "Nuclear formation already in progress."
            )

        if (
            self.state is not AtomicNucleiProcessState.READY
            or self.result is not None
        ):
            raise RuntimeError(
                "Nuclear formation is not ready."
            )

        universe = self.universe

        world = universe.world
        world_before = world.copy()

        history = world.get("cosmic_history")

        if history is not None and not isinstance(history, list):
            raise RuntimeError(
                "Invalid nuclear cosmic history."
            )

        previous_events = tuple(history or ())

        registry = self.nuclei
        registry_before = registry.copy()

        nuclear_state = self.nuclear_state

        flag_values = tuple(
            (field.name, getattr(nuclear_state, field.name))
            for field in fields(nuclear_state)
        )

        previous_state = self.state
        previous_result = self.result
        previous_public = self.public_state

        self._formation_in_progress = True

        try:

            result = self._form_light_nuclei_unprotected()

            if (
                not isinstance(result, AtomicNucleiFormationResult)
                or result is not self.result
                or self.state is not AtomicNucleiProcessState.FORMED
                or result.state is not self.state
                or self.nuclei is not registry
                or self.nuclear_state is not nuclear_state
                or result.nuclear_state is not nuclear_state
                or universe.world is not world
                or world.get("atomic_nuclei") is not self.public_state
            ):
                raise RuntimeError(
                    "Incomplete nuclear formation publication."
                )

            expected = {
                "hydrogen_nucleus": ("hydrogen", 1, 0),
                "deuterium_nucleus": ("hydrogen", 1, 1),
                "helium_nucleus": ("helium", 2, 2),
                "trace_lithium_nucleus": ("lithium", 3, 4),
            }

            if (
                set(registry) != set(expected)
                or set(result.nuclei) != set(expected)
            ):
                raise RuntimeError(
                    "Incomplete nuclear catalogue."
                )

            for name, counts in expected.items():

                nucleus = registry[name]

                if (
                    not isinstance(nucleus, AtomicNucleus)
                    or result.nuclei[name] is not nucleus
                    or nucleus.name != name
                    or (
                        nucleus.element_name,
                        nucleus.protons,
                        nucleus.neutrons,
                    ) != counts
                ):
                    raise RuntimeError(
                        "Invalid canonical nucleus: " + name
                    )

            if not all(
                getattr(nuclear_state, field.name) is True
                for field in fields(nuclear_state)
            ):
                raise RuntimeError(
                    "Incomplete nuclear formation state."
                )

            current_history = world.get("cosmic_history")

            if (
                not isinstance(current_history, list)
                or (
                    history is not None
                    and current_history is not history
                )
                or len(current_history) != len(previous_events) + 1
                or any(
                    actual is not previous
                    for actual, previous in zip(
                        current_history, previous_events
                    )
                )
                or not isinstance(
                    current_history[-1], CosmicHistoryEvent
                )
                or current_history[-1].name
                != "light_atomic_nuclei_formed"
            ):
                raise RuntimeError(
                    "Invalid nuclear history publication."
                )

            require_catalogue_access(universe, self)

            return result

        except BaseException:

            registry.clear()
            registry.update(registry_before)

            self.nuclei = registry

            for name, value in flag_values:

                setattr(nuclear_state, name, value)

            self.nuclear_state = nuclear_state

            self.state = previous_state
            self.result = previous_result
            self.public_state = previous_public

            if history is not None:

                history[:] = previous_events

            world.clear()
            world.update(world_before)

            if universe.world is not world:

                universe.world = world

            raise

        finally:

            self._formation_in_progress = False

    def _form_light_nuclei_unprotected(self):

        from genesis.nuclear_catalogue import (
            require_catalogue_access,
        )

        require_catalogue_access(self.universe, self)

        if not self._formation_in_progress:

            raise RuntimeError(
                "Nuclear formation requires its atomic transaction."
            )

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

        from genesis.nuclear_catalogue import (
            require_catalogue_access,
        )

        require_catalogue_access(self.universe, self)

        self.nuclei[name] = AtomicNucleus(
            name=name,
            element_name=element_name,
            protons=protons,
            neutrons=neutrons,
        )

    def record_history(self):

        from genesis.nuclear_catalogue import (
            require_catalogue_access,
        )

        require_catalogue_access(self.universe, self)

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

        from genesis.nuclear_catalogue import (
            require_catalogue_access,
        )

        require_catalogue_access(self.universe, self)

        self._refresh_public_state()
        self.universe.world["atomic_nuclei"] = self.public_state
