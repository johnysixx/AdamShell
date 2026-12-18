"""Automatic neutral atoms with conserved matter and charge."""

import random

import pytest

from dataclasses import FrozenInstanceError, replace

import universe.energy_gate as gate_module

from genesis.day0_live_session import create_day0_live_session

from genesis.automatic_nuclear_evolution import (
    AutomaticNuclearEvolution,
)

from universe.atoms import Atoms

from universe.primordial_charge_balance import NeutralAtomCounts

from universe.primordial_recombination_policy import (
    PrimordialRecombinationPolicy,
)

from universe.primordial_nuclear_population import LightNucleusCounts

from universe.primordial_nucleosynthesis_policy import (
    PrimordialNucleosynthesisPolicy,
)

from universe.physical_epoch_boundary import (
    require_clear_primordial_epoch,
    require_later_epoch_access,
)

from universe.physical_record_state import CosmicHistoryEvent


ATOMS = "atoms"
BALANCE = "primordial_charge_balance"
EVENT = "primordial_neutral_atoms_formed"

FULL = NeutralAtomCounts(
    hydrogen1=100,
    deuterium=10,
    helium4=20,
    lithium7=5,
)

POLICY = PrimordialRecombinationPolicy(
    min_ticks_after_isotopes=3,
    maximum_temperature_ratio=0.30,
)


@pytest.fixture
def factory(monkeypatch):

    old_random = random.getstate()

    monkeypatch.setattr(
        gate_module,
        "PLANCK_ENERGY_THRESHOLD_J",
        268961224.96362746 / 2.0,
    )

    def construct(
        electrons=1000,
        batch=FULL,
        enabled=True,
    ):

        random.seed(100777)

        session = create_day0_live_session(
            capture_birth_energy=True,
            capture_quantum_entropy=True,
            managed_physical_origin=True,
        )

        universe = session.universe

        receipt = session.request_physical_origin(
            universe.meeting_place
        )

        assert receipt is not None

        evolution = session.enable_primordial_evolution(
            expansion_per_tick=0.5,
            temperature_threshold=0.5,
        )

        automatic = session.enable_automatic_nuclear_evolution(
            protons=1000,
            neutrons=150,
            policy=PrimordialNucleosynthesisPolicy(
                min_ticks_after_particles=2,
                maximum_temperature_ratio=0.4,
                minimum_energy_density_ratio=0.015,
            ),
            batch=LightNucleusCounts(
                hydrogen1=100,
                deuterium=10,
                helium4=20,
                lithium7=5,
            ),
        )

        catalogue = automatic.enable_catalogue()
        isotopes = catalogue.enable_isotopes()

        if electrons is not None:

            automatic.enable_electrons(
                electrons=electrons
            )

        owner = (
            automatic.enable_recombination(
                policy=POLICY,
                batch=batch,
            )
            if enabled else None
        )

        return (
            session,
            universe,
            evolution,
            automatic,
            catalogue,
            isotopes,
            owner,
        )

    try:

        yield construct

    finally:

        random.setstate(old_random)


def advance(bundle, target):

    session, universe, evolution = bundle[:3]

    while evolution.cosmology.state.physical_tick < target:

        assert session.step().ok

    assert (
        evolution.cosmology.state.physical_tick
        == universe.physics["time"].tick
        == universe.spacetime.time_axis.tick
        == target
    )


def assert_absent(bundle):

    universe = bundle[1]

    owner = bundle[6]

    assert ATOMS not in universe.world
    assert BALANCE not in universe.world

    assert not any(
        event.name == EVENT
        for event in universe.world["cosmic_history"]
    )

    if owner is not None:

        assert owner.record is None


def test_capability_exists():

    assert callable(
        getattr(
            AutomaticNuclearEvolution,
            "enable_recombination",
            None,
        )
    )


@pytest.mark.parametrize(
    "electron_count,batch",
    (
        (1000, FULL),
        (3, NeutralAtomCounts(lithium7=1)),
    ),
)
def test_complete_recombination_timeline(
    factory,
    electron_count,
    batch,
):

    bundle = factory(
        electrons=electron_count,
        batch=batch,
    )

    session, universe, evolution, automatic, catalogue, isotopes, owner = (
        bundle
    )

    assert automatic.enable_recombination(
        policy=POLICY,
        batch=batch,
    ) is owner

    for tick in range(21):

        advance(bundle, tick)

        assert_absent(bundle)

        if tick >= 6:

            assert automatic.electron_population is not None

        if tick >= 11:

            assert isotopes.record is not None

    nuclear_record = automatic.record

    catalogue_record = catalogue.record

    isotope_record = isotopes.record

    electrons = automatic.electron_population

    history = universe.world["cosmic_history"]

    events = tuple(history)

    assert len(events) == 10

    advance(bundle, 21)

    record = owner.record

    state = record.state

    assert record.physical_tick == 21

    assert record.origin_receipt is universe.physical_origin_receipt

    assert record.isotope_record is isotope_record

    assert record.decision.conditions is evolution.cosmology.state

    assert record.decision.ready

    assert record.decision.batch is batch

    assert state.isotopes is isotope_record.population

    assert state.electrons is electrons

    assert universe.world[ATOMS] is state

    assert universe.world[BALANCE] is state

    assert state.neutralized == batch

    assert state.total_atoms == batch.total_atoms

    assert state.bound_electrons == batch.required_electrons

    assert state.free_electrons == (
        electron_count - batch.required_electrons
    )

    assert state.total_electrons == electron_count

    assert state.total_nucleons == 1150

    assert state.net_charge_units == 1000 - electron_count

    assert state.neutral_atom_charge_units == 0

    assert state.total_atoms + state.unneutralized_nuclei == 135

    assert state.verify_conservation() is None

    assert electrons.free_electrons == electron_count

    assert electrons.bound_electrons == 0

    for name, count in (
        ("hydrogen_1", batch.hydrogen1),
        ("hydrogen_2", batch.deuterium),
        ("helium_4", batch.helium4),
        ("lithium_7", batch.lithium7),
    ):

        assert state.atom_count_for(name) == count

    assert automatic.record is nuclear_record

    assert catalogue.record is catalogue_record

    assert isotopes.record is isotope_record

    assert len(history) == 11

    assert all(
        actual is original
        for actual, original in zip(history, events)
    )

    assert history[-2] is isotope_record.event

    assert history[-1] is record.event

    assert record.event.name == EVENT

    with pytest.raises(FrozenInstanceError):

        record.event = None

    for tick in range(22, 31):

        advance(bundle, tick)

        assert owner.record is record

        assert owner.record.state is state

        assert universe.world[ATOMS] is state

        assert universe.world[BALANCE] is state

        assert automatic.electron_population is electrons

        assert len(history) == 11

        assert history[-1] is record.event

    assert automatic.enable_recombination(
        policy=POLICY,
        batch=batch,
    ) is owner

    require_clear_primordial_epoch(universe)

    with pytest.raises(RuntimeError):

        Atoms(universe)

    for name in (
        "atoms",
        "radioactive_decay",
        "atomic_time",
        "cosmic_clouds",
        "stars",
        "molecules",
        "planets",
    ):

        with pytest.raises(RuntimeError):

            require_later_epoch_access(
                universe,
                name,
            )

        if name != ATOMS:

            assert name not in universe.world

    assert session.failure is None


@pytest.mark.parametrize(
    "electron_count",
    (0, 164),
)
def test_insufficient_electrons_remain_unallocated(
    factory,
    electron_count,
):

    bundle = factory(electrons=electron_count)

    advance(bundle, 30)

    session, universe, evolution, automatic, catalogue, isotopes, owner = (
        bundle
    )

    assert_absent(bundle)

    assert automatic.electron_population.total_electrons == (
        electron_count
    )

    assert isotopes.record.population.total_isotopes == 135

    assert len(universe.world["cosmic_history"]) == 10

    assert session.failure is None


def test_previous_mode_preserved(factory):

    bundle = factory(enabled=False)

    advance(bundle, 30)

    assert bundle[3].recombination is None

    assert_absent(bundle)

    assert bundle[3].electron_population is not None

    assert bundle[5].record is not None

    assert bundle[0].failure is None


def test_configuration_contract(factory):

    bundle = factory(
        electrons=None,
        enabled=False,
    )

    automatic = bundle[3]

    with pytest.raises(
        RuntimeError,
        match="electrons",
    ):

        automatic.enable_recombination(
            policy=POLICY,
            batch=FULL,
        )

    automatic.enable_electrons(
        electrons=1000
    )

    for policy, batch in (
        (None, FULL),
        (POLICY, {}),
    ):

        with pytest.raises(TypeError):

            automatic.enable_recombination(
                policy=policy,
                batch=batch,
            )

    with pytest.raises(ValueError):

        automatic.enable_recombination(
            policy=POLICY,
            batch=NeutralAtomCounts(),
        )

    assert automatic.recombination is None

    owner = automatic.enable_recombination(
        policy=POLICY,
        batch=FULL,
    )

    with pytest.raises(
        ValueError,
        match="cannot be replaced",
    ):

        automatic.enable_recombination(
            policy=POLICY,
            batch=NeutralAtomCounts(hydrogen1=1),
        )

    assert automatic.recombination is owner


def test_late_configuration_rejected(factory):

    bundle = factory(enabled=False)

    advance(bundle, 1)

    with pytest.raises(
        RuntimeError,
        match="physical zero",
    ):

        bundle[3].enable_recombination(
            policy=POLICY,
            batch=FULL,
        )

    assert bundle[3].recombination is None


def test_direct_publication_denied(factory):

    bundle = factory()

    owner = bundle[6]

    advance(bundle, 20)

    with pytest.raises(RuntimeError):

        owner._advance()

    assert_absent(bundle)

    advance(bundle, 21)

    record = owner.record

    with pytest.raises(RuntimeError):

        owner._advance()

    with pytest.raises(RuntimeError):

        owner._store(record)

    assert owner.record is record

    assert bundle[0].failure is None


@pytest.mark.parametrize(
    "fault",
    ("before_store", "after_store"),
)
def test_recombination_rollback(factory, monkeypatch, fault):

    bundle = factory()

    session, universe, evolution, automatic, catalogue, isotopes, owner = (
        bundle
    )

    advance(bundle, 20)

    world = universe.world

    history = world["cosmic_history"]

    events = tuple(history)

    source = isotopes.record

    nuclear_record = automatic.record

    catalogue_record = catalogue.record

    electrons = automatic.electron_population

    original = type(owner)._store

    marker = "G03_RECOMBINATION_PUBLICATION_FAILURE"

    def fail(self, candidate):

        if fault == "after_store":

            original(self, candidate)

            assert world[ATOMS] is candidate.state

            assert world[BALANCE] is candidate.state

            assert self.record is candidate

        raise RuntimeError(marker)

    with monkeypatch.context() as patch:

        patch.setattr(
            type(owner),
            "_store",
            fail,
        )

        with pytest.raises(
            RuntimeError,
            match=marker,
        ):

            session.step()

    assert_absent(bundle)

    assert universe.world is world

    assert world["cosmic_history"] is history

    assert len(history) == len(events) == 10

    assert all(
        actual is original
        for actual, original in zip(history, events)
    )

    assert automatic.record is nuclear_record

    assert catalogue.record is catalogue_record

    assert isotopes.record is source

    assert automatic.electron_population is electrons

    assert electrons.initial_electrons == 1000

    assert electrons.free_electrons == 1000

    assert universe.physics["time"].tick == 21

    assert universe.spacetime.time_axis.tick == 21

    assert evolution.cosmology.state.physical_tick == 21

    assert automatic.last_tick == 20

    assert not owner._in_progress

    assert not automatic._in_progress

    assert session._g02_evolution_stage is None

    assert session.failure is not None

    with pytest.raises(RuntimeError):

        session.step()


@pytest.mark.parametrize(
    "fault",
    ("atoms", "balance", "event"),
)
def test_stale_recombination_stops_before_clock(
    factory,
    monkeypatch,
    fault,
):

    bundle = factory()

    session, universe, evolution, automatic, catalogue, isotopes, owner = (
        bundle
    )

    advance(bundle, 21)

    record = owner.record

    if fault == "event":

        monkeypatch.setitem(
            universe.world,
            "cosmic_history",
            [
                replace(event)
                if event is record.event
                else event
                for event in universe.world["cosmic_history"]
            ],
        )

    else:

        monkeypatch.setitem(
            universe.world,
            ATOMS if fault == "atoms" else BALANCE,
            replace(record.state),
        )

    reference = session.reference_tick

    with pytest.raises(RuntimeError):

        session.step()

    assert session.reference_tick == reference

    assert universe.physics["time"].tick == 21

    assert owner.record is record

    assert session.failure is not None


@pytest.mark.parametrize(
    "fault",
    ("atoms", "balance", "event"),
)
def test_orphan_recombination_rejected(
    factory,
    monkeypatch,
    fault,
):

    bundle = factory()

    session, universe, evolution, automatic, catalogue, isotopes, owner = (
        bundle
    )

    if fault == "event":

        monkeypatch.setitem(
            universe.world,
            "cosmic_history",
            list(universe.world["cosmic_history"]) + [
                CosmicHistoryEvent(
                    name=EVENT,
                    description="Orphan recombination diagnostic.",
                )
            ],
        )

    else:

        monkeypatch.setitem(
            universe.world,
            ATOMS if fault == "atoms" else BALANCE,
            object(),
        )

    reference = session.reference_tick

    with pytest.raises(RuntimeError):

        session.step()

    assert session.reference_tick == reference

    assert universe.physics["time"].tick == 0

    assert owner.record is None

    assert session.failure is not None
