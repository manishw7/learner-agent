"""Coordination between interactive tutoring and background indexing.

Document indexing runs in a background thread and calls the same local model
server as tutoring. While a teaching turn is active, indexing waits between
batches (bounded) so interactive replies are not stuck behind a long ingest.

This is deliberately a soft priority, not a scheduler: it never deadlocks,
never blocks a request on a background job, and gives up waiting so indexing
still makes progress.
"""
from __future__ import annotations

import threading
import time
from contextlib import contextmanager

_lock = threading.Lock()
_active = 0


@contextmanager
def tutoring():
    global _active
    with _lock:
        _active += 1
    try:
        yield
    finally:
        with _lock:
            _active -= 1


def tutoring_active() -> bool:
    with _lock:
        return _active > 0


def wait_for_quiet(max_wait: float = 5.0, poll: float = 0.25) -> float:
    """Wait until no tutoring turn is active, at most max_wait seconds."""
    started = time.monotonic()
    while tutoring_active() and time.monotonic() - started < max_wait:
        time.sleep(poll)
    return round(time.monotonic() - started, 3)
