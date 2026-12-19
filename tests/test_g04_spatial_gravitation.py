import pytest
from dataclasses import FrozenInstanceError

from test_g03_automatic_recombination import factory, advance
from test_g04_spatial_matter_state import observed
from test_g04_spatial_matter_transfer import partition, A, B, C
from test_g04_automatic_spatial_evolution import enable

from universe.expanding_spatial_geometry import ExpandingSpatialGeometry
from universe.spatial_matter_distribution import distribute_spatial_matter


def gravity(partition, edge=1.0, coupling=1.0):
    from universe.spatial_gravitation import SpatialGravitation

    return SpatialGravitation(
        ExpandingSpatialGeometry(partition, edge), coupling
    )


@pytest.fixture
def distributed(observed):
    return distribute_spatial_matter(
        observed, ((A, 1), (B, 2), (C, 1))
    )


def test_capability_exists():
    from universe.spatial_gravitation import SpatialGravitation
    assert callable(SpatialGravitation)


def test_pair(distributed):
    result = gravity(distributed, coupling=2)
    pair = result.interaction(A, B)

    expected = (
        2 * pair.first_mass_proxy * pair.second_mass_proxy
        / pair.distance**2
    )

    assert pair.magnitude == pytest.approx(expected)
    assert pair.force_on_first == pytest.approx((expected, 0, 0))
    assert pair.force_on_second == pytest.approx((-expected, 0, 0))

    reverse = result.interaction(B, A)
    assert reverse.force_on_first == pair.force_on_second
    assert reverse.force_on_second == pair.force_on_first


def test_empty_cell(partition):
    result = gravity(partition)
    pair = result.interaction(A, C)

    assert pair.second_mass_proxy == 0
    assert pair.magnitude == 0
    assert pair.force_on_first == (0, 0, 0)
    assert result.net_force(C) == (0, 0, 0)


def test_inverse_square(distributed):
    first = gravity(distributed, edge=1).interaction(A, B)
    second = gravity(distributed, edge=2).interaction(A, B)

    assert second.distance == pytest.approx(first.distance * 2)
    assert second.magnitude == pytest.approx(first.magnitude / 4)


def test_expansion(factory):
    bundle = factory()
    owner = enable(bundle)

    advance(bundle, 21)
    first = gravity(owner.read()).interaction(A, B)

    advance(bundle, 31)
    latest = gravity(owner.read()).interaction(A, B)

    ratio = latest.distance / first.distance

    assert ratio > 1
    assert latest.magnitude == pytest.approx(
        first.magnitude / ratio**2
    )


def test_diagonal(observed):
    other = (1, 1, 1)
    partition = distribute_spatial_matter(
        observed, ((A, 1), (other, 1))
    )

    pair = gravity(partition).interaction(A, other)
    expected = pair.magnitude / 3**0.5

    assert pair.force_on_first == pytest.approx((expected,) * 3)
    assert pair.force_on_second == pytest.approx((-expected,) * 3)


def test_net_balance(distributed):
    result = gravity(distributed)

    assert len(result.interactions) == 3
    assert result.net_force(A)[0] > 0
    assert result.net_force(C)[0] < 0

    vectors = [
        result.net_force(cell.address)
        for cell in distributed.cells
    ]

    for i in range(3):
        assert sum(v[i] for v in vectors) == pytest.approx(
            0, abs=1e-9
        )


def test_invalid_address(distributed):
    result = gravity(distributed)

    with pytest.raises(ValueError, match="Self interaction"):
        result.interaction(A, A)

    with pytest.raises(ValueError):
        result.interaction(A, (99, 0, 0))

    with pytest.raises(TypeError):
        result.net_force((True, 0, 0))


@pytest.mark.parametrize("coupling", (
    True, -1, float("nan"), float("inf"),
))
def test_invalid_coupling(distributed, coupling):
    with pytest.raises((TypeError, ValueError)):
        gravity(distributed, coupling=coupling)


def test_zero_coupling(distributed):
    result = gravity(distributed, coupling=0)

    assert all(p.magnitude == 0 for p in result.interactions)
    assert result.net_force(B) == (0, 0, 0)


def test_read_only(factory):
    bundle = factory()
    owner = enable(bundle)
    advance(bundle, 21)

    session, universe = bundle[:2]
    world = universe.world
    before = world.copy()
    state = owner.read()
    reference = session.reference_tick

    result = gravity(state)
    result.net_force(A)

    with pytest.raises(FrozenInstanceError):
        result.coupling = 2

    assert result.geometry.partition is state
    assert owner.read() is state
    assert universe.world is world
    assert world == before
    assert session.reference_tick == reference
    assert "cosmic_clouds" not in world


def test_invalid_geometry():
    from universe.spatial_gravitation import SpatialGravitation

    with pytest.raises(TypeError):
        SpatialGravitation(object(), 1)


def test_overflow(distributed):
    result = gravity(distributed, edge=1e-104, coupling=1e200)

    with pytest.raises(ValueError, match="Gravity outside"):
        result.interaction(A, B)
