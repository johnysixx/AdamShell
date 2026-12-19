import pytest
from dataclasses import replace, FrozenInstanceError

from test_g03_automatic_recombination import factory, advance
from test_g03_automatic_neutron_decay import prepare
from test_g04_automatic_spatial_evolution import enable
from test_g04_canonical_spatial_matter import attach
from test_g04_spatial_publication_atomicity import fail_step

from genesis.canonical_spatial_matter import CanonicalSpatialMatter
from universe.spatial_decay_allocation import advance_spatial_decay
from universe.spatial_matter_distribution import distribute_spatial_matter
from universe.spatial_matter_transport import transport_matter
from test_g04_spatial_pressure_competition import model


def policy(**changes):
    from universe.spatial_matter_transport import MatterTransportPolicy

    values = dict(
        reference_cell_edge=1,
        gravity_coupling=1,
        pressure_coefficient=0,
        max_particles=10,
    )
    values.update(changes)
    return MatterTransportPolicy(**values)


def configured(bundle, **changes):
    owner = enable(bundle)
    owner.enable_transport(policy(**changes))
    return owner


def test_capability_exists():
    assert callable(CanonicalSpatialMatter.enable_transport)


def test_configuration(factory):
    bundle = factory()
    owner = enable(bundle)

    assert owner.transport_policy is None

    first = policy()

    assert owner.enable_transport(first) is first
    assert owner.enable_transport(policy()) is first

    with pytest.raises(ValueError, match="cannot be replaced"):
        owner.enable_transport(policy(max_particles=20))

    with pytest.raises(FrozenInstanceError):
        first.max_particles = 20


@pytest.mark.parametrize("changes", (
    {"reference_cell_edge": 0},
    {"gravity_coupling": -1},
    {"pressure_coefficient": float("nan")},
    {"max_particles": True},
    {"max_particles": 0},
))
def test_invalid_policy(changes):
    with pytest.raises((TypeError, ValueError)):
        policy(**changes)


def test_late_configuration(factory):
    bundle = factory()
    owner = enable(bundle)
    advance(bundle, 1)

    with pytest.raises(RuntimeError, match="physical zero"):
        owner.enable_transport(policy())

    assert owner.transport_policy is None


def test_manual_owner_rejected(factory):
    bundle = factory()
    owner = attach(bundle)

    with pytest.raises(RuntimeError, match="Automatic spatial"):
        owner.enable_transport(policy())


def test_timeline(factory):
    bundle = factory()
    owner = configured(bundle)

    advance(bundle, 20)
    assert owner.read() is None

    advance(bundle, 21)
    first = owner.read()

    initial = distribute_spatial_matter(
        first.matter, owner.layout
    )

    assert first.cells == initial.cells
    previous = first

    for tick in (22, 23, 24):
        advance(bundle, tick)
        latest = owner.read()

        decayed = advance_spatial_decay(previous, latest.matter)
        expected = owner.transport_policy.evaluate(decayed)

        assert expected.moved
        assert latest.cells == expected.after.cells
        assert latest.cells != previous.cells
        assert latest.population == first.population
        assert latest.physical_tick == tick
        assert bundle[1].world["spatial_matter"] is latest

        previous = latest

    assert first.cells == initial.cells
    assert "cosmic_clouds" not in bundle[1].world


def test_decay_then_transport(factory):
    bundle, decay = prepare(factory)
    owner = configured(bundle)

    advance(bundle, 21)
    first = owner.read()

    advance(bundle, 22)
    latest = owner.read()

    decayed = advance_spatial_decay(first, latest.matter)
    expected = owner.transport_policy.evaluate(decayed)

    assert latest.cells == expected.after.cells
    assert latest.matter.decay_record is decay.record
    assert latest.population.count_for("free_neutron") == 76
    assert latest.population.produced_antineutrinos == 4
    assert latest.population.total_nucleons == 1150

    assert tuple(
        c.population.produced_antineutrinos for c in latest.cells
    ) == tuple(
        c.population.produced_antineutrinos for c in decayed.cells
    )


def test_zero_coupling(factory):
    bundle = factory()
    owner = configured(bundle, gravity_coupling=0)

    advance(bundle, 21)
    first = owner.read()

    advance(bundle, 31)
    latest = owner.read()

    assert latest.cells == first.cells
    assert latest.physical_tick == 31


def test_transport_failure(factory, monkeypatch):
    bundle = factory()
    owner = configured(bundle)
    advance(bundle, 21)

    def fail(*args):
        raise RuntimeError("Injected transport failure.")

    monkeypatch.setattr(
        type(owner.transport_policy), "evaluate", fail
    )

    fail_step(bundle, owner, "Injected transport")


def test_wrong_candidate(factory, monkeypatch):
    bundle = factory()
    owner = configured(bundle)
    advance(bundle, 21)

    cls = type(owner.transport_policy)
    original = cls.evaluate

    def forged(self, partition):
        decision = original(self, partition)
        assert decision.moved
        return replace(decision, after=partition)

    monkeypatch.setattr(cls, "evaluate", forged)

    fail_step(bundle, owner, "Invalid transport decision")


def test_excess_budget(factory, monkeypatch):
    bundle = factory()
    owner = configured(bundle)
    advance(bundle, 21)

    def forged(self, partition):
        return transport_matter(
            model(partition, pressure=0),
            max_particles=self.max_particles + 1,
        )

    monkeypatch.setattr(
        type(owner.transport_policy), "evaluate", forged
    )

    fail_step(bundle, owner, "Invalid transport decision")


def test_corrupt_policy(factory, monkeypatch):
    bundle = factory()
    owner = configured(bundle)
    session = bundle[0]
    reference = session.reference_tick

    monkeypatch.setattr(owner, "_transport_policy", object())

    with pytest.raises(RuntimeError, match="transport policy"):
        session.step()

    assert session.failure is not None
    assert session.reference_tick == reference
    assert bundle[1].physics["time"].tick == 0
