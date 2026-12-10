import random
from dataclasses import dataclass, replace
from core.entity.quantum_cat_route import (
    QuantumCatRoute,
    QuantumCatRouteEncounter,
)
from core.entity.components import SpatialVector3
from cats.cat_route_memory_details import (
    CatRouteMemoryDetails,
)
from quantum.geometry_engine import QuantumGeometryEngine
from navigation import NavigationEngine
from universe.quantum_cat_navigation_result_state import (
    QuantumCatRouteNotPlannedResult,
    QuantumCatRoutePlannedResult,
)
from universe.quantum_cat_route_advance_state import (
    QuantumCatRouteAdvancedEvent,
    QuantumCatRouteAlreadyArrivedResult,
    QuantumCatRouteDetouredEvent,
    QuantumCatRouteNoActiveRouteResult,
    QuantumCatRouteParadoxResult,
)

@dataclass(slots=True, frozen=True)
class QuantumLandmark:
    name: str
    position: SpatialVector3

    def __post_init__(self):
        if not isinstance(self.position, SpatialVector3):
            raise TypeError(
                "Quantum landmark position must be a SpatialVector3 object."
            )

    def to_dict(self):
        return {
            "name": self.name,
            "position": self.position.to_dict(),
        }


@dataclass(slots=True, frozen=True)
class QuantumStaircase:
    id: str
    origin: SpatialVector3
    destination: SpatialVector3
    orientation: str
    length: float

    def __post_init__(self):
        if not isinstance(self.origin, SpatialVector3):
            raise TypeError(
                "Quantum staircase origin must be a SpatialVector3 object."
            )
        if not isinstance(self.destination, SpatialVector3):
            raise TypeError(
                "Quantum staircase destination must be a SpatialVector3 object."
            )
        object.__setattr__(self, "length", float(self.length))

    def to_dict(self):
        return {
            "id": self.id,
            "origin": self.origin.to_dict(),
            "destination": self.destination.to_dict(),
            "orientation": self.orientation,
            "length": self.length,
        }


class QuantumUniverseSpace:

    def __init__(self, quantum_die_box):
        self.name = 'quantum_universe_space'
        self.type = 'quantum_space'
        self.quantum_die_box = quantum_die_box
        self.geometry_engine = QuantumGeometryEngine()
        self.navigation_engine = NavigationEngine()
        self.configuration_id = None
        self.configuration_seed = None
        self.reconfiguration_count = 0
        self.reconfiguration_chance = 0.15
        self.staircases = []
        self.cat_routes = []
        self.bar_front_door = QuantumLandmark(
            name='bar_front_door',
            position=SpatialVector3.zero(),
        )
        self.reconfigure(cause='initialization')

    @staticmethod
    def _create_staircase(staircase_id, rng):
        return QuantumStaircase(
            id=staircase_id,
            origin=SpatialVector3(
                x=rng.uniform(-10.0, 10.0),
                y=rng.uniform(-10.0, 10.0),
                z=rng.uniform(-10.0, 10.0),
            ),
            destination=SpatialVector3(
                x=rng.uniform(-10.0, 10.0),
                y=rng.uniform(-10.0, 10.0),
                z=rng.uniform(-10.0, 10.0),
            ),
            orientation=rng.choice(
                ['up', 'down', 'left', 'right', 'inverted', 'impossible']
            ),
            length=rng.uniform(1.0, 8.0),
        )

    def generate_space_sample(self, sample_key, count=8):
        if self.configuration_seed is None:
            raise RuntimeError('Quantum space has no configuration seed.')
        local_rng = random.Random(
            f'{self.configuration_seed}:{sample_key}'
        )
        return [
            self._create_staircase(
                staircase_id=f'generated_staircase_{sample_key}_{index}',
                rng=local_rng,
            )
            for index in range(count)
        ]

    def get_active_cat_routes(self):
        return [route for route in self.cat_routes if route.observation_active]

    def reconfigure(self, cause, rng=None):
        rng = rng or random
        active_routes = self.get_active_cat_routes()
        new_staircases = []
        target_count = rng.randint(8, 16)
        missing_count = target_count
        for index in range(missing_count):
            new_staircases.append(
                self._create_staircase(
                    staircase_id=f'staircase_pending_{index}',
                    rng=rng,
                )
            )

        self.configuration_seed = rng.randint(0, 2 ** 63 - 1)
        self.staircases = [
            replace(
                staircase,
                id=(
                    f'staircase_{self.configuration_seed:016x}'
                    f'_{index:02x}'
                ),
            )
            for index, staircase in enumerate(new_staircases)
        ]
        self.configuration_id = f'quantum_configuration_{self.configuration_seed}'
        self.geometry_engine.configure(self.configuration_seed)
        self.reconfiguration_count += 1
        self.quantum_die_box.move_to(SpatialVector3.zero())
        print(f'QUANTUM SPACE RECONFIGURED CAUSE={cause} CONFIG={self.configuration_id} ACTIVE_CAT_ROUTES={len(active_routes)}')

    def quantum_tick(self, rng=None):
        rng = rng or random
        if rng.random() >= self.reconfiguration_chance:
            return False
        self.reconfigure(cause='unobserved_quantum_tick', rng=rng)
        return True

    def collapse_reconfiguration(self, rng=None):
        self.reconfigure(cause='wave_function_collapse', rng=rng)

    def _get_cat_memory(self, cat):
        return getattr(cat, 'memory', None)

    def _remember_cat_route_event(
        self,
        cat,
        route,
        universe,
        event_type,
        route_steps=(),
        blocked_by=None,
        blocked_position=None,
        detour_position=None,
        returns_to_original_route=None,
        previous_position=None,
        position=None,
        arrival_position=None,
    ):
        memory = self._get_cat_memory(
            cat
        )

        if memory is None:
            return None

        route_details = (
            CatRouteMemoryDetails(
                route_id=
                    route.route_id,
                destination=
                    route.destination,
                start_position=
                    route.start_position,
                current_position=
                    route.current_position,
                current_step_index=
                    route.current_step_index,
                next_position=
                    route.next_position,
                route_state=
                    route.state.value,
                has_arrived=
                    route.has_arrived,
                route_steps=
                    tuple(
                        route_steps
                    ),
                blocked_by=
                    blocked_by,
                blocked_position=
                    blocked_position,
                detour_position=
                    detour_position,
                returns_to_original_route=(
                    returns_to_original_route
                ),
                previous_position=
                    previous_position,
                position=
                    position,
                arrival_position=
                    arrival_position,
            )
        )

        return memory.remember(
            event_type=event_type,
            universe_tick=getattr(
                universe,
                "universe_tick",
                None,
            ),
            location=(
                route.current_position
            ),
            participants=[],
            details=route_details,
        )

    def plan_direct_cat_route(
        self,
        cat_id,
        start_position,
        destination_position,
        destination,
        step_size=None,
    ):
        if not isinstance(
            start_position,
            SpatialVector3,
        ):
            raise TypeError(
                "Cat route start_position must "
                "be a SpatialVector3 object."
            )

        if not isinstance(
            destination_position,
            SpatialVector3,
        ):
            raise TypeError(
                "Cat route destination_position "
                "must be a SpatialVector3 object."
            )

        plan = (
            self.navigation_engine
            .direct_route(
                start_position=
                    start_position,
                destination_position=
                    destination_position,
                step_size=step_size,
            )
        )

        route = self.create_cat_route(
            cat_id=cat_id,
            route_steps=
                plan.route_steps,
            start_position=
                start_position,
            destination=
                destination,
        )

        return (
            QuantumCatRoutePlannedResult(
                cat_id=cat_id,
                destination=destination,
                plan=plan,
                route=route,
            )
        )

    @staticmethod
    def _cronenberg_position(cronenberg):
        position = getattr(cronenberg, 'position', None)
        if not isinstance(position, SpatialVector3):
            return None
        return position

    def plan_cat_route_to_nearest_huntable_cronenberg(
        self,
        cat,
        cronenbergs,
        start_position=None,
        step_size=None,
        max_size_ratio=1.2,
    ):
        cat_id = getattr(
            cat,
            "name",
            None,
        )

        cat_size = float(
            getattr(
                cat,
                "size",
                1.0,
            )
        )

        if start_position is None:
            start_position = getattr(
                cat,
                "position",
                None,
            )

        if start_position is None:
            return (
                QuantumCatRouteNotPlannedResult(
                    cat_id=cat_id,
                    reason="cat_has_no_position",
                )
            )

        huntable = [
            cronenberg
            for cronenberg
            in cronenbergs
            if (
                getattr(
                    cronenberg,
                    "active",
                    True,
                )
                and getattr(
                    cronenberg,
                    "is_alive",
                    False,
                )
                and getattr(
                    cronenberg,
                    "position",
                    None,
                )
                is not None
                and (
                    float(
                        cronenberg.size
                    )
                    / cat_size
                    <= float(
                        max_size_ratio
                    )
                )
            )
        ]

        nearest = (
            self.navigation_engine
            .nearest_target(
                start_position,
                huntable,
                position_getter=
                    self._cronenberg_position,
            )
        )

        if nearest is None:
            return (
                QuantumCatRouteNotPlannedResult(
                    cat_id=cat_id,
                    reason=(
                        "no_huntable_cronenberg"
                    ),
                )
            )

        target = nearest.target

        direct = (
            self.plan_direct_cat_route(
                cat_id=cat_id,
                start_position=
                    start_position,
                destination_position=
                    nearest.position,
                destination=target.id,
                step_size=step_size,
            )
        )

        return (
            QuantumCatRoutePlannedResult(
                name=(
                    "cat_route_to_nearest_"
                    "huntable_cronenberg_planned"
                ),
                cat_id=cat_id,
                destination=
                    direct.destination,
                plan=direct.plan,
                route=direct.route,
                target=target,
                target_id=target.id,
                target_distance=
                    nearest.distance,
            )
        )

    def plan_cat_route_to_bar(
        self,
        cat_id,
        start_position,
        step_size=None,
    ):
        return (
            self.plan_direct_cat_route(
                cat_id=cat_id,
                start_position=
                    start_position,
                destination_position=(
                    self
                    .bar_front_door
                    .position
                ),
                destination=
                    "bar_front_door",
                step_size=step_size,
            )
        )

    def create_cat_route(self, cat_id, route_steps, start_position, destination='bar_front_door'):
        route = QuantumCatRoute(cat_id=cat_id, route_steps=route_steps, start_position=start_position, destination=destination)

        active = [
            item for item in self.cat_routes
            if item.cat_id == cat_id
            and item.observation_active
        ]

        if len(active) == 1:
            existing = active[0]

            if (
                existing.current_step_index == 0
                and existing.destination == destination
                and existing.start_position == start_position
                and existing.current_position == start_position
                and existing.route_steps == route.route_steps
            ):
                return existing

        for previous in active:
            previous.stop_observation()

        self.cat_routes.append(route)
        return route

    def find_cat_route(self, cat_id):
        return next((route for route in self.cat_routes if route.cat_id == cat_id and route.observation_active), None)

    def advance_cat_route(
        self,
        cat,
        cronenbergs,
        encounter_system,
        universe,
        rng=None,
    ):
        cat_id = getattr(
            cat,
            "name",
            None,
        )

        route = self.find_cat_route(
            cat_id
        )

        if route is None:
            return (
                QuantumCatRouteNoActiveRouteResult(
                    cat=cat_id,
                )
            )

        if not route.memory_started:
            self._remember_cat_route_event(
                cat=cat,
                route=route,
                universe=universe,
                event_type="route_started",
                route_steps=(
                    route.route_steps
                ),
            )

            route.memory_started = True

        next_position = (
            route.next_position
        )

        if next_position is None:
            return (
                QuantumCatRouteAlreadyArrivedResult(
                    cat=cat_id,
                    position=
                        route.current_position,
                    destination=
                        route.destination,
                )
            )

        crossing_cronenbergs = [
            cronenberg
            for cronenberg
            in cronenbergs
            if (
                getattr(
                    cronenberg,
                    "is_alive",
                    False,
                )
                and isinstance(
                    getattr(
                        cronenberg,
                        "position",
                        None,
                    ),
                    SpatialVector3,
                )
                and route.position_matches(
                    cronenberg.position
                )
            )
        ]

        encounter = None

        if crossing_cronenbergs:
            cronenberg = min(
                crossing_cronenbergs,
                key=lambda item: (
                    item.size
                ),
            )

            cronenberg_position = (
                cronenberg.position
            )

            previous_detour_count = (
                route.detour_count_for(
                    cronenberg_position
                )
            )

            if previous_detour_count > 0:

                def repeated_cat_route_paradox():
                    raise RuntimeError(
                        "Cat route paradox: "
                        "repeated obstacle on "
                        "shortest path."
                    )

                quantum_error = (
                    universe
                    .quantum_error_boundary
                    .execute(
                        operation=(
                            repeated_cat_route_paradox
                        ),
                        source_component=(
                            "quantum_cat_route"
                        ),
                        source_operation=(
                            "repeated_detour_paradox"
                        ),
                    )
                )

                manifested_cronenberg = (
                    quantum_error.cronenberg
                )

                if (
                    manifested_cronenberg
                    is not None
                ):
                    link_metadata = {
                        "cat":
                            cat_id,
                        "position":
                            cronenberg_position
                            .to_dict(),
                        "source_operation": (
                            "repeated_detour_paradox"
                        ),
                    }

                    (
                        cronenberg
                        .quantum_link_system
                        .add_link(
                            target_id=(
                                manifested_cronenberg
                                .id
                            ),
                            link_type=(
                                "manifested_consequence"
                            ),
                            strength=1.0,
                            created_tick=getattr(
                                universe,
                                "universe_tick",
                                None,
                            ),
                            metadata=
                                link_metadata,
                        )
                    )

                    (
                        manifested_cronenberg
                        .quantum_link_system
                        .add_link(
                            target_id=
                                cronenberg.id,
                            link_type=(
                                "causal_paradox"
                            ),
                            strength=1.0,
                            created_tick=getattr(
                                universe,
                                "universe_tick",
                                None,
                            ),
                            metadata=
                                link_metadata,
                        )
                    )

                paradox_encounter = (
                    QuantumCatRouteEncounter(
                        result=(
                            "cat_route_paradox"
                        ),
                        cat=cat_id,
                        blocked_by=
                            cronenberg.name,
                        position=
                            cronenberg_position,
                    )
                )

                route.record_encounter(
                    paradox_encounter
                )

                return (
                    QuantumCatRouteParadoxResult(
                        cat=cat_id,
                        blocked_by=
                            cronenberg.name,
                        position=
                            cronenberg_position,
                        destination=
                            route.destination,
                        encounter=
                            paradox_encounter,
                    )
                )

            encounter = (
                encounter_system.resolve(
                    cat=cat,
                    cronenberg=
                        cronenberg,
                    route=route,
                    universe=universe,
                    rng=rng,
                )
            )

            if not isinstance(
                encounter,
                QuantumCatRouteEncounter,
            ):
                raise TypeError(
                    "Cat Cronenberg encounter "
                    "must return "
                    "QuantumCatRouteEncounter."
                )

            if (
                encounter.result
                == "cat_avoids_cronenberg"
            ):
                if not isinstance(
                    encounter.detour,
                    SpatialVector3,
                ):
                    raise TypeError(
                        "Avoided Cronenberg encounter "
                        "requires a detour position."
                    )

                self._remember_cat_route_event(
                    cat=cat,
                    route=route,
                    universe=universe,
                    event_type="route_detour",
                    blocked_by=
                        cronenberg.name,
                    blocked_position=
                        cronenberg_position,
                    detour_position=
                        encounter.detour,
                    returns_to_original_route=
                        True,
                )

                return (
                    QuantumCatRouteDetouredEvent(
                        cat=cat_id,
                        position=
                            encounter.detour,
                        destination=
                            route.destination,
                        encounter=
                            encounter,
                    )
                )

        previous_position = (
            route.current_position
        )

        position = (
            route.advance()
        )

        if not isinstance(
            position,
            SpatialVector3,
        ):
            raise TypeError(
                "Advanced cat route must produce "
                "a SpatialVector3 position."
            )

        cat.move_to(
            position
        )

        self._remember_cat_route_event(
            cat=cat,
            route=route,
            universe=universe,
            event_type="route_step",
            previous_position=
                previous_position,
            position=
                position,
        )

        if route.has_arrived:
            self._remember_cat_route_event(
                cat=cat,
                route=route,
                universe=universe,
                event_type="route_arrived",
                arrival_position=(
                    route.current_position
                ),
            )

        return (
            QuantumCatRouteAdvancedEvent(
                cat=cat_id,
                position=position,
                destination=
                    route.destination,
                arrived=
                    route.has_arrived,
                encounter=
                    encounter,
            )
        )

    @property
    def public_state(self):
        return {'name': self.name, 'type': self.type, 'configuration_id': self.configuration_id, 'configuration_seed': self.configuration_seed, 'reconfiguration_count': self.reconfiguration_count, 'staircase_count': len(self.staircases), 'active_cat_route_count': len(self.get_active_cat_routes()), 'active_cat_routes': [route.public_state for route in self.get_active_cat_routes()], 'quantum_die_box': self.quantum_die_box.public_state, 'bar_front_door': self.bar_front_door.to_dict(), 'geometry_engine': self.geometry_engine.public_state}
