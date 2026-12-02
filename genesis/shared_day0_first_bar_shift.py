"""First bar shift using already existing canonical actors.

This adapter does not create worlds, actors, books or dice.
It preserves the independent Library and Idea fire stories.
"""

from core.entity.social_entity import SocialEntity

from genesis.day0 import GenesisDay0
from genesis.day0_first_bar_shift import (
    Day0FirstBarShift,
)

from genesis.day0_serpent_opening_state import (
    SerpentEnteredBarEvent,
)

from genesis.day0_lilith_entry_state import (
    LilithEnteredBarEvent,
)

from genesis.day0_god_library_state import (
    GodLeftLibraryEvent,
    GodEnteredBarEvent,
    GodLibraryDepartureResult,
)

from idea_entities.archetype_state import (
    ArchetypePrincipleState,
    IdeaEntityAccessProfile,
)

from library.god_book import (
    BookCatalogEntry,
    GodBook,
)

from library.god_book_library_status import (
    GodBookLibraryStatus,
)


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def exactly_one_identity(items, actor):
    return sum(
        item is actor
        for item in items
    ) == 1


def named_identity(items, name, actor):
    matches = [
        item
        for item in items
        if getattr(item, "name", None) == name
    ]

    return (
        len(matches) == 1
        and matches[0] is actor
    )


class SharedDay0FirstBarShift(Day0FirstBarShift):

    def __init__(
        self,
        *,
        universe,
        fire_story,
    ):
        if not isinstance(
            fire_story,
            GenesisDay0,
        ):
            raise TypeError(
                "Existing GenesisDay0 required."
            )

        require(
            fire_story.universe is universe,
            "Foreign fire story.",
        )

        ideas = fire_story.idea_entities

        require(
            getattr(
                universe,
                "idea_entities",
                None,
            ) is ideas
            and ideas.universe is universe,
            "Noncanonical IdeaEntities.",
        )

        idea_world = getattr(
            universe,
            "idea_universe",
            None,
        )

        library = getattr(
            universe,
            "library",
            None,
        )

        gods = getattr(
            universe,
            "gods",
            None,
        )

        bar = getattr(
            universe,
            "meeting_place",
            None,
        )

        require(
            all(
                component is not None
                and getattr(
                    component,
                    "universe",
                    None,
                ) is universe
                for component in (
                    idea_world,
                    library,
                    gods,
                    bar,
                )
            ),
            "Missing or foreign story component.",
        )

        require(
            not universe.physical_universe_started,
            "Shared Day0 requires prefysical existence.",
        )

        require(
            getattr(
                bar,
                "_defer_dice_vial",
                False,
            ) is True,
            "Shared bar must begin without a dice vial.",
        )

        require(
            bar.dice_vial is None,
            "Shared opening requires absent vial.",
        )

        super().__init__(
            universe=universe,
            meeting_place=bar,
            library=library,
            gods=gods,
            idea_entities=ideas,
        )

        self.fire_story = fire_story
        self.idea_world = idea_world
        self.serpent_d20 = ideas.serpent_d20

        self.serpent = universe.world.get("serpent")
        self.lilith = universe.world.get("lilith")

        self.fire_guardian = universe.world.get(
            "pazuzu_masculine_principle"
        )

        self.god = getattr(
            universe,
            "god",
            None,
        )

        self.first_book = getattr(
            self.god,
            "book",
            None,
        )

        self._shared_opening_state = "ready"
        self._god_departure_started = False

        self._verify_bindings()
        self._verify_opening_presence()

        # Keep the canonical object registered, but never
        # autonomously rotate it through generic triggers.
        self.serpent_d20._vial_only_autonomy = True

    def _verify_catalogue(self):

        book = self.first_book

        require(
            isinstance(book, GodBook)
            and self.god.book is book
            and exactly_one_identity(
                self.library.books,
                book,
            )
            and exactly_one_identity(
                self.library.catalog,
                book,
            ),
            "Noncanonical first catalogue.",
        )

        require(
            book.title == "Seznam knih"
            and len(book.entries) == 1
            and type(book.entries[0])
            is BookCatalogEntry
            and book.entries[0].title
            == "Seznam knih",
            "First catalogue content changed.",
        )

        require(
            book.library_status
            is GodBookLibraryStatus.SHELVED
            and book.holder is None
            and book.location == "library_shelf",
            "First catalogue must remain shelved.",
        )

    def _verify_bindings(self):

        universe = self.universe
        world = universe.world

        require(
            universe.idea_entities is self.idea_entities
            and universe.idea_universe is self.idea_world
            and universe.library is self.library
            and universe.gods is self.gods
            and universe.meeting_place is self.meeting_place,
            "Story component identity changed.",
        )

        require(
            self.fire_story.idea_entities
            is self.idea_entities
            and self.fire_story.fire_origin
            is self.idea_entities.prefysical_fire_origin,
            "Fire story identity changed.",
        )

        participants = (
            ("serpent", self.serpent),
            ("lilith", self.lilith),
            (
                "pazuzu_masculine_principle",
                self.fire_guardian,
            ),
        )

        for key, actor in participants:

            require(
                isinstance(actor, SocialEntity)
                and world.get(key) is actor,
                "Noncanonical participant: " + key,
            )

            require(
                named_identity(
                    self.idea_entities.idea_entities,
                    actor.name,
                    actor,
                ),
                "Duplicate or missing Idea identity: " + key,
            )

            require(
                named_identity(
                    self.idea_world.entities,
                    actor.name,
                    actor,
                ),
                "Duplicate or missing Idea world identity: "
                + key,
            )

        require(
            self.serpent.name == "serpent"
            and self.lilith.name == "lilith",
            "Invalid canonical actor names.",
        )

        require(
            self.god is not None
            and self.god.name == "god"
            and universe.god is self.god
            and world.get("god") is self.god
            and self.library.librarian is self.god
            and named_identity(
                self.gods.gods,
                "god",
                self.god,
            ),
            "Noncanonical librarian.",
        )

        require(
            len({
                id(self.serpent),
                id(self.lilith),
                id(self.fire_guardian),
                id(self.god),
            }) == 4,
            "Story actors must be distinct.",
        )

        require(
            self.idea_entities.serpent_d20
            is self.serpent_d20
            and self.fire_story.fire_origin.serpent_d20
            is self.serpent_d20
            and named_identity(
                universe.d20_registry.artifacts,
                "serpent_d20",
                self.serpent_d20,
            ),
            "Duplicate or foreign Serpent d20.",
        )

        self._verify_catalogue()

    def _verify_opening_presence(self):

        bar = self.meeting_place

        for actor in (
            self.serpent,
            self.lilith,
            self.fire_guardian,
        ):

            require(
                getattr(
                    actor,
                    "current_layer",
                    None,
                ) == "idea_universe",
                "Expected initial Idea presence.",
            )

            require(
                not any(
                    guest is actor
                    or getattr(
                        guest,
                        "name",
                        None,
                    ) == actor.name
                    for guest in bar.entities
                ),
                "Premature or duplicate bar membership.",
            )

        require(
            self.library.god_present
            and self.god.current_layer == "library"
            and not any(
                guest is self.god
                or getattr(
                    guest,
                    "name",
                    None,
                ) == "god"
                for guest in bar.entities
            ),
            "God must begin in his Library.",
        )

        for actor in (
            self.serpent,
            self.lilith,
        ):

            access = getattr(
                actor,
                "access",
                None,
            )

            require(
                isinstance(
                    access,
                    IdeaEntityAccessProfile,
                )
                and access.meeting_place,
                "Existing actor bar access required.",
            )

            self._verify_admission(actor)

        require(
            isinstance(
                getattr(
                    self.lilith,
                    "principle",
                    None,
                ),
                ArchetypePrincipleState,
            ),
            "Canonical Lilith principle required.",
        )

    def _verify_admission(self, actor):

        require(
            getattr(
                actor,
                "time_position",
                None,
            ) is None,
            "Bound time position requires accounted admission.",
        )

        bar = self.meeting_place

        require(
            actor.name not in bar.bar_banned_humans
            and bar.bouncer.can_enter(actor),
            "Bar admission denied: " + actor.name,
        )

    def _admit_existing_actor(self, actor):

        self._verify_admission(actor)

        require(
            not any(
                guest is actor
                or getattr(
                    guest,
                    "name",
                    None,
                ) == actor.name
                for guest in self.meeting_place.entities
            ),
            "Actor already has bar membership.",
        )

        self.meeting_place.add_entity(actor)

        require(
            named_identity(
                self.meeting_place.entities,
                actor.name,
                actor,
            )
            and actor.current_layer == "meeting_place",
            "Existing actor admission failed.",
        )

    # Birth operations belong to the separate original
    # story paths. They cannot be replayed by this adapter.

    def serpent_is_born_and_enters(self):
        raise RuntimeError(
            "Serpent already exists in Idea Universe."
        )

    def lilith_is_born_and_enters_bar(self):
        raise RuntimeError(
            "Lilith already exists in Idea Universe."
        )

    def god_is_born_and_goes_to_library(self):
        raise RuntimeError(
            "God already exists in the Library."
        )

    def advance_to_lilith_entry(self):

        self._verify_bindings()

        if self._shared_opening_state == "opened":
            return self.checkpoint()

        require(
            self._shared_opening_state == "ready",
            "Shared opening cannot be replayed after failure.",
        )

        self._verify_opening_presence()

        clock = self.meeting_place.bar_clock

        require(
            clock.day == 0
            and (
                clock.hour < 4
                or (
                    clock.hour == 4
                    and clock.minute <= 20
                )
            ),
            "First arrival time has already passed.",
        )

        self._shared_opening_state = "running"

        try:

            if not getattr(self.meeting_place.bartender, "shift_active", False):
                self.start_shift()

            # Preserve the existing first arrival at 04:20.
            # Only the independent bar clock is advanced.
            while clock.hour < 4:
                clock.tick()

            while clock.minute < 20:
                clock.advance_minute()

            self._admit_existing_actor(
                self.serpent
            )

            self.history.append(
                SerpentEnteredBarEvent(
                    bar_time=clock.time_text,
                    bar_hour=clock.hour,
                    bar_minute=clock.minute,
                )
            )

            self.serpent_orders_first_drinks()
            self.serpent_proposes_bet()

            installation = (
                self.meeting_place.install_serpent_d20(
                    self.serpent
                )
            )

            self.history.append(installation)

            # No new God and no empty replacement book.

            self._admit_existing_actor(
                self.lilith
            )

            self.history.append(
                LilithEnteredBarEvent()
            )

            self._verify_bindings()

        except BaseException:

            self._shared_opening_state = "failed"
            raise

        self._shared_opening_state = "opened"

        return self.checkpoint()

    def god_leaves_library_and_enters_bar(self):

        self._verify_bindings()

        require(
            self._shared_opening_state == "opened",
            "First bar opening required.",
        )

        require(
            not self._god_departure_started,
            "God departure already started.",
        )

        require(
            self.library.god_present
            and self.god.current_layer == "library",
            "God is not in the Library.",
        )

        self._verify_admission(self.god)

        require(
            not any(
                guest is self.god
                or getattr(
                    guest,
                    "name",
                    None,
                ) == "god"
                for guest in self.meeting_place.entities
            ),
            "God already has bar membership.",
        )

        self._god_departure_started = True

        # The canonical catalogue is already shelved.
        # Do not recreate, rename or empty it.
        self.library.god_leaves(self.god)

        left = GodLeftLibraryEvent()

        self.history.append(left)

        self._admit_existing_actor(self.god)

        entered = GodEnteredBarEvent()

        self.history.append(entered)

        self._verify_catalogue()

        return GodLibraryDepartureResult(
            god=self.god,
            book=self.first_book,
            left=left,
            entered_bar=entered,
        )



    @property
    def guardian_activity(self):

        from idea_entities.prefysical_guardian_fire import (
            guardian_activity,
        )

        return guardian_activity(
            self.fire_story.fire_origin
        )

    def guardian_fire_step(
        self,
        *,
        rng,
        search_success_probability,
        stockpile_policy=None,
    ):

        if self._shared_opening_state != "opened":
            raise RuntimeError(
                "Shared first bar opening required."
            )

        from idea_entities.prefysical_guardian_fire import (
            guardian_fire_step,
        )

        return guardian_fire_step(
            self.fire_story,
            rng=rng,
            search_success_probability=(
                search_success_probability
            ),
            stockpile_policy=stockpile_policy,
        )



    @property
    def guardian_forecast(self):

        from idea_entities.prefysical_guardian_fire import (
            guardian_forecast,
        )

        return guardian_forecast(
            self.fire_story.fire_origin
        )



    @property
    def guardian_stockpile_forecast(self):

        from idea_entities.prefysical_guardian_fire import (
            guardian_stockpile_forecast,
        )

        return guardian_stockpile_forecast(
            self.fire_story.fire_origin
        )
