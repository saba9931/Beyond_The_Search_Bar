"""The scheduler loop: once a minute, claim due pulses and hand them to the job runner.

Runs as a daemon thread inside the API process (no new service). Several API instances can
run it at once: claiming is atomic (src/automation/schedule.py). A failing tick is logged and
the loop carries on.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable

from src.automation.schedule import DueSchedule, claim_due
from src.db import get_conn

logger = logging.getLogger(__name__)

TICK_SECONDS = 60


class Scheduler:
    def __init__(self, start_pulse: Callable[[DueSchedule], None],
                 tick_seconds: float = TICK_SECONDS) -> None:  # fmt: skip
        self._start_pulse = start_pulse
        self._tick = tick_seconds
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def tick(self) -> int:
        """Claim and start every due pulse. Returns how many were started."""
        with get_conn() as conn:  # unscoped: schedules of every workspace
            due = claim_due(conn)
        for d in due:
            try:
                self._start_pulse(d)
            except Exception:
                logger.exception("Could not start pulse for schedule %s", d.schedule_id)
        return len(due)

    def _loop(self) -> None:
        logger.info("Pulse scheduler started (every %ss)", self._tick)
        while not self._stop.wait(self._tick):
            try:
                self.tick()
            except Exception:
                logger.exception("Scheduler tick failed")

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, name="pulse-scheduler", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=5)
