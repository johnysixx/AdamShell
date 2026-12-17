from core.entity.components import SpatialVector3
from universe.local_time_schedule import (
    root_entity_tick_allowed,
    uses_base_entity_tick,
)
from core.entity.entity_presence_state import (
    LocalTimeAuthority,
)
from universe.reference_time_dispatch import (
    advance_reference_tick,
)
from core.entity.social_entity import _entity_attr_setdefault
from lifecycle import LifeCycleSystem
from cats.cat_lifecycle import CatLifeCycleHandler
import uuid
from typing import Self
from core.entity.factory import EntityFactory
from core.interaction.result_state import (
    InteractionConflictRecord,
)
from cats import Cats
from core.entity.profile_resolver import EntityProfileResolver
from core.entity.quantum_die import QuantumDie
from core.entity.quantum_die_box import QuantumDieBox
from universe.quantum_universe_space import QuantumUniverseSpace
from universe.big_bang import BigBang
from cats.cat_development_stage import CatDevelopmentStage
from cats.cat_quantum_box_origin_state import CatQuantumBoxOriginState
from core.entity.quantum_box import QuantumBox
from core.entity.quantum_box_operation_result_state import (
    QuantumBoxCollapsedEvent,
)
from universe.universe_statistics import UniverseStatistics
from universe.cronenberg_population_statistics import CronenbergPopulationStatistics
from universe.cronenberg_manifestation_state import (
    CronenbergManifestedEvent,
)
from universe.logger import UniverseLogger
from core.entity.cronenberg import Cronenberg
from quantum.error_boundary import QuantumErrorBoundary
from quantum.event_bus import QuantumEventBus
from quantum.d20_registry import D20Registry
from quantum.quantum_die_resolver import QuantumDieResolver
from quantum.cronenberg_pair_encounter import CronenbergPairEncounter
from quantum.cronenberg_pair_encounter_resolver import CronenbergPairEncounterResolver
from universe.law_registry import LawRegistry
from quantum.death_ripple import QuantumDeathRipple
from cats.cronenberg_encounter import CatCronenbergEncounter
from quantum.cat_box_transfer import CatQuantumBoxTransfer
from cats.cat_door_registry import CatDoorRegistry
from universe.cat_recipient_registry import CatRecipientRegistry
from universe.aroma_residue import AromaResidue
from universe.physics_layers import UniversePhysicsLayers
from universe.physics_state import (
    UniverseGravityState,
    UniverseTimeState,
)
from universe.quantum_state import UniverseQuantumState
from universe.quantum_tick_result_state import (
    UniverseQuantumTickResult,
)
from universe.quantum_tick_advanced_state import (
    UniverseQuantumTickAdvancedEvent,
)
from universe.quantum_clock_replayer import (
    UniverseQuantumClockReplayer,
)
from universe.quantum_history_replayer import (
    UniverseQuantumHistoryReplayer,
)
from universe.atomic_symbolic_quantum_replayer import (
    AtomicSymbolicQuantumReplayer,
)
from universe.symbolic_replay_outbox import (
    SymbolicReplayOutbox,
)
from universe.symbolic_replay_outbox_store import (
    SymbolicReplayOutboxStore,
)
from universe.quantum_lifecycle_timeline import (
    UniverseQuantumLifecycleTimeline,
)
from universe.spacetime import UniverseSpacetimeState
from universe.universe_lifecycle_state import (
    UniverseLifecycleState,
)
from universe.universe_history_state import (
    UniverseHistorySnapshot,
)
from universe.quantum_box_creation_state import (
    QuantumBoxCreatedEvent,
)
from universe.quantum_box_disappearance_state import (
    QuantumBoxDisappearedEvent,
)
from universe.quantum_box_lifecycle_replayer import (
    QuantumBoxLifecycleReplayer,
)
from universe.quantum_box_lifecycle_operations import (
    QuantumBoxLifecycleOperations,
)
from universe.quantum_box_open_transaction import (
    QuantumBoxOpenTransaction,
)
from universe.quantum_tick_transaction import (
    QuantumTickTransaction,
)
from universe.cronenberg_publication_transaction import (
    CronenbergPublicationTransaction,
)
from universe.cronenberg_encounter_batch_transaction import (
    CronenbergEncounterBatchTransaction,
)
from universe.entity_tick_transaction import (
    EntityTickTransaction,
)
from universe.universe_phase_transaction import (
    UniversePhaseTransaction,
)
from universe.universe_tick_result_state import (
    UniverseTickPhaseCompletedResult,
    UniverseTickPhaseErrorResult,
    UniverseTickPhaseSkippedResult,
    UniverseTickReport,
)
from universe.cronenberg_quantum_result_state import (
    CronenbergQuantumCounterpartAlreadyExistsResult,
    CronenbergQuantumCounterpartCreatedEvent,
    CronenbergQuantumCounterpartCreatedResult,
    CronenbergQuantumPairConsumedEvent,
    CronenbergQuantumPairConsumptionResult,
    CronenbergQuantumPairMergedEvent,
    CronenbergQuantumPairMergeResult,
)

from universe.manifestation_result_state import (
    CatManifestationResult,
    CatManifestedEvent,
    EmptyQuantumBoxOpenedEvent,
)

class Universe:

    def __init__(self, universe_id=None):
        self.id = universe_id or 'root'
        self.entropy = 0
        self.pressure = 0
        self.universe_tick = 0
        self._local_time_schedule = None
        self._reference_tick_in_progress = False
        self.universe_history = []
        self.energy_pool = 100
        self.last_pressure_cost = 0.0
        self.last_energy_gain = 0.0
        self.last_energy_delta = 0.0
        self.last_classical_entropy_delta = 0.0
        self.classical_entropy_total = 0.0
        self.max_entities = 50
        self.conflict_history = []
        self.conflict_pressure = 0
        self.threshold = 3
        self.entities = []
        self.entity_memory = {}
        self.physics_model = 'symbolic_classical'
        self.physics_layers = UniversePhysicsLayers()
        self.quantum_die_resolver = QuantumDieResolver(self)
        self.cronenberg_pair_encounter = CronenbergPairEncounter()
        self.cronenberg_pair_encounter_resolver = CronenbergPairEncounterResolver(self)
        self.active_cronenberg_pair_encounters = set()
        self.quantum_die = QuantumDie(resolver=self.quantum_die_resolver)
        self.quantum_boxes = []
        self.quantum_events = []
        self.quantum_clock_events = []
        self.symbolic_replay_outbox = []
        self._symbolic_replay_dispatching = False
        self.cronenbergs = []
        self.cronenberg_count = 0
        self.quantum_event_bus = QuantumEventBus()
        self.d20_registry = D20Registry()
        self.law_registry = LawRegistry()
        self.d20_registry.register(self.quantum_die)
        self.quantum_death_ripple = QuantumDeathRipple(self.d20_registry)
        self.cat_cronenberg_encounter = CatCronenbergEncounter()
        self.cat_box_transfer = CatQuantumBoxTransfer(self)
        self.cat_door_registry = CatDoorRegistry()
        self.cat_recipient_registry = CatRecipientRegistry()
        self.quantum_event_bus.subscribe('cronenberg_hunted', self.quantum_death_ripple.on_cronenberg_hunted)
        self.statistics = UniverseStatistics()
        self.cronenberg_population_statistics = CronenbergPopulationStatistics(self)
        self.quantum_state = UniverseQuantumState()
        self.physics = {'light': False, 'space': False, 'time': False, 'gravity': False}
        self.world = {}
        self.spacetime = None
        self.big_bang = None
        self.big_bang_started = False
        self._big_bang_in_progress = False
        self.physical_universe_started = False
        self.universe_exists = False
        self.state = UniverseLifecycleState.PRE_UNIVERSE
        self.factory = EntityFactory()
        self.quantum_error_boundary = QuantumErrorBoundary(cronenberg_factory=self.create_cronenberg_from_quantum_error)
        self.life_cycle_system = LifeCycleSystem(self)
        self.cat_life_cycle_handler = CatLifeCycleHandler(self)
        self.life_cycle_system.register(self.cat_life_cycle_handler)
        UniverseLogger.boot(f'Root reality prepared: {self.id}')
        UniverseLogger.boot('Physical universe has not started yet.')

    @property
    def state(self):
        return self._state

    @state.setter
    def state(self, state):
        if not isinstance(
            state,
            UniverseLifecycleState,
        ):
            raise TypeError(
                "Universe lifecycle state must use "
                "UniverseLifecycleState."
            )

        self._state = state

    @property
    def snapshot(self):
        geometry_state = None
        if hasattr(self, 'quantum_space'):
            geometry_state = self.quantum_space.geometry_engine.public_state
        quantum_layer_map = {'tick': self.universe_tick, 'boxes': [box.public_state for box in self.quantum_boxes if getattr(box, 'current_layer', None) == 'quantum_layer'], 'space': self.quantum_space.public_state if hasattr(self, 'quantum_space') else {}}
        snapshot = {'universe_id': self.id, 'tick': self.universe_tick, 'energy': self.energy_pool, 'pressure': self.pressure, 'entropy': self.entropy, 'statistics': self.statistics.public_state, 'geometry': geometry_state, 'quantum_layer_map': quantum_layer_map}
        snapshot["word_replay_state"] = {
            "light": getattr(self, "light", None),
            "space": getattr(self, "space", None),
            "chaos": getattr(self, "chaos", None),
            "order": getattr(self, "order", None),
            "deep": getattr(self, "deep", None),
            "rules_modified": getattr(
                self, "rules_modified", None
            ),
        }
        snapshot["symbolic_replay_outbox"] = [
            event.to_dict()
            for event in self.symbolic_replay_outbox
        ]
        return snapshot

    def _require_managed_origin_access(self):
        if getattr(
            self,
            "_g01_managed_origin_gate",
            None,
        ) is None:
            return

        if getattr(
            self,
            "_g01_physical_origin_in_progress",
            False,
        ):
            return

        if getattr(
            self,
            "physical_origin_receipt",
            None,
        ) is not None:
            return

        raise RuntimeError(
            "Managed physical origin requires "
            "the energy-backed transaction."
        )

    def start_big_bang(self):
        self._require_managed_origin_access()

        if self._big_bang_in_progress:
            raise RuntimeError(
                "Big Bang is already in progress."
            )

        if self.big_bang_started:
            UniverseLogger.event(
                'BIG BANG ALREADY STARTED'
            )

            if (
                self.big_bang is None
                or self.big_bang.result is None
            ):
                raise RuntimeError(
                    "Started Big Bang has no "
                    "runtime result."
                )

            return self.big_bang.result

        previous_origin = (
            self.big_bang,
            self.big_bang_started,
            self.physical_universe_started,
            self.universe_exists,
            self.state,
        )

        previous_world = self.world.copy()

        self._big_bang_in_progress = True

        try:
            candidate = BigBang(self)

            result = candidate.explode()

            self.big_bang = candidate
            self.big_bang_started = True
            self.physical_universe_started = True
            self.universe_exists = True
            self.state = (
                UniverseLifecycleState.PHYSICAL_UNIVERSE
            )

            UniverseLogger.boot(
                'PHYSICAL UNIVERSE STARTED'
            )
            UniverseLogger.boot(
                'THE UNIVERSE EXISTS'
            )

            return result

        except BaseException:
            (
                self.big_bang,
                self.big_bang_started,
                self.physical_universe_started,
                self.universe_exists,
                self.state,
            ) = previous_origin

            self.world.clear()
            self.world.update(previous_world)

            raise

        finally:
            self._big_bang_in_progress = False

    def hear(self, word, *, _event_sink=None):
        # Normal calls emit immediately. Transactional replay
        # can collect the same canonical events until commit.
        emit = (
            UniverseLogger.event
            if _event_sink is None
            else _event_sink
        )

        if word.name == 'LetThereBeLight':
            self.light = True
            emit('Light is created.')
        elif word.name == 'LetThereBeSpace':
            self.space = True
            self.chaos = False
            self.order = True
            emit('Space is separated from chaos.')
        elif word.name == 'LetThereBeDeep':
            self.deep = True
            emit('The Deep emerges from void.')
        elif word.name == 'RewriteRule':
            self.rules_modified = True
            emit('Reality rules are evolving...')

    def register_conflicts(self, conflicts):
        if not conflicts:
            return

        conflicts = tuple(conflicts)

        if not all(
            isinstance(conflict, InteractionConflictRecord)
            for conflict in conflicts
        ):
            raise TypeError(
                "Universe conflict history requires "
                "InteractionConflictRecord objects."
            )

        self.conflict_history.extend(conflicts)
        self.conflict_pressure += len(conflicts)
        self.check_threshold()
        self.spawn_entities_from_conflicts(conflicts)
        UniverseLogger.event(f'Ă˘ĹˇÂ\xa0 Conflict pressure increased: {self.conflict_pressure}')

    def check_threshold(self):
        if self.conflict_pressure >= self.threshold:
            UniverseLogger.event('Threshold reached reality shift triggered')
            self.trigger_reality_shift()

    def trigger_reality_shift(self):
        self.conflict_pressure = 0
        self.chaos = True
        self.create_entity('TheresholdEvent', streght=3)
        UniverseLogger.event('Reality Shifted new layer formed')

    def create_entity(self, name, streght=1, profile=None):
        entity = self.factory.create(name, self)
        if profile is None:
            profile = EntityProfileResolver.find_profile(world=self.world, technical_name=name)
        entity.profile = profile
        self.add_entity(entity)
        UniverseLogger.event(f'new entity created: {name}')
        return entity

    def spawn_entities_from_conflicts(self, conflicts):
        if not conflicts:
            return
        for c in conflicts:
            key = c.key
            if key == 'light' and self.conflict_pressure > 1:
                self.create_entity('LightEcho', streght=1)
            if key == 'space' and self.conflict_pressure > 1:
                self.create_entity('VoidRipple', streght=1)
            if key == 'deep' and self.conflict_pressure > 1:
                self.create_entity('AbyssSeed', streght=1)

    def tick(self):
        return self.tick_universe()

    def add_entity(self, entity):
        # Registration ownership is distinct from current
        # presence, native world and the entity's local time.
        missing = object()
        previous_owner = getattr(entity, "universe", missing)

        if (
            previous_owner is not missing
            and previous_owner is not None
            and previous_owner is not self
        ):
            raise ValueError(
                "Entity belongs to a different Universe."
            )

        registry = self.entities
        previous_entities = tuple(registry)

        # Python object identity, never display-name equality
        # or domain-specific value equality.
        if any(item is entity for item in previous_entities):
            if previous_owner is not self:
                raise ValueError(
                    "Registered entity has inconsistent ownership."
                )
            return

        previous_policy = getattr(
            entity, "bar_policy", missing
        )

        meeting_place = getattr(
            self, "meeting_place", None
        )

        shelf = (
            meeting_place.glass_shelf
            if meeting_place is not None
            else None
        )

        # Capture the actual registration-owned glass
        # collections without copying domain objects.
        shelf_state = []

        if shelf is not None:
            for name in (
                "personal_glasses",
                "reserved_glasses",
                "shared_glasses",
            ):
                collection = getattr(shelf, name, missing)

                if collection is missing:
                    continue

                if isinstance(collection, dict):
                    contents = tuple(collection.items())
                elif isinstance(collection, list):
                    contents = tuple(collection)
                else:
                    raise TypeError(
                        "Invalid glass shelf collection: "
                        + name
                    )

                shelf_state.append(
                    (name, collection, contents)
                )

        try:
            entity.universe = self
            registry.append(entity)

            entity_type = getattr(entity, "type", None)

            if meeting_place is not None:
                if entity_type == "cat":
                    shelf.appear_shared_glass(
                        kind="beer_mug"
                    )
                elif entity_type == "cronenberg":
                    shelf.appear_shared_glass(
                        kind="shot_glass"
                    )

                profile = getattr(entity, "profile", None)

                decision = (
                    meeting_place.bar_entity_policy.resolve(
                        profile=profile,
                        technical_name=entity.name,
                    )
                )

                entity.bar_policy = decision
                shelf.register_policy_decision(decision)

            UniverseLogger.event(
                f"New entity added: {entity.name}"
            )

        except BaseException:
            # Restore collection identities and membership.
            for name, collection, contents in shelf_state:
                if isinstance(collection, dict):
                    dict.clear(collection)
                    dict.update(collection, contents)
                else:
                    list.__setitem__(
                        collection, slice(None), contents
                    )

                if getattr(shelf, name, missing) is not collection:
                    setattr(shelf, name, collection)

            list.__setitem__(
                registry, slice(None), previous_entities
            )

            if self.entities is not registry:
                self.entities = registry

            # Restore absent attributes as absent, and
            # existing values by their original identity.
            for name, previous in (
                ("bar_policy", previous_policy),
                ("universe", previous_owner),
            ):
                current = getattr(entity, name, missing)

                if previous is missing:
                    if current is not missing:
                        delattr(entity, name)
                elif current is not previous:
                    setattr(entity, name, previous)

            raise

    def update_physics(self):
        self.last_classical_entropy_delta = len(self.entities) * 0.01
        self.classical_entropy_total += self.last_classical_entropy_delta
        self.entropy += self.last_classical_entropy_delta
        if self.quantum_state.enabled:
            self.entropy += self.quantum_state.entropy_delta
        self.pressure = self.entropy / (len(self.entities) + 1)
        if self.spacetime is not None:
            self.pressure += (
                self.spacetime.curvature
            )
        self.energy_pool += len(self.entities) * 0.02
        self.last_energy_gain = 0.05
        self.energy_pool += self.last_energy_gain
        self.last_pressure_cost = self.pressure * 0.1
        self.energy_pool -= self.last_pressure_cost
        self.last_energy_delta = self.last_energy_gain - self.last_pressure_cost

    def enable_physics(self, law):
        self._require_managed_origin_access()

        if getattr(
            self,
            "_g01_managed_origin_gate",
            None,
        ) is not None:

            if (
                law == "time"
                and isinstance(
                    self.physics.get("time"),
                    UniverseTimeState,
                )
            ):
                return

            if (
                law == "gravity"
                and isinstance(
                    self.physics.get("gravity"),
                    UniverseGravityState,
                )
            ):
                return

        if law == 'time':
            self.physics['time'] = (
                UniverseTimeState()
            )
            UniverseLogger.event('Physics enabled: time')
            return
        if law == 'gravity':
            self.physics['gravity'] = (
                UniverseGravityState()
            )
            UniverseLogger.event('Physics enabled: gravity')
            return
        self.physics[law] = True
        UniverseLogger.event(f'Physics enabled: {law}')

    def enable_quantum_layer(self):
        self.physics_layers.enable_quantum()
        self.quantum_state.enable()
        self.physics_model = 'symbolic_quantum'
        if not hasattr(self, 'quantum_die_box'):
            self.quantum_die_box = QuantumDieBox(self.quantum_die)
        if not hasattr(self, 'quantum_space'):
            self.quantum_space = QuantumUniverseSpace(self.quantum_die_box)
        UniverseLogger.event('Quantum layers enabled')

    def boot_physics(self):
        self._require_managed_origin_access()

        self.enable_physics('light')

        # Legacy preparation remains available before
        # physical origin. Live clocks must not restart.
        if (
            not self.big_bang_started
            or not isinstance(
                self.physics.get('time'),
                UniverseTimeState,
            )
        ):
            self.enable_physics('time')

        if (
            not self.big_bang_started
            or not isinstance(
                self.physics.get('gravity'),
                UniverseGravityState,
            )
        ):
            self.enable_physics('gravity')

        self.enable_physics('space')
        self.enable_physics('energy')
        self.bind_spacetime()
        UniverseLogger.event('Physics booted')
        UniverseLogger.event(f'Physics model: {self.physics_model}')
        UniverseLogger.event(f"Physics layers: classical={self.physics_layers.classical} quantum={self.physics_layers.quantum} ")
        UniverseLogger.event(f"Quantum state: enabled={self.quantum_state.enabled} superposition={self.quantum_state.superposition} collapsed={self.quantum_state.collapsed}")

    def tick_time(self):
        # Managed physical time advances exclusively
        # through the canonical spacetime operation.
        # Keep the old API callable for compatibility.
        if getattr(
            self,
            "_g01_managed_origin_gate",
            None,
        ) is not None:
            return

        time_state = self.physics['time']

        if not isinstance(
            time_state,
            UniverseTimeState,
        ):
            return

        pressure = time_state.advance()
        self.energy_pool -= pressure * 0.1
        UniverseLogger.event(f"TIME={time_state.tick}  PRESSURE={time_state.pressure:.2f}  ENERGY={self.energy_pool:.2f}")

    def get_time(self):
        return self.physics['time'].tick

    def get_energy(self):
        return self.energy_pool

    def bind_spacetime(self):
        self._require_managed_origin_access()

        # The canonical physical spacetime has one identity
        # after cosmic origin. Rebinding only republishes it.
        if (
            self.big_bang_started
            and self.spacetime is not None
        ):
            self.world['spacetime'] = self.spacetime
            return

        self.spacetime = UniverseSpacetimeState()
        self.world['spacetime'] = self.spacetime
        UniverseLogger.event('time and space are bound into spacetime')

    def _advance_managed_physical_clock(
        self,
        spacetime,
        gravity,
        curvature_delta,
    ):
        """Advance the two physical clock states together.

        This single-threaded boundary owns the clock
        coordinate, curvature and time pressure only.
        Symbolic energy accounting remains separate.
        """

        from genesis.primordial_evolution_access import (
            require_physical_clock_access,
        )

        require_physical_clock_access(self)

        time_state = self.physics["time"]

        if (
            not self.physical_universe_started
            or not isinstance(
                time_state,
                UniverseTimeState,
            )
        ):
            raise RuntimeError(
                "Managed physical clock is not initialized."
            )

        axis = spacetime.time_axis

        if time_state.tick != axis.tick:
            raise RuntimeError(
                "Physical clock divergence detected."
            )

        if getattr(
            self,
            "_g01_physical_clock_in_progress",
            False,
        ):
            raise RuntimeError(
                "Physical clock advance is already in progress."
            )

        previous_tick = time_state.tick
        previous_pressure = time_state.pressure
        previous_axis_tick = axis.tick
        previous_curvature = spacetime.curvature

        missing = object()

        previous_guard = getattr(
            self,
            "_g01_physical_clock_in_progress",
            missing,
        )

        self._g01_physical_clock_in_progress = True

        try:
            spacetime.advance(curvature_delta)

            time_state.advance()

            if (
                time_state.tick != previous_tick + 1
                or axis.tick != previous_axis_tick + 1
                or time_state.tick != axis.tick
            ):
                raise RuntimeError(
                    "Physical clock advance mismatch."
                )

            if gravity and gravity.enabled:
                UniverseLogger.event(
                    f"SPACETIME TICK={axis.tick} "
                    f"DELTA={curvature_delta:.2f} "
                    f"CURVATURE={spacetime.curvature:.2f}"
                )

        except BaseException:
            time_state.tick = previous_tick
            time_state.pressure = previous_pressure

            axis.tick = previous_axis_tick

            spacetime.curvature = previous_curvature

            raise

        finally:
            if previous_guard is missing:
                del self._g01_physical_clock_in_progress
            else:
                self._g01_physical_clock_in_progress = (
                    previous_guard
                )

    def tick_spacetime(self):

        from genesis.primordial_evolution_access import (
            require_physical_clock_access,
        )

        require_physical_clock_access(self)

        spacetime = self.spacetime

        if spacetime is None:
            UniverseLogger.event('No spacetime bound yet')
            return
        gravity = self.physics['gravity']
        curvature_delta = 0.0
        if gravity and gravity.enabled:
            curvature_delta = (
                gravity.curvature_delta
            )
        if getattr(
            self,
            "_g01_managed_origin_gate",
            None,
        ) is not None:

            self._advance_managed_physical_clock(
                spacetime,
                gravity,
                curvature_delta,
            )

            return

        spacetime.advance(curvature_delta)
        if gravity and gravity.enabled:
            UniverseLogger.event(f"SPACETIME TICK={spacetime.time_axis.tick} DELTA={curvature_delta:.2f} CURVATURE={spacetime.curvature:.2f}")

    def open_quantum_box(self, box_id, observer=None, rng=None):
        return self.quantum_error_boundary.execute(
            operation=lambda: QuantumBoxOpenTransaction.execute(
                self,
                box_id=box_id,
                observer=observer,
                rng=rng,
            ),
            source_component="quantum_box",
            source_operation="open_quantum_box",
        )

    def _open_quantum_box_unprotected(self, box_id, observer=None, rng=None):
        box = next((quantum_box for quantum_box in self.quantum_boxes if quantum_box.id == box_id), None)
        if box is None:
            UniverseLogger.event(f'QUANTUM BOX NOT FOUND: {box_id}')
            return None
        was_collapsed = box.collapse.collapsed
        result = box.collapse_state(cause='opened', observer=observer, tick=self.quantum_state.tick_count, rng=rng)
        self.statistics.record_quantum_collapse()

        if not was_collapsed and box.collapse.collapsed:
            self.quantum_events.append(
                QuantumBoxCollapsedEvent(
                    quantum_box_id=box.id,
                    result=result,
                    cause='opened',
                    observer=observer,
                    tick=self.quantum_state.tick_count,
                )
            )

        if result == 'cat':
            manifestation = self.manifest_cat(
                name=f'cat_from_{box.id}',
                source='quantum_box_opened',
                position=box.position,
                collapse_cause='opened',
                box_id=box.id,
                observer=observer,
            )
            event = manifestation.event
            UniverseLogger.event(f'CAT JUMPS OUT OF QUANTUM BOX: {box.id}')
        else:
            event = EmptyQuantumBoxOpenedEvent(
                box_id=box.id,
                position=box.position,
                observer=observer,
                tick=self.quantum_state.tick_count,
            )
            UniverseLogger.event(f'QUANTUM BOX WAS EMPTY: {box.id}')
        self._remove_quantum_box(
            box,
            cause='opened',
        )
        return event

    def manifest_cat(
        self,
        name,
        source,
        position=None,
        color='black',
        fur_length='short',
        pattern='solid',
        eye_color='green',
        sex='female',
        collapse_cause=None,
        box_id=None,
        observer=None,
    ):
        # Shared Day0 manifestations require a real
        # symbolic quantum coordinate from their birth.
        if (
            position is None
            and getattr(self, "day0_canonical_cats", None)
                is not None
            and source in (
                "day0_fire_ignition",
                "day0_guardian_fire_maintenance",
                "serpent_d20_hidden_roll",
            )
        ):
            position = SpatialVector3.zero()

        cats = getattr(self, 'cats_layer', None)
        if cats is None:
            cats = Cats(self)
            self.cats_layer = cats
        cat = cats.create_cat(name=name, color=color, fur_length=fur_length, pattern=pattern, eye_color=eye_color, sex=sex, origin=source)
        if cat is None:
            return None
        if position is not None:
            if not isinstance(position, SpatialVector3):
                raise TypeError(
                    "Manifested cat position must be a SpatialVector3 object."
                )
            cat.move_to(position)
        if source in {'quantum_box_opened', 'quantum_box_spontaneous_collapse'}:
            self._prepare_quantum_box_cat(cat=cat, source=source)
        entity = self.create_entity(name=name, profile=cat)
        entity.cat_data = cat
        event = CatManifestedEvent(
            cat_name=name,
            source=source,
            position=position,
            tick=self.quantum_state.tick_count,
            collapse_cause=collapse_cause,
            box_id=box_id,
            observer=observer,
        )
        self.quantum_events.append(event)
        self.statistics.record_cat_created()
        UniverseLogger.event(f'CAT MANIFESTED: {name} FROM={source}')
        return CatManifestationResult(
            cat=cat,
            entity=entity,
            event=event,
        )

    def _prepare_quantum_box_cat(self, cat, source):
        learning = cat.learning
        cat.age_days = 98
        cat.developmental_stage = (
            CatDevelopmentStage.JUVENILE
        )

        cat.reproduction.developmental_stage = (
            CatDevelopmentStage.JUVENILE
        )
        cat.quantum_box_origin = (
            CatQuantumBoxOriginState(
                source=source,
            )
        )
        traits = _entity_attr_setdefault(cat, 'special_traits', [])
        for trait in ('quantum_box_cat', 'juvenile_quantum_cat', 'sees_direct_path_to_bar'):
            if trait not in traits:
                traits.append(trait)
        meow = learning.meow_knowledge
        meow.learned = True
        meow.understood = True
        meow.can_speak = True
        meow.teacher = None
        meow.source = 'quantum_box_cat_wisdom'
        meow.learned_on_day = 0
        learning.adult_meowing_learned = True
        learning.human_communication_learned = True
        for skill in learning.skills.records():
            skill.learned = True
            skill.progress = 1.0
            skill.teacher = None
            skill.learned_on_day = 0
        learning.complete = True
        learning.teaching_required = False
        from cats.feline_wisdom import FelineWisdom

        feline_wisdom = (
            FelineWisdom.ensure_state(
                cat
            )
        )

        feline_wisdom.remove_ability(
            'teach_other_cats'
        )

        feline_wisdom.remove_ability(
            'teach_teaching'
        )
        cat.state = 'juvenile_cat_from_quantum_box'
        return cat

    def create_quantum_box(
        self,
        rng=None,
        layer='quantum_layer',
        box_id=None,
    ):
        if box_id is not None and any(
            box.id == box_id
            for box in self.quantum_boxes
        ):
            raise ValueError(
                "Quantum box ID already exists."
            )

        box = QuantumBox(rng=rng, box_id=box_id)
        box.current_layer = layer

        creation_event = QuantumBoxCreatedEvent(
            box_id=box.id,
            position=box.position,
            layer=box.current_layer,
            tick=self.quantum_state.tick_count,
        )

        # Runtime and its creation history must commit
        # together. Preserve the canonical registry objects.
        boxes = self.quantum_boxes
        events = self.quantum_events
        statistics = self.statistics

        if not isinstance(boxes, list) or not isinstance(
            events, list
        ):
            raise TypeError(
                "Quantum box creation requires list registries."
            )

        boxes_before = tuple(boxes)
        events_before = tuple(events)
        created_before = (
            statistics.total_quantum_boxes_created
        )

        try:
            boxes.append(box)
            statistics.record_quantum_box_created()
            events.append(creation_event)

            UniverseLogger.event(
                f"QUANTUM BOX CREATED: {box.id} "
                f"AT x={box.position.x:.3f} "
                f"y={box.position.y:.3f} "
                f"z={box.position.z:.3f}"
            )

        except BaseException:
            # An injected list operation may modify its
            # contents before raising. Bypass overridden
            # methods to restore the original contents.
            list.__setitem__(
                boxes,
                slice(None),
                boxes_before,
            )
            list.__setitem__(
                events,
                slice(None),
                events_before,
            )

            # Preserve the statistics object's identity.
            object.__setattr__(
                statistics,
                "total_quantum_boxes_created",
                created_before,
            )

            raise

        return box

    def replay_quantum_box_created(self, event):
        return QuantumBoxLifecycleOperations.replay_created(
            self,
            event,
        )

    def replay_quantum_box_collapsed(self, event):
        return QuantumBoxLifecycleOperations.replay_collapsed(
            self,
            event,
        )

    def _remove_quantum_box(self, box, cause):
        event = QuantumBoxDisappearedEvent(
            box_id=box.id,
            cause=cause,
            tick=self.quantum_state.tick_count,
        )

        self.quantum_boxes.remove(box)
        self.statistics.record_quantum_box_disappeared()
        self.quantum_events.append(event)

        UniverseLogger.event(
            f'QUANTUM BOX DISAPPEARED: {box.id}'
        )
        return event

    def replay_quantum_box_disappeared(self, event):
        return QuantumBoxLifecycleOperations.replay_disappeared(
            self,
            event,
        )

    def replay_quantum_box_history(self, events):
        return QuantumBoxLifecycleReplayer.replay(
            self,
            events,
        )

    def replay_quantum_clock_history(self, events):
        return UniverseQuantumClockReplayer.replay(
            self,
            events,
        )

    def replay_quantum_history(
        self,
        *,
        box_events,
        clock_events,
        preserve_history=False,
    ):
        return UniverseQuantumHistoryReplayer.replay(
            self,
            box_events=box_events,
            clock_events=clock_events,
            preserve_history=preserve_history,
        )

    def replay_symbolic_quantum_history(
        self,
        *,
        chronicle,
        box_events,
        clock_events,
        preserve_history=True,
        durable_outbox_path=None,
    ):
        return AtomicSymbolicQuantumReplayer.replay(
            self,
            chronicle=chronicle,
            box_events=box_events,
            clock_events=clock_events,
            preserve_history=preserve_history,
            durable_outbox_path=durable_outbox_path,
        )

    @property
    def pending_symbolic_replay_events(self):
        return SymbolicReplayOutbox.pending(self)

    def retry_symbolic_replay_events(
        self, *, sink=None, durable_outbox_path=None,
    ):
        """Retry pending deliveries without runtime replay.

        Custom sinks receive immutable event records with IDs.
        The default sink is UniverseLogger.event.
        """
        if durable_outbox_path is not None:
            return SymbolicReplayOutboxStore.dispatch(
                self,
                durable_outbox_path,
                sink=sink,
            )

        return SymbolicReplayOutbox.dispatch(
            self,
            sink=sink,
        )

    def save_symbolic_replay_outbox(self, path):
        return SymbolicReplayOutboxStore.save(
            self, path,
        )

    def load_symbolic_replay_outbox(self, path):
        return SymbolicReplayOutboxStore.restore(
            self, path,
        )

    def restore_symbolic_replay_outbox(self, records):
        """Rehydrate serialized delivery state."""
        return SymbolicReplayOutbox.restore(self, records)

    def quantum_lifecycle_timeline(self):
        return UniverseQuantumLifecycleTimeline.merge(
            box_events=self.quantum_events,
            clock_events=self.quantum_clock_events,
        )

    def should_collapse_quantum_box(self, box, rng=None):
        import random
        rng = rng or random
        base_chance = 0.01
        age_factor = box.age_ticks * 0.001
        collapse_chance = min(base_chance + age_factor, 0.25)
        return rng.random() < collapse_chance

    def create_cronenberg_from_quantum_error(self, error, source_component, source_operation):
        return CronenbergPublicationTransaction.execute(
            self,
            lambda: self._a414_create_cronenberg_from_quantum_error_unprotected(error, source_component, source_operation),
            participants=(),
        )

    def _a414_create_cronenberg_from_quantum_error_unprotected(self, error, source_component, source_operation):
        cronenberg = Cronenberg(error=error, source_component=source_component, source_operation=source_operation, quantum_tick=self.quantum_state.tick_count)
        self.cronenbergs.append(cronenberg)
        self.cronenberg_count += 1
        self.add_entity(cronenberg)
        event = CronenbergManifestedEvent(
            cronenberg_id=cronenberg.id,
            source_component=source_component,
            source_operation=source_operation,
            error_type=type(error).__name__,
            error_message=str(error),
            quantum_tick=self.quantum_state.tick_count,
        )
        self.quantum_events.append(event)
        UniverseLogger.event(f'CRONENBERG MANIFESTED: {cronenberg.id} FROM={source_component}.{source_operation} ERROR={type(error).__name__}')
        return cronenberg

    def tick_quantum_unprotected(self):
        if not self.quantum_state.enabled:
            return
        return QuantumTickTransaction.execute(self)

    def _tick_quantum_unprotected_impl(self):
        if not self.quantum_state.enabled:
            return
        self.quantum_state.advance_tick()
        self.quantum_clock_events.append(
            UniverseQuantumTickAdvancedEvent(
                tick=self.quantum_state.tick_count,
                observer=self.quantum_state.observer,
            )
        )
        for box in list(self.quantum_boxes):
            box.age_ticks += 1
            if not self.should_collapse_quantum_box(box):
                continue
            was_collapsed = box.collapse.collapsed
            result = box.collapse_state(cause='spontaneous', observer=None, tick=self.quantum_state.tick_count)
            self.statistics.record_quantum_collapse()

            if not was_collapsed and box.collapse.collapsed:
                self.quantum_events.append(
                    QuantumBoxCollapsedEvent(
                        quantum_box_id=box.id,
                        result=result,
                        cause='spontaneous',
                        observer=None,
                        tick=self.quantum_state.tick_count,
                    )
                )

            if result == 'cat':
                self.manifest_cat(
                    name=f'cat_from_{box.id}',
                    source='quantum_box_spontaneous_collapse',
                    position=box.position,
                    collapse_cause='spontaneous',
                    box_id=box.id,
                    observer=None,
                )
                UniverseLogger.event(f'CAT MANIFESTS FROM SPONTANEOUS QUANTUM COLLAPSE: {box.id}')
            else:
                UniverseLogger.event(f'SPONTANEOUSLY COLLAPSED BOX WAS EMPTY: {box.id}')
            self._remove_quantum_box(
                box,
                cause='spontaneous',
            )
        UniverseLogger.event(f"QUANTUM TICK FLUCTUATION={self.quantum_state.fluctuation:.2f} UNCERTAINTY={self.quantum_state.uncertainty:.3f} QENTROPY={self.quantum_state.entropy_delta:.4f} ")

        return UniverseQuantumTickResult(
            tick=self.quantum_state.tick_count,
            collapse_count=(
                self.quantum_state.collapse_count
            ),
            fluctuation=self.quantum_state.fluctuation,
            uncertainty=self.quantum_state.uncertainty,
            entropy_delta=self.quantum_state.entropy_delta,
            entropy_total=self.quantum_state.entropy_total,
        )

    def tick_quantum(self):
        if not self.quantum_state.enabled:
            return None
        return self.quantum_error_boundary.execute(operation=self.tick_quantum_unprotected, source_component='universe', source_operation='tick_quantum')

    def record_universe_state(self):
        curvature = 0.0

        if self.spacetime is not None:
            curvature = self.spacetime.curvature
        snapshot = UniverseHistorySnapshot(
            tick=self.universe_tick,
            energy=self.energy_pool,
            gain=self.last_energy_gain,
            cost=self.last_pressure_cost,
            delta=self.last_energy_delta,
            classical_entropy_delta=(
                self.last_classical_entropy_delta
            ),
            classical_entropy_total=(
                self.classical_entropy_total
            ),
            entropy=self.entropy,
            pressure=self.pressure,
            curvature=curvature,
            physics_model=self.physics_model,
            quantum_enabled=self.quantum_state.enabled,
            quantum_fluctuation=(
                self.quantum_state.fluctuation
            ),
            quantum_uncertainty=(
                self.quantum_state.uncertainty
            ),
            quantum_entropy_delta=(
                self.quantum_state.entropy_delta
            ),
            quantum_entropy_total=(
                self.quantum_state.entropy_total
            ),
        )
        self.universe_history.append(snapshot)

    def resolve_quantum_pair_consumption(self, first, second):
        return CronenbergPublicationTransaction.execute(
            self,
            lambda: self._a414_resolve_quantum_pair_consumption_unprotected(first, second),
            participants=(first, second),
        )

    def _a414_resolve_quantum_pair_consumption_unprotected(self, first, second):
        if not first._is_quantum_counterpart_of(second):
            raise ValueError('Cronenbergs are not quantum counterparts.')
        if not first.active or not second.active:
            raise ValueError('Quantum pair consumption requires two active Cronenbergs.')
        pair_id = first.quantum_state.pair_id
        combined_size = float(first.size) + float(second.size)
        combined_energy = max(0.0, float(first.energy)) + max(0.0, float(second.energy))
        retained_energy = combined_energy * 0.4
        released_energy = combined_energy * 0.35
        dark_energy = combined_energy * 0.25
        recombined_size = combined_size * 0.5
        recombined = Cronenberg(error=RuntimeError('Quantum counterpart consumption caused recombination.'), source_component='cronenberg_quantum_pair_consumption', source_operation='consume', quantum_tick=self.quantum_state.tick_count)
        recombined.state = 'born_from_quantum_pair_consumption'
        recombined.location = first.location
        recombined.current_layer = getattr(first, 'current_layer', None)
        recombined.size = recombined_size
        recombined.juice_value = recombined_size
        recombined.energy = retained_energy
        recombined.age = max(first.age, second.age)
        recombined.quantum_state.reset(spin=0.0)
        recombined.recombined_from = [first.id, second.id]
        recombined.origin.mark_recombined(
            source_ids=recombined.recombined_from,
            former_pair_id=pair_id,
            consumption_location=first.location,
            released_energy=released_energy,
            dark_energy_created=dark_energy,
        )
        first.active = False
        second.active = False
        first.state = 'destroyed_by_quantum_pair_consumption'
        second.state = 'destroyed_by_quantum_pair_consumption'
        first.location = 'quantum_consumption_history'
        second.location = 'quantum_consumption_history'
        first.recombined_into = recombined.id
        second.recombined_into = recombined.id
        first.quantum_state.disentangle()
        second.quantum_state.disentangle()
        self.energy_pool += released_energy
        if not hasattr(self, 'dark_energy'):
            self.dark_energy = 0.0
        self.dark_energy += dark_energy
        self.cronenbergs.append(recombined)
        self.cronenberg_count += 1
        self.add_entity(recombined)
        event = CronenbergQuantumPairConsumedEvent(
            pair_id=pair_id,
            participants=(first.id, second.id),
            recombined_id=recombined.id,
            combined_size=combined_size,
            recombined_size=recombined_size,
            combined_energy=combined_energy,
            retained_energy=retained_energy,
            released_energy=released_energy,
            dark_energy_created=dark_energy,
            tick=self.quantum_state.tick_count,
        )
        self.quantum_events.append(event)
        UniverseLogger.event(f'CRONENBERG QUANTUM PAIR CONSUMED: {first.id} <-> {second.id} -> {recombined.id}')
        return CronenbergQuantumPairConsumptionResult(
            first=first,
            second=second,
            recombined=recombined,
            event=event,
        )

    def merge_cronenberg_quantum_pair(self, first, second, source='cronenberg_quantum_pair_encounter'):
        return CronenbergPublicationTransaction.execute(
            self,
            lambda: self._a414_merge_cronenberg_quantum_pair_unprotected(first, second, source=source),
            participants=(first, second),
        )

    def _a414_merge_cronenberg_quantum_pair_unprotected(self, first, second, source='cronenberg_quantum_pair_encounter'):
        if first is second:
            raise ValueError('Quantum merge requires two different Cronenbergs.')
        if first not in self.cronenbergs:
            raise ValueError('First Cronenberg is not registered.')
        if second not in self.cronenbergs:
            raise ValueError('Second Cronenberg is not registered.')
        first_pair_id = first.quantum_state.pair_id
        second_pair_id = second.quantum_state.pair_id
        if first_pair_id is None or first_pair_id != second_pair_id:
            raise ValueError('Cronenbergs do not belong to the same quantum pair.')
        if first.quantum_state.counterpart_id != second.id or second.quantum_state.counterpart_id != first.id:
            raise ValueError('Cronenbergs are not mutual quantum counterparts.')
        if not first.active or not second.active:
            raise ValueError('Only active Cronenbergs can merge.')
        merged = Cronenberg(error=RuntimeError('Cronenberg quantum pair merged.'), source_component='cronenberg_quantum_pair_merge', source_operation=source, quantum_tick=self.quantum_state.tick_count)
        merged.state = 'born_from_quantum_merge'
        merged.location = first.location
        merged.current_layer = getattr(first, 'current_layer', None)
        merged.size = float(first.size) + float(second.size)
        merged.energy = float(first.energy) + float(second.energy)
        merged.juice_value = merged.size
        merged.age = max(first.age, second.age)
        merged.quantum_state.reset(spin=0.0)
        merged.merged_from = [first.id, second.id]
        merged.origin.mark_merged(
            source_ids=merged.merged_from,
            former_pair_id=first_pair_id,
            merge_location=first.location,
        )
        first.active = False
        second.active = False
        first.state = 'quantum_merged'
        second.state = 'quantum_merged'
        first.merged_into = merged.id
        second.merged_into = merged.id
        first.location = 'merged_history'
        second.location = 'merged_history'
        first.quantum_state.disentangle()
        second.quantum_state.disentangle()
        self.cronenbergs.append(merged)
        self.cronenberg_count += 1
        self.add_entity(merged)
        event = CronenbergQuantumPairMergedEvent(
            pair_id=first_pair_id,
            parents=(first.id, second.id),
            merged_id=merged.id,
            merged_size=merged.size,
            merged_energy=merged.energy,
            merged_spin=merged.quantum_state.spin,
            source=source,
            tick=self.quantum_state.tick_count,
        )
        self.quantum_events.append(event)
        UniverseLogger.event(f'CRONENBERG QUANTUM PAIR MERGED: {first.id} + {second.id} -> {merged.id}')
        return CronenbergQuantumPairMergeResult(
            first=first,
            second=second,
            merged=merged,
            event=event,
        )

    def create_cronenberg_quantum_counterpart(self, original, source='serpent_d20_hidden_roll'):
        return CronenbergPublicationTransaction.execute(
            self,
            lambda: self._a414_create_cronenberg_quantum_counterpart_unprotected(original, source=source),
            participants=(original,),
        )

    def _a414_create_cronenberg_quantum_counterpart_unprotected(self, original, source='serpent_d20_hidden_roll'):
        if original not in self.cronenbergs:
            raise ValueError('Original Cronenberg is not registered in this universe.')
        if not getattr(original, 'is_alive', False):
            raise ValueError('Quantum counterpart requires a living Cronenberg.')
        existing_counterpart_id = original.quantum_state.counterpart_id
        if existing_counterpart_id is not None:
            existing = next((cronenberg for cronenberg in self.cronenbergs if cronenberg.id == existing_counterpart_id), None)
            if existing is not None:
                return CronenbergQuantumCounterpartAlreadyExistsResult(
                    original=original,
                    counterpart=existing,
                    pair_id=original.quantum_state.pair_id,
                )
        pair_id = f'cronenberg_pair_{uuid.uuid4().hex[:8]}'
        counterpart = Cronenberg(error=RuntimeError('Cronenberg quantum counterpart manifestation.'), source_component='cronenberg_quantum_counterpart', source_operation=source, quantum_tick=self.quantum_state.tick_count)
        counterpart.size = original.size
        counterpart.juice_value = original.juice_value
        counterpart.energy = original.energy
        counterpart.age = original.age
        counterpart.state = 'born_as_quantum_counterpart'
        counterpart.location = 'quantum_layer'
        counterpart.quantum_state.pair_with(
            pair_id=pair_id,
            counterpart_id=original.id,
            spin=-float(original.quantum_state.spin),
        )
        original.quantum_state.pair_with(
            pair_id=pair_id,
            counterpart_id=counterpart.id,
        )
        metadata = {'pair_id': pair_id, 'created_by': source, 'spin_relation': 'opposite'}
        original.quantum_link_system.add_link(target_id=counterpart.id, link_type='quantum_counterpart', strength=1.0, created_tick=self.quantum_state.tick_count, metadata=metadata)
        counterpart.quantum_link_system.add_link(target_id=original.id, link_type='quantum_counterpart', strength=1.0, created_tick=self.quantum_state.tick_count, metadata=metadata)
        counterpart.origin.mark_counterpart(
            counterpart_of=original.id,
            pair_id=pair_id,
        )
        self.cronenbergs.append(counterpart)
        self.cronenberg_count += 1
        self.add_entity(counterpart)
        event = CronenbergQuantumCounterpartCreatedEvent(
            original_id=original.id,
            counterpart_id=counterpart.id,
            pair_id=pair_id,
            original_spin=original.quantum_state.spin,
            counterpart_spin=counterpart.quantum_state.spin,
            source=source,
            tick=self.quantum_state.tick_count,
        )
        self.quantum_events.append(event)
        UniverseLogger.event(f'CRONENBERG QUANTUM COUNTERPART CREATED: {original.id} <-> {counterpart.id}')
        return CronenbergQuantumCounterpartCreatedResult(
            original=original,
            counterpart=counterpart,
            pair_id=pair_id,
            event=event,
        )

    def trigger_quantum_error(self, error, source_component, source_operation):
        if not isinstance(error, Exception):
            raise TypeError('Quantum error must be an Exception.')

        def broken_quantum_operation():
            raise error
        return self.quantum_error_boundary.execute(operation=broken_quantum_operation, source_component=source_component, source_operation=source_operation)

    def trigger_test_quantum_error(self):
        return self.trigger_quantum_error(error=RuntimeError('Test quantum geometry failure.'), source_component='quantum_geometry_engine', source_operation='test_failure')

    def detect_cronenberg_pair_encounters(self):
        return CronenbergEncounterBatchTransaction.execute(
            self,
            self._detect_cronenberg_pair_encounters_unprotected,
        )

    def _detect_cronenberg_pair_encounters_unprotected(self):
        active_cronenbergs = [cronenberg for cronenberg in self.cronenbergs if getattr(cronenberg, 'active', True) and cronenberg.is_alive and (cronenberg.quantum_state.pair_id is not None)]
        current_encounters = set()
        detected_events = []
        processed_pair_ids = set()
        cronenbergs_by_id = {cronenberg.id: cronenberg for cronenberg in active_cronenbergs}
        for first in active_cronenbergs:
            counterpart_id = first.quantum_state.counterpart_id
            second = cronenbergs_by_id.get(counterpart_id)
            if second is None:
                continue
            pair_id = first.quantum_state.pair_id
            if pair_id in processed_pair_ids:
                continue
            processed_pair_ids.add(pair_id)
            encounter_key = (pair_id, first.location)
            if first.location != second.location:
                continue
            current_encounters.add(encounter_key)
            if encounter_key in self.active_cronenberg_pair_encounters:
                continue
            event = self.cronenberg_pair_encounter.detect(first, second, universe_tick=self.universe_tick)
            if not event.encountered:
                continue
            resolution = self.cronenberg_pair_encounter_resolver.resolve(first=first, second=second, encounter_event=event)
            resolved_event = event.with_resolution(
                resolution
            )
            self.quantum_events.append(resolved_event)
            detected_events.append(resolved_event)
            UniverseLogger.event(f'CRONENBERG QUANTUM PAIR ENCOUNTERED: {pair_id} AT={first.location}')
        self.active_cronenberg_pair_encounters = current_encounters
        return detected_events

    def tick_entities(
        self,
        *,
        _local_authority=None,
        _dispatched=None,
    ):
        if _local_authority not in (
            None,
            LocalTimeAuthority.ROOT_UNIVERSE,
            LocalTimeAuthority.PHYSICAL_UNIVERSE,
        ):
            raise ValueError(
                "Unsupported entity phase authority."
            )

        physical_phase = (
            _local_authority
            is LocalTimeAuthority.PHYSICAL_UNIVERSE
        )

        results = []

        for entity in list(
            self.entities
        ):
            if not root_entity_tick_allowed(entity):
                continue

            if _local_authority is not None:
                explicit_physical = (
                    uses_base_entity_tick(entity)
                    and entity.presence_state.time_authority
                    is LocalTimeAuthority.PHYSICAL_UNIVERSE
                )

                if physical_phase != explicit_physical:
                    continue

            if not getattr(
                entity,
                "active",
                True,
            ):
                continue

            tick = getattr(
                entity,
                "tick",
                None,
            )

            if not callable(
                tick
            ):
                continue

            if _dispatched is not None:
                identity = id(entity)

                if identity in _dispatched:
                    continue

                _dispatched[identity] = entity

            entity_name = getattr(
                entity,
                "name",
                entity.__class__.__name__,
            )

            result = (
                self._run_tick_operation(
                    phase=(
                        "physical_entities"
                        if physical_phase
                        else "entities"
                    ),
                    operation=(
                        lambda current_universe, _entity=entity, _tick=tick:
                            EntityTickTransaction.execute(
                                current_universe,
                                _entity,
                                lambda: _tick(current_universe),
                            )
                    ),
                    source_component=(
                        f"entity:{entity_name}"
                    ),
                    source_operation="tick",
                    args=(
                        self,
                    ),
                )
            )

            results.append(
                result
            )

        if physical_phase:
            return tuple(results)

        encounters = (
            self._run_tick_operation(
                phase="entities",
                operation=(
                    self.detect_cronenberg_pair_encounters
                ),
                source_component="universe",
                source_operation=(
                    "detect_cronenberg_pair_encounters"
                ),
            )
        )

        results.append(
            encounters
        )

        return tuple(
            results
        )

    def _tick_aroma_residues(self):
        for box in getattr(self, 'quantum_boxes', []):
            AromaResidue.decay(box, ticks=1)
        cats_layer = getattr(
            self,
            "cats_layer",
            None,
        )

        if cats_layer is None:
            return

        if not isinstance(cats_layer, Cats):
            raise TypeError(
                "Universe cats layer must use "
                "the Cats domain object."
            )

        for cat in cats_layer.cats:
            AromaResidue.decay(cat, ticks=1)

    def _run_tick_operation(
        self,
        phase,
        operation,
        source_component,
        source_operation,
        args=None,
        kwargs=None,
    ):
        args = tuple(
            args or ()
        )

        kwargs = dict(
            kwargs or {}
        )

        try:
            if phase in UniversePhaseTransaction.PROTECTED_PHASES:
                value = UniversePhaseTransaction.execute(
                    self,
                    phase,
                    lambda: operation(*args, **kwargs),
                    target=getattr(operation, '__self__', None),
                )
            else:
                value = operation(
                    *args,
                    **kwargs,
                )

            return (
                UniverseTickPhaseCompletedResult(
                    phase=phase,
                    source_component=
                        source_component,
                    source_operation=
                        source_operation,
                    result=value,
                )
            )

        except Exception as error:
            UniverseLogger.event(
                "UNIVERSE TICK ERROR: "
                f"PHASE={phase} "
                f"SOURCE="
                f"{source_component}."
                f"{source_operation} "
                f"ERROR="
                f"{type(error).__name__}: "
                f"{error}"
            )

            cronenberg = (
                self.create_cronenberg_from_quantum_error(
                    error=error,
                    source_component=
                        source_component,
                    source_operation=
                        source_operation,
                )
            )

            return (
                UniverseTickPhaseErrorResult(
                    phase=phase,
                    source_component=
                        source_component,
                    source_operation=
                        source_operation,
                    error_type=
                        type(error).__name__,
                    error_message=
                        str(error),
                    cronenberg_id=getattr(
                        cronenberg,
                        "id",
                        None,
                    ),
                )
            )

    def _run_optional_tick(
        self,
        phase,
        target,
        source_component,
    ):
        if target is None:
            return (
                UniverseTickPhaseSkippedResult(
                    phase=phase,
                    source_component=
                        source_component,
                    reason=(
                        "component_not_present"
                    ),
                )
            )

        tick = getattr(
            target,
            "tick",
            None,
        )

        if not callable(
            tick
        ):
            return (
                UniverseTickPhaseSkippedResult(
                    phase=phase,
                    source_component=
                        source_component,
                    reason=(
                        "component_has_no_tick"
                    ),
                )
            )

        return self._run_tick_operation(
            phase=phase,
            operation=tick,
            source_component=
                source_component,
            source_operation="tick",
        )

    @property
    def local_time_schedule(self):
        return self._local_time_schedule

    def tick_reference(self, *, advance_bar=False):
        return advance_reference_tick(
            self,
            advance_bar=advance_bar,
        )

    def tick_universe(self):

        from genesis.primordial_evolution_access import (
            require_reference_access,
        )

        require_reference_access(self)

        if self._local_time_schedule is not None:
            return self.tick_reference()

        self.universe_tick += 1

        phases = []

        def record(
            result,
        ):
            if not isinstance(
                result,
                (
                    UniverseTickPhaseCompletedResult,
                    UniverseTickPhaseSkippedResult,
                    UniverseTickPhaseErrorResult,
                ),
            ):
                raise TypeError(
                    "Universe tick scheduler "
                    "requires phase result objects."
                )

            phases.append(
                result
            )

            return result

        record(
            self._run_optional_tick(
                phase="layers",
                target=getattr(
                    self,
                    "layers",
                    None,
                ),
                source_component="layers",
            )
        )

        record(
            self._run_optional_tick(
                phase="idea_universe",
                target=getattr(
                    self,
                    "idea_universe",
                    None,
                ),
                source_component=
                    "idea_universe",
            )
        )

        record(
            self._run_tick_operation(
                phase="aroma",
                operation=
                    self._tick_aroma_residues,
                source_component="universe",
                source_operation=
                    "tick_aroma_residues",
            )
        )

        record(
            self._run_tick_operation(
                phase="spacetime",
                operation=
                    self.tick_spacetime,
                source_component="universe",
                source_operation=
                    "tick_spacetime",
            )
        )

        record(
            self._run_tick_operation(
                phase="quantum",
                operation=self.tick_quantum,
                source_component="universe",
                source_operation=
                    "tick_quantum",
            )
        )

        record(
            self._run_tick_operation(
                phase="physics",
                operation=self.update_physics,
                source_component="universe",
                source_operation=
                    "update_physics",
            )
        )

        record(
            self._run_tick_operation(
                phase="biology",
                operation=(
                    self.life_cycle_system
                    .tick_day
                ),
                source_component=
                    "life_cycle_system",
                source_operation="tick_day",
            )
        )

        for entity_result in (
            self.tick_entities()
        ):
            record(
                entity_result
            )

        record(
            self._run_optional_tick(
                phase="cats",
                target=getattr(
                    self,
                    "cats_layer",
                    None,
                ),
                source_component="cats",
            )
        )

        record(
            self._run_optional_tick(
                phase="meeting_place",
                target=getattr(
                    self,
                    "meeting_place",
                    None,
                ),
                source_component=
                    "meeting_place",
            )
        )

        record(
            self._run_tick_operation(
                phase="statistics",
                operation=(
                    self
                    .cronenberg_population_statistics
                    .record_snapshot
                ),
                source_component=(
                    "cronenberg_population_statistics"
                ),
                source_operation=
                    "record_snapshot",
            )
        )

        history_result = record(
            self._run_tick_operation(
                phase="history",
                operation=
                    self.record_universe_state,
                source_component="universe",
                source_operation=
                    "record_universe_state",
            )
        )

        if (
            history_result.ok
            and self.universe_history
        ):
            last_snapshot = (
                self.universe_history[
                    -1
                ]
            )

            UniverseLogger.event(
                f"UNIVERSE TICK="
                f"{self.universe_tick} "
                f"HISTORY="
                f"{len(self.universe_history)} "
                f"MODEL="
                f"{last_snapshot.physics_model} "
                f"QUANTUM="
                f"{last_snapshot.quantum_enabled} "
                f"QFLUCT="
                f"{last_snapshot.quantum_fluctuation:.2f} "
                f"QUNCERT="
                f"{last_snapshot.quantum_uncertainty:.3f} "
                f"QENTROPY="
                f"{last_snapshot.quantum_entropy_delta:.4f} "
                f"QTOTAL="
                f"{last_snapshot.quantum_entropy_total:.4f} "
                f"CENTROPY="
                f"{last_snapshot.classical_entropy_delta:.4f} "
                f"CTOTAL="
                f"{last_snapshot.classical_entropy_total:.4f} "
                f"ENERGY="
                f"{self.energy_pool:.4f} "
                f"GAIN="
                f"{self.last_energy_gain:.4f} "
                f"COST="
                f"{self.last_pressure_cost:.4f} "
                f"DELTA="
                f"{self.last_energy_delta:.4f} "
                f"ENTROPY="
                f"{self.entropy:.4f} "
                f"PRESSURE="
                f"{self.pressure:.4f} "
                f"CURVATURE="
                f"{last_snapshot.curvature:.2f}"
            )

        report = (
            UniverseTickReport(
                tick=self.universe_tick,
                phases=tuple(
                    phases
                ),
                cronenberg_count=
                    self.cronenberg_count,
            )
        )

        UniverseLogger.event(
            "UNIVERSE TICK COMPLETE: "
            f"TICK={self.universe_tick} "
            f"ERRORS={report.error_count} "
            f"CRONENBERGS="
            f"{len(report.cronenbergs_created)}"
        )

        return report
