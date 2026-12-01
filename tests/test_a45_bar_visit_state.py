"""A45.3: individual visits and time accounting."""

from dataclasses import (
    FrozenInstanceError,
    replace,
)

from fractions import Fraction

import pytest

from core.entity.entity import Entity

from meeting_place.bar_clock import BarClock

from meeting_place.bar_visit_state import (
    BarGuestOrigin,
    BarTimeConversion,
    BarVisitRegistry,
    BarVisitStatus,
    SourceTimeCoordinate,
)


def coordinate(
    layer=BarGuestOrigin.ROOT,
    tick=100,
    universe_id="source_alpha",
):
    return SourceTimeCoordinate(
        universe_id=universe_id,
        layer=layer,
        local_tick=tick,
    )


def open_guest(
    registry,
    guest,
    origin=BarGuestOrigin.ROOT,
    source=None,
    arrival=22,
    conversion=1,
):
    if source is None:
        source = coordinate(origin)

    return registry.open_visit(
        guest,
        origin=origin,
        source_entry=source,
        bar_entry_tick=arrival,
        conversion=BarTimeConversion(
            conversion
        ),
    )


def test_01_three_canonical_tariffs():

    assert BarGuestOrigin.IDEA.tariff == 1
    assert BarGuestOrigin.ROOT.tariff == 2
    assert BarGuestOrigin.PHYSICAL.tariff == 1000

    registry = BarVisitRegistry()

    guests = tuple(
        Entity("same_guest")
        for _ in range(3)
    )

    results = []

    for guest, origin in zip(
        guests,
        (
            BarGuestOrigin.IDEA,
            BarGuestOrigin.ROOT,
            BarGuestOrigin.PHYSICAL,
        ),
    ):
        visit = open_guest(
            registry,
            guest,
            origin=origin,
        )

        settled = registry.settle_visit(
            guest,
            visit.visit_id,
            26,
        )

        results.append(
            settled.settlement.time_cost
        )

    assert results == [4, 8, 4000]


def test_02_equal_names_do_not_combine_accounts():

    registry = BarVisitRegistry()

    first = Entity("serpent")
    second = Entity("serpent")

    a = open_guest(
        registry,
        first,
        arrival=22,
    )

    b = open_guest(
        registry,
        second,
        arrival=24,
    )

    assert a.guest_id != b.guest_id
    assert a.visit_id != b.visit_id

    assert registry.current_visit(first) is a
    assert registry.current_visit(second) is b

    settled_a = registry.settle_visit(
        first, a.visit_id, 26
    )

    settled_b = registry.settle_visit(
        second, b.visit_id, 26
    )

    assert settled_a.settlement.time_cost == 8
    assert settled_b.settlement.time_cost == 4


def test_03_origin_does_not_replace_source_world():

    registry = BarVisitRegistry()

    guest = Entity("traveller")

    visit = open_guest(
        registry,
        guest,
        origin=BarGuestOrigin.IDEA,
        source=coordinate(
            BarGuestOrigin.PHYSICAL,
            tick=9000,
            universe_id="physical_beta",
        ),
    )

    settled = registry.settle_visit(
        guest,
        visit.visit_id,
        26,
    )

    target = settled.settlement.return_coordinate

    assert settled.tariff == 1
    assert target.universe_id == "physical_beta"

    assert target.layer is (
        BarGuestOrigin.PHYSICAL
    )

    assert target.local_tick == 9004


def test_04_duplicate_open_does_not_reset_arrival():

    registry = BarVisitRegistry()
    guest = Entity("guest")

    first = open_guest(registry, guest)
    repeated = open_guest(registry, guest)

    assert repeated is first
    assert registry.visits == (first,)

    with pytest.raises(
        RuntimeError,
        match="unfinished visit",
    ):
        open_guest(
            registry,
            guest,
            arrival=25,
        )

    assert registry.current_visit(guest) is first

    assert first.elapsed_at(26) == 4


def test_05_actual_bar_clock_crosses_midnight():

    registry = BarVisitRegistry()
    guest = Entity("guest")
    clock = BarClock()

    for _ in range(22):
        clock.tick()

    assert clock.time_text == "22:00"

    visit = open_guest(
        registry,
        guest,
        arrival=clock.tick_count,
    )

    for _ in range(4):
        clock.tick()

    assert clock.time_text == "02:00"
    assert visit.elapsed_at(clock.tick_count) == 4

    for _ in range(24):
        clock.tick()

    assert clock.time_text == "02:00"
    assert visit.elapsed_at(clock.tick_count) == 28

    settled = registry.settle_visit(
        guest,
        visit.visit_id,
        clock.tick_count,
    )

    assert settled.settlement.time_cost == 56


def test_06_exact_explicit_conversion():

    registry = BarVisitRegistry()
    guest = Entity("fractional")

    visit = open_guest(
        registry,
        guest,
        arrival=10,
        conversion=Fraction(1, 3),
    )

    settled = registry.settle_visit(
        guest,
        visit.visit_id,
        11,
    )

    bill = settled.settlement

    assert bill.base_local_cost == Fraction(1, 3)
    assert bill.time_cost == Fraction(2, 3)

    assert bill.return_coordinate.local_tick == (
        Fraction(302, 3)
    )


def test_07_zero_duration_has_zero_cost():

    registry = BarVisitRegistry()
    guest = Entity("instant")

    visit = open_guest(
        registry,
        guest,
        origin=BarGuestOrigin.PHYSICAL,
    )

    settled = registry.settle_visit(
        guest,
        visit.visit_id,
        22,
    )

    assert settled.settlement.time_cost == 0

    assert (
        settled.settlement.return_coordinate
        == visit.source_entry
    )


def test_08_invalid_coordinates_and_conversion_rejected():

    for invalid in (
        True, 1.0, "1", None
    ):
        with pytest.raises(TypeError):
            BarTimeConversion(invalid)

        with pytest.raises(TypeError):
            coordinate(tick=invalid)

    for invalid in (-1, 0):
        with pytest.raises(ValueError):
            BarTimeConversion(invalid)

    with pytest.raises(ValueError):
        coordinate(tick=-1)

    with pytest.raises(ValueError):
        coordinate(universe_id=" ")

    with pytest.raises(TypeError):
        coordinate(layer="root_universe")

    registry = BarVisitRegistry()
    guest = Entity("invalid")

    with pytest.raises(TypeError):
        registry.open_visit(
            guest,
            origin=BarGuestOrigin.ROOT,
            source_entry=coordinate(),
            bar_entry_tick=22,
            conversion=None,
        )

    assert registry.visits == ()


def test_09_failed_settlement_preserves_open_visit():

    registry = BarVisitRegistry()
    guest = Entity("guest")

    visit = open_guest(
        registry,
        guest,
    )

    for invalid in (21, -1):
        with pytest.raises(ValueError):
            registry.settle_visit(
                guest,
                visit.visit_id,
                invalid,
            )

        assert registry.current_visit(guest) is visit

    with pytest.raises(TypeError):
        registry.settle_visit(
            guest,
            visit.visit_id,
            True,
        )

    assert visit.status is BarVisitStatus.OPEN

    settled = registry.settle_visit(
        guest,
        visit.visit_id,
        26,
    )

    assert settled.status is BarVisitStatus.SETTLED


def test_10_settlement_is_immutable_and_idempotent():

    registry = BarVisitRegistry()
    guest = Entity("guest")

    original = open_guest(
        registry,
        guest,
    )

    settled = registry.settle_visit(
        guest,
        original.visit_id,
        26,
    )

    assert original.status is BarVisitStatus.OPEN
    assert original.settlement is None

    assert settled.status is BarVisitStatus.SETTLED

    assert settled.elapsed_at(100) == 4

    assert registry.settle_visit(
        guest,
        original.visit_id,
        26,
    ) is settled

    with pytest.raises(RuntimeError):
        registry.settle_visit(
            guest,
            original.visit_id,
            27,
        )

    with pytest.raises(FrozenInstanceError):
        settled.bar_entry_tick = 0

    with pytest.raises(FrozenInstanceError):
        settled.settlement.bar_departure_tick = 100

    assert registry.current_visit(guest) is settled


def test_11_return_requires_exact_settled_coordinate():

    registry = BarVisitRegistry()
    guest = Entity("returning")

    visit = open_guest(
        registry,
        guest,
    )

    with pytest.raises(RuntimeError):
        registry.record_return(
            guest,
            visit.visit_id,
            coordinate(),
        )

    settled = registry.settle_visit(
        guest,
        visit.visit_id,
        26,
    )

    target = settled.settlement.return_coordinate

    for wrong in (
        replace(
            target,
            universe_id="other_universe",
        ),
        replace(
            target,
            local_tick=target.local_tick + 1,
        ),
        replace(
            target,
            layer=BarGuestOrigin.IDEA,
        ),
    ):
        with pytest.raises(ValueError):
            registry.record_return(
                guest,
                visit.visit_id,
                wrong,
            )

        assert registry.current_visit(guest) is settled

    returned = registry.record_return(
        guest,
        visit.visit_id,
        target,
    )

    assert returned.status is BarVisitStatus.RETURNED
    assert registry.current_visit(guest) is None

    assert registry.record_return(
        guest,
        visit.visit_id,
        target,
    ) is returned


def test_12_new_visit_has_new_id_and_same_guest_id():

    registry = BarVisitRegistry()
    guest = Entity("returning")

    first = open_guest(
        registry,
        guest,
    )

    settled = registry.settle_visit(
        guest,
        first.visit_id,
        26,
    )

    target = settled.settlement.return_coordinate

    with pytest.raises(RuntimeError):
        open_guest(
            registry,
            guest,
            arrival=26,
        )

    returned = registry.record_return(
        guest,
        first.visit_id,
        target,
    )

    with pytest.raises(ValueError):
        open_guest(
            registry,
            guest,
            source=target,
            arrival=25,
        )

    second = open_guest(
        registry,
        guest,
        source=target,
        arrival=30,
    )

    assert first.guest_id == second.guest_id
    assert first.visit_id != second.visit_id

    assert registry.visits_for(guest) == (
        returned,
        second,
    )

    assert second.status is BarVisitStatus.OPEN


def test_13_wrong_guest_and_stale_visit_cannot_charge():

    registry = BarVisitRegistry()

    first_guest = Entity("same")
    second_guest = Entity("same")

    first = open_guest(
        registry,
        first_guest,
    )

    second = open_guest(
        registry,
        second_guest,
    )

    with pytest.raises(KeyError):
        registry.settle_visit(
            second_guest,
            first.visit_id,
            26,
        )

    assert registry.current_visit(first_guest) is first
    assert registry.current_visit(second_guest) is second

    settled = registry.settle_visit(
        first_guest,
        first.visit_id,
        26,
    )

    returned = registry.record_return(
        first_guest,
        first.visit_id,
        settled.settlement.return_coordinate,
    )

    later = open_guest(
        registry,
        first_guest,
        arrival=30,
    )

    with pytest.raises(RuntimeError):
        registry.settle_visit(
            first_guest,
            first.visit_id,
            34,
        )

    assert registry.current_visit(first_guest) is later

    assert returned.settlement.time_cost == 8


def test_14_accounting_never_mutates_guest_or_clock():

    registry = BarVisitRegistry()
    guest = Entity("unchanged")
    clock = BarClock()

    before_age = guest.age
    before_energy = guest.energy
    before_tick = clock.tick_count

    first = open_guest(
        registry,
        guest,
        arrival=before_tick,
    )

    for _ in range(4):
        clock.tick()

    before_settlement = clock.tick_count

    settled = registry.settle_visit(
        guest,
        first.visit_id,
        before_settlement,
    )

    registry.record_return(
        guest,
        first.visit_id,
        settled.settlement.return_coordinate,
    )

    assert clock.tick_count == before_settlement
    assert guest.age == before_age
    assert guest.energy == before_energy
    assert guest.active

    assert not hasattr(
        guest,
        "current_layer",
    )
