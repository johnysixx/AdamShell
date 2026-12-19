import pytest
from dataclasses import FrozenInstanceError

from test_g03_automatic_recombination import factory, advance
from test_g03_automatic_neutron_decay import prepare
from test_g04_spatial_matter_state import observed
from test_g04_spatial_matter_transfer import partition, A, B, C
from test_g04_automatic_spatial_evolution import enable

from universe.expanding_spatial_geometry import ExpandingSpatialGeometry
from universe.spatial_matter_distribution import distribute_spatial_matter
from universe.spatial_matter_state import SPECIES


def density(partition, edge=1.0):
    from universe.spatial_matter_density import SpatialMatterDensity

    return SpatialMatterDensity(
        ExpandingSpatialGeometry(partition, edge)
    )


def test_capability_exists():
    from universe.spatial_matter_density import SpatialMatterDensity
    assert callable(SpatialMatterDensity)


def test_local_inventory(partition):
    result = density(partition)
    cell = result.cell(A)
    population = cell.population

    for species in SPECIES:
        assert cell.species_density(species) == pytest.approx(
            population.count_for(species) / cell.volume
        )

    for name in ("atoms", "protons", "neutrons", "electrons", "nucleons"):
        singular = {
            "atoms": "atom",
            "protons": "proton",
            "neutrons": "neutron",
            "electrons": "electron",
            "nucleons": "nucleon",
        }[name]

        assert getattr(cell, singular + "_density") == pytest.approx(
            getattr(population, "total_" + name) / cell.volume
        )


def test_empty_cell(partition):
    cell = density(partition).cell(C)

    assert cell.nucleon_density == 0
    assert cell.atom_density == 0

    for species in SPECIES:
        assert cell.species_density(species) == 0


def test_mean_density(partition):
    result = density(partition)

    assert result.mean_nucleon_density == pytest.approx(
        1150 / result.geometry.modeled_volume
    )

    reconstructed = sum(
        result.cell(c.address).nucleon_density
        * result.cell(c.address).volume
        for c in partition.cells
    )

    assert reconstructed == pytest.approx(1150)


def test_contrast(partition):
    result = density(partition)
    contrasts = []

    for cell in partition.cells:
        expected = (
            cell.population.total_nucleons
            * len(partition.cells) / 1150 - 1
        )

        actual = result.nucleon_contrast(cell.address)
        assert actual == pytest.approx(expected)
        contrasts.append(actual)

    assert result.nucleon_contrast(C) == -1
    assert sum(contrasts) == pytest.approx(0, abs=1e-12)


def test_weighted_density(observed):
    population = distribute_spatial_matter(
        observed, ((A, 1), (B, 2), (C, 1))
    )

    result = density(population)

    assert result.cell(B).nucleon_density > result.cell(A).nucleon_density
    assert result.cell(B).nucleon_density > result.cell(C).nucleon_density
    assert result.nucleon_contrast(B) > 0
    assert result.nucleon_contrast(A) < 0


def test_expansion(factory):
    bundle = factory()
    owner = enable(bundle)

    advance(bundle, 21)
    first = density(owner.read())

    advance(bundle, 31)
    latest = density(owner.read())

    ratio = latest.geometry.scale_factor / first.geometry.scale_factor

    assert ratio > 1

    assert latest.mean_nucleon_density == pytest.approx(
        first.mean_nucleon_density / ratio ** 3
    )

    for cell in first.partition.cells:
        assert latest.nucleon_contrast(cell.address) == pytest.approx(
            first.nucleon_contrast(cell.address)
        )

    assert latest.physical_tick == 31
    assert first.physical_tick == 21
    assert latest.origin_receipt is first.origin_receipt


def test_decay(factory):
    bundle, decay = prepare(factory)
    owner = enable(bundle)

    advance(bundle, 21)
    first = density(owner.read())

    advance(bundle, 31)
    latest = density(owner.read())

    ratio = latest.geometry.scale_factor / first.geometry.scale_factor

    assert latest.mean_nucleon_density == pytest.approx(
        first.mean_nucleon_density / ratio ** 3
    )

    for species, count in (
        ("free_neutron", 40),
        ("electron_antineutrino", 40),
    ):
        reconstructed = sum(
            latest.cell(c.address).species_density(species)
            * latest.cell(c.address).volume
            for c in latest.partition.cells
        )

        assert reconstructed == pytest.approx(count)


@pytest.mark.parametrize("address", (
    (True, 0, 0),
    (99, 0, 0),
    [0, 0, 0],
))
def test_invalid_address(partition, address):
    with pytest.raises((TypeError, ValueError)):
        density(partition).cell(address)


def test_invalid_geometry():
    from universe.spatial_matter_density import SpatialMatterDensity

    with pytest.raises(TypeError):
        SpatialMatterDensity(object())


def test_overflow(partition):
    result = density(partition, 1e-104)

    with pytest.raises(ValueError, match="Density outside"):
        result.mean_nucleon_density


def test_read_only(factory):
    bundle = factory()
    owner = enable(bundle)
    advance(bundle, 21)

    session, universe = bundle[:2]
    world = universe.world
    before = world.copy()
    state = owner.read()
    reference = session.reference_tick

    result = density(state)
    cell = result.cell(A)

    with pytest.raises(FrozenInstanceError):
        result.geometry = None

    with pytest.raises(FrozenInstanceError):
        cell.address = B

    assert owner.read() is state
    assert universe.world is world
    assert world == before
    assert session.reference_tick == reference
    assert "cosmic_clouds" not in world
