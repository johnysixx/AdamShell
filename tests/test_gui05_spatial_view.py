import os
import random

from dataclasses import FrozenInstanceError
from unittest.mock import patch

import pytest

from core.entity.components import SpatialVector3
from core.entity.quantum_box import QuantumBox
from core.entity.cronenberg import Cronenberg

from genesis.day0_live_session import (
    create_day0_live_session,
)

from genesis.day0_spatial_view import (
    SpatialView,
    SpatialSnapshot,
    capture_space,
    capture_position,
    project,
    screen_position,
)

from genesis import day0_dashboard


@pytest.fixture
def live():
    return create_day0_live_session()


def find_object(snapshot, source):

    return next(
        item for item in snapshot.objects
        if item.key[-1] == id(source)
    )


def test_projection():

    p = SpatialVector3(2, -3, 4)

    assert project(p, "XY") == (2, -3)
    assert project(p, "XZ") == (2, 4)
    assert project(p, "YZ") == (-3, 4)

    assert screen_position(
        p, "XY", 100, 100, 10
    ) == (70, 80)

    with pytest.raises(ValueError):
        project(p, "invalid")

    with pytest.raises(ValueError):
        screen_position(p, "XY", 100, 100, 0)


def test_position_validation():

    assert capture_position(None) is None

    with pytest.raises(TypeError):
        capture_position((1, 2, 3))

    with pytest.raises(ValueError):
        capture_position(
            SpatialVector3(float("nan"), 0, 0)
        )


def test_canonical_cat_snapshot(live):

    snapshot = capture_space(live.scene)

    assert isinstance(snapshot, SpatialSnapshot)

    cats = live.universe.cats_layer.cats

    assert cats

    displayed = [
        item for item in snapshot.objects
        if item.kind == "cat"
    ]

    assert len(displayed) == len(cats)

    for cat in cats:

        item = find_object(snapshot, cat)

        assert item.position == cat.position
        assert item.layer == cat.current_layer

    with pytest.raises(FrozenInstanceError):
        snapshot.objects = ()

    with pytest.raises(FrozenInstanceError):
        displayed[0].name = "changed"


def test_layer_separation(live):

    cat = live.scene.canonical_cats.garfield.cat

    cat.position = None

    snapshot = capture_space(live.scene)

    item = find_object(snapshot, cat)

    assert item.position is None

    assert item in snapshot.in_layer(
        cat.current_layer
    )

    assert item not in snapshot.in_layer(
        "unrelated_layer"
    )


def test_quantum_objects(live):

    box = QuantumBox(
        rng=random.Random(1),
        position=SpatialVector3(2, 3, 4),
    )

    creature = Cronenberg(
        error=RuntimeError("spatial fixture"),
        source_component="test",
        source_operation="capture",
    )

    creature.position = SpatialVector3(-1, 2, 3)
    creature.location = "between_layers"

    live.universe.quantum_boxes.append(box)
    live.universe.cronenbergs.append(creature)

    snapshot = capture_space(live.scene)

    b = find_object(snapshot, box)
    c = find_object(snapshot, creature)

    assert b.kind == "box"
    assert b.position == box.position

    assert c.kind == "cronenberg"
    assert c.position == creature.position
    assert c.layer == "between_layers"

    assert c not in snapshot.in_layer("quantum_layer")


def test_snapshot_tracks_real_movement(live):

    cat = live.scene.canonical_cats.garfield.cat

    cat.position = SpatialVector3(1, 2, 3)

    first = capture_space(live.scene)

    cat.position = SpatialVector3(4, 5, 6)

    second = capture_space(live.scene)

    assert find_object(
        first, cat
    ).position == SpatialVector3(1, 2, 3)

    assert find_object(
        second, cat
    ).position == SpatialVector3(4, 5, 6)

    assert capture_space(live.scene) == second

    assert live.reference_tick == 0
    assert live.runtime.history == ()
    assert not live.universe.physical_universe_started


@pytest.mark.skipif(
    os.environ.get("ADAMSHELL_GUI_SMOKE") != "1",
    reason="Requires interactive desktop",
)
def test_gui05_real_spatial_window(live):

    import tkinter as tk
    from tkinter import ttk

    cat = live.scene.canonical_cats.garfield.cat
    cat.position = SpatialVector3(0, 0, 0)

    views = []
    executed = []

    def make_view(notebook):

        view = SpatialView(notebook)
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

            assert len(notebook.tabs()) == 14

            assert notebook.tab(
                notebook.tabs()[-3], "text"
            ) == "Prostor"

            notebook.select(view.frame)
            root.update()

            view.layer_box.set(cat.current_layer)

            view.layer_box.event_generate(
                "<<ComboboxSelected>>"
            )

            root.update()

            index = next(
                i for i, item in enumerate(view.visible)
                if item.key[-1] == id(cat)
            )

            assert view.object_list.get(index) == cat.name

            def marker_center():

                # Tk layout can resize the canvas when
                # the selected object's details change.
                root.update_idletasks()

                tag = f"object_{index}"

                marker = next(
                    item
                    for item in view.canvas.find_withtag(tag)
                    if view.canvas.type(item) == "oval"
                )

                a, b, c, d = view.canvas.coords(marker)

                absolute_x = (a + c) / 2
                absolute_y = (b + d) / 2

                width = view.canvas.winfo_width()
                height = view.canvas.winfo_height()

                relative_x = absolute_x - width / 2
                relative_y = absolute_y - height / 2

                print(
                    "CANVAS GEOMETRY:",
                    f"size={width}x{height}",
                    f"marker=({absolute_x}, {absolute_y})",
                    f"origin=({width / 2}, {height / 2})",
                    f"relative=({relative_x}, {relative_y})",
                    f"plane={view.plane.get()}",
                    f"scale={view.scale}",
                )

                return relative_x, relative_y

            before = marker_center()

            # An object at world origin must be
            # drawn at the actual canvas origin.
            assert before == pytest.approx((0, 0))

            view.object_list.selection_set(index)

            view.object_list.event_generate(
                "<<ListboxSelect>>"
            )

            root.update()

            assert "X: 0.000000" in view.inspector.get()

            cat.position = SpatialVector3(1, 0, 0)

            refresh = next(
                item for item in descendants(root)
                if isinstance(item, ttk.Button)
                and item.cget("text") == "Obnovit stav"
            )

            refresh.invoke()

            root.update_idletasks()

            after = marker_center()

            # Independently verify the absolute
            # displacement from the current origin.
            assert after == pytest.approx(
                (view.scale, 0)
            )

            assert after[0] == pytest.approx(
                before[0] + view.scale
            )

            assert after[1] == pytest.approx(before[1])

            assert "X: 1.000000" in view.inspector.get()

            view.plane_box.set("YZ")

            view.plane_box.event_generate(
                "<<ComboboxSelected>>"
            )

            root.update()

            assert marker_center() == pytest.approx(before)

            # X is absent from the YZ projection.
            assert marker_center() == pytest.approx((0, 0))

            view.plane_box.set("XY")

            view.plane_box.event_generate(
                "<<ComboboxSelected>>"
            )

            old_scale = view.scale

            zoom = next(
                item for item in descendants(view.frame)
                if isinstance(item, ttk.Button)
                and item.cget("text") == "Zoom +"
            )

            zoom.invoke()

            assert view.scale > old_scale

            assert marker_center()[0] == pytest.approx(
                before[0] + view.scale
            )

            assert marker_center() == pytest.approx(
                (view.scale, 0)
            )

            assert live.reference_tick == 0
            assert live.runtime.history == ()
            assert not live.universe.physical_universe_started

            print("PASS: Real Canvas")
            print("PASS: Layer selection")
            print("PASS: Object inspector")
            print("PASS: Position refresh")
            print("PASS: Projection switching")
            print("PASS: Zoom")
            print("PASS: No simulation time consumed")

            executed.append(True)

        finally:
            root.destroy()

    with (
        patch.object(
            day0_dashboard,
            "SpatialView",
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
