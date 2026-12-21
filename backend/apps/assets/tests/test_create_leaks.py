import json
import traceback

import pytest
from django.views.debug import SafeExceptionReporterFilter

from apps.assets import services
from apps.assets.models import Asset
from apps.assets.services import create_owned_asset
from apps.assets.tests.conftest import NOW, SENTINEL_LATITUDE, SENTINEL_LONGITUDE
from apps.assets.tests.test_create_api import post, session_client
from apps.assets.tests.test_leaks import (
    EXACT_AND_PUBLIC,
    SENTINEL_FORMS,
    watch_logs,
)

pytestmark = pytest.mark.django_db


@pytest.fixture
def sentinel_body(body):
    return {**body, "latitude": SENTINEL_LATITUDE, "longitude": SENTINEL_LONGITUDE}


def everything_in(response):
    # Cuerpo y cabeceras: todo lo que un cliente recibiría
    return response.content.decode(errors="replace") + str(dict(response.headers))


def assert_without_the_point(text):
    for form in EXACT_AND_PUBLIC + SENTINEL_FORMS:
        assert form.lower() not in text.lower()


def frame_variables(error):
    # Lo que el informe de una excepción enseñaría de cada marco de la traza
    reporter_filter = SafeExceptionReporterFilter()
    shown = []
    for frame, _ in traceback.walk_tb(error.__traceback__):
        # Solo el código de la aplicación: el test y su cliente guardan el texto enviado
        module = frame.f_globals["__name__"]
        if not module.startswith("apps.") or ".tests." in module:
            continue
        variables = reporter_filter.get_traceback_frame_variables(None, frame)
        shown.extend(f"{name}={value!r}" for name, value in variables)
    return " ".join(shown)


def boom(**kwargs):
    raise RuntimeError("fallo de la aproximación")


def test_the_created_asset_answer_has_no_trace_of_the_point(owner, sentinel_body):
    response = post(session_client(owner), sentinel_body)

    assert response.status_code == 201
    assert_without_the_point(everything_in(response))


@pytest.mark.parametrize(
    "changes",
    [{"title": "ab"}, {"category": "nada"}, {"owner": 1}, {"longitude": 99.0}],
    ids=["title", "category", "unknown_key", "longitude"],
)
def test_a_rejected_body_sends_back_no_trace_of_the_point_and_logs_none(
    owner, sentinel_body, monkeypatch, caplog, changes
):
    watch_logs(monkeypatch, caplog)

    response = post(session_client(owner), {**sentinel_body, **changes})

    assert response.status_code == 400
    assert_without_the_point(everything_in(response))
    assert_without_the_point(caplog.text)


def test_an_oversized_body_and_a_broken_one_leave_no_trace_of_the_point(
    owner, sentinel_body, monkeypatch, caplog
):
    watch_logs(monkeypatch, caplog)
    oversized = {**sentinel_body, "description": "a" * 40_000}
    broken = json.dumps(sentinel_body)[:-1]

    answers = [
        post(session_client(owner), oversized),
        post(session_client(owner), broken),
        post(session_client(owner), [sentinel_body]),
    ]

    assert [answer.status_code for answer in answers] == [413, 400, 400]
    for answer in answers:
        assert_without_the_point(everything_in(answer))
    assert_without_the_point(caplog.text)


def test_the_refusals_before_the_body_leave_no_trace_of_the_point(
    sentinel_body, monkeypatch, caplog
):
    watch_logs(monkeypatch, caplog)

    answers = [
        post(session_client(token=None), sentinel_body, token=None),
        post(session_client(), sentinel_body),
    ]

    assert [answer.status_code for answer in answers] == [403, 401]
    for answer in answers:
        assert_without_the_point(everything_in(answer))
    assert_without_the_point(caplog.text)


def test_a_failure_in_the_approximation_logs_nothing_with_the_point(
    owner, sentinel_body, monkeypatch, caplog
):
    watch_logs(monkeypatch, caplog)
    monkeypatch.setattr(services, "_public_location", boom)

    with pytest.raises(RuntimeError):
        post(session_client(owner), sentinel_body)

    assert_without_the_point(caplog.text)
    assert Asset.objects.count() == 0


def test_a_failure_through_the_view_leaves_the_point_out_of_the_error_report(
    owner, sentinel_body, monkeypatch
):
    monkeypatch.setattr(services, "_public_location", boom)

    with pytest.raises(RuntimeError) as failed:
        post(session_client(owner), sentinel_body)

    shown = frame_variables(failed.value)
    assert "fields=" in shown
    assert_without_the_point(shown)


def test_a_failure_in_the_view_itself_leaves_the_point_out_of_the_error_report(
    owner, sentinel_body, monkeypatch
):
    monkeypatch.setattr("apps.assets.views.create_owned_asset", boom)

    with pytest.raises(RuntimeError) as failed:
        post(session_client(owner), sentinel_body)

    shown = frame_variables(failed.value)
    assert "fields=" in shown
    assert_without_the_point(shown)


def test_a_failure_inside_the_service_leaves_the_point_out_of_the_error_report(
    owner, sentinel_body, monkeypatch
):
    monkeypatch.setattr(services, "_public_location", boom)

    # Sin la vista: su decorador ya tapa los marcos que cuelgan de ella
    with pytest.raises(RuntimeError) as failed:
        create_owned_asset(now=NOW, owner_id=owner.pk, fields=sentinel_body)

    shown = frame_variables(failed.value)
    assert "fields=" in shown
    assert_without_the_point(shown)
