"""Read-only navigation pages for the AdamShell Day0 monitor."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class DetailPage:

    key: str
    title: str
    rows: tuple[tuple[str, str], ...]


@dataclass(frozen=True, slots=True)
class DashboardDetails:

    pages: tuple[DetailPage, ...]

    def page(self, key):

        for page in self.pages:

            if page.key == key:
                return page

        raise KeyError(key)


def text(value):

    if value is None:
        return "Nedefinovano"

    if isinstance(value, bool):
        return "Ano" if value else "Ne"

    return str(value)


def make_page(key, title, rows):

    return DetailPage(
        key=key,
        title=title,
        rows=tuple(
            (str(name), text(value))
            for name, value in rows
        ),
    )


def event_name(event):

    return str(
        getattr(event, "name", event)
    )


def capture_details(scene, overview):

    universe = scene.universe
    idea = universe.idea_universe
    bar = scene.meeting_place
    library = scene.library

    fire = scene.fire_story.fire_origin.eternal_fire

    pages = []

    # ROOT UNIVERSE

    pages.append(make_page(
        "root",
        "Root Universe",
        (
            ("Identita", universe.id),
            ("Stav", universe.state.value),
            (
                "Root publication tick",
                universe.universe_tick,
            ),
            (
                "Referencni tick",
                universe.local_time_schedule.reference_tick
                if universe.local_time_schedule is not None
                else None,
            ),
            ("Energeticka zasoba", universe.energy_pool),
            ("Entropie", universe.entropy),
            ("Tlak", universe.pressure),
            ("Registrovane entity", len(universe.entities)),
            ("Fyzikalni vesmir", universe.physical_universe_started),
            ("Big Bang spusten", universe.big_bang_started),
            *(
                (f"Fyzika: {name}", value)
                for name, value in universe.physics.items()
            ),
        ),
    ))

    # IDEA UNIVERSE

    idea_rows = [
        ("Nazev", idea.name),
        ("Typ", idea.type),
        ("Stav", idea.status),
        ("Lokalni tick", idea.tick_count),
        ("Registrovane entity", len(idea.entities)),
        ("Pocet prvotnich hvezd", len(idea.starry_sky)),
    ]

    for actor in idea.entities:

        prefix = f"Entita: {actor.name}"

        idea_rows.extend((
            (
                prefix + " / pritomnost",
                getattr(actor, "current_layer", None),
            ),
            (
                prefix + " / energie",
                getattr(actor, "energy_j", None),
            ),
            (
                prefix + " / vek",
                getattr(actor, "age", None),
            ),
        ))

    pages.append(make_page(
        "idea",
        "Idea Universe",
        idea_rows,
    ))

    # MEETING PLACE

    bar_rows = list(overview.bar)

    bar_rows.extend((
        ("Cas v baru", bar.bar_clock.time_text),
        ("Lokalni tick", bar.bar_clock.tick_count),
        ("Barman", bar.bartender.name),
        ("Vyhazovac", bar.bouncer.name),
        (
            "Vyhazovac je uvnitr",
            getattr(bar.bouncer, "present_in_bar", None),
        ),
        (
            "Vyhazovac je rozhodci",
            getattr(bar.bouncer, "wager_judge", None),
        ),
        (
            "Limonada celkem vyrobena",
            bar.lemonade_reservoir.total_added_litres,
        ),
        (
            "Limonada celkem vydana",
            bar.lemonade_reservoir.total_served_litres,
        ),
    ))

    for guest in bar.entities:

        bar_rows.append((
            f"Host: {guest.name}",
            getattr(guest, "current_layer", None),
        ))

    pages.append(make_page(
        "bar",
        "Bar",
        bar_rows,
    ))

    # LIBRARY

    library_rows = [
        ("Lokalni tick", library.tick_count),
        ("Otevreno", library.is_open),
        ("Buh pritomen", library.god_present),
        ("Knihy", len(library.books)),
        ("Navstevnici", len(library.visitors)),
    ]

    for index, book in enumerate(
        library.books,
        start=1,
    ):

        prefix = f"Kniha {index}"

        library_rows.extend((
            (prefix + " / titul", book.title),
            (prefix + " / autor", book.author),
            (prefix + " / stav", book.state),
            (prefix + " / umisteni", book.location),
            (prefix + " / energie", book.energy_j),
            (prefix + " / zaznamy", len(book.entries)),
        ))

        for number, entry in enumerate(
            book.entries,
            start=1,
        ):

            library_rows.append((
                f"{prefix} / zaznam {number}",
                getattr(
                    entry,
                    "title",
                    str(entry),
                ),
            ))

    pages.append(make_page(
        "library",
        "Knihovna",
        library_rows,
    ))

    # ETERNAL FIRE

    fire_rows = list(overview.fire)

    fire_rows.extend((
        ("Sucha trava", fire.fuel.dry_grass),
        (
            "Pritomnost strazce",
            scene.fire_guardian.current_layer,
        ),
        (
            "Logicky krok ohne",
            scene.fire_story.fire_origin.logical_step,
        ),
    ))

    pages.append(make_page(
        "fire",
        "Vecny ohen",
        fire_rows,
    ))

    # CANONICAL CATS

    coordinator = getattr(
        universe,
        "day0_canonical_cats",
        None,
    )

    cats_layer = getattr(
        universe,
        "cats_layer",
        None,
    )

    cat_rows = [
        (
            "Kanonicky koordinator pripojen",
            coordinator is not None,
        ),
        (
            "Kocici vrstva pripojena",
            cats_layer is not None,
        ),
    ]

    if coordinator is None:

        cat_rows.append((
            "Kanonicke narozeni",
            "V tomto behu neni dostupne",
        ))

    else:

        for slot in coordinator.slots:

            cat_rows.append((
                f"Slot: {slot.name}",
                slot.phase,
            ))

    cats = (
        tuple(cats_layer.cats)
        if cats_layer is not None
        else ()
    )

    cat_rows.append((
        "Registrovane kocky",
        len(cats),
    ))

    for cat in cats:

        identity = (
            cat.canonical_identity
            or cat.name
        )

        prefix = f"Kocka: {identity}"

        cat_rows.extend((
            (prefix + " / jmeno", cat.name),
            (prefix + " / stav", cat.state),
            (prefix + " / vrstva", cat.current_layer),
            (prefix + " / poloha", cat.location),
            (prefix + " / souradnice", cat.position),
            (prefix + " / energie ideje", cat.idea_energy),
            (prefix + " / barva", cat.color),
            (prefix + " / pohlavi", cat.sex),
            (prefix + " / hlad", cat.needs.hunger),
            (prefix + " / zizen", cat.needs.thirst),
            (prefix + " / unava", cat.needs.fatigue),
            (prefix + " / navrh zameru", cat.suggested_intent),
            (prefix + " / cil navigace", cat.navigation_target),
        ))

    pages.append(make_page(
        "cats",
        "Kocky",
        cat_rows,
    ))

    # QUANTUM SYSTEM

    quantum_rows = [
        ("Kvantove boxy", len(universe.quantum_boxes)),
        ("Cronenbergove", universe.cronenberg_count),
        ("Kvantove udalosti", len(universe.quantum_events)),
        ("Kvantove hody", universe.quantum_die.roll_count),
        (
            "Serpent D20 hody",
            scene.serpent_d20.roll_count,
        ),
        (
            "Lahvicka instalovana",
            bar.dice_vial is not None,
        ),
        (
            "Registrovane D20",
            len(universe.d20_registry.artifacts),
        ),
        (
            "Registrovane rotace",
            len(universe.d20_registry.rotation_history),
        ),
    ]

    for number, artifact in enumerate(
        universe.d20_registry.artifacts,
        start=1,
    ):

        quantum_rows.append((
            f"D20 / {number}",
            getattr(
                artifact,
                "name",
                type(artifact).__name__,
            ),
        ))

    for box in universe.quantum_boxes:

        quantum_rows.append((
            f"Box: {box.id}",
            getattr(box, "current_layer", None),
        ))

    pages.append(make_page(
        "quantum",
        "Quantum",
        quantum_rows,
    ))

    # EDEN

    pages.append(make_page(
        "eden",
        "Eden",
        overview.eden,
    ))

    # LAWS
    #
    # Only existing registry entries are listed as laws.
    # The approved creation principle is still a design note.

    registry = universe.law_registry

    law_rows = [
        ("Registrovane zakony", len(registry.laws)),
        ("Spusteni zakonu", len(registry.trigger_history)),
    ]

    for name, law in sorted(registry.laws.items()):

        law_rows.append((
            f"Registrovany zakon: {name}",
            type(law).__name__,
        ))

    law_rows.extend((
        (
            "Kanonicky princip",
            "Vedome uskutecneni ideje",
        ),
        (
            "Implementace principu",
            "Dosud neimplementovano",
        ),
        (
            "Proces",
            "Idea > Zamer > Akt stvoreni > Skutecnost",
        ),
    ))

    pages.append(make_page(
        "laws",
        "Zakony",
        law_rows,
    ))

    # HISTORY
    #
    # These are independent streams.
    # Their ordering does not imply a common timeline.

    history_rows = []

    streams = (
        ("Barovy pribeh", scene.history),
        ("Meeting Place", bar.events),
        ("Genesis ohne", scene.fire_story.history),
        ("Knihovna", library.events),
        ("Kvantovy system", universe.quantum_events),
    )

    for source, events in streams:

        history_rows.append((
            f"--- {source} ---",
            f"{len(events)} udalosti",
        ))

        history_rows.extend(
            (
                f"{source} / {index}",
                event_name(event),
            )
            for index, event in enumerate(
                events,
                start=1,
            )
        )

    pages.append(make_page(
        "history",
        "Historie",
        history_rows,
    ))

    return DashboardDetails(
        pages=tuple(pages),
    )


class DetailNavigator:
    """Tkinter presentation only; never advances simulation."""

    def __init__(self, notebook, details):

        from tkinter import ttk

        self.notebook = notebook
        self.tables = {}

        for page in details.pages:

            frame = ttk.Frame(
                notebook,
                padding=12,
            )

            notebook.add(
                frame,
                text=page.title,
            )

            frame.columnconfigure(0, weight=1)
            frame.rowconfigure(1, weight=1)

            ttk.Label(
                frame,
                text=page.title,
                style="Title.TLabel",
            ).grid(
                row=0,
                column=0,
                sticky="w",
                pady=(0, 12),
            )

            tree = ttk.Treeview(
                frame,
                columns=("name", "value"),
                show="headings",
                selectmode="browse",
            )

            tree.heading(
                "name",
                text="Vlastnost",
            )

            tree.heading(
                "value",
                text="Hodnota",
            )

            tree.column(
                "name",
                width=350,
                minwidth=180,
            )

            tree.column(
                "value",
                width=650,
                minwidth=220,
            )

            tree.grid(
                row=1,
                column=0,
                sticky="nsew",
            )

            vertical = ttk.Scrollbar(
                frame,
                orient="vertical",
                command=tree.yview,
            )

            vertical.grid(
                row=1,
                column=1,
                sticky="ns",
            )

            horizontal = ttk.Scrollbar(
                frame,
                orient="horizontal",
                command=tree.xview,
            )

            horizontal.grid(
                row=2,
                column=0,
                sticky="ew",
            )

            tree.configure(
                yscrollcommand=vertical.set,
                xscrollcommand=horizontal.set,
            )

            if page.key == "history":

                ttk.Label(
                    frame,
                    text=(
                        "Samostatne historie jednotlivych "
                        "systemu, nikoli spolecna casova osa."
                    ),
                    style="Muted.TLabel",
                ).grid(
                    row=3,
                    column=0,
                    sticky="w",
                    pady=(8, 0),
                )

            self.tables[page.key] = tree

        self.refresh(details)

    def refresh(self, details):

        for page in details.pages:

            tree = self.tables[page.key]

            for item in tree.get_children():
                tree.delete(item)

            for row in page.rows:

                tree.insert(
                    "",
                    "end",
                    values=row,
                )
