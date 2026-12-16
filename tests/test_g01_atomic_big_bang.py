"""G01 atomic cosmic origin regression contracts."""

from pathlib import Path

import pytest

import universe.universe as universe_module

from universe.universe import Universe
from universe.big_bang import BigBang
from universe.logger import UniverseLogger


def make_world():
    assert (
        Path(universe_module.__file__).resolve()
        == (
            Path(__file__).resolve().parents[1]
            / "universe"
            / "universe.py"
        )
    )

    return Universe(
        universe_id="g01_atomic_origin"
    )


def capture(world):
    return (
        world.big_bang,
        world.big_bang_started,
        world.physical_universe_started,
        world.universe_exists,
        world.state,
        dict(world.world),
        world.spacetime,
        dict(world.physics),
        world.universe_tick,
        world.energy_pool,
        world.entropy,
        world.pressure,
    )


def assert_clean_retry(world):
    result = world.start_big_bang()

    assert world.big_bang_started
    assert world.physical_universe_started
    assert world.universe_exists

    assert len(result.phases) == 6

    assert len(
        world.world["cosmic_history"]
    ) == 6

    assert world.big_bang.result is result

    return result


def test_completed_process_is_idempotent():
    world = make_world()

    first = world.start_big_bang()

    bang = world.big_bang
    history = world.world["cosmic_history"]

    assert bang.explode() is first
    assert bang.run_process() is first
    assert world.start_big_bang() is first

    assert len(bang.phases) == 6
    assert len(history) == 6

    assert (
        world.world["cosmic_history"]
        is history
    )


@pytest.mark.parametrize(
    "method_name",
    [
        "form_primordial_plasma",
        "write_to_world",
    ],
)
def test_failed_origin_restores_previous_state(
    monkeypatch,
    method_name,
):
    world = make_world()

    sentinel = object()

    world.world["unrelated"] = sentinel

    original_world = world.world

    before = capture(world)

    original = getattr(
        BigBang,
        method_name,
    )

    def fail(self):
        original(self)

        raise RuntimeError(
            "G01_INJECTED_FAILURE"
        )

    with monkeypatch.context() as patch:
        patch.setattr(
            BigBang,
            method_name,
            fail,
        )

        with pytest.raises(
            RuntimeError,
            match="G01_INJECTED_FAILURE",
        ):
            world.start_big_bang()

    assert capture(world) == before

    assert world.world is original_world
    assert world.world["unrelated"] is sentinel

    assert_clean_retry(world)


def test_reentrant_origin_is_rejected(
    monkeypatch,
):
    world = make_world()

    before = capture(world)

    original = BigBang.form_primordial_plasma

    entered = False

    def reenter(self):
        nonlocal entered

        original(self)

        if not entered:
            entered = True
            world.start_big_bang()

    with monkeypatch.context() as patch:
        patch.setattr(
            BigBang,
            "form_primordial_plasma",
            reenter,
        )

        with pytest.raises(
            RuntimeError,
            match="already in progress",
        ):
            world.start_big_bang()

    assert capture(world) == before

    assert_clean_retry(world)


def test_late_origin_failure_rolls_back(
    monkeypatch,
):
    world = make_world()

    before = capture(world)

    original = UniverseLogger.boot

    def fail(message):
        if message == "THE UNIVERSE EXISTS":
            raise RuntimeError(
                "G01_LATE_PUBLICATION_FAILURE"
            )

        return original(message)

    with monkeypatch.context() as patch:
        patch.setattr(
            UniverseLogger,
            "boot",
            staticmethod(fail),
        )

        with pytest.raises(
            RuntimeError,
            match="G01_LATE_PUBLICATION_FAILURE",
        ):
            world.start_big_bang()

    assert capture(world) == before

    assert_clean_retry(world)
