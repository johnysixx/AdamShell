import pytest
from dataclasses import FrozenInstanceError

from test_g03_automatic_recombination import factory, advance
from test_g04_spatial_matter_state import observed
from test_g04_spatial_matter_transfer import partition, A, B, C
from test_g04_automatic_spatial_evolution import enable


def geometry(*args):
    from universe.expanding_spatial_geometry import (
        ExpandingSpatialGeometry,
    )
    return ExpandingSpatialGeometry(*args)


def test_capability_exists():
    from universe.expanding_spatial_geometry import (
        ExpandingSpatialGeometry,
    )
    assert callable(ExpandingSpatialGeometry)


def test_live_expansion(factory):
    bundle = factory()
    owner = enable(bundle)

    advance(bundle, 21)
    first = geometry(owner.read(), 2.0)

    advance(bundle, 31)
    latest = geometry(owner.read(), 2.0)

    ratio = latest.scale_factor / first.scale_factor

    assert ratio > 1.0
    assert latest.physical_cell_edge == pytest.approx(
        first.physical_cell_edge * ratio
    )
    assert latest.physical_cell_volume == pytest.approx(
        first.physical_cell_volume * ratio ** 3
    )
    assert latest.physical_tick == 31
    assert first.physical_tick == 21
    assert latest.origin_receipt is first.origin_receipt
    assert first.partition.population == latest.partition.population


def test_volume(partition):
    result = geometry(partition, 2)

    edge = 2 * partition.matter.conditions.scale_factor

    assert result.physical_cell_edge == pytest.approx(edge)
    assert result.physical_cell_volume == pytest.approx(edge ** 3)
    assert result.modeled_volume == pytest.approx(3 * edge ** 3)
    assert result.partition is partition


def test_distance(partition):
    result = geometry(partition, 1.0)
    edge = result.physical_cell_edge

    assert result.distance_between(A, B) == pytest.approx(edge)
    assert result.distance_between(A, C) == pytest.approx(2 * edge)
    assert result.distance_between(C, A) == pytest.approx(2 * edge)
    assert result.distance_between(A, A) == 0.0


def test_invalid_address(partition):
    result = geometry(partition, 1.0)

    with pytest.raises(ValueError, match="Unknown"):
        result.distance_between(A, (99, 0, 0))

    with pytest.raises(TypeError):
        result.distance_between((True, 0, 0), B)


@pytest.mark.parametrize("edge", (
    True, 0, -1, float("nan"), float("inf"),
    1e-200, 1e200,
))
def test_invalid_edge(partition, edge):
    with pytest.raises((TypeError, ValueError)):
        geometry(partition, edge)


def test_invalid_partition():
    with pytest.raises(TypeError):
        geometry(object(), 1.0)


def test_no_publication(factory):
    bundle = factory()
    owner = enable(bundle)
    advance(bundle, 21)

    session, universe = bundle[:2]
    world = universe.world
    before = world.copy()
    state = owner.read()
    reference = session.reference_tick
    events = tuple(world["cosmic_history"])

    result = geometry(state, 1.0)

    assert result.partition is state

    with pytest.raises(FrozenInstanceError):
        result.reference_cell_edge = 5.0

    assert universe.world is world
    assert world == before
    assert tuple(world["cosmic_history"]) == events
    assert owner.read() is state
    assert session.reference_tick == reference
    assert state.population.total_nucleons == 1150
    assert "cosmic_clouds" not in world
