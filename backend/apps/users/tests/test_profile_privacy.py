import logging
import secrets
import traceback
from datetime import UTC, datetime

import pytest
from django.db import connection
from django.test import Client
from django.views.debug import SafeExceptionReporterFilter

from apps.assets.services import create_asset, update_asset
from apps.categories.models import Category
from apps.photos.models import Photo
from apps.users import services, views
from apps.users.models import User
from apps.users.tests.test_profile_api import (
    JSON,
    TOKEN,
    URL,
    csrf_headers,
    put_name,
    session_client,
)

pytestmark = pytest.mark.django_db

# Un alias válido que no aparece en ningún identificador ni línea del código
SENTINEL = "Kqzv Centinela"
NOW = datetime(2026, 12, 14, 10, 0, tzinfo=UTC)
VALENCIA = {"south": "39.4", "west": "-0.4", "north": "39.5", "east": "-0.3"}


@pytest.fixture
def owner():
    return User.objects.create(email="owner@correo.es", display_name=SENTINEL)


@pytest.fixture
def asset(owner):
    created = create_asset(
        now=NOW,
        owner_id=owner.pk,
        category_id=Category.objects.get(slug="pool").pk,
        title="Taladro",
        description="Taladro de percusion en buen estado",
        price="12.34",
        price_unit="day",
        latitude=39.45,
        longitude=-0.35,
    )
    return update_asset(now=NOW, asset_id=created.pk, status="active")


def everything_in(response):
    # Cuerpo y cabeceras: todo lo que un cliente recibiría
    return response.content.decode(errors="replace") + str(dict(response.headers))


def test_the_alias_is_in_no_public_answer(asset, tmp_path, settings):
    anonymous = Client()
    # Un fichero real: sin él la foto daría 404 y la prueba no miraría nada
    settings.PHOTO_STORAGE_ROOT = tmp_path
    storage_key = secrets.token_hex(16)
    (tmp_path / f"{storage_key}-large.webp").write_bytes(b"RIFF0000WEBP")
    Photo.objects.create(
        asset_id=asset.pk,
        storage_key=storage_key,
        width=1600,
        height=1200,
        created_at=NOW,
    )
    photo = Photo.objects.get(asset_id=asset.pk)

    answers = [
        anonymous.get("/api/v1/public/assets/", VALENCIA),
        anonymous.get(f"/api/v1/public/assets/{asset.public_id}/"),
        anonymous.get(
            f"/api/v1/public/assets/{asset.public_id}/photos/{photo.public_id}/large/"
        ),
    ]

    for response in answers:
        assert SENTINEL not in everything_in(response)
    assert answers[0].status_code == 200 and "Taladro" in answers[0].content.decode()
    assert answers[1].status_code == 200
    assert answers[2].status_code == 200


def test_the_alias_is_in_no_answer_about_the_own_assets_or_the_session(owner, asset):
    client = session_client(owner)

    answers = [
        client.get("/api/v1/me/assets/"),
        client.get("/api/v1/auth/session/"),
    ]

    for response in answers:
        assert response.status_code == 200
        assert SENTINEL not in everything_in(response)
        assert "display_name" not in everything_in(response)


def test_the_alias_is_not_in_the_login_answer():
    User.objects.create(email="owner@correo.es", display_name=SENTINEL, is_active=True)
    account = User.objects.get(email="owner@correo.es")
    account.set_password("correct horse battery staple")
    account.save()
    client = Client()
    client.get("/api/v1/auth/session/")

    login = client.post(
        "/api/v1/auth/login/",
        {"email": "owner@correo.es", "password": "correct horse battery staple"},
        content_type=JSON,
        headers=csrf_headers(client.cookies["csrftoken"].value),
    )

    assert login.status_code == 200
    assert SENTINEL not in everything_in(login)
    assert list(login.json()) == ["user", "propose_display_name"]
    assert '"display_name"' not in login.content.decode()


def test_another_account_never_reads_the_alias_through_its_own_profile(owner):
    other = User.objects.create(email="other@correo.es")

    response = session_client(other).get(URL)

    assert response.json() == {"display_name": ""}
    assert SENTINEL not in everything_in(response)


def watch_logs(monkeypatch, caplog):
    # Todo lo que pueda escribirse, escrito: el cursor de depuración registra cada SQL
    caplog.set_level(logging.DEBUG)
    monkeypatch.setattr(connection, "force_debug_cursor", True)
    caplog.clear()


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


def test_a_save_a_rejection_and_a_refusal_log_nothing_with_the_alias(
    monkeypatch, caplog
):
    user = User.objects.create(email="ana@correo.es")
    client = session_client(user)
    watch_logs(monkeypatch, caplog)

    saved = put_name(client, SENTINEL)
    rejected = put_name(client, "Kqzv@Centinela")
    refused = put_name(client, SENTINEL, token=None)
    for index in range(10):
        put_name(client, f"Otro {chr(97 + index)}x")
    throttled = put_name(client, SENTINEL + " dos")

    assert [saved.status_code, rejected.status_code, refused.status_code] == [
        200,
        400,
        403,
    ]
    assert throttled.status_code == 429
    for response in (rejected, refused, throttled):
        assert "Kqzv" not in everything_in(response)
    assert "Kqzv" not in caplog.text


def test_a_failure_while_saving_leaves_the_alias_out_of_the_error_report(monkeypatch):
    user = User.objects.create(email="ana@correo.es")

    def boom(**kwargs):
        raise RuntimeError("fallo del almacén")

    monkeypatch.setattr(views, "save_display_name", boom)
    client = Client(enforce_csrf_checks=True)
    client.force_login(user)
    client.cookies["csrftoken"] = TOKEN

    with pytest.raises(RuntimeError) as failed:
        put_name(client, SENTINEL)

    assert SENTINEL not in frame_variables(failed.value)


def test_a_failure_inside_the_service_leaves_the_alias_out_of_the_error_report(
    monkeypatch,
):
    user = User.objects.create(email="ana@correo.es")

    def boom(moment):
        raise RuntimeError("fallo del reloj")

    # Sin la vista: su decorador ya tapa los marcos que cuelgan de ella
    monkeypatch.setattr(services, "_aware", boom)

    with pytest.raises(RuntimeError) as failed:
        services.save_display_name(
            user_id=user.pk, display_name=SENTINEL, clock=lambda: NOW
        )

    assert SENTINEL not in frame_variables(failed.value)
