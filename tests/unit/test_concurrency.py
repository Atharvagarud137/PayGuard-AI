from threading import Event, Lock

import pytest

from tests.concurrency import run_concurrently


def test_run_concurrently_releases_workers_together_and_preserves_index_order():
    started = []
    started_lock = Lock()

    def worker(index):
        with started_lock:
            started.append(index)
        return index * 10

    results = run_concurrently(
        worker,
        worker_count=4,
        timeout=2,
    )

    assert results == [0, 10, 20, 30]
    assert sorted(started) == [0, 1, 2, 3]


def test_run_concurrently_runs_after_start_callback_after_barrier_release():
    started = [Event(), Event(), Event()]

    def worker(index):
        started[index].set()
        return index

    def verify_workers_started():
        assert all(event.wait(timeout=1) for event in started)

    assert run_concurrently(
        worker,
        worker_count=3,
        timeout=2,
        after_start=verify_workers_started,
    ) == [0, 1, 2]


@pytest.mark.parametrize("worker_count", [0, -1, True, 1.5])
def test_run_concurrently_rejects_invalid_worker_count(worker_count):
    with pytest.raises(ValueError, match="worker_count"):
        run_concurrently(lambda _index: None, worker_count=worker_count)


@pytest.mark.parametrize("timeout", [0, -1, -0.1])
def test_run_concurrently_rejects_non_positive_timeout(timeout):
    with pytest.raises(ValueError, match="timeout"):
        run_concurrently(lambda _index: None, worker_count=1, timeout=timeout)


def test_run_concurrently_propagates_worker_failure():
    def worker(index):
        if index == 1:
            raise RuntimeError("synthetic worker failure")
        return index

    with pytest.raises(RuntimeError, match="synthetic worker failure"):
        run_concurrently(worker, worker_count=2, timeout=2)
