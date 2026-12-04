from dataclasses import FrozenInstanceError

import pytest

from genesis.day0_dashboard import (
    DashboardSnapshot,
    capture_dashboard,
)

from test_g00_eden_garden_idea import scene


def test_dashboard_reads_existing_scene(scene):

    scene.continue_to_eden_garden_idea()

    snapshot = capture_dashboard(scene)

    assert isinstance(
        snapshot,
        DashboardSnapshot,
    )

    assert ("Nazev", "eden") in snapshot.eden
    assert ("Stav", "idea") in snapshot.eden
    assert ("Autor", "god") in snapshot.eden

    assert (
        "Fyzikalni vesmir vytvoren",
        "Ne",
    ) in snapshot.worlds

    assert (
        "Sazka rozhodnuta",
        "Ne",
    ) in snapshot.bar


def test_dashboard_does_not_change_runtime(scene):

    scene.continue_to_eden_garden_idea()

    universe = scene.universe
    bar = scene.meeting_place

    before = (
        universe.universe_tick,
        universe.idea_universe.tick_count,
        bar.bar_clock.tick_count,
        tuple(scene.history),
        tuple(bar.events),
        tuple(bar.entities),
        bar.lemonade_reservoir.amount_litres,
        scene.serpent_d20.roll_count,
    )

    first = capture_dashboard(scene)
    second = capture_dashboard(scene)

    assert first == second

    after = (
        universe.universe_tick,
        universe.idea_universe.tick_count,
        bar.bar_clock.tick_count,
        tuple(scene.history),
        tuple(bar.events),
        tuple(bar.entities),
        bar.lemonade_reservoir.amount_litres,
        scene.serpent_d20.roll_count,
    )

    assert after == before


def test_dashboard_history_reads_eden_events(scene):

    scene.continue_to_eden_garden_idea()

    snapshot = capture_dashboard(scene)

    assert snapshot.history[-2][1] == (
        "lilith_orders_cronenberg_lemonade"
    )

    assert snapshot.history[-1][1] == (
        "god_proposes_eden_garden"
    )


def test_dashboard_snapshot_is_immutable(scene):

    snapshot = capture_dashboard(scene)

    with pytest.raises(FrozenInstanceError):
        snapshot.worlds = ()


def test_dashboard_does_not_create_eden_idea(scene):

    assert scene.eden_garden_conversation is None

    snapshot = capture_dashboard(scene)

    assert scene.eden_garden_conversation is None

    assert snapshot.eden == (
        ("Idea Edenu", "Dosud nezaznamenana"),
    )
