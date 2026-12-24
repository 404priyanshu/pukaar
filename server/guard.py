"""Ends a call when the agent can no longer hear, think or speak."""

import asyncio
from collections.abc import Awaitable, Callable


class CallGuard:
    """Runs `end` once, if the agent stays silent when it should speak."""

    def __init__(self, end: Callable[[], Awaitable[None]], seconds: float):
        self._end = end
        self._seconds = seconds
        self._timer: asyncio.Task | None = None
        self._ending: asyncio.Task | None = None
        self._closed = False

    def expect_voice(self) -> None:
        """The agent should speak now. Start counting."""
        self.relax()
        if not self._ending and not self._closed:
            self._timer = asyncio.create_task(self._wait())

    def relax(self) -> None:
        """The agent spoke, or it is the operator's turn."""
        if self._timer:
            self._timer.cancel()
            self._timer = None

    def fail(self) -> None:
        """Something is broken for good. Do not wait."""
        self.relax()
        if not self._ending and not self._closed:
            self._ending = asyncio.create_task(self._end())

    def close(self) -> None:
        """The call is over. Nothing can end it again."""
        self._closed = True
        self.relax()
        if self._ending:
            self._ending.cancel()

    async def _wait(self) -> None:
        await asyncio.sleep(self._seconds)
        self._timer = None
        self.fail()
