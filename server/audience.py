"""People who listen to a call in the browser."""

import asyncio
import time

# The first two bytes of each piece of sound say who is speaking.
AGENT, OPERATOR = b"\x00\x00", b"\x01\x00"


class Audience:
    """Everyone who listens to one call. Each piece of sound starts with who is speaking."""

    def __init__(self):
        self._queues: set[asyncio.Queue[bytes | None]] = set()
        self.empty_since: float | None = None
        self._closed = False

    def join(self) -> asyncio.Queue[bytes | None]:
        queue: asyncio.Queue[bytes | None] = asyncio.Queue(maxsize=500)
        self._queues.add(queue)
        self.empty_since = None
        if self._closed:
            queue.put_nowait(None)
        return queue

    def leave(self, queue: asyncio.Queue[bytes | None]) -> None:
        self._queues.discard(queue)
        if not self._queues:
            self.empty_since = time.monotonic()

    def hear(self, speaker: bytes, sound: bytes) -> None:
        for queue in self._queues:
            # A listener with a bad connection misses some sound. The call does not wait.
            if not queue.full():
                queue.put_nowait(speaker + sound)

    def close(self) -> None:
        self._closed = True
        for queue in self._queues:
            if queue.full():
                queue.get_nowait()
            queue.put_nowait(None)
