import os

from dataclasses import FrozenInstanceError
from unittest.mock import patch

import pytest

from cats.cat_mind import CatMind
from cats.cat_perception_state import CatPerceptionState

from genesis.day0_cat_mind_view import (
    CatMindView,
    capture_cat_mind,
    capture_cat_minds,
)

from genesis.day0_live_session import (
    create_day0_live_session,
)

from genesis import day0_dashboard


@pytest.fixture
def live():

    return create_day0_live_session()


def rows_for(snapshot, section):

    return {
        label: value
        for group, label, value in snapshot.rows
        if group == section
    }


def test_real_registered_cat_minds(live):

    cats = live.universe.cats_layer.cats

    snapshots = capture_cat_minds(live.scene)

    assert cats

    assert len(snapshots) == len(cats)

    for cat, snapshot in zip(cats, snapshots):

        assert snapshot.key == id(cat)
        assert snapshot.name == cat.name

        needs = rows_for(
            snapshot, "Potreby"
        )

        assert float(
            needs["hunger"]
        ) == pytest.approx(cat.needs.hunger)

        intellect = rows_for(
            snapshot, "Intelekt"
        )

        assert intellect["score"] == str(
            cat.intellect.score
        )


def test_snapshot_is_immutable_and_detached(live):

    cat = live.scene.canonical_cats.garfield.cat

    cat.needs.hunger = 0.25

    before = capture_cat_mind(cat)

    cat.needs.hunger = 0.75

    after = capture_cat_mind(cat)

    assert rows_for(
        before, "Potreby"
    )["hunger"] == "0.25"

    assert rows_for(
        after, "Potreby"
    )["hunger"] == "0.75"

    with pytest.raises(FrozenInstanceError):

        before.rows = ()


def test_actual_decision_and_clearing(live):

    cat = live.scene.canonical_cats.garfield.cat

    # Controlled perception for this isolated test.
    # Use the original CatMind decision engine.

    observations = CatPerceptionState(
        cat=cat.name,
        position=cat.position,
        current_layer=cat.current_layer,
        bar_known=True,
        bar_visible=True,
    )

    decision = CatMind.decide(
        cat,
        observations,
        quantum_roll=1,
    )

    assert decision.selected

    snapshot = capture_cat_mind(cat)

    assert rows_for(
        snapshot,
        "Aktualni zamer",
    )["Typ"] == cat.mind.current_intention.type

    assert rows_for(
        snapshot,
        "Posledni rozhodnuti",
    )["Vybrany zamer"] == decision.intention

    assert int(rows_for(
        snapshot,
        "Kandidati",
    )["Pocet"]) == len(cat.mind.candidates)

    for index, finalist in enumerate(
        decision.finalists,
        start=1,
    ):

        assert rows_for(
            snapshot,
            f"Finalista {index}",
        )["Typ"] == finalist.type

    CatMind.clear_intention(
        cat,
        reason="test_clear",
    )

    cleared = capture_cat_mind(cat)

    assert rows_for(
        cleared,
        "Aktualni zamer",
    )["Stav"] == "Nedefinovano"

    assert rows_for(
        cleared,
        "Posledni udalost mysli",
    )["Duvod"] == "test_clear"

    assert not rows_for(
        cleared,
        "Posledni rozhodnuti",
    )


def test_capture_does_not_think_or_advance(live):

    cats = live.universe.cats_layer.cats

    before = tuple(
        (
            cat.mind.decision_count,
            len(cat.mind.history),
            len(cat.mind.observation_history),
            cat.needs.tick,
        )
        for cat in cats
    )

    first = capture_cat_minds(live.scene)

    second = capture_cat_minds(live.scene)

    assert first == second

    after = tuple(
        (
            cat.mind.decision_count,
            len(cat.mind.history),
            len(cat.mind.observation_history),
            cat.needs.tick,
        )
        for cat in cats
    )

    assert before == after

    assert live.reference_tick == 0
    assert live.runtime.history == ()
    assert not live.universe.physical_universe_started


@pytest.mark.skipif(
    os.environ.get("ADAMSHELL_GUI_SMOKE") != "1",
    reason="Requires interactive desktop",
)
def test_gui06_real_mind_window(live):

    import tkinter as tk

    from tkinter import ttk

    views = []
    executed = []

    def make_view(notebook):

        view = CatMindView(notebook)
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

            view = views[0]

            notebook = view.frame.master

            assert len(notebook.tabs()) == 14

            assert notebook.tab(
                notebook.tabs()[-2], "text"
            ) == "Mysl kocky"

            notebook.select(view.frame)

            root.update()

            cats = live.universe.cats_layer.cats

            index = next(
                index
                for index, cat in enumerate(cats)
                if cat is live.scene.canonical_cats.garfield.cat
            )

            cat = cats[index]

            view.selector.current(index)

            view.selector.event_generate(
                "<<ComboboxSelected>>"
            )

            root.update()

            assert view.selected == id(cat)

            def actual_rows():

                return tuple(
                    tuple(
                        view.tree.item(item, "values")
                    )
                    for item in view.tree.get_children()
                )

            assert actual_rows() == capture_cat_mind(cat).rows

            # Explicit test mutation, not GUI mutation.

            cat.needs.hunger = 0.625

            refresh = next(
                widget
                for widget in descendants(root)
                if isinstance(widget, ttk.Button)
                and widget.cget("text") == "Obnovit stav"
            )

            refresh.invoke()

            root.update_idletasks()

            assert view.selected == id(cat)

            assert (
                "Potreby",
                "hunger",
                "0.625",
            ) in actual_rows()

            assert actual_rows() == capture_cat_mind(cat).rows

            assert live.reference_tick == 0
            assert live.runtime.history == ()

            print("PASS: Real cognitive inspector")
            print("PASS: Canonical cat selection")
            print("PASS: Actual state refresh")
            print("PASS: No simulation time consumed")

            executed.append(True)

        finally:

            root.destroy()

    with (
        patch.object(
            day0_dashboard,
            "CatMindView",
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
