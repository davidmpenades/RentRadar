import pytest
from django.conf import settings
from django.contrib.sessions.backends.db import SessionStore
from django.contrib.sessions.models import Session
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from apps.core.tests.helpers import (
    EACH_MALFORMED_SESSION_VALUE,
    KEY_WITHOUT_ROW,
    raw_cookie_header,
)
from apps.users.models import User

pytestmark = pytest.mark.django_db


@pytest.fixture
def member(db):
    return User.objects.create(email="member@correo.es")


@pytest.fixture
def listed(make_asset):
    asset = make_asset(status="active", title="Taladro de prueba")
    asset.save()
    return asset


def url_of(asset):
    return f"/api/v1/public/assets/{asset.public_id}/"


def sql_of(captured):
    return [query["sql"] for query in captured.captured_queries]


def fetch(asset, **extra):
    with CaptureQueriesContext(connection) as captured:
        response = Client().get(url_of(asset), **extra)
    return response, sql_of(captured)


def valid_session_key(member):
    client = Client()
    client.force_login(member)
    key = client.cookies[settings.SESSION_COOKIE_NAME].value
    # Condición previa: la cookie corresponde a una sesión viva de un usuario activo
    stored = SessionStore(session_key=key)
    assert stored.exists(key)
    assert member.is_active
    return key


def assert_never_authenticates(sql):
    assert not [query for query in sql if "django_session" in query]
    assert not [query for query in sql if "assets_asset" not in query]


def assert_same_as_anonymous(response, baseline):
    assert response.status_code == baseline.status_code == 200
    assert response.content == baseline.content
    assert dict(response.headers) == dict(baseline.headers)
    assert not response.cookies


def test_a_valid_session_is_never_read_and_the_answer_is_the_same(listed, member):
    baseline, _ = fetch(listed)
    key = valid_session_key(member)

    response, sql = fetch(listed, HTTP_COOKIE=raw_cookie_header(sessionid=key))

    assert_same_as_anonymous(response, baseline)
    assert_never_authenticates(sql)


def test_an_expired_session_changes_nothing(listed, member):
    baseline, _ = fetch(listed)
    key = valid_session_key(member)
    Session.objects.filter(session_key=key).update(
        expire_date=timezone.now() - timezone.timedelta(days=1)
    )

    response, sql = fetch(listed, HTTP_COOKIE=raw_cookie_header(sessionid=key))

    assert_same_as_anonymous(response, baseline)
    assert_never_authenticates(sql)


def test_an_unknown_session_key_changes_nothing(listed):
    baseline, _ = fetch(listed)

    response, sql = fetch(
        listed, HTTP_COOKIE=raw_cookie_header(sessionid=KEY_WITHOUT_ROW)
    )

    assert_same_as_anonymous(response, baseline)
    assert_never_authenticates(sql)


@EACH_MALFORMED_SESSION_VALUE
def test_a_malformed_cookie_changes_nothing_and_sets_no_cookie(listed, value):
    baseline, _ = fetch(listed)

    response, sql = fetch(listed, HTTP_COOKIE=raw_cookie_header(sessionid=value))

    assert_same_as_anonymous(response, baseline)
    assert "Set-Cookie" not in response.headers
    assert_never_authenticates(sql)


def test_a_not_found_answer_sets_no_cookie_either(member):
    client = Client()
    client.force_login(member)

    response = client.get(
        "/api/v1/public/assets/" + "0" * 8 + "-0000-4000-8000-" + "0" * 12 + "/"
    )

    assert response.status_code == 404
    assert "Set-Cookie" not in response.headers
    assert not response.cookies
