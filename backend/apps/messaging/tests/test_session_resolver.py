from datetime import timedelta

import pytest
from django.contrib.auth import BACKEND_SESSION_KEY, HASH_SESSION_KEY, SESSION_KEY
from django.contrib.sessions.models import Session
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from apps.core.session_store import SessionStore
from apps.messaging.realtime.session import session_user_id

pytestmark = pytest.mark.django_db


def session_key_of(user):
    client = Client()
    client.force_login(user)
    return client.session.session_key


def test_a_live_session_gives_its_account(interested):
    assert session_user_id(session_key_of(interested)) == interested.pk


def test_the_answer_is_an_integer_that_names_the_group(interested):
    assert isinstance(session_user_id(session_key_of(interested)), int)


def test_an_unknown_session_gives_nothing():
    assert session_user_id("a" * 32) is None


def test_an_expired_session_gives_nothing(interested):
    key = session_key_of(interested)
    Session.objects.filter(session_key=key).update(
        expire_date=timezone.now() - timedelta(seconds=1)
    )

    assert session_user_id(key) is None


def test_an_inactive_account_gives_nothing(interested):
    key = session_key_of(interested)
    interested.is_active = False
    interested.save()

    assert session_user_id(key) is None


def test_a_changed_password_gives_nothing_and_leaves_the_session_alone(interested):
    key = session_key_of(interested)
    interested.set_password("another-password-9")
    interested.save()

    assert session_user_id(key) is None
    # La comprobación de Django cerraría la sesión: esta no escribe nada
    assert Session.objects.filter(session_key=key).exists()


def stored_session(**values):
    store = SessionStore()
    for name, value in values.items():
        store[name] = value
    store.save()
    return store.session_key


def test_a_session_of_an_unknown_backend_gives_nothing(interested):
    key = stored_session(
        **{
            SESSION_KEY: str(interested.pk),
            BACKEND_SESSION_KEY: "django.contrib.auth.backends.ModelBackend",
            HASH_SESSION_KEY: interested.get_session_auth_hash(),
        }
    )

    assert session_user_id(key) is None


def test_a_session_without_a_hash_gives_nothing(interested):
    key = stored_session(
        **{
            SESSION_KEY: str(interested.pk),
            BACKEND_SESSION_KEY: "apps.users.backends.EmailPasswordBackend",
        }
    )

    assert session_user_id(key) is None


def test_a_session_of_a_missing_account_gives_nothing(interested):
    key = stored_session(
        **{
            SESSION_KEY: "999999999",
            BACKEND_SESSION_KEY: "apps.users.backends.EmailPasswordBackend",
            HASH_SESSION_KEY: "x",
        }
    )

    assert session_user_id(key) is None


@pytest.mark.parametrize(
    "key",
    [None, "", "short", "A" * 32, "a" * 33, "a" * 31 + "'", "a" * 31 + "\x00", 5],
)
def test_a_malformed_key_gives_nothing_without_queries(key):
    with CaptureQueriesContext(connection) as captured:
        assert session_user_id(key) is None

    assert len(captured) == 0


def test_the_resolver_only_reads(interested):
    live = session_key_of(interested)
    interested.set_password("another-password-9")
    interested.save()

    with CaptureQueriesContext(connection) as captured:
        # Una sesión con el hash cambiado es el caso en que Django escribiría
        session_user_id(live)
        session_user_id("a" * 32)

    statements = [query["sql"].lstrip().split(None, 1)[0].upper() for query in captured]
    assert statements
    assert set(statements) == {"SELECT"}
