import os

from dataclasses import FrozenInstanceError
from unittest.mock import patch

import pytest

from genesis.day0_live_session import (
    create_day0_live_session,
)

from genesis.day0_bar_view import (
    BarView,
    capture_bar,
    fit_geometry,
)

from genesis import day0_dashboard


@pytest.fixture
def live():

    return create_day0_live_session()


def test_canonical_bar_geometry(live):

    bar = live.scene.meeting_place

    snapshot = capture_bar(live.scene)

    cells = bar.bar_geometry.cells

    assert len(snapshot.cells) == len(cells)

    for actual, captured in zip(cells, snapshot.cells):

        for field in (
            "name", "x", "y", "kind",
            "walkable", "standing", "seating",
            "door", "connects_to", "occupied_by",
            "immutable", "furniture_allowed", "ring",
        ):

            assert getattr(
                captured, field
            ) == getattr(actual, field)

    by_name = {
        cell.name: cell
        for cell in snapshot.cells
    }

    assert by_name["center_table"].x == 0
    assert by_name["center_table"].y == 0

    assert not by_name["center_table"].walkable

    assert by_name["entrance_door"].door

    assert (
        by_name["back_room_door"].connects_to
        == "back_room"
    )

    with pytest.raises(FrozenInstanceError):

        snapshot.cells[0].x = 50


def test_projection_preserves_geometry(live):

    snapshot = capture_bar(live.scene)

    ox, oy, scale = fit_geometry(
        snapshot, 900, 600
    )

    assert scale > 0

    cells = {
        cell.name: cell
        for cell in snapshot.cells
    }

    center = cells["center_table"]
    entrance = cells["entrance_door"]

    center_x = ox + center.x * scale

    entrance_x = ox + entrance.x * scale

    assert center_x - entrance_x == pytest.approx(
        (center.x - entrance.x) * scale
    )

    for cell in snapshot.cells:

        assert 0 < ox + cell.x * scale < 900

        assert 0 < oy + cell.y * scale < 600


def test_guest_equipment_and_explicit_occupancy(live):

    bar = live.scene.meeting_place

    before = capture_bar(live.scene)

    for guest in bar.entities:

        assert (
            f"Host: {guest.name}",
            "Registrace v baru",
            "Ano",
        ) in before.rows

    assert (
        "Vybaveni",
        "Lahvicka instalovana",
        "Ano",
    ) in before.rows

    assert (
        "Vybaveni",
        bar.dice_vial.name,
        bar.dice_vial.location,
    ) in before.rows

    assert (
        "Obsluha",
        "Barman",
        bar.bartender.name,
    ) in before.rows

    assert (
        "Limonada",
        "Aktualni litry",
        f"{bar.lemonade_reservoir.amount_litres:.6g}",
    ) in before.rows

    cell = next(
        cell for cell in bar.bar_geometry.cells
        if cell.seating
        and cell.occupied_by is None
    )

    old = next(
        item for item in before.cells
        if item.name == cell.name
    )

    # Isolated fixture mutation, not GUI behavior.

    cell.occupied_by = "test_guest"

    after = capture_bar(live.scene)

    new = next(
        item for item in after.cells
        if item.name == cell.name
    )

    assert old.occupied_by is None

    assert new.occupied_by == "test_guest"

    assert old.x == new.x
    assert old.y == new.y


def test_capture_does_not_change_bar(live):

    bar = live.scene.meeting_place

    guests = tuple(id(item) for item in bar.entities)

    events = tuple(id(item) for item in bar.events)

    geometry = tuple(
        (
            id(cell),
            cell.name,
            cell.x,
            cell.y,
            cell.occupied_by,
        )
        for cell in bar.bar_geometry.cells
    )

    screen = bar.bar_menu_sign.current_screen

    history = tuple(bar.bar_menu_sign.screen_history)

    stock = bar.lemonade_reservoir.amount_litres

    clock = bar.bar_clock.tick_count

    first = capture_bar(live.scene)

    assert first == capture_bar(live.scene)

    assert guests == tuple(
        id(item) for item in bar.entities
    )

    assert events == tuple(
        id(item) for item in bar.events
    )

    assert geometry == tuple(
        (
            id(cell),
            cell.name,
            cell.x,
            cell.y,
            cell.occupied_by,
        )
        for cell in bar.bar_geometry.cells
    )

    assert bar.bar_menu_sign.current_screen is screen

    assert tuple(
        bar.bar_menu_sign.screen_history
    ) == history

    assert bar.lemonade_reservoir.amount_litres == stock

    assert bar.bar_clock.tick_count == clock

    assert live.reference_tick == 0
    assert live.runtime.history == ()
    assert not live.universe.physical_universe_started


@pytest.mark.skipif(
    os.environ.get("ADAMSHELL_GUI_SMOKE") != "1",
    reason="Requires interactive desktop",
)
def test_gui07_real_bar_window(live):

    import tkinter as tk

    from tkinter import ttk

    views = []
    executed = []

    def make_view(notebook):

        view = BarView(notebook)
        views.append(view)
        return view

    def descendants(widget):

        for child in widget.winfo_children():

            yield child
            yield from descendants(child)

    def inspect_window(root, *args, **kwargs):

        try:

            root.update_idletasks()
            root.update()

            assert len(views) == 1

            view = views[0]

            notebook = view.frame.master

            tabs = notebook.tabs()

            assert len(tabs) == 14

            assert notebook.tab(
                tabs[-1], "text"
            ) == "Mapa baru"

            assert notebook.tab(
                tabs[-2], "text"
            ) == "Mysl kocky"

            assert notebook.tab(
                tabs[-3], "text"
            ) == "Prostor"

            notebook.select(view.frame)

            root.update()

            snapshot = capture_bar(live.scene)

            assert view.snapshot == snapshot

            polygons = [
                item
                for item in view.canvas.find_withtag(
                    "bar_cell"
                )
                if view.canvas.type(item) == "polygon"
            ]

            assert len(polygons) == len(snapshot.cells)

            view.select("center_table")

            assert "center_table" in view.cell_info.get()

            assert "X=0.0000" in view.cell_info.get()
            assert "Y=0.0000" in view.cell_info.get()

            bar = live.scene.meeting_place

            cell = next(
                cell for cell in bar.bar_geometry.cells
                if cell.seating
                and cell.occupied_by is None
            )

            old_count = len(
                view.canvas.find_withtag("occupied_cell")
            )

            # Change only the isolated test fixture.

            cell.occupied_by = "gui07_test_guest"

            refresh = next(
                widget
                for widget in descendants(root)
                if isinstance(widget, ttk.Button)
                and widget.cget("text") == "Obnovit stav"
            )

            refresh.invoke()

            root.update_idletasks()

            assert view.snapshot == capture_bar(live.scene)

            assert len(
                view.canvas.find_withtag("occupied_cell")
            ) == old_count + 1

            view.select(cell.name)

            assert (
                "gui07_test_guest" in view.cell_info.get()
            )

            cell.occupied_by = None

            refresh.invoke()

            root.update_idletasks()

            assert len(
                view.canvas.find_withtag("occupied_cell")
            ) == old_count

            assert (
                "gui07_test_guest"
                not in view.cell_info.get()
            )

            assert live.reference_tick == 0

            assert live.runtime.history == ()

            assert not live.universe.physical_universe_started

            print("PASS: Canonical bar Canvas")
            print("PASS: Fourteen navigation tabs")
            print("PASS: Real hex cell inspection")
            print("PASS: Occupancy appears and disappears")
            print("PASS: No simulation time consumed")

            executed.append(True)

        finally:

            root.destroy()

    with (
        patch.object(
            day0_dashboard,
            "BarView",
            side_effect=make_view,
        ),
        patch.object(
            tk.Tk,
            "mainloop",
            inspect_window,
        ),
    ):

        day0_dashboard.open_dashboard(
            live.scene,
            session=live,
        )

    assert executed == [True]
