"""Separate, in-process clock exercise. No link to host.py or a real timer."""
from pathlib import Path
import runpy

BASE = Path(__file__).resolve().parents[1] / "safeguard_prototype.py"
fixture = runpy.run_path(str(BASE))
Original, Access = fixture["SyntheticHost"], fixture["Access"]


class DeadlineHost(Original):
    def raise_signal(self, actor, signal):
        if signal == "synthetic-severe" and actor not in self._contained:
            self._signals.setdefault(actor, self._minute + 5)
            self._contained.add(actor)  # Restrictions apply before the next action.

    def advance_clock(self, minute):
        if minute < self._minute:
            raise ValueError("Clock must advance monotonically")
        self._minute = minute
        for actor, deadline in list(self._signals.items()):
            if minute >= deadline:
                # Confirm at the first observed tick on or after the deadline.
                self._contained.add(actor)
                self._events.append((minute, "contained", actor))
                del self._signals[actor]
