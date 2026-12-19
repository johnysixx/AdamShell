import pytest
from dataclasses import FrozenInstanceError

from test_g03_automatic_recombination import factory, advance
from test_g04_spatial_matter_state import observed
from test_g04_spatial_matter_transfer import make_partition, A, B, C
from test_g04_spatial_matter_density import density
from test_g04_automatic_matter_transport import configured

from universe.spatial_matter_distribution import distribute_spatial_matter
from universe.spatial_matter_state import SpatialMatterPartition


def policy(**changes):
    from universe.spatial_cloud_detection import CosmicCloudDetectionPolicy

    values = dict(
        minimum_nucleon_contrast=0.1,
        minimum_nucleons=1,
        minimum_atoms=1,
        minimum_cells=1,
    )
    values.update(changes)
    return CosmicCloudDetectionPolicy(**values)


def detect(partition, **changes):
    return policy(**changes).detect(density(partition))


def test_capability_exists():
    from universe.spatial_cloud_detection import CosmicCloudDetectionPolicy
    assert callable(CosmicCloudDetectionPolicy.detect)


def test_single_cloud(observed):
    partition = make_partition(observed)

    cloud, = detect(partition, minimum_nucleon_contrast=2)

    assert cloud.addresses == (A,)
    assert cloud.population == partition.population
    assert cloud.population.total_nucleons == 1150
    assert cloud.population.total_atoms == 135
    assert cloud.physical_tick == 21
    assert cloud.origin_receipt is partition.origin_receipt
    assert cloud.volume == cloud.density.geometry.physical_cell_volume


def test_connected_cloud(observed):
    partition = distribute_spatial_matter(
        observed, ((A, 3), (B, 3), (C, 1))
    )

    cloud, = detect(partition, minimum_cells=2)

    assert cloud.addresses == (A, B)
    assert cloud.population.total_nucleons == sum(
        c.population.total_nucleons
        for c in partition.cells if c.address in (A, B)
    )
    assert cloud.volume == 2 * cloud.density.geometry.physical_cell_volume


def test_separated_clouds(observed):
    partition = distribute_spatial_matter(
        observed, ((A, 3), (B, 1), (C, 3))
    )

    first, second = detect(partition)

    assert first.addresses == (A,)
    assert second.addresses == (C,)
    assert (
        first.population.total_nucleons
        + second.population.total_nucleons
        < 1150
    )


def test_diagonal_not_connected(observed):
    diagonal = (1, 1, 0)

    partition = distribute_spatial_matter(
        observed, ((A, 3), (diagonal, 3), (C, 1))
    )

    assert tuple(c.addresses for c in detect(partition)) == (
        (A,), (diagonal,),
    )


def test_uniform_distribution(observed):
    partition = distribute_spatial_matter(
        observed, ((A, 1), (B, 1), (C, 1))
    )

    assert detect(partition) == ()


@pytest.mark.parametrize("changes", (
    {"minimum_cells": 2},
    {"minimum_nucleons": 1151},
    {"minimum_atoms": 136},
))
def test_minimum_requirements(observed, changes):
    assert detect(make_partition(observed), **changes) == ()


def test_order_independent(observed):
    partition = distribute_spatial_matter(
        observed, ((A, 3), (B, 1), (C, 3))
    )

    reverse = SpatialMatterPartition(
        partition.matter, tuple(reversed(partition.cells))
    )

    assert [
        (c.addresses, c.population) for c in detect(partition)
    ] == [
        (c.addresses, c.population) for c in detect(reverse)
    ]


def test_live_growth(factory):
    bundle = factory()
    owner = configured(bundle)

    advance(bundle, 21)
    first, = detect(owner.read())

    advance(bundle, 24)
    latest, = detect(owner.read())

    assert first.addresses == latest.addresses == (B,)
    assert first.physical_tick == 21
    assert latest.physical_tick == 24
    assert latest.origin_receipt is first.origin_receipt

    assert (
        latest.population.total_nucleons
        > first.population.total_nucleons
    )

    assert owner.read().population.total_nucleons == 1150


def test_read_only(factory):
    bundle = factory()
    owner = configured(bundle)
    advance(bundle, 21)

    session, universe = bundle[:2]
    world = universe.world
    before = world.copy()
    reference = session.reference_tick
    state = owner.read()

    rule = policy()
    cloud, = rule.detect(density(state))

    assert cloud.density.partition is state

    with pytest.raises(FrozenInstanceError):
        cloud.addresses = ()

    with pytest.raises(FrozenInstanceError):
        rule.minimum_atoms = 2

    assert universe.world is world
    assert world == before
    assert owner.read() is state
    assert session.reference_tick == reference
    assert "cosmic_clouds" not in world


@pytest.mark.parametrize("changes", (
    {"minimum_nucleon_contrast": 0},
    {"minimum_nucleon_contrast": float("nan")},
    {"minimum_cells": True},
    {"minimum_atoms": 0},
))
def test_invalid_policy(changes):
    with pytest.raises((TypeError, ValueError)):
        policy(**changes)


@pytest.mark.parametrize("addresses", (
    (A, A), (A, C),
))
def test_invalid_candidate(observed, addresses):
    from universe.spatial_cloud_detection import CosmicCloudCandidate

    with pytest.raises(ValueError):
        CosmicCloudCandidate(
            density(make_partition(observed)), addresses
        )
