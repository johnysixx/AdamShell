"""Canonical cats in the shared prefysical Day 0 story.

Births use existing manifestation and profile mechanisms.
No synthetic genetic rolls or replacement D20 objects.

A partial failure is fail-stop, not an automatic retry.
"""

import random

from dataclasses import dataclass
from contextlib import contextmanager

from cats.cat import Cat
from cats.cat_birth_resolver import CatBirthResolver
from cats.cat_birth_effect_result_state import (
    GarfieldBirthEffectCombinationEvent,
)

from genesis.day0 import GenesisDay0
from genesis.shared_day0_first_bar_shift import (
    SharedDay0FirstBarShift,
)

from idea_entities.prefysical_fire_origin import (
    PrefysicalFireIgnitedResult,
)

from meeting_place.cat_d20_adapter import CatD20Adapter

from meeting_place.pazuzu_birth_dice_resonance_state import (
    PazuzuBirthDiceResonanceEvent,
)

from universe.manifestation_result_state import (
    CatManifestationResult,
    CatManifestedEvent,
)


RESERVED_NAMES = frozenset({
    "garfield",
    "pazuzu",
    "cat_d20",
})


def require(condition, message):

    if not condition:
        raise RuntimeError(message)


@dataclass(slots=True)
class CanonicalBirthSlot:

    name: str
    phase: str = "pending"
    cat: Cat | None = None
    birth_event: CatManifestedEvent | None = None
    effects: object = None


class Day0CanonicalCats:

    def __init__(self, story):

        self.story = story
        self.universe = story.universe

        require(
            getattr(
                self.universe,
                "day0_canonical_cats",
                None,
            ) is None,
            "Canonical Day0 cat coordinator already exists.",
        )

        self.garfield = CanonicalBirthSlot("garfield")
        self.pazuzu = CanonicalBirthSlot("pazuzu")
        self.cat_d20 = CanonicalBirthSlot("cat_d20")

        self.resolver = CatBirthResolver(
            self.universe,
            None,
        )

        self._creation_name = None
        self._creation_claimed = False

        self.guardian = None

        self.check_healthy()

        self.universe.day0_canonical_cats = self

    @property
    def slots(self):

        return (
            self.garfield,
            self.pazuzu,
            self.cat_d20,
        )

    def matching_cats(self, name):

        layer = getattr(
            self.universe,
            "cats_layer",
            None,
        )

        if layer is None:
            return ()

        return tuple(
            cat
            for cat in layer.cats
            if (
                str(cat.name).casefold() == name
                or getattr(
                    cat,
                    "canonical_identity",
                    None,
                ) == name
                or (
                    name == "cat_d20"
                    and "d20_cat" in cat.special_traits
                )
            )
        )

    def matching_wrappers(self, name):

        result = []

        for entity in self.universe.entities:

            cat = getattr(
                entity,
                "cat_data",
                None,
            )

            if not isinstance(cat, Cat):

                profile = getattr(
                    entity,
                    "profile",
                    None,
                )

                if isinstance(profile, Cat):
                    cat = profile
                else:
                    continue

            if (
                str(cat.name).casefold() == name
                or cat.canonical_identity == name
                or (
                    name == "cat_d20"
                    and "d20_cat" in cat.special_traits
                )
            ):
                result.append(entity)

        return tuple(result)

    def matching_births(self, name):

        return tuple(
            event
            for event in self.universe.quantum_events
            if isinstance(event, CatManifestedEvent)
            and event.cat_name.casefold() == name
        )

    def verify_slot(self, slot):

        cats = self.matching_cats(slot.name)
        wrappers = self.matching_wrappers(slot.name)
        births = self.matching_births(slot.name)

        if slot.phase == "pending":

            require(
                not cats
                and not wrappers
                and not births,
                "Unexpected prior canonical birth: "
                + slot.name,
            )

            return

        require(
            slot.phase in (
                "born",
                "effects_running",
                "ready",
            ),
            "Canonical birth incomplete: " + slot.name,
        )

        require(
            isinstance(slot.cat, Cat)
            and cats == (slot.cat,)
            and len(wrappers) == 1
            and wrappers[0].cat_data is slot.cat
            and len(births) == 1
            and births[0] is slot.birth_event,
            "Duplicate or inconsistent canonical cat: "
            + slot.name,
        )

        if slot.name != "cat_d20":

            require(
                slot.cat.canonical_identity == slot.name
                and (
                    "canonical_cat_" + slot.name
                    in slot.cat.special_traits
                ),
                "Canonical cat identity changed: "
                + slot.name,
            )

    def check_healthy(self):

        from genesis.physical_continuation import (
            require_day0_continuation,
        )

        require_day0_continuation(
            self.universe,
            "Canonical cats require verified physical origin.",
        )

        for slot in self.slots:

            require(
                slot.phase in ("pending", "born", "ready"),
                "Canonical birth incomplete: " + slot.name,
            )

            self.verify_slot(slot)

        if self.guardian is not None:

            require(
                self.universe.world.get(
                    "pazuzu_masculine_principle"
                ) is self.guardian,
                "Original masculine principle changed.",
            )

            require(
                self.pazuzu.cat is not self.guardian,
                "Pazuzu cat cannot be the masculine principle.",
            )

    def authorize_cat_creation(self, name, layer):

        if not isinstance(name, str):
            return

        identity = name.casefold()

        if identity not in RESERVED_NAMES:
            return

        require(
            layer is self.universe.cats_layer,
            "Canonical cat layer mismatch.",
        )

        require(
            name == self._creation_name
            and not self._creation_claimed,
            "Reserved canonical cat creation denied: "
            + name,
        )

        require(
            not self.matching_cats(identity)
            and not self.matching_wrappers(identity)
            and not self.matching_births(identity),
            "Canonical cat already exists: " + name,
        )

        self._creation_claimed = True

    @contextmanager
    def creation_scope(self, name):

        require(
            self._creation_name is None,
            "Nested canonical cat creation denied.",
        )

        self._creation_name = name
        self._creation_claimed = False

        try:
            yield

            require(
                self._creation_claimed,
                "Canonical creation guard was not used.",
            )
        finally:
            self._creation_name = None
            self._creation_claimed = False

    def _bind_manifestation(self, slot, result):

        require(
            isinstance(result, CatManifestationResult),
            "Typed cat manifestation result required.",
        )

        require(
            result.cat.name == slot.name
            and result.entity.cat_data is result.cat,
            "Manifestation identity mismatch.",
        )

        slot.cat = result.cat
        slot.birth_event = result.event

    def manifest(self, slot, source):

        if slot.phase in ("born", "ready"):

            self.verify_slot(slot)
            return slot.cat

        require(
            slot.phase == "pending",
            "Canonical birth incomplete: " + slot.name,
        )

        self.verify_slot(slot)

        if slot is self.garfield:
            profile = self.resolver.garfield_profile

        elif slot is self.pazuzu:
            profile = self.resolver.canonical_profile

        else:
            raise RuntimeError(
                "Cat D20 requires original welcome mechanism."
            )

        slot.phase = "manifesting"

        try:

            with self.creation_scope(slot.name):

                result = self.universe.manifest_cat(
                    name=slot.name,
                    source=source,
                    color=profile.color,
                    fur_length=profile.fur_length,
                    pattern=profile.pattern,
                    eye_color=profile.eye_color,
                    sex=profile.sex,
                )

            self._bind_manifestation(slot, result)

            canonical = (
                self.resolver._resolve_canonical_profile(
                    profile
                )
            )

            require(
                canonical.identity == slot.name
                and canonical.occurrence == 1,
                "Existing canonical profile rejected.",
            )

            cat = slot.cat

            cat.birth_profile = profile
            cat.birth_canonical = canonical
            cat.canonical_identity = slot.name

            for trait in (
                slot.name,
                "canonical_cat_" + slot.name,
            ):
                if trait not in cat.special_traits:
                    cat.special_traits.append(trait)

            # No invented rolled profile or percentile.
            require(
                cat.rolled_birth_profile is None
                and cat.birth_percentile is None,
                "Story birth must not fabricate dice results.",
            )

            slot.phase = "born"

            self.verify_slot(slot)

            self.story.history.append(
                slot.birth_event
            )

        except BaseException:

            slot.phase = "failed"
            raise

        return slot.cat

    def bind_bar(self, bar):

        require(
            bar is self.universe.meeting_place
            and bar.universe is self.universe,
            "Canonical bar binding required.",
        )

        require(
            self.resolver.meeting_place in (None, bar),
            "Canonical birth resolver bar changed.",
        )

        self.resolver.meeting_place = bar

        self.resolver.birth_effect_resolver.meeting_place = (
            bar
        )

    def verify_cat_d20(self, bar):

        slot = self.cat_d20

        require(
            slot.phase == "ready",
            "Canonical Cat D20 is not ready.",
        )

        self.verify_slot(slot)

        cat = slot.cat

        adapters = tuple(
            artifact
            for artifact
            in self.universe.d20_registry.artifacts
            if getattr(
                artifact, "name", None
            ) == "cat_d20"
        )

        require(
            len(adapters) == 1
            and isinstance(adapters[0], CatD20Adapter)
            and adapters[0] is bar.cat_d20_adapter
            and adapters[0].meeting_place is bar
            and bar.bar_security_protocol.cat_d20
            is adapters[0],
            "Duplicate or inconsistent Cat D20 adapter.",
        )

        require(
            sum(
                guest is cat for guest in bar.entities
            ) == 1
            and cat.current_layer == "meeting_place"
            and cat.cat_d20_box is bar.cat_d20_box
            and bar.cat_d20_box.occupied_by == cat.name,
            "Canonical Cat D20 is not in her own bar box.",
        )

        return cat

    def welcome_cat_d20(self, bar):

        self.bind_bar(bar)

        slot = self.cat_d20

        if slot.phase == "ready":

            return self.verify_cat_d20(bar)

        self.verify_slot(slot)

        require(
            slot.phase == "pending"
            and bar.dice_vial is not None,
            "Cat D20 arrival requires completed vial installation.",
        )

        require(
            not any(
                getattr(item, "name", None) == "cat_d20"
                for item in self.universe.d20_registry.artifacts
            ),
            "Premature Cat D20 adapter already exists.",
        )

        slot.phase = "manifesting"

        try:

            with self.creation_scope("cat_d20"):

                arrival = bar.welcome_cat_d20()

            require(
                arrival.created
                and isinstance(arrival.cat, Cat)
                and arrival.entity.cat_data is arrival.cat,
                "Original Cat D20 welcome failed.",
            )

            births = self.matching_births("cat_d20")

            require(
                len(births) == 1,
                "Exactly one Cat D20 birth required.",
            )

            slot.cat = arrival.cat
            slot.birth_event = births[0]
            slot.phase = "ready"

            self.verify_cat_d20(bar)

        except BaseException:

            slot.phase = "failed"
            raise

        return slot.cat

    def execute_birth_effects(self, slot, bar, rng):

        self.bind_bar(bar)
        self.verify_cat_d20(bar)

        if slot.phase == "ready":

            self.verify_slot(slot)
            return slot.effects

        require(
            slot.phase == "born",
            "Canonical birth effects unavailable: "
            + slot.name,
        )

        self.verify_slot(slot)

        slot.phase = "effects_running"

        try:

            result = (
                self.resolver.birth_effect_resolver.execute(
                    identity=slot.name,
                    cat_name=slot.name,
                    rng=rng,
                    special_birth_event=(
                        slot.cat.birth_canonical
                        .special_birth_event
                    ),
                )
            )

            expected_type = (
                GarfieldBirthEffectCombinationEvent
                if slot is self.garfield
                else PazuzuBirthDiceResonanceEvent
            )

            require(
                isinstance(result, expected_type),
                "Canonical birth effect execution failed: "
                + slot.name,
            )

            slot.effects = result
            slot.phase = "ready"

            self.verify_slot(slot)
            self.verify_cat_d20(bar)

        except BaseException:

            slot.phase = "failed"
            raise

        return result


class CanonicalCatGenesisDay0(GenesisDay0):

    def __init__(
        self,
        universe,
        idea_entities,
        *,
        execute_serpent_consequences=True,
    ):

        if type(execute_serpent_consequences) is not bool:
            raise TypeError(
                "Canonical execution option must be boolean."
            )

        super().__init__(universe, idea_entities)

        self.canonical_cats = Day0CanonicalCats(self)

        self.serpent_execution = None

        if execute_serpent_consequences:

            from genesis.day0_serpent_execution import (
                Day0SerpentExecution,
            )

            self.serpent_execution = (
                Day0SerpentExecution(universe)
            )

    def _require_serpent_execution_healthy(self):

        if self.serpent_execution is not None:
            self.serpent_execution.require_healthy()

    def _execute_pending_serpent_consequences(self):

        if self.serpent_execution is not None:
            self.serpent_execution.drain()

    def attempt_fire(self, rng=None):

        self._require_serpent_execution_healthy()

        self.canonical_cats.check_healthy()

        guardian = self.universe.world.get(
            "pazuzu_masculine_principle"
        )

        require(
            guardian is not None,
            "Original masculine principle required.",
        )

        births = self.canonical_cats

        if births.guardian is None:
            births.guardian = guardian

        require(
            births.guardian is guardian,
            "Original masculine principle changed.",
        )

        result = super().attempt_fire(rng=rng)

        if isinstance(result, PrefysicalFireIgnitedResult):

            births.manifest(
                births.garfield,
                "day0_fire_ignition",
            )

        self._execute_pending_serpent_consequences()

        return result

    def search_fuel(self, *, rng=None):

        self._require_serpent_execution_healthy()

        result = super().search_fuel(rng=rng)

        self._execute_pending_serpent_consequences()

        return result

    def maintenance_step(self, *, rng=None):

        self._require_serpent_execution_healthy()

        result = super().maintenance_step(rng=rng)

        self._execute_pending_serpent_consequences()

        return result


class CanonicalCatFirstBarShift(
    SharedDay0FirstBarShift
):

    def __init__(
        self,
        *,
        universe,
        fire_story,
        birth_rng=None,
    ):

        require(
            isinstance(
                fire_story,
                CanonicalCatGenesisDay0,
            ),
            "Canonical cat fire story required.",
        )

        super().__init__(
            universe=universe,
            fire_story=fire_story,
        )

        self.canonical_cats = fire_story.canonical_cats

        self._birth_rng = (
            random.Random()
            if birth_rng is None
            else birth_rng
        )

        self.canonical_cats.check_healthy()

        require(
            self.canonical_cats.garfield.phase == "born",
            "Garfield must already exist from ignition.",
        )

    def advance_to_lilith_entry(self):

        self.fire_story._require_serpent_execution_healthy()

        births = self.canonical_cats

        births.check_healthy()

        super().advance_to_lilith_entry()

        # Preserve the private Serpent+Bartender scene.
        # Cat D20 arrives only after the vial is installed.

        self.cat_d20 = births.welcome_cat_d20(
            self.meeting_place
        )

        births.execute_birth_effects(
            births.garfield,
            self.meeting_place,
            self._birth_rng,
        )

        births.check_healthy()

        return self.checkpoint()

    def guardian_fire_step(
        self,
        *,
        rng,
        search_success_probability,
        stockpile_policy=None,
    ):

        concurrent = getattr(
            self.universe,
            "_day0_concurrent_run",
            None,
        )

        if concurrent is not None:

            concurrent.authorize_guardian_step(
                self
            )

        self.fire_story._require_serpent_execution_healthy()

        births = self.canonical_cats

        births.check_healthy()

        require(
            births.garfield.phase == "ready",
            "Canonical first bar opening required.",
        )

        births.verify_cat_d20(
            self.meeting_place
        )

        result = super().guardian_fire_step(
            rng=rng,
            search_success_probability=(
                search_success_probability
            ),
            stockpile_policy=stockpile_policy,
        )

        # A story milestone, not a manipulated dice result.
        # No new life is forced by a failed/ember step.

        if (
            not result.fuel_exhausted
            and births.pazuzu.phase == "pending"
        ):

            births.manifest(
                births.pazuzu,
                "day0_guardian_fire_maintenance",
            )

            births.execute_birth_effects(
                births.pazuzu,
                self.meeting_place,
                self._birth_rng,
            )

        births.check_healthy()

        return result
