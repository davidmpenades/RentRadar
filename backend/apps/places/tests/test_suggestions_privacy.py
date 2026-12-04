from datetime import timedelta
from decimal import Decimal

import pytest
from django.contrib.gis.geos import Point
from django.contrib.sessions.backends.db import SessionStore
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from apps.core.tests.helpers import MALFORMED_SESSION_VALUES, raw_cookie_header
from apps.places.models import Municipality
from apps.places.rules import folded_name, search_text_of
from apps.users.models import User

pytestmark = pytest.mark.django_db

URL = "/api/v1/public/municipalities/"
QUERY = {"q": "valencia"}
SENTINEL = "marker-9f3a"
# El límite de Django para los parámetros de una petición es de 1000
TOO_MANY = "&".join(f"p{number}=1" for number in range(1001))


@pytest.fixture(autouse=True)
def valencia():
    return Municipality.objects.create(
        ine_code="46250",
        name="València",
        province="València/Valencia",
        location=Point(-0.3763, 39.4699, srid=4326),
        population=807693,
        area_hectares=Decimal("13465.0000"),
        search_text=search_text_of("València"),
        name_folded=folded_name("València"),
    )


def directives(response):
    return {
        part.strip().lower() for part in response["Cache-Control"].split(",") if part
    }


def vary_tokens(response):
    return {
        token.strip().lower()
        for token in response.headers.get("Vary", "").split(",")
        if token.strip()
    }


def assert_no_cookies(response):
    assert "Set-Cookie" not in response.headers
    assert not response.cookies
    assert "cookie" not in vary_tokens(response)


def set_cookies(client, cookies):
    # Pisa la cabecera que el cliente construiría con su almacén de cookies
    client.defaults["HTTP_COOKIE"] = raw_cookie_header(**cookies)


# la caché


def test_the_success_is_private_with_one_minute_and_nothing_else(client):
    response = client.get(URL, QUERY)

    assert response.status_code == 200
    assert directives(response) == {"private", "max-age=60"}


def test_head_has_the_same_cache_header_and_no_body(client):
    get = client.get(URL, QUERY)

    head = client.head(URL, QUERY)

    assert head.status_code == 200
    assert head.content == b""
    assert directives(head) == {"private", "max-age=60"}
    for header in ("Cache-Control", "Vary", "Allow", "Content-Type"):
        assert head.headers.get(header) == get.headers.get(header)
    assert_no_cookies(head)


def test_an_empty_list_is_cached_in_the_same_private_way(client):
    response = client.get(URL, {"q": "zzzz"})

    assert response.status_code == 200
    assert directives(response) == {"private", "max-age=60"}


ERROR_REQUESTS = {
    "invalid_q": (400, lambda client: client.get(URL)),
    "method_not_allowed": (405, lambda client: client.post(URL)),
    "too_many_parameters": (400, lambda client: client.get(f"{URL}?q=ab&{TOO_MANY}")),
}


@pytest.mark.parametrize("case", ERROR_REQUESTS, ids=ERROR_REQUESTS)
def test_every_error_is_json_and_is_never_cached(client, case):
    status, send = ERROR_REQUESTS[case]

    response = send(client)

    assert response.status_code == status
    assert response["Content-Type"] == "application/json"
    assert "no-store" in directives(response)
    assert "public" not in directives(response)
    assert "max-age=60" not in directives(response)


def test_more_than_a_thousand_parameters_is_a_400_in_the_single_format(client):
    response = client.get(f"{URL}?q=ab&{TOO_MANY}")

    assert response.status_code == 400
    assert response.json() == {"code": "bad_request"}


def test_exactly_a_thousand_parameters_are_still_answered(client):
    parameters = "&".join(f"p{number}=1" for number in range(999))

    response = client.get(f"{URL}?q=valencia&{parameters}")

    assert response.status_code == 200


def test_the_parameter_limit_error_does_not_repeat_what_was_received(client):
    response = client.get(f"{URL}?q={SENTINEL}&{TOO_MANY}")

    assert response.status_code == 400
    assert SENTINEL not in response.content.decode()
    assert "p1000" not in response.content.decode()


# sin cookies


def expired_session_key():
    session = SessionStore()
    session["marker"] = SENTINEL
    session.create()
    row = session.model.objects.get(session_key=session.session_key)
    row.expire_date = timezone.now() - timedelta(days=1)
    row.save()
    return session.session_key


COOKIE_SETS = {
    "csrftoken": lambda client: {"csrftoken": "x"},
    "short_session": lambda client: {"sessionid": "short"},
    "both": lambda client: {"csrftoken": "x", "sessionid": "short"},
    "null_characters": lambda client: {
        "sessionid": MALFORMED_SESSION_VALUES["null-characters"]
    },
    "uppercase_session": lambda client: {
        "sessionid": MALFORMED_SESSION_VALUES["uppercase"]
    },
    "expired_session": lambda client: {"sessionid": expired_session_key()},
}


@pytest.mark.parametrize("case", COOKIE_SETS, ids=COOKIE_SETS)
def test_the_success_has_no_cookies_whatever_the_request_cookies(client, case):
    baseline = client.get(URL, QUERY)
    set_cookies(client, COOKIE_SETS[case](client))

    response = client.get(URL, QUERY)

    assert response.status_code == 200
    assert response.content == baseline.content
    assert response["Cache-Control"] == baseline["Cache-Control"]
    assert_no_cookies(response)


@pytest.mark.parametrize("case", COOKIE_SETS, ids=COOKIE_SETS)
@pytest.mark.parametrize("status", [400, 405, "too_many"])
def test_the_errors_have_no_cookies_whatever_the_request_cookies(client, case, status):
    set_cookies(client, COOKIE_SETS[case](client))

    if status == 400:
        response = client.get(URL)
    elif status == 405:
        response = client.post(URL)
    else:
        response = client.get(f"{URL}?q=ab&{TOO_MANY}")

    assert response.status_code == (400 if status == "too_many" else status)
    assert_no_cookies(response)


def test_a_valid_session_cookie_is_not_refreshed_or_changed(client):
    client.force_login(User.objects.create(email="user@correo.es"))

    response = client.get(URL, QUERY)

    assert response.status_code == 200
    assert_no_cookies(response)


def test_an_unmarked_response_for_the_same_cookie_does_set_cookies(client):
    set_cookies(client, {"csrftoken": "x"})

    response = client.get("/api/v1/public/not-the-suggestions/")

    assert response.status_code == 404
    assert "csrftoken" in response.cookies


# la sesión no se lee


def test_no_query_touches_the_session_table(client):
    client.force_login(User.objects.create(email="user@correo.es"))

    with CaptureQueriesContext(connection) as captured:
        client.get(URL, QUERY)
        client.get(URL)
        client.post(URL)

    statements = [query["sql"] for query in captured.captured_queries]
    assert not [sql for sql in statements if "django_session" in sql]
    assert not [sql for sql in statements if '"users_user"' in sql]


def test_the_session_is_never_loaded(client):
    client.force_login(User.objects.create(email="user@correo.es"))
    client.get(URL, QUERY)
    baseline = client.get(URL, QUERY)

    with CaptureQueriesContext(connection) as captured:
        response = client.get(URL, QUERY)

    assert response.content == baseline.content
    assert len(captured.captured_queries) == 1


# la misma respuesta para cualquiera


def test_anonymous_user_and_staff_get_the_same_answer(client):
    anonymous = client.get(URL, QUERY)
    client.force_login(User.objects.create(email="user@correo.es"))
    user = client.get(URL, QUERY)
    client.force_login(
        User.objects.create(email="staff@correo.es", is_staff=True, is_superuser=True)
    )
    staff = client.get(URL, QUERY)

    for response in (user, staff):
        assert response.status_code == 200
        assert response.content == anonymous.content
        assert response["Cache-Control"] == anonymous["Cache-Control"]
        assert response.headers.get("Vary") == anonymous.headers.get("Vary")
        assert_no_cookies(response)
