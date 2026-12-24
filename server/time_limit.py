"""A hard limit on how long a call can last."""

import asyncio
from collections.abc import Awaitable, Callable


async def run_with_limit(
    run: Callable[[], Awaitable[None]],
    stop: Callable[[], Awaitable[None]],
    seconds: float,
) -> bool:
    """Run a call and stop it once the limit is reached.

    Returns True if the limit ended the call.
    """
    reached = False

    async def stop_at_limit() -> None:
        nonlocal reached
        await asyncio.sleep(seconds)
        reached = True
        await stop()

    timer = asyncio.create_task(stop_at_limit())
    try:
        await run()
    finally:
        timer.cancel()
    return reached
