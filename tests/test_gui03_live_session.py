import os
import sys

from unittest.mock import patch

import pytest

from genesis.day0_dashboard import (
    capture_dashboard,
    open_dashboard,
)

from genesis.day0_dashboard_details import (
    capture_details,
)

from genesis.day0_live_session import (
    Day0LiveSession,
    create_day0_live_session,
)


@pytest.fixture
def live():

    return create_day0_live_session()


def test_live_session_is_canonical(live):

    assert isinstance(
        live,
        Day0LiveSession,
    )

    universe = live.universe
    scene = live.scene
    runtime = live.runtime

    assert runtime.scene is scene

    assert runtime.universe is universe

    assert (
        universe._day0_concurrent_run
        is runtime
    )

    assert runtime.bar is universe.meeting_place

    assert runtime.idea is universe.idea_universe

    assert (
        runtime.fire
        is universe.idea_entities.eternal_fire
    )

    assert (
        runtime.die
        is universe.idea_entities.serpent_d20
    )

    assert live.reference_tick == 0

    assert runtime.history == ()

    assert not universe.physical_universe_started


def test_live_session_opens_real_bar_without_skipping_story(live):

    scene = live.scene
    universe = live.universe
    bar = universe.meeting_place

    assert universe.library.god_present

    assert scene.god.current_layer == "library"

    assert scene.serpent.current_layer == "meeting_place"

    assert scene.lilith.current_layer == "meeting_place"

    assert scene.fire_guardian.current_layer == "idea_universe"

    assert bar.dice_vial.dice is scene.serpent_d20

    assert scene.canonical_cats.garfield.phase == "ready"

    assert scene.canonical_cats.garfield.cat is not None

    assert scene.canonical_cats.cat_d20.cat is not None

    assert scene.eden_garden_conversation is None

    wager = getattr(
        scene,
        "serpent_lilith_drink_wager",
        None,
    )

    assert wager is None or not wager.accepted

    assert not universe.physical_universe_started


def test_live_step_advances_original_scheduler(live):

    universe = live.universe
    runtime = live.runtime

    bar_clock = runtime.bar.bar_clock

    before_root = universe.universe_tick

    before_idea = runtime.idea.tick_count

    before_bar = bar_clock.tick_count

    before_reference = live.reference_tick

    report = live.step()

    assert report.ok

    assert live.reference_tick == before_reference + 1

    assert universe.universe_tick == before_root + 1

    assert runtime.idea.tick_count == before_idea

    assert bar_clock.tick_count == before_bar

    assert runtime.bar.bar_clock is bar_clock

    assert len(runtime.history) == 1

    assert (
        runtime.history[-1].reference_tick
        == live.reference_tick
    )

    assert not universe.physical_universe_started


def test_live_snapshot_does_not_consume_time(live):

    before = live.reference_tick

    first = capture_dashboard(live.scene)

    details = capture_details(
        live.scene,
        first,
    )

    second = capture_dashboard(live.scene)

    assert first == second

    assert live.reference_tick == before

    assert live.runtime.history == ()

    assert (
        "Referencni tick",
        str(before),
    ) in first.worlds

    assert (
        "Referencni tick",
        str(before),
    ) in details.page("root").rows

    assert (
        "Kanonicky koordinator pripojen",
        "Ano",
    ) in details.page("cats").rows


def test_live_session_stops_after_failed_tick(
    live,
    monkeypatch,
):

    calls = []

    def fail():

        calls.append(True)

        raise RuntimeError(
            "INJECTED_GUI03_FAILURE"
        )

    monkeypatch.setattr(
        live.universe,
        "tick",
        fail,
    )

    with pytest.raises(
        RuntimeError,
        match="INJECTED_GUI03_FAILURE",
    ):

        live.step()

    assert live.failure is not None

    assert "INJECTED_GUI03_FAILURE" in live.failure

    with pytest.raises(
        RuntimeError,
        match="session stopped",
    ):

        live.step()

    assert calls == [True]

    assert live.reference_tick == 0


def test_live_launcher_without_test_fixture_imports(
    monkeypatch,
):

    import builtins

    original_import = builtins.__import__

    def guarded_import(name, *args, **kwargs):

        if (
            name.startswith("test_")
            or name == "tests"
            or name.startswith("tests.")
        ):

            raise AssertionError(
                "Production launcher imported a test."
            )

        return original_import(
            name,
            *args,
            **kwargs,
        )

    monkeypatch.setattr(
        builtins,
        "__import__",
        guarded_import,
    )

    session = create_day0_live_session()

    assert session.reference_tick == 0


def test_independent_live_sessions_do_not_share_worlds():

    first = create_day0_live_session()

    second = create_day0_live_session()

    assert first.universe is not second.universe

    assert first.scene.god is not second.scene.god

    assert first.runtime.fire is not second.runtime.fire

    assert first.runtime.die is not second.runtime.die

    first.step()

    assert first.reference_tick == 1

    assert second.reference_tick == 0


@pytest.mark.skipif(
    os.environ.get(
        "ADAMSHELL_GUI_SMOKE"
    ) != "1",
    reason="Requires an interactive desktop",
)
def test_live_window_step_and_refresh(live):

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

            widgets = tuple(
                descendants(root)
            )

            buttons = {
                widget.cget("text"): widget
                for widget in widgets
                if isinstance(widget, ttk.Button)
            }

            assert "Krok +1" in buttons

            assert "Obnovit stav" in buttons

            assert live.reference_tick == 0

            buttons["Obnovit stav"].invoke()

            assert live.reference_tick == 0

            buttons["Krok +1"].invoke()

            root.update_idletasks()

            assert live.reference_tick == 1

            assert len(live.runtime.history) == 1

            notebooks = [
                widget
                for widget in widgets
                if isinstance(widget, ttk.Notebook)
            ]

            assert len(notebooks) == 1

            notebook = notebooks[0]

            tabs = notebook.tabs()

            assert len(tabs) == 13

            assert notebook.tab(
                tabs[-1], "text"
            ) == "Mysl kocky"

            assert notebook.tab(
                tabs[-2], "text"
            ) == "Prostor"

            root_page = root.nametowidget(
                tabs[1]
            )

            tree = next(
                widget
                for widget in descendants(root_page)
                if isinstance(widget, ttk.Treeview)
            )

            rows = tuple(
                tuple(
                    tree.item(item, "values")
                )
                for item in tree.get_children()
            )

            assert (
                "Referencni tick",
                "1",
            ) in rows

            assert (
                "Fyzikalni vesmir",
                "Ne",
            ) in rows

            assert live.scene.eden_garden_conversation is None

            print(
                "PASS: GUI step advances real scheduler"
            )

            print(
                "PASS: GUI displays new reference coordinate"
            )

            buttons["Obnovit stav"].invoke()

            assert live.reference_tick == 1

            print(
                "PASS: Read-only refresh does not advance time"
            )

            def fail():

                raise RuntimeError(
                    "GUI03_WINDOW_FAILURE"
                )

            with patch.object(
                live.universe,
                "tick",
                fail,
            ):

                buttons["Krok +1"].invoke()

            assert live.failure is not None

            assert buttons["Krok +1"].instate(
                ["disabled"]
            )

            assert live.reference_tick == 1

            print(
                "PASS: GUI disables stepping after failure"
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
            live.scene,
            session=live,
        )

    assert executed == [True]
