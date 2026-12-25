"""Limits for people who use Pukaar without the passcode, so they cannot use up the credits."""

import json
from collections import defaultdict
from collections.abc import Iterable
from datetime import datetime, timedelta
from pathlib import Path

from calls import Call, now_in_india
from config import (
    DEMO_CALLS_AT_ONCE,
    DEMO_CALLS_PER_DAY,
    PHONE_CALLS_PER_DAY,
    PUBLIC_BRIEFS_PER_DAY,
    PUBLIC_CALLS_AT_ONCE,
    VISITOR_BRIEFS_PER_DAY,
    VISITOR_CALLS_PER_DAY,
    VISITOR_DEMOS_PER_DAY,
)

DAY = timedelta(hours=24)


class LimitReached(Exception):
    """The message is shown to the visitor."""


class DayCount:
    """Counts what happened in the last 24 hours. With a file, the count survives a restart."""

    def __init__(self, file: Path | None = None):
        self._file = file
        self._times: dict[str, list[datetime]] = defaultdict(list)
        if file and file.exists():
            for name, times in json.loads(file.read_text()).items():
                self._times[name] = [datetime.fromisoformat(time) for time in times]
        # Fails when the server starts, not in the middle of a call.
        self._save()

    def count(self, name: str) -> int:
        start = now_in_india() - DAY
        recent = [time for time in self._times.get(name, []) if time > start]
        if recent:
            self._times[name] = recent
        else:
            self._times.pop(name, None)
        return len(recent)

    def add(self, name: str) -> None:
        self._times[name].append(now_in_india())
        for known in list(self._times):
            self.count(known)
        self._save()

    def _save(self) -> None:
        if self._file is None:
            return
        times = {name: [time.isoformat() for time in times] for name, times in self._times.items()}
        new = self._file.with_suffix(".new")
        new.write_text(json.dumps(times))
        new.replace(self._file)


class PublicLimits:
    def __init__(self, calls_per_day: int, file: Path | None = None):
        self._calls_per_day = calls_per_day
        # The file holds only times. Visitors are counted in memory, so no address is saved.
        self._everyone = DayCount(file)
        self._visitors = DayCount()

    @property
    def is_open(self) -> bool:
        return self._calls_per_day > 0

    def calls_left(self, calls: Iterable[Call]) -> int:
        used = self._everyone.count("calls") + len(_held(calls))
        return max(0, self._calls_per_day - used)

    def check_new_call(self, visitor: str, calls: Iterable[Call]) -> None:
        held = _held(calls)
        if not self.calls_left(held):
            raise LimitReached("All of today's public calls are used. Please try again tomorrow.")
        mine = sum(call.visitor == visitor for call in held)
        if self._visitors.count(f"calls {visitor}") + mine >= VISITOR_CALLS_PER_DAY:
            raise LimitReached(
                f"You can set up {VISITOR_CALLS_PER_DAY} calls a day. Please try again tomorrow."
            )

    def check_line_is_free(self, calls: Iterable[Call]) -> None:
        live = sum(
            call.visitor is not None and call.audience is None and call.status == "in_call"
            for call in calls
        )
        if live >= PUBLIC_CALLS_AT_ONCE:
            raise LimitReached("All lines are busy. Please try again in a few minutes.")

    def count_call(self, call: Call) -> None:
        """A call counts once the operator joins, because only then does it cost anything."""
        if call.visitor is None or call.counted:
            return
        call.counted = True
        self._visitors.add(f"calls {call.visitor}")
        self._everyone.add("calls")

    def check_phone_call(self, calls: Iterable[Call]) -> None:
        """Real phone calls cost money, so they have a limit even with the passcode."""
        if any(call.contact and call.status in ("ringing", "in_call") for call in calls):
            raise LimitReached("Another phone call is still running. Please wait for it to end.")
        if self._everyone.count("phone calls") >= PHONE_CALLS_PER_DAY:
            raise LimitReached("All of today's phone calls are used. Please try again tomorrow.")

    def count_phone_call(self) -> None:
        self._everyone.add("phone calls")

    def count_demo(self, visitor: str | None, calls: Iterable[Call]) -> None:
        """The message of each limit ends the live try. The page then plays a recorded call."""
        if self._everyone.count("demos") >= DEMO_CALLS_PER_DAY:
            raise LimitReached("All of today's live demo calls are used.")
        if visitor and self._visitors.count(f"demos {visitor}") >= VISITOR_DEMOS_PER_DAY:
            raise LimitReached("You have watched all of your live demo calls for today.")
        live = sum(call.audience is not None and call.status == "in_call" for call in calls)
        if live >= DEMO_CALLS_AT_ONCE:
            raise LimitReached("Other people are watching live calls right now.")
        if visitor:
            self._visitors.add(f"demos {visitor}")
        self._everyone.add("demos")

    def count_brief(self, visitor: str) -> None:
        name = f"briefs {visitor}"
        if (
            self._everyone.count("briefs") >= PUBLIC_BRIEFS_PER_DAY
            or self._visitors.count(name) >= VISITOR_BRIEFS_PER_DAY
        ):
            raise LimitReached("Too many complaints for one day. Please try again tomorrow.")
        self._visitors.add(name)
        self._everyone.add("briefs")


def _held(calls: Iterable[Call]) -> list[Call]:
    """Public calls that may still be answered. Each one holds a place in the day's limit."""
    return [
        call
        for call in calls
        if call.visitor is not None
        and call.audience is None
        and not call.counted
        and not call.link_expired
    ]
