"""Close all audited later physical publication APIs."""

import importlib
import inspect
import random

import pytest

import universe.energy_gate as gate_module

from genesis.day0_live_session import (
    create_day0_live_session,
)

from universe.universe import Universe
from universe.cosmic_clouds import CosmicClouds
from universe.stars import Stars
from universe.molecules import Molecules
from universe.periodic_table import PeriodicTable

from universe.physical_record_state import (
    CosmicHistoryEvent,
)


SPECIFICATIONS = [('universe.atomic_time',
  'AtomicTime',
  ('atomic_time',),
  ('atomic_time_defined',),
  ('__init__',
   '_refresh_public_state',
   'define_si_second',
   '_define_si_second_unprotected',
   'ensure_isotopes',
   'record_history',
   'write_to_world')),
 ('universe.biochemical_foundations',
  'BiochemicalFoundations',
  ('biochemical_foundations',),
  ('biochemical_foundations_formed',),
  ('__init__',
   '_refresh_public_state',
   'form_biochemical_foundations',
   '_form_biochemical_foundations_unprotected',
   'add_compound',
   'record_history',
   'write_to_world')),
 ('universe.heavy_element_nucleosynthesis',
  'HeavyElementNucleosynthesis',
  ('heavy_element_nucleosynthesis', 'heavy_elements'),
  ('heavy_elements_forged',),
  ('__init__',
   '_refresh_public_state',
   'forge_heavy_elements',
   'add_heavy_element',
   'update_enriched_clouds',
   'record_history',
   'write_to_world')),
 ('universe.isotopes',
  'Isotopes',
  ('isotopes',),
  ('reference_isotopes_formed',),
  ('__init__',
   '_refresh_public_state',
   'form_reference_isotopes',
   '_form_reference_isotopes_unprotected',
   'ensure_periodic_table',
   'create_isotope',
   'record_history',
   'write_to_world')),
 ('universe.molecules',
  'Molecules',
  ('molecules',),
  ('reference_molecules_formed',),
  ('__init__',
   '_refresh_public_state',
   'form_reference_molecules',
   '_form_reference_molecules_unprotected',
   'ensure_periodic_table',
   'create_molecule',
   'create_alcohol',
   'resolve_elements',
   'record_history',
   'write_to_world')),
 ('universe.planetary_materials',
  'PlanetaryMaterials',
  ('planetary_material_layer',),
  ('planetary_materials_materialized',),
  ('__init__',
   '_refresh_public_state',
   'materialize',
   '_materialize_unprotected',
   'make_available',
   'record_history',
   'write_to_world')),
 ('universe.planets',
  'Planets',
  ('planets',),
  ('planets_formed',),
  ('__init__',
   '_refresh_public_state',
   'form_planets',
   '_form_planets_unprotected',
   'record_history',
   'write_to_world')),
 ('universe.radioactive_decay',
  'RadioactiveDecay',
  ('radioactive_decay',),
  ('radioactive_decay_patterns_recorded',),
  ('__init__',
   '_refresh_public_state',
   'define_reference_decay',
   '_define_reference_decay_unprotected',
   'ensure_isotopes',
   'create_decay_pattern',
   'record_history',
   'write_to_world')),
 ('universe.stars',
  'Stars',
  ('stars',),
  ('first_stars_formed',),
  ('__init__',
   '_refresh_public_state',
   'form_first_stars',
   '_form_first_stars_unprotected',
   'record_history',
   'write_to_world')),
 ('universe.stellar_nucleosynthesis',
  'StellarNucleosynthesis',
  ('stellar_nucleosynthesis',),
  ('elements_up_to_iron_forged',),
  ('__init__',
   '_refresh_public_state',
   'forge_elements_up_to_iron',
   'add_stellar_element',
   'record_history',
   'write_to_world')),
 ('universe.stellar_systems',
  'StellarSystems',
  ('stellar_systems',),
  ('stellar_systems_formed',),
  ('__init__',
   '_refresh_public_state',
   'form_stellar_systems',
   '_form_stellar_systems_unprotected',
   'record_history',
   'write_to_world')),
 ('universe.supernova_enrichment',
  'SupernovaEnrichment',
  ('supernova_enrichment', 'supernovae'),
  ('supernova_enrichment',),
  ('__init__',
   '_refresh_public_state',
   'enrich_space',
   '_enrich_space_unprotected',
   'record_history',
   'write_to_world'))]


@pytest.fixture
def origin(monkeypatch):

    previous_random = random.getstate()

    try:

        random.seed(100756)

        monkeypatch.setattr(
            gate_module,
            "PLANCK_ENERGY_THRESHOLD_J",
            268961224.96362746 / 2.0,
        )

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

        yield session, world, receipt

    finally:

        random.setstate(previous_random)


def enable(session):

    return session.enable_primordial_evolution(
        expansion_per_tick=0.5,
        temperature_threshold=0.5,
    )


def resolve(spec):

    module = importlib.import_module(spec[0])

    return getattr(module, spec[1])


def snapshot(world):

    return (
        world.world.copy(),
        tuple(world.world["cosmic_history"]),
        tuple(world.big_bang.phases),
        world.physical_origin_receipt,
        world.physics["time"].tick,
        world.spacetime.time_axis.tick,
        tuple(world.cronenbergs),
        {
            name: value
            for name, value in vars(world).items()
            if name.endswith("_layer")
        },
    )


def arguments_for(method):

    positional = []
    keywords = {}

    for parameter in inspect.signature(
        method
    ).parameters.values():

        if parameter.default is not inspect.Parameter.empty:

            continue

        if parameter.kind in (
            inspect.Parameter.POSITIONAL_ONLY,
            inspect.Parameter.POSITIONAL_OR_KEYWORD,
        ):

            positional.append(None)

        elif parameter.kind is inspect.Parameter.KEYWORD_ONLY:

            keywords[parameter.name] = None

    return positional, keywords


@pytest.mark.parametrize(
    "spec",
    SPECIFICATIONS,
    ids=[spec[1] for spec in SPECIFICATIONS],
)
def test_remaining_constructor_is_blocked(origin, spec):

    session, world, receipt = origin

    enable(session)

    before = snapshot(world)

    cls = resolve(spec)

    with pytest.raises(
        RuntimeError,
        match="G02 later physical epoch is not enabled",
    ):

        cls(world)

    assert snapshot(world) == before

    assert session.failure is None

    assert session.step().ok


@pytest.mark.parametrize(
    "spec",
    SPECIFICATIONS,
    ids=[spec[1] for spec in SPECIFICATIONS],
)
def test_existing_process_cannot_mutate_or_publish(
    origin,
    spec,
):

    session, world, receipt = origin

    cls = resolve(spec)

    # Legacy empty object created before activation.

    process = cls(world)

    initial_public = process.public_state

    initial_state = process.state

    initial_result = process.result

    evolution = enable(session)

    for tick in (0, 6):

        while evolution.cosmology.state.physical_tick < tick:

            assert session.step().ok

        before = snapshot(world)

        previous_cosmology = evolution.cosmology.state

        previous_record = evolution.particles.record

        for name in spec[4]:

            if name == "__init__":

                continue

            method = getattr(process, name)

            args, kwargs = arguments_for(method)

            # Dummy arguments are intentional. The epoch
            # guard must reject before any domain processing.

            with pytest.raises(
                RuntimeError,
                match="G02 later physical epoch is not enabled",
            ):

                method(*args, **kwargs)

            assert snapshot(world) == before

            assert process.public_state is initial_public

            assert process.state is initial_state

            assert process.result is initial_result

            assert evolution.cosmology.state is previous_cosmology

            assert evolution.particles.record is previous_record

            for key in spec[2]:

                assert key not in world.world

        assert session.failure is None

    assert evolution.particles.record.physical_tick == 6

    assert len(world.world["cosmic_history"]) == 7

    assert len(world.big_bang.phases) == 6

    assert world.physical_origin_receipt is receipt


@pytest.mark.parametrize(
    "spec",
    SPECIFICATIONS,
    ids=[spec[1] for spec in SPECIFICATIONS],
)
def test_later_publication_and_history_cannot_be_adopted(
    origin,
    spec,
    monkeypatch,
):

    session, world, receipt = origin

    for key in spec[2]:

        # Synthetic publication marker tests every alias,
        # independently from the legacy formation process.

        with monkeypatch.context() as patch:

            marker = object()

            patch.setitem(world.world, key, marker)

            before = snapshot(world)

            with pytest.raises(
                RuntimeError,
                match="later physical publication",
            ):

                enable(session)

            assert snapshot(world) == before

            assert world.world[key] is marker

            assert session.primordial_evolution is None

    history = world.world["cosmic_history"]

    for name in spec[3]:

        event = CosmicHistoryEvent(
            name=name,
            description="Isolated epoch adoption fixture.",
        )

        history.append(event)

        try:

            before = snapshot(world)

            with pytest.raises(
                RuntimeError,
                match="later physical history",
            ):

                enable(session)

            assert snapshot(world) == before

            assert history[-1] is event

            assert session.primordial_evolution is None

        finally:

            assert history.pop() is event

    assert not hasattr(world, "primordial_cosmology")

    assert not hasattr(world, "primordial_particle_formation")

    assert not hasattr(world, "_g02_automatic_evolution")

    assert session.failure is None

    evolution = enable(session)

    assert evolution.cosmology.state.physical_tick == 0


def test_foreign_clouds_cannot_create_stars(origin):

    session, world, receipt = origin

    foreign = Universe()

    foreign.start_big_bang()

    clouds = CosmicClouds(foreign)

    clouds.form_germinal_clouds()

    assert clouds.clouds

    enable(session)

    before = snapshot(world)

    with pytest.raises(
        RuntimeError,
        match="G02 later physical epoch is not enabled",
    ):

        Stars(
            world,
            source_clouds=tuple(clouds.clouds),
        )

    assert snapshot(world) == before

    assert "stars" not in world.world


def test_real_legacy_molecules_cannot_be_adopted(origin):

    session, world, receipt = origin

    molecules = Molecules(world)

    molecules.form_reference_molecules()

    assert len(molecules.molecules) == 6

    before = snapshot(world)

    with pytest.raises(
        RuntimeError,
        match="later physical publication",
    ):

        enable(session)

    assert snapshot(world) == before

    assert session.primordial_evolution is None

    assert session.failure is None


def test_periodic_table_is_reference_knowledge(origin):

    session, world, receipt = origin

    evolution = enable(session)

    history = tuple(world.world["cosmic_history"])

    table = PeriodicTable(world)

    table.build_known_table()

    assert len(table.elements) == 118

    assert "periodic_table" in world.world

    assert tuple(world.world["cosmic_history"]) == history

    assert evolution.particles.record is None

    assert evolution.cosmology.state.physical_tick == 0

    assert "atoms" not in world.world

    assert "molecules" not in world.world

    assert session.step().ok

    assert evolution.cosmology.state.physical_tick == 1
