import pytest

from test_g03_automatic_recombination import factory, advance
from test_g03_automatic_neutron_decay import prepare
from test_g04_canonical_spatial_matter import LAYOUT

from genesis.day0_live_session import Day0LiveSession
from universe.primordial_charge_balance import NeutralAtomCounts

OWNER = "_g04_canonical_spatial_matter"
MODE = "_g04_automatic_spatial_matter"


def enable(bundle, layout=LAYOUT):
    return bundle[0].enable_automatic_spatial_matter(layout=layout)


def test_capability_exists():
    assert callable(Day0LiveSession.enable_automatic_spatial_matter)


def test_opt_in_only(factory):
    bundle = factory()
    advance(bundle, 21)

    assert bundle[0].automatic_spatial_matter is None
    assert "spatial_matter" not in bundle[1].world


def test_idempotent(factory):
    bundle = factory()
    session, universe = bundle[:2]
    owner = enable(bundle)

    assert session.automatic_spatial_matter is owner
    assert getattr(universe, MODE) is owner
    assert getattr(session, OWNER) is owner
    assert enable(bundle, tuple(reversed(LAYOUT))) is owner

    with pytest.raises(ValueError):
        enable(bundle, (((0, 0, 0), 1),))


def test_automatic_timeline(factory):
    bundle, decay = prepare(factory)
    owner = enable(bundle)
    universe = bundle[1]

    advance(bundle, 20)
    assert owner.read() is None

    advance(bundle, 21)
    first = owner.read()

    assert first is universe.world["spatial_matter"]
    assert first.population.total_atoms == 135
    assert first.population.count_for("free_neutron") == 80

    advance(bundle, 31)
    latest = owner.read()

    assert latest is universe.world["spatial_matter"]
    assert latest.physical_tick == 31
    assert latest.matter.decay_record is decay.record
    assert latest.population.count_for("free_neutron") == 40
    assert latest.population.produced_antineutrinos == 40
    assert latest.population.total_nucleons == 1150
    assert first.population.count_for("free_neutron") == 80
    assert "cosmic_clouds" not in universe.world


def test_without_decay(factory):
    bundle = factory()
    owner = enable(bundle)

    advance(bundle, 21)
    first = owner.read()

    advance(bundle, 31)
    latest = owner.read()

    assert latest.physical_tick == 31
    assert first.population == latest.population
    assert all(a is b for a, b in zip(first.cells, latest.cells))


def test_charged(factory):
    bundle, decay = prepare(
        factory, electrons=3,
        batch=NeutralAtomCounts(lithium7=1),
    )
    owner = enable(bundle)
    advance(bundle, 31)

    state = owner.read()

    assert state.population.total_nucleons == 1150
    assert state.population.total_atoms == 1
    assert state.population.net_charge_units == 997
    assert state.population.tracked_lepton_number == 3


def test_late_attachment(factory):
    bundle = factory()
    advance(bundle, 1)

    with pytest.raises(RuntimeError, match="physical zero"):
        enable(bundle)

    assert bundle[0].automatic_spatial_matter is None


def test_orphan_projection(factory, monkeypatch):
    bundle = factory()
    session, universe = bundle[:2]
    reference = session.reference_tick

    monkeypatch.setitem(universe.world, "spatial_matter", object())

    with pytest.raises(RuntimeError, match="spatial projection"):
        session.step()

    assert session.reference_tick == reference
    assert session.failure is not None


@pytest.mark.parametrize("target, attribute", (
    (0, MODE),
    (1, MODE),
    (1, OWNER),
))
def test_lost_binding(factory, monkeypatch, target, attribute):
    bundle = factory()
    enable(bundle)

    session = bundle[0]
    reference = session.reference_tick

    monkeypatch.delattr(bundle[target], attribute)

    with pytest.raises(RuntimeError, match="ownership"):
        session.step()

    assert session.reference_tick == reference
    assert session.failure is not None


def test_stale_clock(factory, monkeypatch):
    bundle = factory()
    owner = enable(bundle)

    session = bundle[0]
    reference = session.reference_tick

    monkeypatch.setattr(owner, "_last_tick", -1)

    with pytest.raises(RuntimeError, match="clock offset"):
        session.step()

    assert session.reference_tick == reference
    assert session.failure is not None


def test_failed_spatial_phase(factory, monkeypatch):
    bundle, decay = prepare(factory)
    owner = enable(bundle)

    session, universe = bundle[:2]

    advance(bundle, 21)
    prior = owner.read()
    reference = session.reference_tick

    def fail(self):
        raise RuntimeError("Injected spatial failure.")

    monkeypatch.setattr(type(owner), "_advance", fail)

    with pytest.raises(RuntimeError, match="Injected spatial"):
        session.step()

    assert session.failure is not None
    assert session.reference_tick == reference + 1
    assert universe.physics["time"].tick == 22
    assert universe.world["spatial_matter"] is prior
    assert owner._state is prior
    assert owner._last_tick == 21
    assert not session._stepping

    with pytest.raises(RuntimeError):
        owner.read()

    with pytest.raises(RuntimeError, match="stopped"):
        session.step()
