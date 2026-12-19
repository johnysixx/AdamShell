import pytest
from dataclasses import FrozenInstanceError

from test_g03_automatic_recombination import factory, advance
from test_g04_spatial_matter_state import observed
from test_g04_spatial_matter_transfer import make_partition, A, B, C
from test_g04_spatial_gravitation import distributed
from test_g04_automatic_spatial_evolution import enable

from universe.expanding_spatial_geometry import ExpandingSpatialGeometry
from universe.spatial_gravitation import SpatialGravitation
from universe.spatial_matter_density import SpatialMatterDensity
from universe.spatial_thermal_state import SpatialThermalState


def model(partition, gravity=1, pressure=1, edge=1):
    from universe.spatial_pressure_competition import (
        SpatialPressureCompetition,
    )

    geometry = ExpandingSpatialGeometry(partition, edge)

    return SpatialPressureCompetition(
        SpatialGravitation(geometry, gravity),
        SpatialThermalState(SpatialMatterDensity(geometry)),
        pressure,
    )


def test_capability_exists():
    from universe.spatial_pressure_competition import (
        SpatialPressureCompetition,
    )
    assert callable(SpatialPressureCompetition)


def test_pair(distributed):
    result = model(distributed, pressure=2).compare(A, B)

    assert result.pressure_difference < 0
    assert result.pressure_direction == (-1, 0, 0)

    assert result.pressure_magnitude == pytest.approx(
        2 * abs(result.pressure_difference) * result.face_area
    )

    assert result.gravity_magnitude > 0
    assert result.dominance_margin == pytest.approx(
        result.gravity_magnitude - result.pressure_magnitude
    )


def test_reverse(distributed):
    state = model(distributed)
    first = state.compare(A, B)
    reverse = state.compare(B, A)

    assert first.regime is reverse.regime
    assert first.gravity_magnitude == reverse.gravity_magnitude
    assert first.pressure_magnitude == reverse.pressure_magnitude
    assert first.pressure_difference == -reverse.pressure_difference
    assert first.pressure_direction == reverse.pressure_direction


def test_gravity_dominant(distributed):
    result = model(distributed, pressure=0).compare(A, B)

    assert result.regime.value == "gravity_dominant"
    assert result.pressure_magnitude == 0
    assert result.pressure_direction == (0, 0, 0)
    assert result.dominance_margin > 0


def test_pressure_dominant(distributed):
    result = model(distributed, gravity=0).compare(A, B)

    assert result.regime.value == "pressure_dominant"
    assert result.gravity_magnitude == 0
    assert result.dominance_margin < 0


def test_balanced(distributed):
    first = model(distributed).compare(A, B)
    coefficient = first.gravity_magnitude / first.pressure_magnitude

    result = model(
        distributed, pressure=coefficient
    ).compare(A, B)

    assert result.gravity_magnitude == pytest.approx(
        result.pressure_magnitude
    )
    assert result.regime.value == "balanced"


def test_empty_cells(observed):
    state = model(make_partition(observed))
    empty = state.compare(B, C)

    assert empty.gravity_magnitude == 0
    assert empty.pressure_magnitude == 0
    assert empty.regime.value == "balanced"

    boundary = state.compare(A, B)

    assert boundary.gravity_magnitude == 0
    assert boundary.pressure_magnitude > 0
    assert boundary.pressure_direction == (1, 0, 0)
    assert boundary.regime.value == "pressure_dominant"


def test_expansion(factory):
    bundle = factory()
    owner = enable(bundle)

    advance(bundle, 21)
    first = model(owner.read()).compare(A, B)

    advance(bundle, 31)
    latest = model(owner.read()).compare(A, B)

    ratio = latest.gravity.distance / first.gravity.distance

    assert ratio > 1

    assert latest.gravity_magnitude == pytest.approx(
        first.gravity_magnitude / ratio**2
    )

    assert latest.pressure_magnitude == pytest.approx(
        first.pressure_magnitude / ratio**2
    )

    assert first.regime is latest.regime


@pytest.mark.parametrize("route", (
    (A, A), (A, C), (A, (99, 0, 0)),
))
def test_invalid_route(distributed, route):
    with pytest.raises(ValueError):
        model(distributed).compare(*route)


@pytest.mark.parametrize("coefficient", (
    True, -1, float("inf"),
))
def test_invalid_coefficient(distributed, coefficient):
    with pytest.raises((TypeError, ValueError)):
        model(distributed, pressure=coefficient)


def test_different_geometry(distributed):
    first = model(distributed)
    second = model(distributed)

    with pytest.raises(ValueError, match="Different spatial geometry"):
        type(first)(first.gravity, second.thermal, 1)


def test_read_only(factory):
    bundle = factory()
    owner = enable(bundle)
    advance(bundle, 21)

    session, universe = bundle[:2]
    world = universe.world
    before = world.copy()
    state = owner.read()
    reference = session.reference_tick

    result = model(state)
    pair = result.compare(A, B)

    with pytest.raises(FrozenInstanceError):
        result.pressure_coefficient = 2

    with pytest.raises(FrozenInstanceError):
        pair.pressure_coefficient = 2

    assert owner.read() is state
    assert universe.world is world
    assert world == before
    assert session.reference_tick == reference
    assert "cosmic_clouds" not in world
