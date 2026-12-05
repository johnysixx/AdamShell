"""Cooperative GUI control of the existing Day0 scheduler.

All simulation steps run in the Tk event-loop thread.
No independent simulation clock or worker thread is created.
"""

from time import monotonic


class GuiClockControl:

    RATES = (1, 10, 100, 1000)

    SLICE_SECONDS = 0.025

    AUTO_INTERVAL_MS = 200

    BATCH_INTERVAL_MS = 50

    MAX_SLICE_STEPS = 200

    def __init__(
        self,
        *,
        session,
        scheduler,
        on_update,
        on_state,
        clock=monotonic,
    ):

        self.session = session
        self.scheduler = scheduler

        self.on_update = on_update
        self.on_state = on_state

        self.clock = clock

        self.rate = 100

        self.mode = (
            "failed"
            if session.failure is not None
            else "paused"
        )

        self.failure = session.failure

        self.remaining = 0

        self._pending = None
        self._generation = 0

    @property
    def active(self):

        return self.mode in (
            "running",
            "batch",
        )

    def set_rate(self, rate):

        if (
            type(rate) is not int
            or rate not in self.RATES
        ):

            raise ValueError(
                "Unsupported GUI clock rate."
            )

        if self.mode != "paused":

            raise RuntimeError(
                "Pause before changing the rate."
            )

        self.rate = rate

        self.on_state()

    def _cancel(self):

        self._generation += 1

        pending = self._pending

        self._pending = None

        if pending is not None:

            self.scheduler.after_cancel(
                pending
            )

    def _schedule(self, delay):

        if self._pending is not None:

            raise RuntimeError(
                "GUI clock callback already pending."
            )

        generation = self._generation

        def callback():

            if generation != self._generation:
                return

            self._pending = None

            if self.active:

                self._pump()

        self._pending = self.scheduler.after(
            delay,
            callback,
        )

    def _auto_interval(self):

        if self.rate == 1:
            return 1000

        return self.AUTO_INTERVAL_MS

    def _quota(self):

        if self.mode == "batch":

            return min(
                self.remaining,
                self.MAX_SLICE_STEPS,
            )

        if self.rate == 1:
            return 1

        return min(
            self.rate // 5,
            self.MAX_SLICE_STEPS,
        )

    def start(self):

        if self.mode != "paused":
            return

        self.mode = "running"

        self.on_state()

        self._schedule(
            self._auto_interval()
        )

    def pause(self):

        if not self.active:
            return

        self._cancel()

        self.remaining = 0
        self.mode = "paused"

        self.on_state()

    def batch(self, count):

        if (
            type(count) is not int
            or count not in (1, 100, 1000)
        ):

            raise ValueError(
                "Unsupported GUI batch size."
            )

        if self.mode != "paused":
            return

        self.mode = "batch"

        self.remaining = count

        self.on_state()

        if count == 1:

            # Retain synchronous manual single-step
            # behaviour from GUI.03.

            self._pump()

        else:

            self._schedule(1)

    def _fail(self, error):

        self._cancel()

        self.remaining = 0

        self.mode = "failed"

        self.failure = (
            self.session.failure
            or f"{type(error).__name__}: {error}"
        )

        self.on_state()

    def refresh_now(self):

        if self.mode in ("closed", "failed"):
            return

        try:

            self.on_update()

        except Exception as error:

            self._fail(error)

    def _pump(self):

        if not self.active:
            return

        try:

            deadline = (
                self.clock()
                + self.SLICE_SECONDS
            )

            quota = self._quota()

            for index in range(quota):

                if not self.active:
                    break

                if (
                    index > 0
                    and self.clock() >= deadline
                ):
                    break

                # The only operation that advances
                # simulation time.

                self.session.step()

                if self.mode == "batch":

                    self.remaining -= 1

                    if self.remaining == 0:

                        self.mode = "paused"

                        break

            self.on_update()

            if self.mode == "running":

                self._schedule(
                    self._auto_interval()
                )

            elif self.mode == "batch":

                self._schedule(
                    self.BATCH_INTERVAL_MS
                )

        except Exception as error:

            self._fail(error)

    def close(self):

        if self.mode == "closed":
            return

        self._cancel()

        self.remaining = 0

        self.mode = "closed"
