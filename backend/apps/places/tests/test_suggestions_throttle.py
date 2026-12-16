import re

import pytest
from django.conf import settings
from django.test import RequestFactory
from rest_framework.throttling import SimpleRateThrottle

from apps.assets.views import PublicListThrottle
from apps.core.tests.helpers import raw_cookie_header
from apps.places.views import MunicipalitySuggestionThrottle, MunicipalitySuggestionView

pytestmark = pytest.mark.django_db

URL = "/api/v1/public/municipalities/"
LIST_URL = "/api/v1/public/assets/"
LIMIT = 120
LIST_LIMIT = 60
CLOCK_START = 1_000_000.0
OTHER_IP = "10.1.1.1"


class FakeClock:
    def __init__(self):
        self.now = CLOCK_START

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds


@pytest.fixture
def clock(monkeypatch):
    fake = FakeClock()
    # staticmethod: una función normal recibiría la instancia como primer argumento
    monkeypatch.setattr(MunicipalitySuggestionThrottle, "timer", staticmethod(fake))
    monkeypatch.setattr(PublicListThrottle, "timer", staticmethod(fake))
    return fake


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


def send(client, count, **extra):
    # Peticiones inválidas: cuestan una anotación y ninguna consulta
    return [client.get(URL, **extra).status_code for _ in range(count)]


def exhaust(client, **extra):
    assert send(client, LIMIT, **extra) == [400] * LIMIT


# la configuración


def test_the_throttle_is_a_simple_rate_throttle_with_its_own_scope_and_rate():
    assert issubclass(MunicipalitySuggestionThrottle, SimpleRateThrottle)
    assert MunicipalitySuggestionThrottle.rate == "120/min"
    assert MunicipalitySuggestionThrottle.scope == "municipality_suggestions"
    assert MunicipalitySuggestionThrottle.scope != PublicListThrottle.scope


def test_the_view_has_only_its_own_throttle():
    assert MunicipalitySuggestionView.throttle_classes == [
        MunicipalitySuggestionThrottle
    ]


def test_no_new_key_in_the_rest_framework_or_cache_settings():
    rates = settings.REST_FRAMEWORK.get("DEFAULT_THROTTLE_RATES", {})

    assert "municipality_suggestions" not in rates
    # Este límite no abre almacén propio: usa el de por defecto
    assert set(settings.CACHES) == {
        "default",
        "login",
        "messaging_reads",
        "display_name",
    }


# el límite


def test_the_first_120_are_answered_and_the_121st_is_429(client, clock):
    assert send(client, LIMIT) == [400] * LIMIT

    response = client.get(URL)

    assert response.status_code == 429


def test_the_120_valid_requests_count_the_same(client, clock):
    assert send(client, LIMIT - 1) == [400] * (LIMIT - 1)
    assert client.get(URL, {"q": "valencia"}).status_code == 200

    assert client.get(URL, {"q": "valencia"}).status_code == 429


def test_the_429_has_the_single_format_retry_after_and_no_store(client, clock):
    exhaust(client)
    clock.advance(10)

    response = client.get(URL)

    assert response.status_code == 429
    assert response["Content-Type"] == "application/json"
    assert response.json() == {"code": "throttled", "retry_after": 50}
    assert re.fullmatch(r"[1-9][0-9]*", response["Retry-After"])
    assert int(response["Retry-After"]) == 50
    assert "no-store" in directives(response)
    assert "public" not in directives(response)


def test_the_429_has_no_cookies_whatever_the_request_cookies(client, clock):
    exhaust(client)
    client.defaults["HTTP_COOKIE"] = raw_cookie_header(csrftoken="x", sessionid="short")

    response = client.get(URL)

    assert response.status_code == 429
    assert "Set-Cookie" not in response.headers
    assert not response.cookies
    assert "cookie" not in vary_tokens(response)


def test_the_429_does_not_query_the_database(client, clock, django_assert_num_queries):
    exhaust(client)

    with django_assert_num_queries(0):
        assert client.get(URL, {"q": "valencia"}).status_code == 429


def test_the_limit_comes_before_the_405_and_before_validating(client, clock):
    exhaust(client)

    assert client.post(URL).status_code == 429
    assert client.delete(URL).status_code == 429
    assert client.get(f"{URL}?q=a").status_code == 429
    assert client.get(f"{URL}?q=ab&q=cd").status_code == 429


def test_the_405_before_the_limit_is_exhausted_still_counts(client, clock):
    assert [client.post(URL).status_code for _ in range(LIMIT)] == [405] * LIMIT

    assert client.get(URL, {"q": "valencia"}).status_code == 429


@pytest.mark.parametrize("method", ["head", "options", "post"])
def test_head_options_and_other_methods_count(client, clock, method):
    assert send(client, LIMIT - 1) == [400] * (LIMIT - 1)

    assert getattr(client, method)(URL).status_code != 429

    assert client.get(URL).status_code == 429


def test_the_rejected_requests_do_not_count(client, clock):
    exhaust(client)
    clock.advance(30)
    assert send(client, 2 * LIMIT) == [429] * (2 * LIMIT)

    # Las 120 aceptadas caducan a los 60 s; las rechazadas no han dejado huella
    clock.advance(31)

    assert client.get(URL).status_code == 400


def test_the_window_slides_and_a_new_request_is_accepted_after_a_minute(client, clock):
    exhaust(client)
    clock.advance(59)
    assert client.get(URL).status_code == 429

    clock.advance(2)

    assert client.get(URL).status_code == 400


def test_a_session_does_not_escape_the_limit(client, clock, django_user_model):
    exhaust(client)
    client.force_login(django_user_model.objects.create(email="user@correo.es"))

    assert client.get(URL).status_code == 429


# contadores separados


def test_the_suggestions_counter_does_not_limit_the_public_list(client, clock):
    exhaust(client)
    assert client.get(URL).status_code == 429

    response = client.get(LIST_URL)

    assert response.status_code == 400
    assert response.json()["code"] == "invalid_parameters"


def test_the_public_list_counter_does_not_limit_the_suggestions(client, clock):
    assert [client.get(LIST_URL).status_code for _ in range(LIST_LIMIT)] == [
        400
    ] * LIST_LIMIT
    assert client.get(LIST_URL).status_code == 429

    assert send(client, LIMIT) == [400] * LIMIT


# quién cuenta


def test_each_address_has_its_own_counter(client, clock):
    exhaust(client)

    assert client.get(URL).status_code == 429
    assert client.get(URL, REMOTE_ADDR=OTHER_IP).status_code == 400


def test_x_forwarded_for_is_ignored_in_both_directions(client, clock):
    exhaust(client, HTTP_X_FORWARDED_FOR="203.0.113.1")

    same_address_other_header = client.get(URL, HTTP_X_FORWARDED_FOR="203.0.113.2")
    other_address_same_header = client.get(
        URL, REMOTE_ADDR=OTHER_IP, HTTP_X_FORWARDED_FOR="203.0.113.1"
    )

    assert same_address_other_header.status_code == 429
    assert other_address_same_header.status_code == 400


def test_an_ipv6_network_shares_one_counter(client, clock):
    exhaust(client, REMOTE_ADDR="2001:db8:0:1::1")

    assert client.get(URL, REMOTE_ADDR="2001:db8:0:1::ffff").status_code == 429
    assert client.get(URL, REMOTE_ADDR="2001:db8:0:1:1234::7").status_code == 429
    assert client.get(URL, REMOTE_ADDR="2001:db8:0:2::1").status_code == 400


def test_an_ipv4_mapped_address_counts_as_the_ipv4(client, clock):
    exhaust(client, REMOTE_ADDR="198.51.100.7")

    assert client.get(URL, REMOTE_ADDR="::ffff:198.51.100.7").status_code == 429


def call_view(remote_addr):
    request = RequestFactory().get(URL)
    if remote_addr is None:
        request.META.pop("REMOTE_ADDR", None)
    else:
        request.META["REMOTE_ADDR"] = remote_addr
    return MunicipalitySuggestionView.as_view()(request)


def test_without_remote_addr_every_request_shares_the_unknown_key(clock):
    assert [call_view(None).status_code for _ in range(LIMIT)] == [400] * LIMIT

    assert call_view(None).status_code == 429
    assert call_view("not an address").status_code == 429
    assert call_view("198.51.100.9").status_code == 400


def test_the_cache_key_is_built_from_the_scope_and_the_bucket_only():
    request = RequestFactory().get(URL, HTTP_X_FORWARDED_FOR="203.0.113.1")
    request.META["REMOTE_ADDR"] = "2001:db8:0:1::7"

    key = MunicipalitySuggestionThrottle().get_cache_key(request, None)

    assert key == "throttle_municipality_suggestions_2001:db8:0:1::/64"
