import time

from app.services import activity


def test_no_wait_when_idle():
    started = time.monotonic()
    waited = activity.wait_for_quiet(max_wait=1.0)
    assert waited < 0.2
    assert time.monotonic() - started < 0.5


def test_tutoring_marks_activity_and_bounds_the_wait():
    assert activity.tutoring_active() is False
    with activity.tutoring():
        assert activity.tutoring_active() is True
        started = time.monotonic()
        waited = activity.wait_for_quiet(max_wait=0.4, poll=0.1)
        elapsed = time.monotonic() - started
        assert waited >= 0.35
        assert elapsed < 2.0
    assert activity.tutoring_active() is False
