from datetime import UTC, datetime, timedelta

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.users.models import User
from apps.users.services import (
    create_user,
    mark_display_name_decided,
    save_display_name,
)

PASSWORD = "correct horse battery staple"
NOW = datetime(2026, 12, 14, 10, 0, tzinfo=UTC)
LATER = NOW + timedelta(hours=2)


def make_user(email="ana@correo.es"):
    return create_user(email=email, password=PASSWORD)


def stored(user):
    return User.objects.values("display_name", "display_name_decided_at").get(
        pk=user.pk
    )


@pytest.mark.django_db
def test_a_new_account_has_no_alias_and_has_not_decided():
    user = make_user()

    assert stored(user) == {"display_name": "", "display_name_decided_at": None}


@pytest.mark.django_db
def test_saving_stores_the_alias_and_marks_the_decision():
    user = make_user()

    save_display_name(user_id=user.pk, display_name="Ana", clock=lambda: NOW)

    assert stored(user) == {"display_name": "Ana", "display_name_decided_at": NOW}


@pytest.mark.django_db
def test_saving_an_empty_alias_removes_it_and_still_marks_the_decision():
    user = make_user()
    save_display_name(user_id=user.pk, display_name="Ana", clock=lambda: NOW)

    save_display_name(user_id=user.pk, display_name="", clock=lambda: LATER)

    assert stored(user) == {"display_name": "", "display_name_decided_at": NOW}


@pytest.mark.django_db
def test_saving_never_moves_an_earlier_decision():
    user = make_user()
    save_display_name(user_id=user.pk, display_name="Ana", clock=lambda: NOW)

    save_display_name(user_id=user.pk, display_name="Ana López", clock=lambda: LATER)

    assert stored(user) == {"display_name": "Ana López", "display_name_decided_at": NOW}


@pytest.mark.django_db
def test_saving_is_one_update_that_touches_only_the_two_columns():
    user = make_user()

    with CaptureQueriesContext(connection) as queries:
        save_display_name(user_id=user.pk, display_name="Ana", clock=lambda: NOW)

    statements = [q["sql"] for q in queries.captured_queries]
    assert len(statements) == 1
    sql = statements[0]
    assert sql.startswith('UPDATE "users_user" SET')
    assert '"display_name"' in sql and '"display_name_decided_at"' in sql
    for other in ("password", "email", "is_active", "last_login", "is_superuser"):
        assert other not in sql.split(" WHERE ")[0]


@pytest.mark.django_db
def test_saving_only_changes_the_given_account():
    ana = make_user("ana@correo.es")
    luis = make_user("luis@correo.es")

    save_display_name(user_id=ana.pk, display_name="Ana", clock=lambda: NOW)

    assert stored(luis) == {"display_name": "", "display_name_decided_at": None}


@pytest.mark.django_db
@pytest.mark.parametrize("dirty", ["  Ana", "Ana  López", "A", "a@b.es", "Admin"])
def test_saving_a_value_the_rules_did_not_clean_is_a_programming_error(dirty):
    user = make_user()

    with pytest.raises(ValueError, match="display_name_not_clean"):
        save_display_name(user_id=user.pk, display_name=dirty, clock=lambda: NOW)

    assert stored(user) == {"display_name": "", "display_name_decided_at": None}


@pytest.mark.django_db
def test_a_clock_without_a_time_zone_is_refused():
    user = make_user()
    naive = datetime(2026, 12, 14, 10, 0)

    with pytest.raises(ValueError, match="now_not_aware"):
        save_display_name(user_id=user.pk, display_name="Ana", clock=lambda: naive)
    with pytest.raises(ValueError, match="now_not_aware"):
        mark_display_name_decided(user_id=user.pk, clock=lambda: naive)
    with pytest.raises(ValueError, match="now_not_aware"):
        mark_display_name_decided(user_id=user.pk, clock=lambda: 1000.0)

    assert stored(user) == {"display_name": "", "display_name_decided_at": None}


@pytest.mark.django_db
def test_marking_the_decision_keeps_the_alias_and_returns_true_once():
    user = make_user()

    assert mark_display_name_decided(user_id=user.pk, clock=lambda: NOW) is True
    assert mark_display_name_decided(user_id=user.pk, clock=lambda: LATER) is False

    assert stored(user) == {"display_name": "", "display_name_decided_at": NOW}


@pytest.mark.django_db
def test_marking_the_decision_does_not_touch_an_existing_alias():
    user = make_user()
    User.objects.filter(pk=user.pk).update(display_name="Ana")

    mark_display_name_decided(user_id=user.pk, clock=lambda: NOW)

    assert stored(user) == {"display_name": "Ana", "display_name_decided_at": NOW}


@pytest.mark.django_db
def test_registration_still_validates_with_the_new_columns():
    user = make_user()

    user.full_clean(exclude={"password"})
