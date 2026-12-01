from contextlib import suppress
from datetime import UTC, datetime, timedelta

import pytest
from django.db import connection, transaction
from django.test.utils import CaptureQueriesContext

from apps.photos.errors import UploadWindowExceeded
from apps.photos.models import PhotoUploadWindow
from apps.photos.services import count_upload

START = datetime(2026, 11, 28, 10, 0, tzinfo=UTC)


def at(seconds=0):
    return START + timedelta(seconds=seconds)


def window_of(user):
    return PhotoUploadWindow.objects.get(user=user)


def fill_the_quota(user):
    for _ in range(30):
        count_upload(user_id=user.pk, now=START)


def refused(user, now):
    with pytest.raises(UploadWindowExceeded) as caught:
        count_upload(user_id=user.pk, now=now)
    return caught.value


def statements_of(user, now):
    with CaptureQueriesContext(connection) as captured, suppress(UploadWindowExceeded):
        count_upload(user_id=user.pk, now=now)
    return [query["sql"].strip() for query in captured.captured_queries]


def index_of(statements, matches):
    return next(position for position, sql in enumerate(statements) if matches(sql))


def is_the_lock(sql):
    return sql.startswith("SELECT") and sql.endswith("FOR UPDATE")


def is_the_update(sql):
    return sql.startswith('UPDATE "photos_photouploadwindow"')


def test_the_first_upload_opens_a_window(owner):
    count_upload(user_id=owner.pk, now=START)

    window = window_of(owner)
    assert (window.window_start, window.count) == (START, 1)


def test_each_upload_adds_one_inside_the_window(owner):
    for seconds in range(5):
        count_upload(user_id=owner.pk, now=at(seconds))

    window = window_of(owner)
    assert (window.window_start, window.count) == (START, 5)


def test_the_thirtieth_is_accepted_and_the_thirty_first_is_refused(owner):
    fill_the_quota(owner)

    error = refused(owner, at(10))

    assert window_of(owner).count == 30
    assert error.wait_seconds == 3590


def test_the_refusal_changes_nothing_in_the_window(owner):
    fill_the_quota(owner)

    refused(owner, at(10))
    refused(owner, at(20))

    window = window_of(owner)
    assert (window.window_start, window.count) == (START, 30)


def test_a_second_before_the_end_it_is_still_refused(owner):
    fill_the_quota(owner)

    assert refused(owner, at(3599)).wait_seconds == 1


def test_at_the_end_of_the_window_the_next_one_opens_another(owner):
    fill_the_quota(owner)

    count_upload(user_id=owner.pk, now=at(3600))

    window = window_of(owner)
    assert (window.window_start, window.count) == (at(3600), 1)


def test_another_account_is_not_affected(owner, stranger):
    fill_the_quota(owner)
    refused(owner, at(1))

    count_upload(user_id=stranger.pk, now=at(1))

    assert window_of(stranger).count == 1
    assert window_of(owner).count == 30


def test_the_count_survives_a_later_failure_of_the_upload(owner):
    count_upload(user_id=owner.pk, now=START)

    with pytest.raises(RuntimeError), transaction.atomic():
        raise RuntimeError

    assert window_of(owner).count == 1


def test_the_counter_has_its_own_transaction_and_cannot_be_nested(owner):
    with transaction.atomic(), pytest.raises(RuntimeError):
        count_upload(user_id=owner.pk, now=START)

    assert not PhotoUploadWindow.objects.exists()


@pytest.mark.parametrize("now", [datetime(2026, 11, 28, 10, 0), "2026-11-28", None])
def test_the_time_must_be_a_datetime_with_a_time_zone(owner, now):
    with pytest.raises(ValueError, match="now_not_aware"):
        count_upload(user_id=owner.pk, now=now)

    assert not PhotoUploadWindow.objects.exists()


def test_the_refusal_is_raised_outside_any_except(owner):
    fill_the_quota(owner)

    error = refused(owner, at(1))

    assert error.__context__ is None
    assert error.__cause__ is None
    assert isinstance(error.wait_seconds, int)


def test_the_row_is_locked_before_it_is_updated(owner):
    count_upload(user_id=owner.pk, now=START)

    statements = statements_of(owner, at(1))

    savepoint = index_of(statements, lambda sql: sql.startswith("SAVEPOINT"))
    lock = index_of(statements, is_the_lock)
    update = index_of(statements, is_the_update)
    release = index_of(statements, lambda sql: sql.startswith("RELEASE SAVEPOINT"))
    assert savepoint < lock < update < release
    assert '"photos_photouploadwindow"' in statements[lock]


def test_the_first_upload_creates_the_row_before_locking_it(owner):
    statements = statements_of(owner, START)

    insert = index_of(
        statements, lambda sql: sql.startswith('INSERT INTO "photos_photouploadwindow"')
    )
    lock = index_of(statements, is_the_lock)
    update = index_of(statements, is_the_update)
    assert insert < lock < update


def test_a_refusal_locks_the_row_and_writes_nothing(owner):
    fill_the_quota(owner)

    statements = statements_of(owner, at(1))

    assert any(is_the_lock(sql) for sql in statements)
    assert not any(is_the_update(sql) for sql in statements)
