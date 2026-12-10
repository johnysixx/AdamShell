from copy import deepcopy
from universe.logger import UniverseLogger
from .memory import CatMemory
from .reproduction import CatReproduction
from .genotype import CatGenotype
from .cat_learning import CatLearning
from .cat import Cat
from .cats_state import CatsState
from .cat_access_rules import CatAccessRules
from .cat_personality import CatPersonality
from .cat_mind import CatMind
from .cat_intellect import CatIntellect
from .cat_intention_executor import CatIntentionExecutor
from .cat_perception import CatPerception
from universe.aroma_profile import AromaProfile
from universe.aroma_composition import AromaComposition
from universe.aroma_foundations import AromaMixture
from .cat_knowledge import CatKnowledge
from .cat_need_system import CatNeedSystem
from .cat_navigation_system import (
    CatNavigationSystem,
)

from .cat_quantum_return_state import CatQuantumReturnState

from .cat_quantum_exploration_state import CatQuantumExplorationState

from .cat_mind_result_state import (
    CatIntentionNotSelectedResult,
    CatIntentionSelectedEvent,
)
from .cat_autonomy_result_state import (
    CatAutonomousTickCompletedEvent,
    CatAutonomousTickSkippedResult,
    CatGroupTickOperationResult,
    CatsTickCompletedEvent,
    CatThoughtCycleCompletedEvent,
    CatThoughtCycleFailedResult,
    CatTickErrorResult,
    CatTickOperationResult,
)
from .cat_overpopulation_activation_state import (
    CatOverpopulationActivatedEvent,
    CatOverpopulationActivationDeniedResult,
)

from quantum.cat_quantum_return_result_state import (
    CatQuantumReturnNotAdvancedResult,
)
from quantum.cat_quantum_exploration_result_state import (
    CatQuantumExplorationNotAdvancedResult,
)

class Cats:

    def __init__(self, universe):
        self.universe = universe
        self.universe.cats_layer = self
        self.cats_state = CatsState()
        self.state = self.cats_state
        self.navigation_system = (
            CatNavigationSystem(
                self
            )
        )
        self.intention_executor = CatIntentionExecutor(self)
        self.perception = CatPerception(self)
        self.write_to_world()
        UniverseLogger.boot('CATS CREATED')
        UniverseLogger.boot('CATS ACCESS: anywhere via boxes and cat doors')

    @property
    def cats(self):
        return self.cats_state.cats

    @property
    def events(self):
        return self.cats_state.events

    @property
    def tick_count(self):
        return self.cats_state.tick_count

    @tick_count.setter
    def tick_count(self, value):
        self.cats_state.tick_count = value

    @property
    def allowed_colors(self):
        return self.cats_state.allowed_colors

    @property
    def allowed_patterns(self):
        return self.cats_state.allowed_patterns

    @property
    def allowed_eye_colors(self):
        return self.cats_state.allowed_eye_colors

    @property
    def allowed_fur_lengths(self):
        return self.cats_state.allowed_fur_lengths

    @property
    def allowed_sexes(self):
        return self.cats_state.allowed_sexes

    @property
    def default_idea_energy(self):
        return self.cats_state.default_idea_energy

    @property
    def access_rules(self):
        access_rules = (
            self.cats_state.access_rules
        )

        if not isinstance(
            access_rules,
            CatAccessRules,
        ):
            raise TypeError(
                'Cat access rules must be '
                'CatAccessRules.'
            )

        return access_rules

    @property
    def public_state(self):
        access_rules_boundary = {
            "can_access_anywhere": (
                self.access_rules
                .can_access_anywhere
            ),
            "access_via": list(
                self.access_rules.access_via
            ),
        }

        cats_state_boundary = {
            "type": (
                self.cats_state.layer_type
            ),
            "state": (
                self.cats_state.status
            ),
            "cats": list(
                self.cats_state.cats
            ),
            "events": deepcopy(
                self.cats_state.events
            ),
            "tick_count": (
                self.cats_state.tick_count
            ),
            "allowed_colors": list(
                self.cats_state.allowed_colors
            ),
            "allowed_patterns": list(
                self.cats_state.allowed_patterns
            ),
            "allowed_eye_colors": list(
                self.cats_state
                .allowed_eye_colors
            ),
            "allowed_fur_lengths": list(
                self.cats_state
                .allowed_fur_lengths
            ),
            "allowed_sexes": list(
                self.cats_state.allowed_sexes
            ),
            "default_idea_energy": (
                self.cats_state
                .default_idea_energy
            ),
            "access_rules": {
                "can_access_anywhere": (
                    self.cats_state
                    .access_rules
                    .can_access_anywhere
                ),
                "access_via": list(
                    self.cats_state
                    .access_rules
                    .access_via
                ),
            },
        }

        return {
            "type": (
                self.cats_state.layer_type
            ),
            "state": (
                self.cats_state.status
            ),
            "allowed_colors": (
                self.allowed_colors
            ),
            "allowed_patterns": (
                self.allowed_patterns
            ),
            "allowed_eye_colors": (
                self.allowed_eye_colors
            ),
            "allowed_fur_lengths": (
                self.allowed_fur_lengths
            ),
            "allowed_sexes": (
                self.allowed_sexes
            ),
            "default_idea_energy": (
                self.default_idea_energy
            ),
            "access_rules": (
                access_rules_boundary
            ),
            "cats": self.cats,
            "cats_state": (
                cats_state_boundary
            ),
        }

    def write_to_world(self):
        self.universe.world['cats'] = self.public_state
        self.universe.world['cats_state'] = self.cats_state

    def create_cat(self, name, color, fur_length, pattern='solid', eye_color='green', sex='female', origin='manual_creation'):
        canonical_births = getattr(
            self.universe,
            "day0_canonical_cats",
            None,
        )

        if canonical_births is not None:
            canonical_births.authorize_cat_creation(
                name,
                self,
            )

        if color not in self.allowed_colors:
            UniverseLogger.event(f'CAT CREATION DENIED: invalid color {color}')
            return None
        if fur_length not in self.allowed_fur_lengths:
            UniverseLogger.event(f'CAT CREATION DENIED: invalid fur length {fur_length}')
            return None
        if pattern not in self.allowed_patterns:
            UniverseLogger.event(f'CAT CREATION DENIED: invalid pattern {pattern}')
            return None
        if eye_color not in self.allowed_eye_colors:
            UniverseLogger.event(f'CAT CREATION DENIED: invalid eye color {eye_color}')
            return None
        if sex not in self.allowed_sexes:
            UniverseLogger.event(f'CAT CREATION DENIED: invalid sex {sex}')
            return None
        cat = Cat(name=name, color=color, pattern=pattern, eye_color=eye_color, fur_length=fur_length, sex=sex, genotype=CatGenotype.create_founder(sex=sex), reproduction=CatReproduction.create_state(sex=sex, neutered=False), origin=origin, idea_energy=self.default_idea_energy, memory=CatMemory(name), access=self.access_rules, learning=CatLearning.create_complete_state(), personality=CatPersonality.create_state(), mind=CatMind.create_state(), intellect=CatIntellect.create_state(), aroma=AromaProfile(
            identity=f"cat:{name}",
            base_components=(
                AromaComposition.from_pairs(
                    ("cat", 1.0),
                    ("fur", 0.8),
                    (
                        f"individual_cat:{name}",
                        2.0,
                    ),
                )
            ),
            base_intensity=1.0,
        ))
        self.cats.append(cat)
        self.write_to_world()
        UniverseLogger.event(f'CAT CREATED: {name}')
        return cat

    def learn_raspberry_rum_aroma(self, cat, meeting_place):
        raspberry_rum = getattr(meeting_place, 'raspberry_rum', None)
        if not isinstance(raspberry_rum, AromaMixture):
            raise TypeError(
                'meeting_place.raspberry_rum must be an AromaMixture object.'
            )
        return CatKnowledge.learn_aroma(cat=cat, identity='raspberry_rum', components=raspberry_rum.aroma_profile, source='direct_raspberry_rum_experience')

    def learn_cat_aroma(self, observer, observed_cat):
        aroma = observed_cat.aroma.current()
        return CatKnowledge.learn_aroma(cat=observer, identity=observed_cat.aroma.identity, components=aroma, source='direct_cat_contact')

    def learn_cronenberg_aroma(self, cat, cronenberg):
        aroma = cronenberg.aroma.current()
        return CatKnowledge.learn_aroma(cat=cat, identity='cronenberg', components=aroma, source='direct_cronenberg_encounter')

    def learn_aroma(self, cat, identity, components, source='direct_experience'):
        return CatKnowledge.learn_aroma(cat=cat, identity=identity, components=components, source=source)

    def add_surface_aroma(self, cat, source, components, intensity=1.0, decay_rate=0.03):
        return cat.aroma.add_surface(source=source, components=components, intensity=intensity, decay_rate=decay_rate)

    def current_aroma(self, cat):
        return cat.aroma.current()

    def decay_cat_aroma(self, cat, ticks=1):
        return cat.aroma.decay(ticks=ticks)

    def activate_for_cronenberg_overpopulation(
        self,
        cat,
        hunt_quota=10,
    ):
        if not isinstance(
            cat,
            Cat,
        ):
            return (
                CatOverpopulationActivationDeniedResult(
                    reason="invalid_cat",
                )
            )

        if cat.type != "cat":
            return (
                CatOverpopulationActivationDeniedResult(
                    reason="not_a_cat",
                    cat=cat.name,
                )
            )

        if not self.can_travel(
            cat,
            via="boxes",
        ):
            return (
                CatOverpopulationActivationDeniedResult(
                    reason="box_travel_unavailable",
                    cat=cat.name,
                )
            )

        eaten = int(
            cat.cronenbergs_eaten
        )

        hunt_quota = int(
            hunt_quota
        )

        if eaten < hunt_quota:
            intent = (
                "hunt_nearest_cronenberg"
            )
        else:
            intent = (
                "return_to_bar"
            )

        cat.state = (
            "aware_of_cronenberg_overpopulation"
        )

        cat.suggested_intent = intent
        cat.hunt_quota = hunt_quota

        cat.overpopulation_response_available = (
            True
        )

        event = (
            CatOverpopulationActivatedEvent(
                cat=cat.name,
                suggested_intent=intent,
                cronenbergs_eaten=eaten,
                hunt_quota=hunt_quota,
            )
        )

        self.emit_event(
            event
        )

        return event

    def offer_navigation_for_suggested_intent(
        self,
        cat,
        cronenbergs=None,
        step_size=None,
    ):
        return (
            self.navigation_system
            .offer_navigation_for_suggested_intent(
                cat=cat,
                cronenbergs=cronenbergs,
                step_size=step_size,
            )
        )

    def accept_navigation_offer(
        self,
        cat,
    ):
        return (
            self.navigation_system
            .accept_navigation_offer(
                cat
            )
        )

    def decline_navigation_offer(
        self,
        cat,
    ):
        return (
            self.navigation_system
            .decline_navigation_offer(
                cat
            )
        )

    def decide_navigation_offer(
        self,
        cat,
        rng=None,
        acceptance_chance=0.7,
    ):
        return (
            self.navigation_system
            .decide_navigation_offer(
                cat=cat,
                rng=rng,
                acceptance_chance=
                    acceptance_chance,
            )
        )


    def observe_cat(self, cat, vision_radius=None):
        return self.perception.observe(cat=cat, vision_radius=vision_radius)

    def think_and_act(
        self,
        cat,
        quantum_roll=None,
        vision_radius=None,
        cronenbergs=None,
        step_size=None,
    ):
        observations = (
            self.observe_cat(
                cat=cat,
                vision_radius=
                    vision_radius,
            )
        )

        if not observations.observed:
            return (
                CatThoughtCycleFailedResult(
                    cat=getattr(
                        cat,
                        "name",
                        None,
                    ),
                    observation=
                        observations,
                )
            )

        decision = (
            CatMind.decide(
                cat=cat,
                observations=
                    observations,
                quantum_roll=
                    quantum_roll,
            )
        )

        if isinstance(
            decision,
            CatIntentionNotSelectedResult,
        ):
            return (
                CatThoughtCycleFailedResult(
                    cat=cat.name,
                    observation=
                        observations,
                    decision=
                        decision,
                )
            )

        if not isinstance(
            decision,
            CatIntentionSelectedEvent,
        ):
            raise TypeError(
                "Cat thought cycle requires "
                "a cat intention decision object."
            )

        execution = (
            self.execute_cat_intention(
                cat=cat,
                cronenbergs=
                    cronenbergs,
                step_size=
                    step_size,
            )
        )

        event = (
            CatThoughtCycleCompletedEvent(
                cat=cat.name,
                observations=
                    observations,
                decision=
                    decision,
                execution=
                    execution,
            )
        )

        self.emit_event(
            event
        )

        return event


    def advance_cat_quantum_exploration(
        self,
        cat,
        rng=None,
    ):
        transfer_system = getattr(
            self.universe,
            "cat_box_transfer",
            None,
        )

        if transfer_system is None:
            return (
                CatQuantumExplorationNotAdvancedResult(
                    cat=cat.name,
                    reason=(
                        "cat_box_transfer_unavailable"
                    ),
                )
            )

        return (
            transfer_system
            .advance_quantum_exploration(
                cat=cat,
                rng=rng,
            )
        )


    def advance_cat_quantum_return(
        self,
        cat,
        rng=None,
    ):
        transfer_system = getattr(
            self.universe,
            "cat_box_transfer",
            None,
        )

        if transfer_system is None:
            return (
                CatQuantumReturnNotAdvancedResult(
                    cat=cat.name,
                    reason=(
                        "cat_box_transfer_unavailable"
                    ),
                )
            )

        return (
            transfer_system
            .advance_quantum_return(
                cat=cat,
                rng=rng,
            )
        )


    def execute_cat_intention(self, cat, cronenbergs=None, step_size=None):
        return self.intention_executor.execute_current_intention(cat=cat, cronenbergs=cronenbergs, step_size=step_size)

    def can_travel(self, cat, via):
        if cat.type != 'cat':
            return False
        access_rules = self.access_rules

        if not access_rules.can_access_anywhere:
            return False

        return via in access_rules.access_via

    def emit_event(self, event):
        self.events.append(event)
        self.write_to_world()
        UniverseLogger.event(f'CATS EVENT: {event}')

    def tick(
        self,
    ):
        self._clear_events()

        self.tick_count += 1

        UniverseLogger.event(
            f"CATS TICK {self.tick_count}"
        )

        cat_results = []
        group_results = []
        errors = []
        cronenbergs_created = []

        for cat in list(
            self.cats
        ):
            result = (
                self._run_cat_tick_operation(
                    cat=cat,
                    operation=
                        self._tick_cat_autonomously,
                )
            )

            cat_results.append(
                result
            )

            if not result.ok:
                errors.append(
                    result
                )

                if (
                    result.cronenberg_id
                    is not None
                ):
                    cronenbergs_created.append(
                        result.cronenberg_id
                    )

        group_results.extend(
            self._tick_groups()
        )

        for result in group_results:
            if not result.ok:
                errors.append(
                    result
                )

                if (
                    result.cronenberg_id
                    is not None
                ):
                    cronenbergs_created.append(
                        result.cronenberg_id
                    )

        report = (
            CatsTickCompletedEvent(
                tick=self.tick_count,
                cats=tuple(
                    cat_results
                ),
                groups=tuple(
                    group_results
                ),
                errors=tuple(
                    errors
                ),
                cronenbergs_created=tuple(
                    cronenbergs_created
                ),
            )
        )

        self.emit_event(
            report
        )

        return report


    def _continue_day0_social_route(
        self,
        cat,
        needs_event,
    ):
        from cats.cat_intention_state import (
            CatApproachCatTarget,
        )
        from cats.cat_basic_intention_result_state import (
            CatApproachStartedEvent,
            CatApproachCompletedEvent,
        )
        from core.entity.components import SpatialVector3
        from universe.quantum_cat_route_advance_state import (
            QuantumCatRouteAdvancedEvent,
        )

        universe = self.universe

        runtime = getattr(
            universe, "_day0_concurrent_run", None
        )

        bar = getattr(universe, "meeting_place", None)

        if (
            runtime is None
            or bar is None
            or runtime.bar is not bar
            or universe.physical_universe_started
            or cat.current_layer != "meeting_place"
        ):
            return None

        if sum(item is cat for item in bar.entities) != 1:
            raise RuntimeError(
                "Invalid local cat membership."
            )

        space = universe.quantum_space
        route = space.find_cat_route(cat.name)

        if route is None:
            return None

        destination = route.destination

        if (
            not isinstance(destination, str)
            or not destination.startswith("cat:")
        ):
            return None

        def release(old_route):

            if old_route.observation_active:
                old_route.stop_observation()

            if (
                getattr(cat, "active_route_id", None)
                == old_route.route_id
            ):
                del cat.active_route_id
                cat.navigation_target = None

            execution = cat.mind.active_body_execution

            if (
                isinstance(execution, CatApproachStartedEvent)
                and execution.route_id == old_route.route_id
            ):
                cat.mind.active_body_execution = None

        intention = cat.mind.current_intention
        execution = cat.mind.active_body_execution

        if (
            intention is None
            or intention.type != "approach_cat"
            or not isinstance(
                intention.target, CatApproachCatTarget
            )
            or not isinstance(
                execution, CatApproachStartedEvent
            )
            or execution.route_id != route.route_id
            or getattr(cat, "active_route_id", None)
                != route.route_id
            or destination !=
                f"cat:{intention.target.cat_name}"
            or route.current_position != cat.position
        ):
            release(route)
            return None

        target_name = intention.target.cat_name

        matches = [
            item for item in self.cats
            if item is not cat
            and item.name == target_name
        ]

        if len(matches) != 1:
            release(route)
            return None

        target = matches[0]

        if (
            target.current_layer != "meeting_place"
            or not getattr(target, "active", True)
            or not isinstance(target.position, SpatialVector3)
            or sum(item is target for item in bar.entities) != 1
        ):
            release(route)
            return None

        def completed(result):

            return CatAutonomousTickCompletedEvent(
                cat=cat.name,
                mode="social_navigation",
                result=result,
                needs=needs_event,
                needs_after_action=CatNeedSystem.apply_action(
                    cat, "approach_cat"
                ),
                completed=True,
            )

        def meet_at_current_position():

            release(route)

            result = self.execute_cat_intention(cat)

            if not isinstance(
                result, CatApproachCompletedEvent
            ):
                raise RuntimeError(
                    "Local social arrival did not complete."
                )

            CatMind.clear_intention(
                cat,
                reason="social_approach_completed",
            )

            return completed(result)

        if cat.position.is_close_to(
            target.position, tolerance=1e-09
        ):
            return meet_at_current_position()

        endpoint = (
            route.route_steps[-1]
            if route.route_steps
            else route.start_position
        )

        # A living target may move between cat ticks.
        if endpoint != target.position:

            release(route)

            started = self.execute_cat_intention(cat)

            if not isinstance(
                started, CatApproachStartedEvent
            ):
                raise RuntimeError(
                    "Local social replanning failed."
                )

            route = space.find_cat_route(cat.name)

            if (
                route is None
                or route.route_id != started.route_id
                or route.destination != destination
                or route.current_position != cat.position
                or not route.route_steps
                or route.route_steps[-1] != target.position
            ):
                raise RuntimeError(
                    "Invalid replanned social route."
                )

        # This route is local to the bar.
        # Quantum-layer obstacles are not local obstacles.
        movement = space.advance_cat_route(
            cat=cat,
            cronenbergs=[],
            encounter_system=universe.cat_cronenberg_encounter,
            universe=universe,
        )

        if not isinstance(
            movement, QuantumCatRouteAdvancedEvent
        ):
            raise TypeError(
                "Unexpected local social route result."
            )

        if route.has_arrived:

            if not cat.position.is_close_to(
                target.position, tolerance=1e-09
            ):
                release(route)
                return completed(movement)

            return meet_at_current_position()

        return completed(movement)


    def _admit_day0_cat_at_bar_door(self, cat):

        from meeting_place.cat_arrival_state import (
            CatBarArrivalResult,
        )
        from universe.universe_phase_transaction import (
            UniversePhaseTransaction,
        )

        universe = self.universe

        runtime = getattr(
            universe,
            "_day0_concurrent_run",
            None,
        )

        bar = getattr(universe, "meeting_place", None)

        if (
            runtime is None
            or bar is None
            or runtime.bar is not bar
            or universe.physical_universe_started
        ):
            return None

        if (
            not isinstance(cat, Cat)
            or not getattr(cat, "active", True)
            or cat.current_layer != "quantum_layer"
            or cat.state != "at_bar_front_door"
            or cat.position !=
                universe.quantum_space.bar_front_door.position
        ):
            return None

        if sum(item is cat for item in self.cats) != 1:
            raise RuntimeError(
                "Canonical cat registration required."
            )

        wrappers = [
            entity
            for entity in universe.entities
            if getattr(entity, "cat_data", None) is cat
        ]

        if len(wrappers) != 1:
            return None

        wrapper = wrappers[0]

        # Do not bypass accounted guest visits.
        if (
            getattr(cat, "time_position", None) is not None
            or getattr(wrapper, "time_position", None) is not None
        ):
            return None

        if any(entity is cat for entity in bar.entities):
            raise RuntimeError(
                "Cat presence and bar membership disagree."
            )

        def admit():

            result = bar.admit_cat(cat)

            if not isinstance(result, CatBarArrivalResult):
                raise TypeError(
                    "Canonical cat arrival result required."
                )

            count = sum(
                entity is cat
                for entity in bar.entities
            )

            if result.entered:

                if (
                    result.already_inside
                    or count != 1
                    or cat.current_layer != "meeting_place"
                    or cat.location != "meeting_place"
                ):
                    raise RuntimeError(
                        "Incomplete cat bar admission."
                    )

                if cat.state == "at_bar_front_door":
                    cat.state = "at_bar"

                cat.memory.remember(
                    event_type="bar_entry",
                    universe_tick=universe.universe_tick,
                    location="meeting_place",
                    participants=["bouncer", "bartender"],
                    details=result,
                )

            elif (
                count != 0
                or cat.current_layer != "quantum_layer"
            ):
                raise RuntimeError(
                    "Denied cat admission changed presence."
                )

            return result

        return UniversePhaseTransaction.execute(
            universe,
            "meeting_place",
            admit,
            target=(
                bar,
                cat,
                wrapper,
                universe.world,
            ),
        )


    def _continue_autonomous_bar_route(
        self,
        cat,
        needs_event,
    ):
        from .cat_navigation_offer_state import (
            CatNavigationOfferState,
        )
        from universe.quantum_cat_route_advance_state import (
            QuantumCatRouteAdvancedEvent,
            QuantumCatRouteAlreadyArrivedResult,
            QuantumCatRouteDetouredEvent,
            QuantumCatRouteParadoxResult,
        )

        offer = cat.navigation_offer

        if (
            not isinstance(offer, CatNavigationOfferState)
            or not offer.accepted
            or offer.declined
            or offer.suggested_intent != "return_to_bar"
            or getattr(cat, "intent", None) != "return_to_bar"
        ):
            return None

        space = getattr(self.universe, "quantum_space", None)

        if space is None:
            return None

        route = space.find_cat_route(cat.name)

        def release():
            if (
                route is not None
                and route.route_id == offer.route_id
                and route.observation_active
            ):
                route.stop_observation()

            if cat.navigation_offer is offer:
                cat.navigation_offer = None

            if (
                getattr(cat, "active_route_id", None)
                == offer.route_id
            ):
                del cat.active_route_id
                if getattr(cat, "intent", None) == "return_to_bar":
                    del cat.intent

            if cat.suggested_intent == "return_to_bar":
                cat.suggested_intent = None

            execution = cat.mind.active_body_execution

            if getattr(execution, "route_id", None) == offer.route_id:
                cat.mind.active_body_execution = None

        intention = cat.mind.current_intention

        if (
            intention is None
            or intention.type != "visit_bar"
            or cat.current_layer != "quantum_layer"
            or route is None
            or route.route_id != offer.route_id
            or route.route_id != getattr(cat, "active_route_id", None)
            or route.destination != "bar_front_door"
            or route.current_position != cat.position
        ):
            release()
            return None

        endpoint = (
            route.route_steps[-1]
            if route.route_steps
            else route.start_position
        )

        if endpoint != space.bar_front_door.position:
            release()
            return None

        local_cronenbergs = [
            item for item in self.universe.cronenbergs
            if getattr(item, "location", None) == "quantum_layer"
            and getattr(item, "current_layer", None) != "meeting_place"
        ]

        result = space.advance_cat_route(
            cat=cat,
            cronenbergs=local_cronenbergs,
            encounter_system=self.universe.cat_cronenberg_encounter,
            universe=self.universe,
        )

        arrival = None

        if isinstance(result, QuantumCatRouteDetouredEvent):
            # The existing route engine records the detour
            # coordinate; the cat must also occupy that position.
            if cat.position != result.position:
                cat.move_to(result.position)

        elif isinstance(result, QuantumCatRouteParadoxResult):
            release()
            CatMind.clear_intention(
                cat,
                reason="bar_route_paradox",
            )

        elif isinstance(
            result,
            (
                QuantumCatRouteAdvancedEvent,
                QuantumCatRouteAlreadyArrivedResult,
            ),
        ):
            if route.has_arrived:
                if cat.position != space.bar_front_door.position:
                    raise RuntimeError(
                        "Bar route ended away from the door."
                    )

                release()

                cat.state = "at_bar_front_door"

                CatMind.clear_intention(
                    cat,
                    reason="bar_front_door_reached",
                )

                arrival = self._admit_day0_cat_at_bar_door(
                    cat
                )

        else:
            raise TypeError(
                "Unexpected autonomous bar route result."
            )

        return CatAutonomousTickCompletedEvent(
            cat=cat.name,
            mode=(
                "bar_navigation"
                if arrival is None
                else "bar_admission"
            ),
            result=(
                result
                if arrival is None
                else arrival
            ),
            needs=needs_event,
            needs_after_action=CatNeedSystem.apply_action(
                cat,
                "visit_bar",
            ),
            completed=True,
        )


    def _tick_cat_autonomously(
        self,
        cat,
    ):
        if not getattr(
            cat,
            "active",
            True,
        ):
            return (
                CatAutonomousTickSkippedResult(
                    cat=cat.name,
                    reason="inactive",
                )
            )

        quantum_return = getattr(
            cat,
            "quantum_return",
            None,
        )

        if (
            quantum_return is not None
            and not isinstance(
                quantum_return,
                CatQuantumReturnState,
            )
        ):
            raise TypeError(
                "Cat quantum return state "
                "must be CatQuantumReturnState."
            )

        if (
            isinstance(
                quantum_return,
                CatQuantumReturnState,
            )
            and quantum_return.active
        ):
            result = (
                self.advance_cat_quantum_return(
                    cat
                )
            )

            return (
                CatAutonomousTickCompletedEvent(
                    cat=cat.name,
                    mode="quantum_return",
                    result=result,
                    completed=True,
                )
            )

        quantum_exploration = getattr(
            cat,
            "quantum_exploration",
            None,
        )

        if (
            quantum_exploration is not None
            and not isinstance(
                quantum_exploration,
                CatQuantumExplorationState,
            )
        ):
            raise TypeError(
                "Cat quantum exploration state "
                "must be "
                "CatQuantumExplorationState."
            )

        if (
            isinstance(
                quantum_exploration,
                CatQuantumExplorationState,
            )
            and quantum_exploration.active
        ):
            result = (
                self.advance_cat_quantum_exploration(
                    cat
                )
            )

            return (
                CatAutonomousTickCompletedEvent(
                    cat=cat.name,
                    mode=(
                        "quantum_exploration"
                    ),
                    result=result,
                    completed=True,
                )
            )

        if getattr(
            cat,
            "position",
            None,
        ) is None:
            return (
                CatAutonomousTickSkippedResult(
                    cat=cat.name,
                    reason="no_position",
                )
            )

        needs_event = (
            CatNeedSystem.advance(
                cat
            )
        )

        navigation = self._continue_autonomous_bar_route(
            cat,
            needs_event,
        )

        if navigation is not None:
            return navigation

        social_navigation = (
            self._continue_day0_social_route(
                cat,
                needs_event,
            )
        )

        if social_navigation is not None:
            return social_navigation

        thought = (
            self.think_and_act(
                cat=cat,
                cronenbergs=
                    getattr(
                        self.universe,
                        "cronenbergs",
                        [],
                    ),
            )
        )

        if not isinstance(
            thought,
            (
                CatThoughtCycleFailedResult,
                CatThoughtCycleCompletedEvent,
            ),
        ):
            raise TypeError(
                "Cat autonomous tick thought "
                "must be a thought cycle result."
            )

        decision = (
            thought.decision
        )

        if isinstance(
            decision,
            CatIntentionSelectedEvent,
        ):
            intention_type = (
                decision.intention
            )

        elif isinstance(
            decision,
            CatIntentionNotSelectedResult,
        ):
            intention_type = None

        elif decision is None:
            intention_type = None

        else:
            raise TypeError(
                "Cat autonomous tick thought "
                "decision must be a cat mind "
                "decision result object."
            )

        if intention_type is None:
            current = (
                cat.mind.current_intention
            )

            intention_type = (
                current.type
                if current is not None
                else None
            )

        needs_after_action = (
            CatNeedSystem.apply_action(
                cat,
                intention_type,
            )
        )

        return (
            CatAutonomousTickCompletedEvent(
                cat=cat.name,
                mode="thought_cycle",
                needs=
                    needs_event,
                needs_after_action=
                    needs_after_action,
                thought=
                    thought,
                completed=
                    thought.completed,
            )
        )


    def _tick_groups(self):
        group_system = getattr(self, 'group_system', None)
        if group_system is None:
            return []
        from .cat_group_lifecycle_system import CatGroupLifecycleSystem
        lifecycle = getattr(self, 'group_lifecycle_system', None)
        if lifecycle is None or lifecycle.group_system is not group_system:
            lifecycle = CatGroupLifecycleSystem(group_system)
            self.group_lifecycle_system = lifecycle
        results = []
        for group_id in list(group_system.groups):
            result = self._run_group_tick_operation(group_id=group_id, operation=lifecycle.advance)
            results.append(result)
        return results

    def _run_cat_tick_operation(
        self,
        cat,
        operation,
    ):
        try:
            value = operation(
                cat
            )

            return (
                CatTickOperationResult(
                    cat=cat.name,
                    result=value,
                )
            )

        except Exception as error:
            return self._cat_tick_error(
                error=error,
                source_component=
                    f"cat:{cat.name}",
                source_operation=
                    "autonomous_tick",
                cat_name=
                    cat.name,
            )


    def _run_group_tick_operation(
        self,
        group_id,
        operation,
    ):
        try:
            value = operation(
                group_id,
                self.cats,
            )

            return (
                CatGroupTickOperationResult(
                    group_id=
                        group_id,
                    result=
                        value,
                )
            )

        except Exception as error:
            return self._cat_tick_error(
                error=error,
                source_component=
                    f"cat_group:{group_id}",
                source_operation=
                    "lifecycle_advance",
                group_id=
                    group_id,
            )


    def _cat_tick_error(
        self,
        error,
        source_component,
        source_operation,
        cat_name=None,
        group_id=None,
    ):
        UniverseLogger.event(
            "CATS TICK ERROR: "
            f"SOURCE={source_component}."
            f"{source_operation} "
            f"ERROR={type(error).__name__}: "
            f"{error}"
        )

        cronenberg = None

        create_cronenberg = getattr(
            self.universe,
            "create_cronenberg_from_quantum_error",
            None,
        )

        if callable(
            create_cronenberg
        ):
            cronenberg = (
                create_cronenberg(
                    error=error,
                    source_component=
                        source_component,
                    source_operation=
                        source_operation,
                )
            )

        return (
            CatTickErrorResult(
                source_component=
                    source_component,
                source_operation=
                    source_operation,
                error_type=
                    type(error).__name__,
                error_message=
                    str(error),
                cat_name=
                    cat_name,
                group_id=
                    group_id,
                cronenberg_id=
                    getattr(
                        cronenberg,
                        "id",
                        None,
                    ),
            )
        )


    def _clear_events(self):
        self.events.clear()
