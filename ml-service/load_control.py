"""Keeps the heavy recognition work off the event loop, bounded and measured.

Recognition is CPU-bound (CLIP, FastSAM, SIFT). Running it inside an ``async``
route blocked the whole server for the length of a click (up to ~6 s on hard
ones), including /health. Here it runs on a worker thread instead:

- One click runs at a time per process. The models (FastSAM, the SIFT cache)
  are not guaranteed thread-safe, so more throughput comes from more
  processes (``ML_WORKERS``), not more threads.
- At most ``max_pending`` clicks (running + waiting) are admitted. The next
  ones are refused at once with ``Busy``, so a queue can never grow without
  limit and a player gets "busy, try again" instead of a click that hangs.
- Every click is timed (wait in the queue and run time) for /health and logs.
"""

from __future__ import annotations

import asyncio
import math
import threading
import time
from collections import deque
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import Any


class Busy(Exception):
    """The queue is full; the caller should answer "busy" and let the client retry."""


@dataclass
class GateResult:
    value: Any
    wait_ms: float
    run_ms: float
    # Clicks pending (running + waiting) when this one was admitted, itself included.
    pending: int


def _percentile(sorted_values: list[float], p: float) -> float:
    """Nearest-rank percentile of an already sorted list (0 when empty)."""
    if not sorted_values:
        return 0.0
    rank = max(1, min(len(sorted_values), math.ceil(p / 100 * len(sorted_values))))
    return sorted_values[rank - 1]


class RecognitionGate:
    def __init__(self, max_pending: int = 6, window: int = 200):
        self.max_pending = max(1, max_pending)
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="recognition")
        self._lock = threading.Lock()
        self._pending = 0
        self._served = 0
        self._failed = 0
        self._rejected = 0
        # (wait_ms, run_ms) of the last `window` finished clicks
        self._samples: deque[tuple[float, float]] = deque(maxlen=window)

    @property
    def pending(self) -> int:
        return self._pending

    def _admit(self) -> int | None:
        with self._lock:
            if self._pending >= self.max_pending:
                self._rejected += 1
                return None
            self._pending += 1
            return self._pending

    def _leave(self) -> None:
        with self._lock:
            self._pending -= 1

    async def run(self, fn: Callable[..., Any], *args: Any) -> GateResult:
        """Run ``fn(*args)`` on the worker thread. Raises Busy when the queue is full.

        An exception raised by ``fn`` (e.g. HTTPException 400) propagates as is.
        """
        pending = self._admit()
        if pending is None:
            raise Busy()

        queued_at = time.perf_counter()

        def timed() -> tuple[Any, float, float]:
            started = time.perf_counter()
            try:
                value = fn(*args)
            except BaseException:
                with self._lock:
                    self._failed += 1
                raise
            run_ms = (time.perf_counter() - started) * 1000
            wait_ms = (started - queued_at) * 1000
            with self._lock:
                self._served += 1
                self._samples.append((wait_ms, run_ms))
            return value, wait_ms, run_ms

        future = self._executor.submit(timed)
        # Also fires if the caller goes away (client disconnect): the slot is
        # freed only when the work really ended, or was cancelled before it started.
        future.add_done_callback(lambda _f: self._leave())
        value, wait_ms, run_ms = await asyncio.wrap_future(future)
        return GateResult(value=value, wait_ms=wait_ms, run_ms=run_ms, pending=pending)

    def snapshot(self) -> dict:
        """Load figures for /health (the last clicks only, not since start)."""
        with self._lock:
            samples = list(self._samples)
            counts = {
                "pending": self._pending,
                "served": self._served,
                "failed": self._failed,
                "rejected_busy": self._rejected,
            }
        waits = sorted(w for w, _ in samples)
        runs = sorted(r for _, r in samples)
        return {
            "max_pending": self.max_pending,
            **counts,
            "recent": {
                "clicks": len(samples),
                "run_ms_p50": round(_percentile(runs, 50)),
                "run_ms_p95": round(_percentile(runs, 95)),
                "run_ms_max": round(runs[-1]) if runs else 0,
                "wait_ms_p50": round(_percentile(waits, 50)),
                "wait_ms_p95": round(_percentile(waits, 95)),
                "wait_ms_max": round(waits[-1]) if waits else 0,
            },
        }
