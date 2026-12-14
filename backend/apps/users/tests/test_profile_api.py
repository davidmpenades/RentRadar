import json

import pytest
from django.conf import settings as django_settings
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext

from apps.users.models import User
from apps.users.tests.helpers import assert_throttled

pytestmark = pytest.mark.django_db

URL = "/api/v1/me/profile/"
SKIP_URL = "/api/v1/me/profile/skip/"
JSON = "application/json"
TOKEN = "a1B2c3D4" * 4
CSRF_COOKIE = django_settings.CSRF_COOKIE_NAME
NOT_AUTHENTICATED = {"code": "not_authenticated"}


def account(email="ana@correo.es", **fields):
    return User.objects.create(email=email, **fields)


def session_client(user=None, *, token=TOKEN):
    client = Client(enforce_csrf_checks=True)
    if user is not None:
        client.force_login(user)
    if token is not None:
        client.cookies[CSRF_COOKIE] = token
    return client


def csrf_headers(token=TOKEN):
    return {} if token is None else {"X-CSRFToken": token}


def put(client, body, *, token=TOKEN, raw=None, content_type=JSON, **extra):
    data = raw if raw is not None else json.dumps(body)
    return client.put(
        URL, data, content_type=content_type, headers=csrf_headers(token), **extra
    )


def put_name(client, value, **extra):
    return put(client, {"display_name": value}, **extra)


def stored(user):
    return User.objects.values("display_name", "display_name_decided_at").get(
        pk=user.pk
    )


def assert_private(response):
    assert response["Cache-Control"] == "no-store"
    assert "Cookie" in response["Vary"]


# --- lectura ---------------------------------------------------------------


def test_reading_returns_the_own_alias_or_an_empty_one():
    user = account()
    client = session_client(user)

    empty = client.get(URL)
    User.objects.filter(pk=user.pk).update(display_name="Ana")
    named = client.get(URL)

    assert empty.status_code == 200 and empty.json() == {"display_name": ""}
    assert named.json() == {"display_name": "Ana"}
    assert_private(empty)
    assert_private(named)


def test_reading_costs_no_query_beyond_the_session(django_assert_num_queries):
    user = account()
    client = session_client(user)
    client.get(URL)

    # Sesión y cuenta; el perfil sale de la cuenta ya cargada
    with django_assert_num_queries(2):
        assert client.get(URL).status_code == 200


def test_reading_never_returns_the_email_or_other_fields():
    user = account(display_name="Ana")

    body = session_client(user).get(URL).json()

    assert list(body) == ["display_name"]


def test_a_visitor_cannot_read_and_gets_the_same_401_with_or_without_token():
    for client in (session_client(), session_client(token=None)):
        response = client.get(URL)
        assert response.status_code == 401
        assert response.json() == NOT_AUTHENTICATED
        assert response["WWW-Authenticate"] == "Session"
        assert_private(response)


def test_an_inactive_account_with_a_session_gets_a_401():
    user = account()
    client = session_client(user)
    User.objects.filter(pk=user.pk).update(is_active=False)

    response = client.get(URL)

    assert response.status_code == 401
    assert response.json() == NOT_AUTHENTICATED


def test_the_profile_serves_only_the_documented_methods():
    client = session_client(account())

    for method in ("post", "patch", "delete"):
        response = getattr(client, method)(URL, headers=csrf_headers())
        assert response.status_code == 405
        assert response.json() == {"code": "method_not_allowed"}
        assert_private(response)
    assert client.head(URL).status_code == 200


# --- guardado --------------------------------------------------------------


def test_saving_returns_the_normalized_value_and_reading_gives_it_back():
    user = account()
    client = session_client(user)

    response = put_name(client, "  Ana   López ")

    assert response.status_code == 200
    assert response.json() == {"display_name": "Ana López"}
    assert client.get(URL).json() == {"display_name": "Ana López"}
    assert stored(user)["display_name"] == "Ana López"
    assert stored(user)["display_name_decided_at"] is not None
    assert_private(response)


@pytest.mark.parametrize("empty", ["", "     "])
def test_saving_an_empty_field_removes_the_alias(empty):
    user = account(display_name="Ana")
    client = session_client(user)

    response = put_name(client, empty)

    assert response.status_code == 200
    assert response.json() == {"display_name": ""}
    assert stored(user)["display_name"] == ""
    assert stored(user)["display_name_decided_at"] is not None


def test_saving_changes_only_the_account_of_the_session():
    ana = account("ana@correo.es", display_name="Ana")
    luis = account("luis@correo.es", display_name="Luis")

    put_name(session_client(ana), "Ana Maria")

    assert stored(luis)["display_name"] == "Luis"
    assert stored(ana)["display_name"] == "Ana Maria"


def test_a_body_cannot_name_another_account():
    ana = account("ana@correo.es")
    luis = account("luis@correo.es")
    client = session_client(ana)

    for key in ("user_id", "id", "email", "pk"):
        response = put(client, {"display_name": "Eva", key: luis.pk})
        assert response.status_code == 400
        assert response.json() == {"code": "invalid_request"}

    assert stored(ana)["display_name"] == "" and stored(luis)["display_name"] == ""


@pytest.mark.parametrize(
    "body",
    [{}, {"display_name": None}, {"display_name": 5}, {"display_name": ["Ana"]}, []],
)
def test_a_body_without_the_text_is_invalid_and_never_removes_the_alias(body):
    user = account(display_name="Ana")

    response = put(session_client(user), body)

    assert response.status_code == 400
    assert response.json() == {"code": "invalid_request"}
    assert stored(user)["display_name"] == "Ana"


@pytest.mark.parametrize("raw", ["", "no es json", "[", "null", "5"])
def test_a_body_that_is_not_a_json_object_is_invalid(raw):
    user = account(display_name="Ana")

    response = put(session_client(user), None, raw=raw)

    assert response.status_code == 400
    assert response.json() == {"code": "invalid_request"}
    assert stored(user)["display_name"] == "Ana"


def test_a_body_of_another_type_is_invalid():
    user = account(display_name="Ana")

    response = put(
        session_client(user), None, raw="display_name=Eva", content_type="text/plain"
    )

    assert response.status_code == 400
    assert response.json() == {"code": "invalid_request"}


def test_a_body_over_the_limit_is_413_and_changes_nothing():
    user = account(display_name="Ana")

    response = put_name(session_client(user), "a" * 1100)

    assert response.status_code == 413
    assert response.json() == {"code": "payload_too_large"}
    assert stored(user)["display_name"] == "Ana"
    assert_private(response)


def test_the_longest_valid_alias_written_with_escapes_still_fits():
    user = account()
    escaped = '{"display_name": "' + "".join(f"\\u{0xE9:04x}" for _ in range(30)) + '"}'

    response = put(session_client(user), None, raw=escaped)

    assert response.status_code == 200
    assert response.json() == {"display_name": "é" * 30}


RULE_CASES = [
    ("q", "display_name_too_short"),
    ("k" * 31, "display_name_too_long"),
    ("kzq@kz.es", "display_name_has_at_sign"),
    ("Kzq!", "display_name_character_not_allowed"),
    ("1234", "display_name_needs_letter"),
    ("Admin", "display_name_reserved"),
]


@pytest.mark.parametrize(("text", "code"), RULE_CASES)
def test_each_rule_answers_its_code_without_the_text_and_changes_nothing(text, code):
    user = account(display_name="Ana")

    response = put_name(session_client(user), text)

    assert response.status_code == 400
    assert response.json() == {
        "code": "invalid_fields",
        "params": {"display_name": [code]},
    }
    assert text not in response.content.decode()
    assert stored(user) == {"display_name": "Ana", "display_name_decided_at": None}
    assert_private(response)


def test_a_rejected_alias_neither_decides_nor_spends_the_allowance():
    user = account()
    client = session_client(user)

    for _ in range(15):
        assert put_name(client, "a@b.es").status_code == 400

    assert stored(user)["display_name_decided_at"] is None
    assert put_name(client, "Ana").status_code == 200


# --- orden: token, sesión, cuerpo ------------------------------------------


def test_a_visitor_gets_403_without_token_and_401_with_it_never_reading_the_body():
    huge = "x" * 50_000

    without = put_name(session_client(), huge, token=None)
    with_token = put_name(session_client(), huge)

    assert without.status_code == 403
    assert without.json() == {"code": "csrf_failed"}
    assert with_token.status_code == 401
    assert with_token.json() == NOT_AUTHENTICATED
    assert_private(without)
    assert_private(with_token)


def test_a_session_without_the_token_is_403_and_changes_nothing():
    user = account(display_name="Ana")
    client = session_client(user)

    response = put_name(client, "Eva", token=None)
    wrong = put_name(client, "Eva", token="z9Y8x7W6" * 4)

    assert response.status_code == 403 and wrong.status_code == 403
    assert response.json() == {"code": "csrf_failed"}
    assert stored(user)["display_name"] == "Ana"


# --- cupo ------------------------------------------------------------------


def test_the_eleventh_change_in_an_hour_is_429_and_keeps_the_previous_alias():
    user = account()
    client = session_client(user)
    for index in range(10):
        assert put_name(client, f"Alias {chr(97 + index)}x").status_code == 200

    response = put_name(client, "Alias once")

    retry = assert_throttled(response)
    assert retry <= 3600
    assert_private(response)
    assert stored(user)["display_name"] == "Alias jx"


def test_the_allowance_belongs_to_each_account():
    ana = account("ana@correo.es")
    luis = account("luis@correo.es")
    ana_client = session_client(ana)
    for index in range(10):
        put_name(ana_client, f"Alias {chr(97 + index)}x")

    assert put_name(ana_client, "Otro nombre").status_code == 429
    assert put_name(session_client(luis), "Luis").status_code == 200


def test_saving_the_same_value_neither_spends_nor_is_refused_without_allowance():
    user = account()
    client = session_client(user)
    for index in range(10):
        put_name(client, f"Alias {chr(97 + index)}x")

    again = put_name(client, "Alias jx")
    spaced = put_name(client, "  Alias   jx ")

    assert again.status_code == 200 and spaced.status_code == 200
    assert again.json() == {"display_name": "Alias jx"}


def test_an_invalid_alias_with_the_allowance_spent_is_400_and_not_429():
    user = account()
    client = session_client(user)
    for index in range(10):
        put_name(client, f"Alias {chr(97 + index)}x")

    assert put_name(client, "a@b.es").status_code == 400


def test_refused_requests_do_not_spend_the_allowance():
    user = account()
    client = session_client(user)
    for _ in range(12):
        put_name(client, "Eva", token=None)
        put(client, {"display_name": "Eva", "email": "x"})
        put_name(session_client(), "Eva")

    for index in range(10):
        assert put_name(client, f"Alias {chr(97 + index)}x").status_code == 200


# --- decidir ---------------------------------------------------------------


def test_saving_the_same_value_marks_the_decision_once():
    user = account(display_name="Ana")
    client = session_client(user)

    assert put_name(client, "Ana").status_code == 200
    first = stored(user)["display_name_decided_at"]
    assert put_name(client, "Ana").status_code == 200

    assert first is not None
    assert stored(user)["display_name_decided_at"] == first


def test_saving_is_one_update_of_the_two_columns_and_never_touches_the_rest():
    user = account()
    client = session_client(user)

    with CaptureQueriesContext(connection) as queries:
        assert put_name(client, "Ana").status_code == 200

    updates = [q["sql"] for q in queries if q["sql"].startswith("UPDATE")]
    assert len(updates) == 1
    assigned = updates[0].split(" WHERE ")[0]
    for other in ("password", "email", "is_active", "last_login", "is_superuser"):
        assert other not in assigned


# --- «Ahora no» ------------------------------------------------------------


def skip(client, *, token=TOKEN, **extra):
    return client.post(SKIP_URL, headers=csrf_headers(token), **extra)


def test_skipping_marks_the_decision_without_touching_the_alias():
    user = account(display_name="Ana")
    client = session_client(user)

    response = skip(client)

    assert response.status_code == 204 and response.content == b""
    assert stored(user)["display_name"] == "Ana"
    assert stored(user)["display_name_decided_at"] is not None
    assert_private(response)


def test_skipping_again_does_not_move_the_date():
    user = account()
    client = session_client(user)
    skip(client)
    first = stored(user)["display_name_decided_at"]

    with CaptureQueriesContext(connection) as queries:
        assert skip(client).status_code == 204

    assert stored(user)["display_name_decided_at"] == first
    assert [q for q in queries if q["sql"].startswith("UPDATE")] != []
    assert stored(user)["display_name_decided_at"] == first


def test_skipping_never_spends_the_allowance():
    user = account()
    client = session_client(user)
    for index in range(10):
        put_name(client, f"Alias {chr(97 + index)}x")

    assert skip(client).status_code == 204


def test_skipping_without_a_session_or_token_is_refused():
    user = account()

    visitor_no_token = skip(session_client(), token=None)
    visitor = skip(session_client())
    no_token = skip(session_client(user), token=None)

    assert visitor_no_token.status_code == 403
    assert visitor.status_code == 401
    assert no_token.status_code == 403
    assert stored(user)["display_name_decided_at"] is None


@pytest.mark.parametrize("method", ["get", "put", "patch", "delete"])
def test_skipping_serves_only_post(method):
    client = session_client(account())

    response = getattr(client, method)(SKIP_URL, headers=csrf_headers())

    assert response.status_code == 405
    assert_private(response)
