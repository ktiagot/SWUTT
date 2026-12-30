"""RecognitionGate: work off the event loop, bounded queue, busy answer, metrics."""

import asyncio
import threading
import time

import pytest

from load_control import Busy, RecognitionGate


def test_runs_off_the_event_loop_so_other_requests_are_served():
    """While a click runs, the loop keeps answering (the old code blocked /health)."""
    gate = RecognitionGate(max_pending=2)

    async def scenario():
        loop_ticks = 0

        async def ticker():
            nonlocal loop_ticks
            while True:
                await asyncio.sleep(0.01)
                loop_ticks += 1

        task = asyncio.create_task(ticker())
        result = await gate.run(time.sleep, 0.3)
        task.cancel()
        return result, loop_ticks

    result, ticks = asyncio.run(scenario())
    assert ticks >= 10  # the loop ran ~30 times during the 0.3 s of work
    assert result.run_ms >= 290


def test_refuses_with_busy_when_the_queue_is_full():
    gate = RecognitionGate(max_pending=2)
    release = threading.Event()

    async def scenario():
        first = asyncio.create_task(gate.run(release.wait))
        second = asyncio.create_task(gate.run(release.wait))
        await asyncio.sleep(0.05)
        with pytest.raises(Busy):
            await gate.run(release.wait)
        snapshot = gate.snapshot()
        release.set()
        await asyncio.gather(first, second)
        return snapshot

    snapshot = asyncio.run(scenario())
    assert snapshot["pending"] == 2
    assert snapshot["rejected_busy"] == 1
    assert gate.pending == 0  # the slots are freed when the work ends
    assert gate.snapshot()["served"] == 2


def test_one_click_at_a_time_and_queue_wait_is_measured():
    gate = RecognitionGate(max_pending=3)
    running = 0
    peak = 0
    lock = threading.Lock()

    def work():
        nonlocal running, peak
        with lock:
            running += 1
            peak = max(peak, running)
        time.sleep(0.1)
        with lock:
            running -= 1

    async def scenario():
        return await asyncio.gather(*(gate.run(work) for _ in range(3)))

    results = asyncio.run(scenario())
    assert peak == 1  # the models are not shared between threads
    waits = sorted(r.wait_ms for r in results)
    assert waits[0] < 50 and waits[-1] >= 150  # the third one waited for two clicks
    recent = gate.snapshot()["recent"]
    assert recent["clicks"] == 3 and recent["wait_ms_max"] >= 150 and recent["run_ms_p50"] >= 90


def test_errors_propagate_and_free_the_slot():
    gate = RecognitionGate(max_pending=1)

    def boom():
        raise ValueError("bad image")

    async def scenario():
        with pytest.raises(ValueError):
            await gate.run(boom)
        return await gate.run(lambda: "ok")

    assert asyncio.run(scenario()).value == "ok"
    snapshot = gate.snapshot()
    assert snapshot["failed"] == 1 and snapshot["served"] == 1 and snapshot["pending"] == 0
