"""Deterministic helpers for bounded, barrier-controlled test concurrency."""

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, BrokenBarrierError
from typing import TypeVar

T = TypeVar("T")


def run_concurrently(
        worker: Callable[[int], T],
        *,
        worker_count: int,
        timeout: float = 10.0,
        after_start: Callable[[], None] | None = None,
) -> list[T]:
    """Run indexed workers from one barrier with bounded synchronization.

    Each worker receives a stable zero-based index. The caller joins the same
    barrier, so no worker enters its operation until every worker is ready.
    The optional callback runs on the caller thread after the shared start
    gate opens and can coordinate staged race scenarios with Events.
    """
    if not isinstance(worker_count, int) or isinstance(worker_count, bool):
        raise ValueError("worker_count must be a positive integer.")
    if worker_count < 1:
        raise ValueError("worker_count must be a positive integer.")
    if timeout <= 0:
        raise ValueError("timeout must be greater than zero.")

    start_gate = Barrier(worker_count + 1)

    def invoke(index: int) -> T:
        try:
            start_gate.wait(timeout=timeout)
        except BrokenBarrierError as exc:
            raise TimeoutError(
                "Concurrent workers did not reach the start barrier in time."
            ) from exc
        return worker(index)

    executor = ThreadPoolExecutor(max_workers=worker_count)
    futures = [
        executor.submit(invoke, index)
        for index in range(worker_count)
    ]

    try:
        try:
            start_gate.wait(timeout=timeout)
        except BrokenBarrierError as exc:
            raise TimeoutError(
                "Concurrent workers did not reach the start barrier in time."
            ) from exc

        if after_start is not None:
            after_start()

        return [future.result(timeout=timeout) for future in futures]
    except BaseException:
        start_gate.abort()
        for future in futures:
            future.cancel()
        raise
    finally:
        executor.shutdown(wait=True, cancel_futures=True)
