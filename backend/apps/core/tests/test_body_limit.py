import json
from unittest import mock

import pytest
from django.conf import settings as django_settings
from django.contrib.sessions.backends.db import SessionStore
from django.core.handlers.wsgi import LimitedStream
from django.urls import path
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.csrf import CsrfEnforcedMixin
from apps.core.tests import csrf_views

LIMIT = 15_745_024
MIDDLEWARE_PATH = "apps.core.middleware.RequestBodyLimitMiddleware"
CLEANER_PATH = "apps.core.middleware.CleanMarkedResponseMiddleware"
SMALL_BODY = b"x"


class Open:
    authentication_classes = []
    permission_classes = [AllowAny]


class LimitedView(Open, APIView):
    limits_request_body = True

    def post(self, request):
        return Response({"ok": True})

    def delete(self, request):
        return Response({"ok": True})


class LimitedCsrfView(CsrfEnforcedMixin, LimitedView):
    csrf_before_authentication = True


class UnlimitedView(Open, APIView):
    def post(self, request):
        return Response({"ok": True})


urlpatterns = [
    path("limited/", LimitedView.as_view()),
    path("limited-csrf/", LimitedCsrfView.as_view()),
    path("unlimited/", UnlimitedView.as_view()),
    path("throttled/", csrf_views.ThrottledView.as_view()),
]


@pytest.fixture(autouse=True)
def own_urls(settings):
    settings.ROOT_URLCONF = __name__


@pytest.fixture
def never_read():
    with mock.patch.object(LimitedStream, "read", side_effect=AssertionError):
        yield


def send(client, url="/limited/", method="post", **extra):
    return getattr(client, method)(
        url, data=SMALL_BODY, content_type="application/octet-stream", **extra
    )


def assert_too_large(response):
    assert response.status_code == 413
    assert json.loads(response.content) == {"code": "payload_too_large"}
    assert response["Content-Type"] == "application/json"
    assert response["Cache-Control"] == "no-store"


@pytest.mark.parametrize("method", ["post", "delete"])
def test_a_declared_length_over_the_limit_is_rejected_without_reading(
    csrf_client, never_read, method
):
    response = send(csrf_client, method=method, CONTENT_LENGTH=str(LIMIT + 1))

    assert_too_large(response)


def test_a_declared_length_of_exactly_the_limit_goes_through(csrf_client):
    response = send(csrf_client, CONTENT_LENGTH=str(LIMIT))

    assert response.status_code == 200
    assert response.json() == {"ok": True}


@pytest.mark.parametrize("value", ["chunked", "identity", "gzip, chunked", ""])
def test_a_transfer_encoding_header_is_rejected_whatever_it_says(
    csrf_client, never_read, value
):
    response = send(csrf_client, HTTP_TRANSFER_ENCODING=value)

    assert_too_large(response)


def test_the_anonymous_without_a_token_gets_413_before_csrf(csrf_client, never_read):
    response = send(csrf_client, "/limited-csrf/", CONTENT_LENGTH=str(LIMIT + 1))

    assert_too_large(response)


def test_under_the_limit_the_same_request_does_reach_csrf(csrf_client):
    response = send(csrf_client, "/limited-csrf/")

    assert response.status_code == 403
    assert response.json() == {"code": "csrf_failed"}


@pytest.mark.parametrize("value", ["abc", "", "-5", "1e9"])
def test_a_length_that_is_not_a_number_counts_as_an_empty_body(csrf_client, value):
    response = send(csrf_client, CONTENT_LENGTH=value)

    assert response.status_code == 200


def test_the_rejection_touches_neither_the_session_nor_the_cookies(csrf_client):
    csrf_client.cookies["sessionid"] = "0123456789abcdefghijklmnopqrstuv"
    with mock.patch.object(
        SessionStore, "load", side_effect=AssertionError("Sesión cargada")
    ) as load:
        response = send(csrf_client, CONTENT_LENGTH=str(LIMIT + 1))

    assert_too_large(response)
    load.assert_not_called()
    assert len(response.cookies) == 0
    assert "Vary" not in response


def test_a_view_that_is_not_marked_is_left_alone(csrf_client):
    response = send(csrf_client, "/unlimited/", CONTENT_LENGTH=str(LIMIT + 1))

    assert response.status_code == 200


def test_a_chunked_request_to_an_unmarked_view_still_reaches_its_throttle(
    csrf_client,
):
    response = send(csrf_client, "/throttled/", HTTP_TRANSFER_ENCODING="chunked")

    assert response.status_code == 429
    assert response.json() == {"code": "throttled", "retry_after": 3}


def test_the_response_is_the_one_the_views_give_for_the_same_error(client, settings):
    settings.ROOT_URLCONF = "apps.core.tests.csrf_urls"
    from_a_view = client.post(
        "/post-only/",
        data=SMALL_BODY,
        content_type="application/json",
        HTTP_TRANSFER_ENCODING="chunked",
    )
    settings.ROOT_URLCONF = __name__
    from_the_middleware = send(client, HTTP_TRANSFER_ENCODING="chunked")

    assert from_a_view.status_code == from_the_middleware.status_code == 413
    assert from_a_view.content == from_the_middleware.content
    for header in ("Content-Type", "Cache-Control"):
        assert from_a_view[header] == from_the_middleware[header]


# Configuración


def test_the_limit_is_fifteen_mib_plus_sixteen_kib():
    assert django_settings.PHOTO_REQUEST_MAX_BYTES == 15 * 1024 * 1024 + 16 * 1024
    assert django_settings.PHOTO_REQUEST_MAX_BYTES == LIMIT


def test_the_middleware_comes_right_after_the_cookie_cleaner(settings):
    assert settings.MIDDLEWARE[0] == CLEANER_PATH
    assert settings.MIDDLEWARE[1] == MIDDLEWARE_PATH


def test_the_photo_storage_is_outside_the_code():
    assert str(django_settings.PHOTO_STORAGE_ROOT) == "/var/lib/rentradar/photos"
