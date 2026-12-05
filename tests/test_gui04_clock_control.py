import os

from unittest.mock import patch

import pytest

from genesis.day0_gui_clock_control import (
    GuiClockControl,
)

from genesis.day0_live_session import (
    create_day0_live_session,
)

from genesis.day0_dashboard import (
    open_dashboard,
)


class FakeScheduler:

    def __init__(self):

        self.pending = {}
        self.sequence = 0

    def after(self, delay, callback):

        self.sequence += 1

        token = self.sequence

        self.pending[token] = (
            delay,
            callback,
        )

        return token

    def after_cancel(self, token):

        del self.pending[token]

    def run_next(self):

        assert len(self.pending) == 1

        token = next(
            iter(self.pending)
        )

        delay, callback = (
            self.pending.pop(token)
        )

        callback()

        return delay


class FakeSession:

    def __init__(self):

        self.reference_tick = 0
        self.failure = None

        self.attempts = 0
        self.fail_on = None

    def step(self):

        self.attempts += 1

        if self.attempts == self.fail_on:

            self.failure = "INJECTED_TICK_FAILURE"

            raise RuntimeError(
                self.failure
            )

        self.reference_tick += 1


def make_control():

    session = FakeSession()

    scheduler = FakeScheduler()

    updates = []

    states = []

    control = GuiClockControl(
        session=session,
        scheduler=scheduler,
        on_update=lambda: updates.append(
            session.reference_tick
        ),
        on_state=lambda: states.append(
            control.mode
        ),
        clock=lambda: 0.0,
    )

    return (
        control,
        session,
        scheduler,
        updates,
    )


def test_start_pause_and_stale_callback():

    control, session, scheduler, updates = (
        make_control()
    )

    assert control.mode == "paused"

    assert not scheduler.pending

    control.set_rate(10)

    control.start()
    control.start()

    assert len(scheduler.pending) == 1

    assert scheduler.run_next() == 200

    assert session.reference_tick == 2

    assert updates == [2]

    stale = next(
        iter(scheduler.pending.values())
    )[1]

    control.pause()

    assert control.mode == "paused"

    assert not scheduler.pending

    stale()

    assert session.reference_tick == 2

    control.refresh_now()

    assert session.reference_tick == 2


def test_manual_batches_and_cancellation():

    control, session, scheduler, updates = (
        make_control()
    )

    control.batch(1)

    assert session.reference_tick == 1

    assert control.mode == "paused"

    control.batch(1000)

    assert session.reference_tick == 1

    scheduler.run_next()

    assert session.reference_tick == 201

    assert control.remaining == 800

    control.pause()

    assert session.reference_tick == 201

    assert control.remaining == 0

    assert not scheduler.pending

    control.batch(100)

    scheduler.run_next()

    assert session.reference_tick == 301

    assert control.mode == "paused"

    assert not scheduler.pending


def test_rate_and_slice_budget():

    control, session, scheduler, updates = (
        make_control()
    )

    for invalid in (
        0,
        -1,
        11,
        True,
        "100",
    ):

        with pytest.raises(ValueError):

            control.set_rate(invalid)

    control.set_rate(1)

    control.start()

    with pytest.raises(RuntimeError):

        control.set_rate(100)

    assert scheduler.run_next() == 1000

    assert session.reference_tick == 1

    control.pause()

    control.set_rate(1000)

    times = iter((0.0, 1.0))

    control.clock = lambda: next(times)

    control.start()

    scheduler.run_next()

    # The first step is always allowed.
    # The second step exceeds the slice budget.

    assert session.reference_tick == 2

    assert len(scheduler.pending) == 1

    control.pause()


def test_tick_failure_is_fail_stop():

    control, session, scheduler, updates = (
        make_control()
    )

    session.fail_on = 3

    control.batch(100)

    scheduler.run_next()

    assert session.reference_tick == 2

    assert session.attempts == 3

    assert control.mode == "failed"

    assert control.failure == (
        "INJECTED_TICK_FAILURE"
    )

    assert not scheduler.pending

    control.start()
    control.batch(1)

    assert session.attempts == 3


def test_close_cancels_pending_callback():

    control, session, scheduler, updates = (
        make_control()
    )

    control.start()

    stale = next(
        iter(scheduler.pending.values())
    )[1]

    control.close()
    control.close()

    assert control.mode == "closed"

    assert not scheduler.pending

    stale()

    control.start()

    assert session.reference_tick == 0

    assert not scheduler.pending


def test_refresh_failure_stops_control():

    control, session, scheduler, updates = (
        make_control()
    )

    def fail():

        raise RuntimeError(
            "INJECTED_REFRESH_FAILURE"
        )

    control.on_update = fail

    control.start()

    control.refresh_now()

    assert control.mode == "failed"

    assert (
        "INJECTED_REFRESH_FAILURE"
        in control.failure
    )

    assert session.reference_tick == 0

    assert not scheduler.pending


@pytest.mark.skipif(
    os.environ.get(
        "ADAMSHELL_GUI_SMOKE"
    ) != "1",
    reason="Requires interactive desktop",
)
def test_gui04_real_controls():

    import tkinter as tk

    from tkinter import ttk

    session = (
        create_day0_live_session()
    )

    executed = []

    def descendants(widget):

        for child in widget.winfo_children():

            yield child

            yield from descendants(child)

    def inspect_window(
        root,
        *args,
        **kwargs,
    ):

        try:

            root.update_idletasks()
            root.update()

            widgets = tuple(
                descendants(root)
            )

            buttons = {
                widget.cget("text"): widget
                for widget in widgets
                if isinstance(
                    widget,
                    ttk.Button,
                )
            }

            required = {
                "Start",
                "Pauza",
                "Krok +1",
                "Krok +100",
                "Krok +1000",
                "Obnovit stav",
            }

            assert required <= buttons.keys()

            assert buttons["Pauza"].instate(
                ["disabled"]
            )

            assert session.reference_tick == 0

            buttons["Start"].invoke()

            assert buttons["Start"].instate(
                ["disabled"]
            )

            assert buttons["Krok +1"].instate(
                ["disabled"]
            )

            buttons["Pauza"].invoke()

            assert session.reference_tick == 0

            buttons["Krok +1"].invoke()

            assert session.reference_tick == 1

            buttons["Obnovit stav"].invoke()

            assert session.reference_tick == 1

            buttons["Krok +1000"].invoke()

            assert buttons["Pauza"].instate(
                ["!disabled"]
            )

            # Cancel before the scheduled batch.

            buttons["Pauza"].invoke()

            root.update_idletasks()

            assert session.reference_tick == 1

            assert not (
                session.universe
                .physical_universe_started
            )

            assert (
                session.scene
                .eden_garden_conversation
                is None
            )

            executed.append(True)

        finally:

            root.destroy()

    with patch.object(
        tk.Tk,
        "mainloop",
        inspect_window,
    ):

        open_dashboard(
            session.scene,
            session=session,
        )

    assert executed == [True]
