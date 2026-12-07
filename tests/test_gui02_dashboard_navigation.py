import os

from dataclasses import FrozenInstanceError
from unittest.mock import patch

import pytest

from genesis.day0_dashboard import (
    capture_dashboard,
    open_dashboard,
)

from genesis.day0_dashboard_details import (
    DashboardDetails,
    DetailPage,
    capture_details,
)

from test_g00_eden_garden_idea import scene

from test_g00_shared_day0_first_bar_shift import (
    make_canonical_cat_scene,
)


EXPECTED_KEYS = (
    "root",
    "idea",
    "bar",
    "library",
    "fire",
    "cats",
    "quantum",
    "eden",
    "laws",
    "history",
)


def capture(scene):

    return capture_details(
        scene,
        capture_dashboard(scene),
    )


def test_all_detail_pages_exist(scene):

    result = capture(scene)

    assert isinstance(
        result,
        DashboardDetails,
    )

    assert tuple(
        page.key
        for page in result.pages
    ) == EXPECTED_KEYS

    assert all(
        isinstance(page, DetailPage)
        for page in result.pages
    )

    assert all(
        page.rows
        for page in result.pages
    )

    with pytest.raises(KeyError):
        result.page("nonexistent")


def test_detail_pages_are_immutable(scene):

    result = capture(scene)

    with pytest.raises(FrozenInstanceError):
        result.pages = ()

    with pytest.raises(FrozenInstanceError):
        result.page("root").rows = ()


def test_live_eden_change_is_visible(scene):

    before = capture(scene)

    assert before.page("eden").rows == (
        ("Idea Edenu", "Dosud nezaznamenana"),
    )

    scene.continue_to_eden_garden_idea()

    after = capture(scene)

    assert ("Nazev", "eden") in after.page("eden").rows

    assert ("Stav", "idea") in after.page("eden").rows

    assert ("Autor", "god") in after.page("eden").rows

    assert (
        "Fyzikalni vesmir",
        "Ne",
    ) in after.page("root").rows

    assert (
        "Sazka rozhodnuta",
        "Ne",
    ) in after.page("bar").rows

    assert before.page("eden") != after.page("eden")


def test_library_and_quantum_are_real_sources(scene):

    universe = scene.universe

    result = capture(scene)

    library = result.page("library").rows
    quantum = result.page("quantum").rows
    laws = result.page("laws").rows

    assert (
        "Kniha 1 / titul",
        scene.first_book.title,
    ) in library

    assert (
        "Kniha 1 / zaznam 1",
        scene.first_book.entries[0].title,
    ) in library

    assert (
        "Kvantove boxy",
        str(len(universe.quantum_boxes)),
    ) in quantum

    assert (
        "Registrovane D20",
        str(len(universe.d20_registry.artifacts)),
    ) in quantum

    assert (
        "Registrovane zakony",
        str(len(universe.law_registry.laws)),
    ) in laws


def test_preview_does_not_invent_canonical_cats(scene):

    result = capture(scene)

    assert (
        "Kanonicky koordinator pripojen",
        "Ne",
    ) in result.page("cats").rows

    assert not any(
        name.startswith("Slot:")
        for name, value
        in result.page("cats").rows
    )


def test_canonical_cat_view_reads_real_births():

    universe, scene = make_canonical_cat_scene()

    result = capture(scene)

    rows = result.page("cats").rows

    assert (
        "Kanonicky koordinator pripojen",
        "Ano",
    ) in rows

    for slot in scene.canonical_cats.slots:

        assert (
            f"Slot: {slot.name}",
            slot.phase,
        ) in rows

    garfield = (
        scene.canonical_cats.garfield.cat
    )

    assert (
        "Kocka: garfield / jmeno",
        garfield.name,
    ) in rows

    assert (
        "Kocka: garfield / vrstva",
        garfield.current_layer,
    ) in rows

    assert (
        "Kocka: garfield / barva",
        garfield.color,
    ) in rows


def test_navigation_capture_never_advances_runtime(scene):

    scene.continue_to_eden_garden_idea()

    universe = scene.universe
    bar = scene.meeting_place

    def state():

        return (
            universe.universe_tick,
            universe.idea_universe.tick_count,
            scene.library.tick_count,
            bar.bar_clock.tick_count,
            scene.serpent_d20.roll_count,
            universe.quantum_die.roll_count,
            tuple(scene.history),
            tuple(bar.events),
            tuple(scene.library.events),
            tuple(universe.law_registry.trigger_history),
            tuple(universe.d20_registry.rotation_history),
            bar.lemonade_reservoir.amount_litres,
            universe.physical_universe_started,
        )

    before = state()

    first = capture(scene)
    second = capture(scene)

    assert first == second

    for key in EXPECTED_KEYS:
        assert first.page(key).rows

    assert state() == before


@pytest.mark.skipif(
    os.environ.get(
        "ADAMSHELL_GUI_SMOKE"
    ) != "1",
    reason="Requires an interactive desktop",
)
def test_real_window_navigation_and_refresh(scene):

    import tkinter as tk
    from tkinter import ttk

    executed = []

    def descendants(widget):

        for child in widget.winfo_children():

            yield child

            yield from descendants(child)

    def inspect_window(root, *args, **kwargs):

        try:

            root.update_idletasks()
            root.update()

            widgets = tuple(descendants(root))

            notebooks = [
                widget
                for widget in widgets
                if isinstance(widget, ttk.Notebook)
            ]

            assert len(notebooks) == 1

            notebook = notebooks[0]

            tabs = notebook.tabs()

            assert len(tabs) == 14

            assert notebook.tab(
                tabs[-2], "text"
            ) == "Mysl kocky"

            assert notebook.tab(
                tabs[-3], "text"
            ) == "Prostor"

            assert notebook.tab(
                tabs[0],
                "text",
            ) == "Prehled"

            expected = capture(scene)

            def read_tree(tree):

                return tuple(
                    tuple(tree.item(item, "values"))
                    for item in tree.get_children()
                )

            for index, page in enumerate(
                expected.pages,
                start=1,
            ):

                notebook.select(tabs[index])

                root.update_idletasks()

                assert notebook.select() == tabs[index]

                assert notebook.tab(
                    tabs[index],
                    "text",
                ) == page.title

                frame = root.nametowidget(
                    tabs[index]
                )

                trees = [
                    widget
                    for widget in descendants(frame)
                    if isinstance(widget, ttk.Treeview)
                ]

                assert len(trees) == 1

                assert read_tree(
                    trees[0]
                ) == page.rows

            print(
                "PASS: Original eleven tabs and spatial tab present"
            )

            overview = root.nametowidget(
                tabs[0]
            )

            assert len([
                widget
                for widget in descendants(overview)
                if isinstance(widget, ttk.Treeview)
            ]) == 6

            buttons = [
                widget
                for widget in widgets
                if isinstance(widget, ttk.Button)
                and widget.cget("text") == "Obnovit stav"
            ]

            assert len(buttons) == 1

            # Change the simulation explicitly, outside GUI.
            # The GUI must only display that change.

            scene.continue_to_eden_garden_idea()

            after = capture(scene)

            buttons[0].invoke()

            root.update_idletasks()

            for index, page in enumerate(
                after.pages,
                start=1,
            ):

                frame = root.nametowidget(
                    tabs[index]
                )

                tree = next(
                    widget
                    for widget in descendants(frame)
                    if isinstance(widget, ttk.Treeview)
                )

                assert read_tree(tree) == page.rows

            assert capture(scene) == after

            assert (
                scene.universe.physical_universe_started
                is False
            )

            print(
                "PASS: Refresh displays real runtime changes"
            )

            print(
                "PASS: Original six-panel overview preserved"
            )

            executed.append(True)

        finally:

            root.destroy()

    with patch.object(
        tk.Tk,
        "mainloop",
        inspect_window,
    ):

        open_dashboard(
            scene,
            preview=True,
        )

    assert executed == [True]
