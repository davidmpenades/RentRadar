import ast
import dataclasses
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from apps.photos import rules
from apps.photos.rules import (
    UPLOAD_WINDOW,
    UPLOADS_PER_WINDOW,
    WindowDecision,
    window_decision,
)

START = datetime(2026, 11, 28, 10, 0, tzinfo=UTC)


def at(seconds=0, microseconds=0):
    return START + timedelta(seconds=seconds, microseconds=microseconds)


def test_the_values_are_the_ones_of_the_spec():
    assert UPLOADS_PER_WINDOW == 30
    assert UPLOAD_WINDOW.total_seconds() == 3600


@pytest.mark.parametrize("count", [0, 1, 28, 29])
def test_an_upload_inside_the_quota_is_counted(count):
    decision = window_decision(START, count, at(10))

    assert decision == WindowDecision(START, count + 1, None)


def test_the_upload_that_reaches_the_quota_is_accepted():
    assert window_decision(START, 29, at(10)).count == UPLOADS_PER_WINDOW


def test_the_next_one_is_refused_and_nothing_changes():
    decision = window_decision(START, 30, at(10))

    assert decision.window_start == START
    assert decision.count == 30
    assert decision.wait_seconds == 3590


@pytest.mark.parametrize("seconds", [3599, 3600, 3601])
def test_the_window_ends_exactly_one_hour_after_it_started(seconds):
    decision = window_decision(START, 30, at(seconds))

    if seconds < 3600:
        assert decision == WindowDecision(START, 30, 3600 - seconds)
    else:
        assert decision == WindowDecision(at(seconds), 1, None)


def test_an_expired_window_restarts_whatever_its_count():
    assert window_decision(START, 5, at(4000)) == WindowDecision(at(4000), 1, None)
    assert window_decision(START, 0, at(3600)) == WindowDecision(at(3600), 1, None)


def test_a_window_that_is_still_open_keeps_its_start():
    assert window_decision(START, 3, at(3599)).window_start == START


@pytest.mark.parametrize(
    ("elapsed", "expected"),
    [
        ((0, 0), 3600),
        ((10, 0), 3590),
        ((10, 200_000), 3590),
        ((3598, 0), 2),
        ((3598, 1), 2),
        ((3598, 999_999), 2),
        ((3599, 500_000), 1),
        ((3599, 999_999), 1),
    ],
)
def test_the_wait_is_rounded_up_to_whole_seconds(elapsed, expected):
    decision = window_decision(START, 30, at(*elapsed))

    assert decision.wait_seconds == expected


def test_the_wait_is_never_less_than_one_second():
    for microseconds in (1, 500_000, 999_999):
        decision = window_decision(START, 30, at(3599, microseconds))

        assert decision.wait_seconds >= 1


def test_the_decision_is_an_immutable_value():
    decision = window_decision(START, 0, at(1))

    assert dataclasses.is_dataclass(decision)
    with pytest.raises(dataclasses.FrozenInstanceError):
        decision.count = 99


def test_the_rules_import_neither_django_nor_the_database():
    tree = ast.parse(Path(rules.__file__).read_text())
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported |= {alias.name.split(".")[0] for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            imported.add((node.module or "").split(".")[0])

    assert imported <= {"dataclasses", "datetime", "math"}
