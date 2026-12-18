"""Atomic and idempotent legacy nuclear formation."""

import pytest

import universe.atomic_nuclei as nuclei_module

from universe.universe import Universe

from universe.atomic_nuclei import AtomicNuclei

from universe.atomic_nuclei_process_state import (
    AtomicNucleiProcessState,
)

from universe.physical_formation_result_state import (
    AtomicNucleiFormationResult,
)

from universe.nuclear_objects import AtomicNucleus


EVENT = "light_atomic_nuclei_formed"


@pytest.fixture
def nuclear():

    universe = Universe()

    universe.start_big_bang()

    return universe, AtomicNuclei(universe)


def history_count(universe):

    return sum(
        event.name == EVENT
        for event in universe.world.get(
            "cosmic_history", []
        )
    )


def capture(universe, process):

    history = universe.world.get("cosmic_history")

    return (
        universe.world,
        history,
        tuple(history or ()),
        process.nuclei,
        dict(process.nuclei),
        process.nuclear_state,
        process.nuclear_state.to_dict(),
        process.state,
        process.public_state,
        process.result,
    )


def assert_rolled_back(universe, process, before):

    (
        world,
        history,
        events,
        registry,
        nuclei,
        flags,
        flag_values,
        state,
        public,
        result,
    ) = before

    assert universe.world is world

    assert universe.world.get(
        "cosmic_history"
    ) is history

    assert tuple(history or ()) == events

    assert process.nuclei is registry

    assert process.nuclei == nuclei

    assert process.nuclear_state is flags

    assert flags.to_dict() == flag_values

    assert process.state is state

    assert process.public_state is public

    assert process.result is result

    assert "atomic_nuclei" not in universe.world


def assert_complete(universe, process, result):

    assert isinstance(
        result,
        AtomicNucleiFormationResult,
    )

    assert result is process.result

    assert process.state is (
        AtomicNucleiProcessState.FORMED
    )

    assert result.nuclear_state is (
        process.nuclear_state
    )

    assert universe.world["atomic_nuclei"] is (
        process.public_state
    )

    expected = {
        "hydrogen_nucleus": (1, 0),
        "deuterium_nucleus": (1, 1),
        "helium_nucleus": (2, 2),
        "trace_lithium_nucleus": (3, 4),
    }

    assert set(result.nuclei) == set(expected)

    for name, counts in expected.items():

        nucleus = result.nuclei[name]

        assert isinstance(nucleus, AtomicNucleus)

        assert nucleus is process.nuclei[name]

        assert (
            nucleus.protons,
            nucleus.neutrons,
        ) == counts

    assert all(
        process.nuclear_state.to_dict().values()
    )

    assert history_count(universe) == 1


def test_repeated_formation_preserves_identity(nuclear):

    universe, process = nuclear

    first = process.form_light_nuclei()

    assert_complete(universe, process, first)

    original_history = tuple(
        universe.world["cosmic_history"]
    )

    original_public = process.public_state

    original_nuclei = dict(process.nuclei)

    for _ in range(10):

        assert process.form_light_nuclei() is first

        assert process.public_state is original_public

        for name, nucleus in original_nuclei.items():

            assert process.nuclei[name] is nucleus

        assert tuple(
            universe.world["cosmic_history"]
        ) == original_history

    assert len(universe.big_bang.phases) == 6

    assert history_count(universe) == 1


@pytest.mark.parametrize(
    "stage",
    ("mid", "publication", "result"),
)
def test_failure_rolls_back_before_diagnostic(
    nuclear,
    monkeypatch,
    stage,
):

    universe, process = nuclear

    before = capture(universe, process)

    original_add = process.add_nucleus

    original_write = process.write_to_world

    marker = "G03_NUCLEAR_FAILURE_" + stage

    def fail_add(*args, **kwargs):

        original_add(*args, **kwargs)

        if len(process.nuclei) == 2:

            raise RuntimeError(marker)

    def fail_write():

        original_write()

        raise RuntimeError(marker)

    def fail_result(*args, **kwargs):

        raise RuntimeError(marker)

    with monkeypatch.context() as patch:

        if stage == "mid":

            patch.setattr(
                process,
                "add_nucleus",
                fail_add,
            )

        elif stage == "publication":

            patch.setattr(
                process,
                "write_to_world",
                fail_write,
            )

        else:

            patch.setattr(
                nuclei_module,
                "AtomicNucleiFormationResult",
                fail_result,
            )

        error = process.form_light_nuclei()

    assert error.type == "quantum_error"

    assert error.cronenberg in universe.cronenbergs

    assert error.cronenberg.origin.error_message == marker

    assert_rolled_back(
        universe, process, before
    )

    assert history_count(universe) == 0

    result = process.form_light_nuclei()

    assert_complete(universe, process, result)

    assert process.form_light_nuclei() is result


def test_rollback_without_existing_history(monkeypatch):

    universe = Universe()

    universe.world.pop("cosmic_history", None)

    process = AtomicNuclei(universe)

    before = capture(universe, process)

    original_write = process.write_to_world

    def fail():

        original_write()

        raise RuntimeError("G03_NO_HISTORY_FAILURE")

    with monkeypatch.context() as patch:

        patch.setattr(
            process,
            "write_to_world",
            fail,
        )

        error = process.form_light_nuclei()

    assert error.type == "quantum_error"

    assert_rolled_back(universe, process, before)

    assert "cosmic_history" not in universe.world

    result = process.form_light_nuclei()

    assert_complete(universe, process, result)


def test_reentrant_formation_is_rejected(
    nuclear,
    monkeypatch,
):

    universe, process = nuclear

    before = capture(universe, process)

    def reenter(*args, **kwargs):

        process.form_light_nuclei()

    with monkeypatch.context() as patch:

        patch.setattr(
            process,
            "add_nucleus",
            reenter,
        )

        error = process.form_light_nuclei()

    assert error.type == "quantum_error"

    assert "already in progress" in (
        error.cronenberg.origin.error_message
    )

    assert_rolled_back(universe, process, before)

    result = process.form_light_nuclei()

    assert_complete(universe, process, result)


def test_stale_completed_publication_is_rejected(nuclear):

    universe, process = nuclear

    result = process.form_light_nuclei()

    history = tuple(
        universe.world["cosmic_history"]
    )

    marker = object()

    universe.world["atomic_nuclei"] = marker

    with pytest.raises(
        RuntimeError,
        match="not current",
    ):

        process.form_light_nuclei()

    assert universe.world["atomic_nuclei"] is marker

    assert process.result is result

    assert tuple(
        universe.world["cosmic_history"]
    ) == history


def test_legacy_reference_mode_remains_available():

    universe = Universe()

    assert not universe.physical_universe_started

    process = AtomicNuclei(universe)

    result = process.form_light_nuclei()

    assert_complete(universe, process, result)

    assert not universe.physical_universe_started

    assert "particles" not in universe.world

    assert process.form_light_nuclei() is result
