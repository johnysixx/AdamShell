from copy import deepcopy
from dataclasses import dataclass

from library.god_book_library_status import (
    GodBookLibraryStatus,
)


@dataclass(frozen=True, slots=True)
class BookCatalogEntry:
    """One written title in the Book Catalogue."""

    title: str

    def __post_init__(self):
        if type(self.title) is not str:
            raise TypeError(
                "Book title must be a string."
            )

        if not self.title.strip():
            raise ValueError(
                "Book title cannot be empty."
            )


class GodBook:

    def __init__(
        self,
        author
    ):
        self.type = "god_book"
        self.author = author

        self.title = None
        self.state = "being_written"

        self.energy_j = 0.0

        self.location = "with_author"
        self.library_status = (
            GodBookLibraryStatus.UNREGISTERED
        )
        self.holder = None

        self.entries = []

    @property
    def library_status(self):
        return self._library_status

    @library_status.setter
    def library_status(
        self,
        status
    ):
        if not isinstance(
            status,
            GodBookLibraryStatus,
        ):
            raise TypeError(
                "God book library status must use "
                "GodBookLibraryStatus."
            )

        self._library_status = status

    def shelve(
        self
    ):
        self.location = "library_shelf"
        self.library_status = (
            GodBookLibraryStatus.SHELVED
        )
        self.holder = None

    def check_out_for_edit(
        self,
        holder
    ):
        self.library_status = (
            GodBookLibraryStatus.CHECKED_OUT_FOR_EDIT
        )
        self.holder = holder
        self.location = "with_god"

    def return_to_shelf(
        self
    ):
        self.shelve()

    def write_entry(
        self,
        entry
    ):
        if type(entry) is BookCatalogEntry:
            self.entries.append(entry)
            return

        # Preserve the existing historical entry API.
        self.entries.append(
            deepcopy(dict(entry))
        )

    def receive_energy(
        self,
        amount_j
    ):
        if amount_j <= 0.0:
            raise ValueError(
                "Book energy transfer must be positive."
            )

        self.energy_j += float(
            amount_j
        )

    def is_checked_out_by(
        self,
        holder
    ):
        return (
            self.library_status
            is GodBookLibraryStatus.CHECKED_OUT_FOR_EDIT
            and self.holder is holder
        )

    def __repr__(
        self
    ):
        return (
            "<GodBook "
            f"author={self.author!r} "
            f"title={self.title!r} "
            f"state={self.state!r}>"
        )
