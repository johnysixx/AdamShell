"""Universe-only execution of existing Serpent D20 plans."""

from core.entity.serpent_d20 import (
    SerpentD20HiddenResolutionEvent,
)

from quantum.serpent_consequence_executor import (
    SerpentConsequenceExecutor,
    SerpentConsequencesExecutedEvent,
)

from universe.manifestation_result_state import (
    CatManifestedEvent,
)


def require(condition, message):

    if not condition:
        raise RuntimeError(message)


class Day0SerpentExecution:

    def __init__(self, universe):

        require(
            getattr(
                universe,
                "_day0_serpent_execution",
                None,
            ) is None,
            "Canonical Serpent executor already installed.",
        )

        self.universe = universe
        self.die = universe.idea_entities.serpent_d20

        self.engine = SerpentConsequenceExecutor(universe)

        self._claimed = set()

        self._active_roll_id = None
        self._rotating = False
        self._failed_roll_id = None

        self._verify_die()

        require(
            not self.die._hidden_history,
            "Execution must bind before the first Serpent roll.",
        )

        universe._day0_serpent_execution = self

    @property
    def execution_history(self):

        return tuple(self.engine.execution_history)

    @property
    def failed_roll_id(self):

        return self._failed_roll_id

    def _verify_die(self):

        from genesis.physical_continuation import (
            require_day0_continuation,
        )

        require_day0_continuation(
            self.universe,
            "Canonical Serpent execution requires verified physical origin.",
        )

        require(
            self.universe.idea_entities.serpent_d20
            is self.die,
            "Canonical Serpent die identity changed.",
        )

        matching = tuple(
            item
            for item in self.universe.d20_registry.artifacts
            if getattr(item, "name", None) == self.die.name
        )

        require(
            matching == (self.die,),
            "Canonical Serpent die registry is inconsistent.",
        )

    def require_healthy(self):

        self._verify_die()

        require(
            self._failed_roll_id is None,
            "Incomplete Serpent execution: automatic retry blocked.",
        )

        require(
            self._active_roll_id is None
            and not self._rotating,
            "Reentrant Serpent execution denied.",
        )

    def _validate_history(self):

        hidden = tuple(self.die._hidden_history)

        require(
            all(
                isinstance(
                    item,
                    SerpentD20HiddenResolutionEvent,
                )
                for item in hidden
            ),
            "Canonical hidden roll objects required.",
        )

        ids = tuple(item.roll_id for item in hidden)

        require(
            len(ids) == len(set(ids)),
            "Duplicate Serpent roll_id.",
        )

        resolver_history = tuple(
            self.die.roll_resolver.history
        )

        resolver_ids = tuple(
            item.roll_id for item in resolver_history
        )

        require(
            len(resolver_ids) == len(set(resolver_ids))
            and set(ids) == set(resolver_ids),
            "Serpent resolver history mismatch.",
        )

        for item in hidden:

            selected = tuple(item.possible_consequences)

            original = next(
                plan
                for plan in resolver_history
                if plan.roll_id == item.roll_id
            )

            require(
                item.visibility == "universe_only"
                and item.value == original.value
                and selected == original.selected_effects
                and len(selected) == len(set(selected)),
                "Hidden consequence plan changed.",
            )

        return hidden

    def validate_new_cat_name(self, name):

        require(
            self._active_roll_id is not None,
            "Manifestation requires active Serpent execution.",
        )

        identity = name.casefold()

        require(
            identity not in {
                "garfield", "pazuzu", "cat_d20",
            },
            "Reserved canonical cat name.",
        )

        layer = getattr(self.universe, "cats_layer", None)

        cats = () if layer is None else layer.cats

        require(
            not any(
                str(cat.name).casefold() == identity
                for cat in cats
            )
            and not any(
                str(entity.name).casefold() == identity
                for entity in self.universe.entities
            )
            and not any(
                isinstance(event, CatManifestedEvent)
                and event.cat_name.casefold() == identity
                for event in self.universe.quantum_events
            ),
            "Duplicate Serpent manifestation name.",
        )

    def execute(self, serpent_d20, roll_id):

        self.require_healthy()

        require(
            serpent_d20 is self.die,
            "Noncanonical Serpent die rejected.",
        )

        hidden_history = self._validate_history()

        matches = tuple(
            item
            for item in hidden_history
            if item.roll_id == roll_id
        )

        require(
            len(matches) == 1,
            "Unknown canonical Serpent roll.",
        )

        hidden = matches[0]

        completed = tuple(
            event
            for event in self.engine.execution_history
            if event.roll_id == roll_id
        )

        published = tuple(
            event
            for event in self.universe.quantum_events
            if isinstance(
                event,
                SerpentConsequencesExecutedEvent,
            )
            and event.roll_id == roll_id
        )

        if roll_id in self._claimed:

            require(
                len(completed) == len(published) == 1
                and completed[0] is published[0],
                "Incomplete or inconsistent execution history.",
            )

            return completed[0]

        require(
            not completed and not published,
            "Unexpected previously executed Serpent roll.",
        )

        previous = tuple(hidden.resolved_consequences)

        require(
            all(
                item.consequence == "prefysical_fuel_search"
                for item in previous
            )
            and len(previous) <= 1,
            "Unaccounted earlier Serpent consequence.",
        )

        # Claim before any effect is allowed to execute.
        self._claimed.add(roll_id)
        self._active_roll_id = roll_id

        try:

            if (
                "quantum_tick" in hidden.possible_consequences
                and not self.universe.quantum_state.enabled
            ):
                self.universe.enable_quantum_layer()

            result = self.engine._execute_hidden_plan(
                serpent_d20,
                roll_id,
                preserve_existing=True,
            )

            require(
                isinstance(
                    result,
                    SerpentConsequencesExecutedEvent,
                )
                and result.roll_id == roll_id
                and result.visibility == "universe_only",
                "Invalid canonical execution event.",
            )

            require(
                tuple(
                    item.consequence
                    for item in result.resolved_consequences
                ) == hidden.possible_consequences
                and not result.unresolved_consequences,
                "Incomplete selected consequence execution.",
            )

            require(
                tuple(hidden.resolved_consequences)
                == previous + result.resolved_consequences,
                "Earlier resolved consequences were lost.",
            )

            self.universe.quantum_events.append(result)

            self._verify_die()

        except BaseException:

            # Existing individual handlers have their own
            # publication contracts. The complete batch is
            # not yet one reversible transaction.
            self._failed_roll_id = roll_id

            raise

        finally:

            self._active_roll_id = None

        return result

    def drain(self):

        self.require_healthy()

        hidden = self._validate_history()

        results = []

        for item in hidden:

            results.append(
                self.execute(self.die, item.roll_id)
            )

        return tuple(results)

    def rotate_vial(self, bar, *, rng=None):

        self.require_healthy()

        require(
            bar is self.universe.meeting_place,
            "Noncanonical bar rejected.",
        )

        before = tuple(self.die._hidden_history)

        self._rotating = True

        try:

            result = bar._advance_secret_dice_rotation_raw(
                rng=rng
            )

            after = tuple(self.die._hidden_history)

            require(
                len(after) in (
                    len(before),
                    len(before) + 1,
                )
                and all(
                    old is new
                    for old, new in zip(before, after)
                ),
                "Unexpected secret rotation history change.",
            )

        except BaseException:

            # Fail closed if rotation itself unexpectedly
            # fails. Do not silently repeat the operation.
            self._failed_roll_id = "vial_rotation_failed"

            raise

        finally:

            self._rotating = False

        if len(after) == len(before) + 1:

            self.execute(
                self.die,
                after[-1].roll_id,
            )

        # Preserve the existing private-rotation API.
        return result
