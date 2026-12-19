import pytest
from dataclasses import FrozenInstanceError

from test_g03_automatic_recombination import factory, advance
from test_g03_automatic_neutron_decay import prepare
from test_g04_spatial_matter_state import observed
from test_g04_spatial_matter_transfer import make_partition, A, B, C
from test_g04_spatial_gravitation import distributed
from test_g04_spatial_pressure_competition import model
from test_g04_automatic_spatial_evolution import enable

from universe.current_atomic_matter import read_current_atomic_matter
from universe.spatial_matter_distribution import distribute_spatial_matter
from universe.spatial_matter_state import SpatialMatterPartition


def move(state, budget=10):
    from universe.spatial_matter_transport import transport_matter
    return transport_matter(state, max_particles=budget)


@pytest.fixture
def pair_partition(observed):
    return distribute_spatial_matter(
        observed, ((A, 1), (B, 3))
    )


def test_capability_exists():
    from universe.spatial_matter_transport import transport_matter
    assert callable(transport_matter)


def test_gravity(pair_partition):
    result = move(model(pair_partition, pressure=0))

    assert result.moved
    assert result.source_address == A
    assert result.destination_address == B
    assert sum(result.population.counts) == 10
    assert result.after.population == pair_partition.population


def test_pressure(pair_partition):
    result = move(model(pair_partition, gravity=0))

    assert result.source_address == B
    assert result.destination_address == A
    assert sum(result.population.counts) == 10


def test_balance(pair_partition):
    pair = model(pair_partition).compare(A, B)
    coefficient = pair.gravity_magnitude / pair.pressure_magnitude

    result = move(model(
        pair_partition, pressure=coefficient
    ))

    assert not result.moved
    assert result.after is pair_partition


def test_zero(distributed):
    result = move(model(distributed, gravity=0, pressure=0))

    assert not result.moved
    assert result.before is result.after
    assert result.source_address is None
    assert result.destination_address is None
    assert sum(result.population.counts) == 0


def test_empty_target(observed):
    partition = make_partition(observed)
    result = move(model(partition, gravity=0))

    assert result.source_address == A
    assert result.destination_address == B
    assert sum(result.after.cells[1].population.counts) == 10
    assert result.after.cells[2] is partition.cells[2]


def test_transport_budget(pair_partition):
    result = move(model(pair_partition, pressure=0), 1)

    assert result.moved
    assert sum(result.population.counts) == 1


def test_conservation(pair_partition):
    result = move(model(pair_partition, pressure=0), 25)
    before, after = result.before, result.after

    assert after.matter is before.matter
    assert after.physical_tick == before.physical_tick
    assert after.population == before.population
    assert after.population.total_nucleons == 1150
    assert after.population.net_charge_units == 0

    amount = result.population.counts

    assert after.cells[0].population.counts == tuple(
        n-d for n,d in zip(before.cells[0].population.counts, amount)
    )

    assert after.cells[1].population.counts == tuple(
        n+d for n,d in zip(before.cells[1].population.counts, amount)
    )

    after.verify_conservation()


def test_order_independent(distributed):
    reverse = SpatialMatterPartition(
        distributed.matter, tuple(reversed(distributed.cells))
    )

    first = move(model(distributed, pressure=0))
    second = move(model(reverse, pressure=0))

    assert first.source_address == second.source_address
    assert first.destination_address == second.destination_address
    assert first.population == second.population

    assert {
        c.address: c.population for c in first.after.cells
    } == {
        c.address: c.population for c in second.after.cells
    }


def test_antineutrino_exclusion(factory):
    bundle, decay = prepare(factory)
    advance(bundle, 31)

    matter = read_current_atomic_matter(bundle[1])
    partition = make_partition(matter)

    result = move(model(partition, gravity=0), 10000)

    assert result.source_address == A
    assert result.destination_address == B
    assert sum(result.population.counts) == 1925
    assert result.population.produced_antineutrinos == 0

    assert result.after.cells[0].population.total_nucleons == 0
    assert result.after.cells[0].population.produced_antineutrinos == 40
    assert result.after.cells[1].population.total_nucleons == 1150
    assert result.after.population == partition.population


@pytest.mark.parametrize("budget", (True, 0, -1, 1.5))
def test_invalid_budget(pair_partition, budget):
    with pytest.raises((TypeError, ValueError)):
        move(model(pair_partition), budget)


def test_invalid_model():
    with pytest.raises(TypeError):
        move(object())


def test_read_only(factory):
    bundle = factory()
    owner = enable(bundle)
    advance(bundle, 21)

    session, universe = bundle[:2]
    world = universe.world
    before = world.copy()
    state = owner.read()
    reference = session.reference_tick

    result = move(model(state, pressure=0))

    assert result.before is state
    assert owner.read() is state
    assert universe.world is world
    assert world == before
    assert session.reference_tick == reference

    with pytest.raises(FrozenInstanceError):
        result.after = state

    assert "cosmic_clouds" not in world
