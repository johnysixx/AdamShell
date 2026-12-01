from universe.layerRegistry import LayerRegistry
from meeting_place.meeting_place import MeetingPlace
from library import Library
from library.god_book import BookCatalogEntry
from root_universe import RootUniverse
from idea_universe import IdeaUniverse
from gods.gods import Gods
from core.transitions.root_transition import RootTransition
from cats.cat_distribution_system import CatDistributionSystem


class UniverseBootstrap:

    def __init__(
        self,
        universe_registry,
        universe
    ):
        self.universe_registry = universe_registry
        self.universe = universe

    def begin_library_origin(self):
        """Create only the first chapter of existence.

        Library, librarian, and the self-listing catalogue.
        No other story layer is created here.
        """

        universe = self.universe

        if getattr(
            universe, "_library_origin_started", False
        ):
            raise RuntimeError(
                "Library origin has already started."
            )

        if (
            universe.world
            or universe.universe_tick != 0
            or universe.physical_universe_started
            or any(
                getattr(universe, name, None) is not None
                for name in (
                    "library",
                    "gods",
                    "god",
                    "meeting_place",
                    "idea_universe",
                    "quantum_space",
                )
            )
        ):
            raise RuntimeError(
                "Library origin requires a fresh universe."
            )

        # Only the existing technical registry is bound.
        # This is not the creation of another story world.
        missing = object()

        attributes = (
            "universe_registry",
            "library",
            "gods",
            "god",
            "_library_origin_started",
        )

        previous = {
            name: getattr(universe, name, missing)
            for name in attributes
        }

        world = universe.world
        previous_world = dict(world)

        try:
            universe.universe_registry = (
                self.universe_registry
            )

            # FIRST: the empty Library.
            library = Library(universe)
            universe.library = library

            # SECOND: God is born as its librarian.
            gods = Gods(universe)
            universe.gods = gods

            god = gods.create_god(
                name="god",
                role="librarian",
            )

            god.origin_layer = "library"
            god.current_layer = "library"
            god.location = "library"

            universe.god = god
            universe.world["god"] = god

            library.assign_librarian(god)
            library.god_enters(god)

            # THIRD: the first actual book.
            book = gods.create_book(god)
            book.title = "Seznam knih"

            library.shelve_book(book)

            # FOURTH: God records the book itself.
            library.check_out_for_edit(
                book=book,
                editor=god,
            )

            library.write_book_entry(
                book=book,
                editor=god,
                entry=BookCatalogEntry(
                    title=book.title,
                ),
            )

            library.return_book(book)
            library.write_to_world()

            universe._library_origin_started = True

            return library

        except BaseException:
            # Restore the initial publication state.
            # The newly created objects are not retained
            # in the universe after a failed genesis.
            world.clear()
            world.update(previous_world)
            universe.world = world

            for name, value in previous.items():
                if value is missing:
                    if hasattr(universe, name):
                        delattr(universe, name)
                else:
                    setattr(universe, name, value)

            raise


    def run(self):
        if getattr(
            self.universe,
            "_library_origin_started",
            False,
        ):
            raise RuntimeError(
                "Legacy bootstrap cannot overwrite "
                "the new Library origin."
            )

        self.universe.universe_registry = (
            self.universe_registry
        )

        layers = LayerRegistry()

        # Permanent Multiverse infrastructure exists
        # before quantum physics.
        meeting_place = MeetingPlace(
            self.universe
        )

        layers.register(
            "meeting",
            meeting_place
        )

        library = Library(
            self.universe
        )

        layers.register(
            "library",
            library
        )

        self.universe.library = (
            library
        )

        # Idea Universe is pre-physical.
        idea_universe = IdeaUniverse(
            self.universe
        )

        self.universe.meeting_place = (
            meeting_place
        )

        self.universe.idea_universe = (
            idea_universe
        )

        gods = Gods(
            self.universe
        )

        # God exists first as the Librarian.
        god = gods.create_god(
            name="god",
            role="librarian"
        )

        self.universe.gods = gods
        self.universe.god = god

        self.universe.world[
            "god"
        ] = god

        # God enters the Library before his book exists.
        library.assign_librarian(
            god
        )

        library.god_enters(
            god
        )

        # The book is created here, in the Library,
        # as a separate event after God's own creation.
        god_book = gods.create_book(
            god
        )

        library.shelve_book(
            god_book
        )

        meeting_place.cat_distribution_system = (
            CatDistributionSystem(
                meeting_entities=(
                    meeting_place.entities
                ),
                idea_entities=(
                    idea_universe.entities
                ),
                recipient_registry=(
                    self.universe.cat_recipient_registry
                )
            )
        )

        self.universe.cat_distribution_system = (
            meeting_place.cat_distribution_system
        )

        self.universe.cat_door_registry.create_pair(
            name="front_cat_door",
            layer_a="meeting_place",
            layer_b="meeting_place",
            location_a="outside_front_door",
            location_b="inside_front_door"
        )

        self.universe.cat_door_registry.create_pair(
            name="back_room_cat_door",
            layer_a="meeting_place",
            layer_b="meeting_place",
            location_a="meeting_place",
            location_b="back_room"
        )

        world_cat_door = (
            self.universe
            .cat_door_registry
            .create(
                name="world_cat_door",
                source_layer="meeting_place",
                target_layer=None,
                source_location="back_room",
                destination_mode="cat_choice"
            )
        )

        meeting_place.back_room.attach_world_cat_door(
            world_cat_door
        )


        # Quantum and physical structures are
        # initialized afterwards.
        self.universe.enable_quantum_layer()
        self.universe.boot_physics()

        root_transition = RootTransition()

        layers.register(
            "root_universe",
            RootUniverse(self.universe)
        )

        return (
            root_transition,
            layers,
            idea_universe
        )
