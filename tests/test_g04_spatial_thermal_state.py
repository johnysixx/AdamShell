import pytest
from dataclasses import FrozenInstanceError

from test_g03_automatic_recombination import factory, advance
from test_g03_automatic_neutron_decay import prepare
from test_g04_spatial_matter_state import observed
from test_g04_spatial_matter_transfer import partition, A, B, C
from test_g04_automatic_spatial_evolution import enable
from test_g04_spatial_matter_density import density

from universe.primordial_charge_balance import NeutralAtomCounts
from universe.spatial_matter_distribution import distribute_spatial_matter


def thermal(partition, edge=1.0):
    from universe.spatial_thermal_state import SpatialThermalState
    return SpatialThermalState(density(partition, edge))


def test_capability_exists():
    from universe.spatial_thermal_state import SpatialThermalState
    assert callable(SpatialThermalState)


def test_local_inventory(partition):
    result = thermal(partition)

    assert result.gas_particle_count == 1885

    for cell in partition.cells:
        state = result.cell(cell.address)
        expected = sum(cell.population.counts[:11])

        assert state.gas_particle_count == expected
        assert state.gas_number_density == pytest.approx(
            expected / state.density.volume
        )
        assert state.pressure_proxy == pytest.approx(
            state.gas_number_density
            * result.background_temperature_ratio
        )

    pressures = [
        result.cell(c.address).pressure_proxy
        for c in partition.cells
    ]

    assert result.mean_pressure_proxy == pytest.approx(
        sum(pressures) / len(pressures)
    )


def test_empty_cell(partition):
    state = thermal(partition).cell(C)

    assert state.gas_particle_count == 0
    assert state.gas_number_density == 0
    assert state.pressure_proxy == 0
    assert state.gas_temperature_ratio is None
    assert state.background_temperature_ratio > 0


def test_weighted_pressure(observed):
    population = distribute_spatial_matter(
        observed, ((A, 1), (B, 2), (C, 1))
    )

    result = thermal(population)
    first, middle = result.cell(A), result.cell(B)

    assert middle.gas_particle_count > first.gas_particle_count
    assert middle.pressure_proxy > first.pressure_proxy
    assert middle.gas_temperature_ratio == first.gas_temperature_ratio


def test_expansion_and_cooling(factory):
    bundle = factory()
    owner = enable(bundle)

    advance(bundle, 21)
    first = thermal(owner.read())

    advance(bundle, 31)
    latest = thermal(owner.read())

    expansion = (
        latest.density.geometry.scale_factor
        / first.density.geometry.scale_factor
    )

    cooling = (
        latest.background_temperature_ratio
        / first.background_temperature_ratio
    )

    assert expansion > 1
    assert cooling < 1

    assert latest.mean_pressure_proxy == pytest.approx(
        first.mean_pressure_proxy * cooling / expansion**3
    )

    assert latest.gas_particle_count == first.gas_particle_count
    assert latest.origin_receipt is first.origin_receipt
    assert latest.physical_tick == 31
    assert first.physical_tick == 21


def test_decay_excludes_antineutrinos(factory):
    bundle, decay = prepare(factory)
    owner = enable(bundle)

    advance(bundle, 21)
    first = thermal(owner.read())

    advance(bundle, 31)
    latest = thermal(owner.read())

    assert first.gas_particle_count == 1885
    assert latest.gas_particle_count == 1925

    population = latest.density.partition.population

    assert population.produced_antineutrinos == 40
    assert population.total_nucleons == 1150
    assert sum(population.counts) == 1965

    assert sum(
        latest.cell(c.address).gas_particle_count
        for c in latest.density.partition.cells
    ) == 1925


def test_charged(factory):
    bundle, decay = prepare(
        factory, electrons=3,
        batch=NeutralAtomCounts(lithium7=1),
    )

    owner = enable(bundle)
    advance(bundle, 31)

    result = thermal(owner.read())
    population = result.density.partition.population

    assert result.gas_particle_count == 1090
    assert population.net_charge_units == 997
    assert population.total_nucleons == 1150
    assert result.mean_pressure_proxy > 0


@pytest.mark.parametrize("address", (
    (True, 0, 0),
    (99, 0, 0),
    [0, 0, 0],
))
def test_invalid_address(partition, address):
    with pytest.raises((TypeError, ValueError)):
        thermal(partition).cell(address)


def test_invalid_density():
    from universe.spatial_thermal_state import (
        SpatialThermalState, CellThermalState,
    )

    for cls in (SpatialThermalState, CellThermalState):
        with pytest.raises(TypeError):
            cls(object())


def test_overflow(partition):
    result = thermal(partition, 1e-104)

    with pytest.raises(ValueError, match="outside model range"):
        result.mean_pressure_proxy


def test_read_only(factory):
    bundle = factory()
    owner = enable(bundle)
    advance(bundle, 21)

    session, universe = bundle[:2]
    world = universe.world
    before = world.copy()
    state = owner.read()
    reference = session.reference_tick

    result = thermal(state)
    cell = result.cell(A)

    with pytest.raises(FrozenInstanceError):
        result.density = None

    with pytest.raises(FrozenInstanceError):
        cell.density = None

    assert result.density.partition is state
    assert owner.read() is state
    assert universe.world is world
    assert world == before
    assert session.reference_tick == reference
    assert "cosmic_clouds" not in world
