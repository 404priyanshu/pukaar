import asyncio

import pytest
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.worker import PipelineWorker
from pipecat.processors.filters.identity_filter import IdentityFilter
from pipecat.workers.runner import WorkerRunner

from time_limit import run_with_limit


async def test_long_call_is_stopped_at_the_limit():
    ended = asyncio.Event()

    async def stop():
        ended.set()

    async with asyncio.timeout(1):
        assert await run_with_limit(ended.wait, stop, 0.01) is True


async def test_short_call_is_not_stopped():
    stopped = False

    async def run():
        await asyncio.sleep(0)

    async def stop():
        nonlocal stopped
        stopped = True

    assert await run_with_limit(run, stop, 0.02) is False
    await asyncio.sleep(0.04)
    assert stopped is False


async def test_timer_is_cleared_when_the_call_fails():
    stopped = False

    async def run():
        raise RuntimeError("call failed")

    async def stop():
        nonlocal stopped
        stopped = True

    with pytest.raises(RuntimeError, match="call failed"):
        await run_with_limit(run, stop, 0.02)
    await asyncio.sleep(0.04)
    assert stopped is False


async def test_limit_ends_a_real_pipeline():
    runner = WorkerRunner(handle_sigint=False)
    await runner.add_workers(PipelineWorker(Pipeline([IdentityFilter()])))

    async with asyncio.timeout(10):
        assert await run_with_limit(runner.run, runner.cancel, 0.5) is True
