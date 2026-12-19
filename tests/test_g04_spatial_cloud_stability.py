import pytest
from fractions import Fraction
from dataclasses import FrozenInstanceError

from test_g03_automatic_recombination import factory, advance
from test_g03_automatic_neutron_decay import prepare
from test_g04_spatial_matter_state import observed
from test_g04_spatial_cloud_detection import detect, policy
from test_g04_spatial_cloud_lifecycle import timeline, region
from test_g04_spatial_matter_transfer import make_partition, A, B, C
from test_g04_automatic_cloud_publication import setup

from universe.current_atomic_matter import read_current_atomic_matter
from universe.spatial_matter_distribution import distribute_spatial_matter


def stability(cloud, gravity=1, thermal=1):
    from universe.spatial_cloud_stability import CloudStabilityObservation

    return CloudStabilityObservation(cloud, gravity, thermal)


@pytest.fixture
def cloud(observed):
    partition = distribute_spatial_matter(
        observed, ((A, 3), (B, 3), (C, 1))
    )

    result, = detect(partition)
    assert result.addresses == (A, B)
    return result


def test_capability_exists():
    from universe.spatial_cloud_stability import CloudStabilityObservation
    assert callable(CloudStabilityObservation)


def test_formula(cloud):
    result = stability(cloud, gravity=2, thermal=3)

    a = cloud.density.cell(A).population.total_nucleons
    b = cloud.density.cell(B).population.total_nucleons
    r = cloud.density.geometry.distance_between(A, B)

    temperature = cloud.density.partition.matter.conditions.temperature_ratio
    gas = sum(cloud.population.counts[:11])

    assert result.gravitational_proxy == Fraction(2*a*b) / Fraction(r)
    assert result.thermal_support_proxy == 9 * gas * Fraction(temperature)
    assert result.gas_particle_count == gas
    assert result.spatially_resolved
    assert result.support_ratio == (
        result.thermal_support_proxy / result.gravitational_proxy
    )


def test_gravity_dominant(cloud):
    result = stability(cloud, thermal=0)

    assert result.regime.value == "gravity_dominant"
    assert result.gravitational_proxy > 0
    assert result.support_ratio == 0


def test_thermal_dominant(cloud):
    result = stability(cloud, gravity=0)

    assert result.regime.value == "thermal_dominant"
    assert result.thermal_support_proxy > 0
    assert result.support_ratio is None


def test_balanced(cloud):
    first = stability(cloud)
    coefficient = float(
        first.gravitational_proxy / first.thermal_support_proxy
    )

    result = stability(cloud, thermal=coefficient)

    assert result.regime.value == "balanced"
    assert float(result.support_ratio) == pytest.approx(1)


def test_zero_couplings(cloud):
    result = stability(cloud, gravity=0, thermal=0)

    assert result.regime.value == "unresolved"
    assert result.support_ratio is None


def test_single_cell(observed):
    cloud, = detect(make_partition(observed))
    result = stability(cloud)

    assert result.occupied_cells == (A,)
    assert not result.spatially_resolved
    assert result.regime.value == "unresolved"
    assert result.gravitational_proxy == 0
    assert result.support_ratio is None


def test_expansion(timeline):
    first, = policy().detect(region(timeline[0], (3, 3, 1)))
    latest, = policy().detect(region(timeline[1], (3, 3, 1)))

    a, b = stability(first), stability(latest)
    ratio = latest.density.geometry.scale_factor / (
        first.density.geometry.scale_factor
    )

    assert ratio > 1

    assert float(b.gravitational_proxy) == pytest.approx(
        float(a.gravitational_proxy) / ratio
    )

    assert float(b.thermal_support_proxy) == pytest.approx(
        float(a.thermal_support_proxy) / ratio
    )

    assert float(a.support_ratio) == pytest.approx(
        float(b.support_ratio)
    )

    assert a.physical_tick == 21
    assert b.physical_tick == 22
    assert a.origin_receipt is b.origin_receipt


def test_antineutrino_exclusion(factory):
    bundle, decay = prepare(factory)
    advance(bundle, 31)

    matter = read_current_atomic_matter(bundle[1])
    partition = distribute_spatial_matter(
        matter, ((A, 3), (B, 3), (C, 1))
    )

    cloud, = detect(partition)
    result = stability(cloud)

    assert cloud.population.produced_antineutrinos > 0
    assert result.gas_particle_count == (
        sum(cloud.population.counts)
        - cloud.population.produced_antineutrinos
    )


@pytest.mark.parametrize("changes", (
    {"gravity": True},
    {"gravity": -1},
    {"thermal": float("nan")},
    {"thermal": float("inf")},
))
def test_invalid_coefficients(cloud, changes):
    with pytest.raises((TypeError, ValueError)):
        stability(cloud, **changes)


def test_immutable(cloud):
    result = stability(cloud)

    with pytest.raises(FrozenInstanceError):
        result.gravity_coupling = 2


def test_invalid_candidate():
    with pytest.raises(TypeError):
        stability(object())


def test_no_publication(factory):
    bundle = factory()
    owner = setup(bundle)
    advance(bundle, 24)

    session, universe = bundle[:2]
    world = universe.world
    before = world.copy()
    reference = session.reference_tick
    partition = owner.read()
    clouds = owner.read_clouds()
    history = owner.read_cloud_history()

    result = stability(clouds.active[0].candidate)
    assert result.regime.value == "unresolved"

    assert owner.read() is partition
    assert owner.read_clouds() is clouds
    assert owner.read_cloud_history() is history
    assert universe.world is world
    assert world == before
    assert session.reference_tick == reference
    assert partition.population.total_nucleons == 1150
    assert "stars" not in world
