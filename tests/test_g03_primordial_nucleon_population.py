"""Explicit initial population and canonical provenance."""

import random

from dataclasses import FrozenInstanceError, replace

import pytest

import universe.energy_gate as gate_module

from genesis.day0_live_session import (
    create_day0_live_session,
)

from universe.atomic_nuclei import AtomicNuclei

from universe.primordial_cosmology_runtime import (
    PrimordialCosmologyRuntime,
)

from universe.primordial_particle_formation import (
    PrimordialParticleFormation,
)

from universe.radiation_expansion_policy import (
    RadiationExpansionPolicy,
)


KEY = "primordial_nucleon_population"

# Experimental integer counts only.
PROTONS = 1000
NEUTRONS = 150


def population_type():

    from universe.primordial_nucleon_population import (
        PrimordialNucleonPopulation,
    )

    return PrimordialNucleonPopulation


@pytest.fixture
def factory(monkeypatch):

    old_random = random.getstate()

    monkeypatch.setattr(
        gate_module,
        "PLANCK_ENERGY_THRESHOLD_J",
        268961224.96362746 / 2.0,
    )

    def construct(mode="auto"):

        random.seed(100763)

        session = create_day0_live_session(
            capture_birth_energy=True,
            capture_quantum_entropy=True,
            managed_physical_origin=True,
        )

        world = session.universe

        receipt = session.request_physical_origin(
            world.meeting_place
        )

        assert receipt is not None

        if mode == "auto":

            evolution = session.enable_primordial_evolution(
                expansion_per_tick=0.5,
                temperature_threshold=0.5,
            )

            runtime = evolution.cosmology
            owner = evolution.particles

        else:

            runtime = PrimordialCosmologyRuntime.attach(
                world,
                RadiationExpansionPolicy(
                    expansion_per_tick=0.5,
                ),
            )

            owner = PrimordialParticleFormation.attach(
                runtime,
                temperature_threshold=0.5,
            )

        return session, world, runtime, owner, receipt, mode

    try:

        yield construct

    finally:

        random.setstate(old_random)


def advance(bundle, target):

    session, world, runtime, owner, receipt, mode = bundle

    while runtime.state.physical_tick < target:

        assert session.step().ok

        if mode == "manual":

            runtime.synchronize()

            owner.form_if_ready()

    assert runtime.state.physical_tick == target

    assert world.physics["time"].tick == target

    assert world.spacetime.time_axis.tick == target


def assert_absent(world):

    assert not hasattr(world, KEY)

    assert KEY not in world.world


def attach(owner):

    return population_type().attach(
        owner,
        protons=PROTONS,
        neutrons=NEUTRONS,
    )


@pytest.mark.parametrize("mode", ("auto", "manual"))
def test_population_is_canonical_and_immutable(factory, mode):

    cls = population_type()

    bundle = factory(mode)

    session, world, runtime, owner, receipt, _ = bundle

    advance(bundle, 6)

    assert_absent(world)

    history = tuple(world.world["cosmic_history"])

    record = owner.record

    result = record.result

    population = attach(owner)

    assert isinstance(population, cls)

    assert population.particle_record is record

    assert population.origin_receipt is receipt

    assert population.universe_id == world.id

    assert population.physical_tick == 6

    assert population.initial_protons == PROTONS

    assert population.initial_neutrons == NEUTRONS

    assert population.free_protons == PROTONS

    assert population.free_neutrons == NEUTRONS

    assert population.total_nucleons == 1150

    assert population.proton_definition is (
        result.composite_particles["proton"]
    )

    assert population.neutron_definition is (
        result.composite_particles["neutron"]
    )

    assert getattr(world, KEY) is population

    assert world.world[KEY] is population

    with pytest.raises(FrozenInstanceError):

        population.initial_protons = 2000

    assert attach(owner) is population

    with pytest.raises(ValueError):

        cls.attach(
            owner,
            protons=2000,
            neutrons=NEUTRONS,
        )

    advance(bundle, 12)

    assert attach(owner) is population

    assert population.total_nucleons == 1150

    assert owner.record is record

    assert tuple(world.world["cosmic_history"]) == history

    assert len(history) == 7

    assert len(world.big_bang.phases) == 6

    assert "atomic_nuclei" not in world.world

    assert "atoms" not in world.world

    with pytest.raises(RuntimeError):

        AtomicNuclei(world)


def test_population_cannot_precede_particles(factory):

    bundle = factory()

    session, world, runtime, owner, receipt, mode = bundle

    for tick in (0, 5):

        advance(bundle, tick)

        assert owner.record is None

        with pytest.raises(
            RuntimeError,
            match="have not formed",
        ):

            attach(owner)

        assert_absent(world)

        assert session.failure is None

    advance(bundle, 6)

    assert attach(owner).total_nucleons == 1150


def test_new_population_cannot_be_backdated(factory):

    bundle = factory()

    session, world, runtime, owner, receipt, mode = bundle

    advance(bundle, 7)

    assert owner.record.physical_tick == 6

    with pytest.raises(
        RuntimeError,
        match="formation tick",
    ):

        attach(owner)

    assert_absent(world)

    assert session.failure is None


@pytest.mark.parametrize(
    "protons,neutrons,error",
    (
        (True, 1, TypeError),
        (1.0, 1, TypeError),
        (-1, 1, ValueError),
        (0, 0, ValueError),
        ("1000", 1, TypeError),
        (1000, False, TypeError),
        (1000, float("inf"), TypeError),
    ),
)
def test_invalid_population_counts(
    factory,
    protons,
    neutrons,
    error,
):

    cls = population_type()

    bundle = factory()

    session, world, runtime, owner, receipt, mode = bundle

    advance(bundle, 6)

    before = tuple(world.world["cosmic_history"])

    with pytest.raises(error):

        cls.attach(
            owner,
            protons=protons,
            neutrons=neutrons,
        )

    assert_absent(world)

    assert tuple(world.world["cosmic_history"]) == before

    assert session.failure is None


@pytest.mark.parametrize(
    "fault",
    (
        "publication",
        "history",
        "owner",
    ),
)
def test_stale_particle_provenance_is_rejected(
    factory,
    monkeypatch,
    fault,
):

    bundle = factory()

    session, world, runtime, owner, receipt, mode = bundle

    advance(bundle, 6)

    record = owner.record

    with monkeypatch.context() as patch:

        if fault == "publication":

            patch.setitem(
                world.world,
                "particles",
                object(),
            )

        elif fault == "history":

            history = world.world["cosmic_history"]

            index = next(
                index
                for index, event in enumerate(history)
                if event is record.event
            )

            replacement = list(history)

            replacement[index] = replace(record.event)

            patch.setitem(
                world.world,
                "cosmic_history",
                replacement,
            )

        else:

            patch.setattr(
                world,
                "primordial_particle_formation",
                object(),
            )

        with pytest.raises(RuntimeError):

            attach(owner)

        assert_absent(world)

    assert attach(owner).particle_record is record


@pytest.mark.parametrize(
    "fault",
    (
        "orphan_publication",
        "orphan_owner",
    ),
)
def test_unowned_population_cannot_be_adopted(
    factory,
    monkeypatch,
    fault,
):

    bundle = factory()

    session, world, runtime, owner, receipt, mode = bundle

    advance(bundle, 6)

    marker = object()

    with monkeypatch.context() as patch:

        if fault == "orphan_publication":

            patch.setitem(
                world.world,
                KEY,
                marker,
            )

        else:

            patch.setattr(
                world,
                KEY,
                marker,
                raising=False,
            )

        with pytest.raises(
            RuntimeError,
            match="Invalid existing",
        ):

            attach(owner)

        if fault == "orphan_publication":

            assert world.world[KEY] is marker

            assert not hasattr(world, KEY)

        else:

            assert getattr(world, KEY) is marker

            assert KEY not in world.world

    assert attach(owner).total_nucleons == 1150


def test_population_publication_rolls_back(
    factory,
    monkeypatch,
):

    cls = population_type()

    bundle = factory()

    session, world, runtime, owner, receipt, mode = bundle

    advance(bundle, 6)

    history = world.world["cosmic_history"]

    events = tuple(history)

    before_world = world.world.copy()

    record = owner.record

    original_publish = cls._publish

    def fail(universe, candidate):

        original_publish(
            universe,
            candidate,
        )

        assert universe.world[KEY] is candidate

        raise RuntimeError(
            "G03_POPULATION_PUBLICATION_FAILURE"
        )

    with monkeypatch.context() as patch:

        patch.setattr(
            cls,
            "_publish",
            staticmethod(fail),
        )

        with pytest.raises(
            RuntimeError,
            match="G03_POPULATION_PUBLICATION_FAILURE",
        ):

            attach(owner)

    assert_absent(world)

    assert world.world == before_world

    assert world.world["cosmic_history"] is history

    assert tuple(history) == events

    assert owner.record is record

    assert not world._g03_population_attaching

    assert session.failure is None

    assert attach(owner).particle_record is record


def test_failed_auto_session_cannot_access_population(
    factory,
    monkeypatch,
):

    bundle = factory()

    session, world, runtime, owner, receipt, mode = bundle

    advance(bundle, 6)

    population = attach(owner)

    def fail(self, state):

        raise RuntimeError(
            "G03_POPULATION_FAIL_STOP"
        )

    with monkeypatch.context() as patch:

        patch.setattr(
            PrimordialCosmologyRuntime,
            "_publish_state",
            fail,
        )

        with pytest.raises(RuntimeError):

            session.step()

    assert session.failure is not None

    with pytest.raises(RuntimeError):

        attach(owner)

    assert world.world[KEY] is population

    assert population.total_nucleons == 1150


def test_arbitrarily_large_integer_counts_remain_exact(factory):

    cls = population_type()

    bundle = factory()

    session, world, runtime, owner, receipt, mode = bundle

    advance(bundle, 6)

    protons = 10 ** 80 + 17

    neutrons = 10 ** 79 + 23

    population = cls.attach(
        owner,
        protons=protons,
        neutrons=neutrons,
    )

    assert type(population.total_nucleons) is int

    assert population.free_protons == protons

    assert population.free_neutrons == neutrons

    assert population.total_nucleons == (
        protons + neutrons
    )
