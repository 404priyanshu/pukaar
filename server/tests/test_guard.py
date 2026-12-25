import asyncio

import pytest

from guard import CallGuard


@pytest.fixture
def ended():
    return []


@pytest.fixture
def guard(ended):
    async def end():
        ended.append(True)

    return CallGuard(end, seconds=0.02)


async def test_silence_ends_the_call_once(guard, ended):
    guard.expect_voice()
    await asyncio.sleep(0.05)
    guard.expect_voice()
    guard.fail()
    await asyncio.sleep(0.05)
    assert ended == [True]


async def test_a_reply_in_time_keeps_the_call(guard, ended):
    guard.expect_voice()
    guard.relax()
    await asyncio.sleep(0.05)
    assert ended == []


async def test_a_new_turn_restarts_the_count(guard, ended):
    for _ in range(4):
        guard.expect_voice()
        await asyncio.sleep(0.01)
    guard.close()
    await asyncio.sleep(0.05)
    assert ended == []


async def test_nothing_happens_after_the_call_is_over(guard, ended):
    guard.close()
    guard.expect_voice()
    guard.fail()
    await asyncio.sleep(0.05)
    assert ended == []
