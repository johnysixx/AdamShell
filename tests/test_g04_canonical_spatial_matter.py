import pytest

from test_g03_automatic_recombination import factory, advance
from test_g03_automatic_neutron_decay import prepare
from test_g04_authorized_matter_access import hook
from universe.primordial_charge_balance import NeutralAtomCounts

A = (0, 0, 0)
B = (1, 0, 0)
C = (2, 0, 0)

LAYOUT = ((A, 1), (B, 2), (C, 1))
OWNER = "_g04_canonical_spatial_matter"


def attach(bundle, layout=LAYOUT):
    from genesis.canonical_spatial_matter import CanonicalSpatialMatter
    return CanonicalSpatialMatter.attach(bundle[0], layout=layout)


def integrate(bundle, monkeypatch):
    owner = attach(bundle)
    hook(bundle, monkeypatch, lambda u, n: owner._advance())
    return owner


def test_capability_exists():
    from genesis.canonical_spatial_matter import CanonicalSpatialMatter
    assert callable(CanonicalSpatialMatter.attach)


def test_attachment(factory):
    bundle = factory()
    session, universe = bundle[:2]
    owner = attach(bundle)

    assert getattr(session, OWNER) is owner
    assert getattr(universe, OWNER) is owner
    assert owner.read() is None
    assert "spatial_matter" not in universe.world
    assert attach(bundle, tuple(reversed(LAYOUT))) is owner

    with pytest.raises(ValueError, match="cannot be replaced"):
        attach(bundle, ((A, 1),))


@pytest.mark.parametrize("layout", (
    (),
    ((A, True),),
    ((A, 1), (A, 2)),
))
def test_invalid_layout(factory, layout):
    bundle = factory()

    with pytest.raises((TypeError, ValueError)):
        attach(bundle, layout)

    assert not hasattr(bundle[0], OWNER)
    assert not hasattr(bundle[1], OWNER)


def test_late_attachment(factory):
    bundle = factory()
    advance(bundle, 1)

    with pytest.raises(RuntimeError, match="physical zero"):
        attach(bundle)


def test_idle_advance(factory):
    bundle = factory()
    owner = attach(bundle)

    with pytest.raises(RuntimeError, match="phase"):
        owner._advance()

    assert owner.read() is None


def test_live_timeline(factory, monkeypatch):
    bundle, decay = prepare(factory)
    owner = integrate(bundle, monkeypatch)
    world = bundle[1].world

    advance(bundle, 20)
    assert owner.read() is None
    assert "spatial_matter" not in world

    advance(bundle, 21)
    first = owner.read()

    assert first is world["spatial_matter"]
    assert first.physical_tick == 21
    assert first.population.count_for("free_neutron") == 80

    assert tuple(
        c.population.count_for("free_neutron")
        for c in first.cells
    ) == (20, 40, 20)

    advance(bundle, 31)
    latest = owner.read()

    assert latest is world["spatial_matter"]
    assert latest is not first
    assert latest.physical_tick == 31
    assert latest.matter.decay_record is decay.record
    assert latest.population.count_for("free_neutron") == 40
    assert latest.population.produced_antineutrinos == 40
    assert latest.population.total_nucleons == 1150
    assert latest.population.net_charge_units == 0
    assert first.population.count_for("free_neutron") == 80

    assert tuple(c.address for c in first.cells) == tuple(
        c.address for c in latest.cells
    )
    assert "cosmic_clouds" not in world


def test_without_decay(factory, monkeypatch):
    bundle = factory()
    owner = integrate(bundle, monkeypatch)

    advance(bundle, 21)
    first = owner.read()

    advance(bundle, 31)
    latest = owner.read()

    assert latest.physical_tick == 31
    assert latest.population == first.population
    assert all(a is b for a, b in zip(first.cells, latest.cells))


def test_corrupt_projection(factory, monkeypatch):
    bundle = factory()
    owner = integrate(bundle, monkeypatch)
    advance(bundle, 21)

    with monkeypatch.context() as patch:
        patch.setitem(bundle[1].world, "spatial_matter", object())

        with pytest.raises(RuntimeError, match="projection"):
            owner.read()

    assert owner.read().physical_tick == 21


def test_missing_owner(factory, monkeypatch):
    bundle = factory()
    owner = attach(bundle)

    with monkeypatch.context() as patch:
        patch.delattr(bundle[1], OWNER)

        with pytest.raises(RuntimeError, match="ownership"):
            owner.read()


def test_stale_owner(factory):
    bundle = factory()
    owner = attach(bundle)
    advance(bundle, 1)

    with pytest.raises(RuntimeError, match="clock offset"):
        owner.read()


def test_repeated_advance(factory, monkeypatch):
    bundle = factory()
    owner = attach(bundle)
    observed = []

    def callback(universe, nuclear):
        owner._advance()

        with pytest.raises(RuntimeError, match="one physical tick"):
            owner._advance()

        observed.append(True)

    hook(bundle, monkeypatch, callback)
    advance(bundle, 1)
    assert observed == [True]


def test_charged(factory, monkeypatch):
    bundle, decay = prepare(
        factory, electrons=3,
        batch=NeutralAtomCounts(lithium7=1),
    )
    owner = integrate(bundle, monkeypatch)
    advance(bundle, 31)

    state = owner.read()

    assert state.population.total_nucleons == 1150
    assert state.population.total_atoms == 1
    assert state.population.net_charge_units == 997
    assert state.population.tracked_lepton_number == 3
