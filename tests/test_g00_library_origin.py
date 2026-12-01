"""G00.1: Library, Librarian, and the first catalogue."""

from dataclasses import FrozenInstanceError

import pytest

from gods.gods import Gods
from library import Library
from library.god_book import (
    BookCatalogEntry,
    GodBook,
)
from library.god_book_library_status import (
    GodBookLibraryStatus,
)
from multiverse import UniverseRegistry
from universe.universe import Universe
from universe.bootstraps.universe_bootstrap import (
    UniverseBootstrap,
)


def make_origin():
    universe = Universe()
    registry = UniverseRegistry()

    bootstrap = UniverseBootstrap(
        universe_registry=registry,
        universe=universe,
    )

    return universe, bootstrap


def test_01_first_library_and_self_listing_book():

    universe, bootstrap = make_origin()

    library = bootstrap.begin_library_origin()
    god = universe.god

    assert library is universe.library
    assert library.librarian is god
    assert library.god_present
    assert library.door.god_sign == "GOD IS: IN"

    assert god.name == "god"
    assert god.role == "librarian"
    assert god.origin_layer == "library"
    assert god.current_layer == "library"
    assert god.location == "library"

    assert len(universe.gods.gods) == 1
    assert universe.gods.gods[0] is god

    assert len(library.books) == 1
    assert len(library.catalog) == 1

    book = library.books[0]

    assert isinstance(book, GodBook)
    assert library.catalog[0] is book
    assert god.book is book
    assert book.author == "god"
    assert book.title == "Seznam knih"

    assert len(book.entries) == 1
    assert type(book.entries[0]) is BookCatalogEntry
    assert book.entries[0].title == "Seznam knih"

    assert book.library_status is (
        GodBookLibraryStatus.SHELVED
    )

    assert book.holder is None
    assert book.location == "library_shelf"

    assert universe.world["god"] is god

    assert universe.world["library"]["books"][0] is book

    assert universe.world["library"]["catalog"][0] is book


def test_02_no_other_story_layers_created():

    universe, bootstrap = make_origin()

    bootstrap.begin_library_origin()

    assert universe.universe_tick == 0
    assert universe.library.tick_count == 0
    assert universe.gods.tick_count == 0
    assert universe.local_time_schedule is None

    assert not universe.physical_universe_started
    assert not universe.big_bang_started
    assert universe.spacetime is None
    assert universe.big_bang is None

    assert universe.entities == []
    assert universe.universe_history == []

    for layer in (
        "meeting_place",
        "idea_universe",
        "quantum_space",
    ):
        assert getattr(
            universe, layer, None
        ) is None

    for key in (
        "meeting_place",
        "idea_universe",
        "serpent",
        "lilith",
        "pazuzu",
    ):
        assert key not in universe.world


def test_03_library_precedes_god_and_book(monkeypatch):

    universe, bootstrap = make_origin()

    order = []

    original_god = Gods.create_god
    original_book = Gods.create_book

    def create_god(gods, *args, **kwargs):

        library = universe.library

        assert isinstance(library, Library)
        assert not library.books
        assert not library.catalog
        assert library.librarian is None

        order.append("empty_library")
        god = original_god(gods, *args, **kwargs)
        order.append("god_created")

        return god

    def create_book(gods, god):

        assert universe.library.librarian is god
        assert universe.library.god_present
        assert not hasattr(god, "book")
        assert not universe.library.catalog

        order.append("librarian_present")

        book = original_book(gods, god)

        order.append("book_created")

        return book

    monkeypatch.setattr(
        Gods, "create_god", create_god
    )

    monkeypatch.setattr(
        Gods, "create_book", create_book
    )

    bootstrap.begin_library_origin()

    assert order == [
        "empty_library",
        "god_created",
        "librarian_present",
        "book_created",
    ]


def test_04_origin_cannot_be_duplicated_or_overwritten():

    universe, bootstrap = make_origin()

    library = bootstrap.begin_library_origin()
    god = universe.god
    book = god.book

    with pytest.raises(
        RuntimeError,
        match="already started",
    ):
        bootstrap.begin_library_origin()

    with pytest.raises(
        RuntimeError,
        match="cannot overwrite",
    ):
        bootstrap.run()

    assert universe.library is library
    assert universe.god is god
    assert god.book is book

    assert len(library.books) == 1
    assert len(library.catalog) == 1
    assert len(book.entries) == 1


def test_05_catalogue_entry_is_immutable_object():

    entry = BookCatalogEntry(
        title="Seznam knih",
    )

    with pytest.raises(FrozenInstanceError):
        entry.title = "Another book"

    with pytest.raises(TypeError):
        BookCatalogEntry(title=None)

    with pytest.raises(ValueError):
        BookCatalogEntry(title=" ")

    assert not hasattr(entry, "__dict__")
    assert not hasattr(entry, "get")


def test_06_failed_first_entry_does_not_publish_origin(
    monkeypatch,
):

    universe, bootstrap = make_origin()

    world = universe.world

    def fail(*args, **kwargs):
        raise RuntimeError(
            "G00_INJECTED_FIRST_ENTRY_FAILURE"
        )

    with monkeypatch.context() as patch:
        patch.setattr(
            Library,
            "write_book_entry",
            fail,
        )

        with pytest.raises(
            RuntimeError,
            match="G00_INJECTED_FIRST_ENTRY_FAILURE",
        ):
            bootstrap.begin_library_origin()

        assert universe.world is world
        assert universe.world == {}

        assert getattr(
            universe, "library", None
        ) is None

        assert getattr(
            universe, "god", None
        ) is None

        assert getattr(
            universe, "gods", None
        ) is None

        assert not getattr(
            universe, "_library_origin_started", False
        )

    library = bootstrap.begin_library_origin()

    assert len(library.books) == 1
    assert len(library.books[0].entries) == 1
    assert library.books[0].title == "Seznam knih"
