import logging
import uuid
from datetime import UTC, datetime

import pytest
from django.contrib.admin.models import DELETION, LogEntry
from django.contrib.auth.hashers import make_password
from django.contrib.auth.models import Permission
from django.core.files.storage import FileSystemStorage
from django.db import DatabaseError
from django.test import Client

from apps.assets.services import create_asset
from apps.categories.models import Category
from apps.messaging.models import Conversation, Message
from apps.users import admin as user_admin
from apps.users import deletion
from apps.users.deletion_texts import (
    ACTION,
    CANCEL,
    CONFIRM,
    FAILURE,
    FIGURES_NOTICE,
    GONE,
    NOTHING_SELECTED,
    REMINDER,
    STAFF,
    TITLE,
    TOO_MANY,
)
from apps.users.models import User

pytestmark = pytest.mark.django_db

PASSWORD = "vela roja en el puerto"
LIST_URL = "/backoffice/users/user/"
LOGIN_PREFIX = "/backoffice/login/"
NOW = datetime(2026, 12, 11, 12, 0, tzinfo=UTC)
EMAIL = "victima-centinela@correo.es"


def make(email, **fields):
    return User.objects.create(email=email, password=make_password(PASSWORD), **fields)


def logged_in(user):
    client = Client()
    client.force_login(user)
    return client


def delete_url(object_id):
    return f"{LIST_URL}{object_id}/delete-account/"


def change_url(user):
    return f"{LIST_URL}{user.pk}/change/"


def choose(client, *users, **extra):
    return client.post(
        LIST_URL,
        {"action": "delete_account", "_selected_action": [u.pk for u in users]},
        **extra,
    )


def texts(response):
    return [str(message) for message in response.context["messages"]]


@pytest.fixture
def boss():
    return make("jefe@correo.es", is_staff=True, is_superuser=True)


@pytest.fixture
def victim():
    return make(EMAIL)


@pytest.fixture
def plain_staff():
    staff = make("personal@correo.es", is_staff=True)
    staff.user_permissions.set(
        Permission.objects.filter(codename__in=["view_user", "change_user"])
    )
    return staff


def make_asset(owner, title="Taladro"):
    return create_asset(
        now=NOW,
        owner_id=owner.pk,
        category_id=Category.objects.get(slug="pool").pk,
        title=title,
        description="Taladro de percusion en buen estado",
        price="12.34",
        price_unit="day",
        latitude=40.4168,
        longitude=-3.7038,
    )


# --- La acción de la lista -----------------------------------------------------


def test_a_superuser_is_offered_the_action_and_not_the_standard_delete(boss, victim):
    body = logged_in(boss).get(LIST_URL).content.decode()

    assert 'value="delete_account"' in body
    assert ACTION in body
    assert 'value="delete_selected"' not in body


def test_staff_without_superuser_is_not_offered_the_action(plain_staff, victim):
    body = logged_in(plain_staff).get(LIST_URL).content.decode()

    assert 'value="delete_account"' not in body
    assert 'value="delete_selected"' not in body


def test_staff_without_superuser_cannot_trigger_the_action_by_posting_it(
    plain_staff, victim
):
    response = choose(logged_in(plain_staff), victim)

    assert "delete-account" not in response.get("Location", "")
    assert User.objects.filter(pk=victim.pk).exists()


def test_a_visitor_is_sent_to_the_login_for_the_action_and_the_page(victim):
    client = Client()

    for response in (
        choose(client, victim),
        client.get(delete_url(victim.pk)),
        client.post(delete_url(victim.pk)),
    ):
        assert response.status_code == 302
        assert response["Location"].startswith(LOGIN_PREFIX)
    assert User.objects.filter(pk=victim.pk).exists()


def test_one_selected_account_goes_to_the_confirmation_page(boss, victim):
    response = choose(logged_in(boss), victim)

    assert response.status_code == 302
    assert response["Location"] == delete_url(victim.pk)
    assert User.objects.filter(pk=victim.pk).exists()


def test_an_empty_selection_says_so_and_deletes_nothing(boss, victim):
    response = logged_in(boss).post(LIST_URL, {"action": "delete_account"}, follow=True)

    assert texts(response) == [NOTHING_SELECTED]
    assert User.objects.filter(pk=victim.pk).exists()


def test_more_than_one_account_is_rejected_without_deleting_any(boss, victim):
    other = make("otra@correo.es")

    response = choose(logged_in(boss), victim, other, follow=True)

    assert texts(response) == [TOO_MANY]
    assert User.objects.filter(pk__in=[victim.pk, other.pk]).count() == 2


# --- La página de confirmación --------------------------------------------------


def test_staff_without_superuser_gets_403_on_the_page_and_nothing_is_deleted(
    plain_staff, victim
):
    client = logged_in(plain_staff)

    assert client.get(delete_url(victim.pk)).status_code == 403
    assert client.post(delete_url(victim.pk)).status_code == 403
    assert User.objects.filter(pk=victim.pk).exists()


def test_the_page_shows_the_email_the_figures_the_notice_and_the_reminder(boss, victim):
    other = make("otra@correo.es")
    mine = make_asset(victim)
    theirs = make_asset(other, "Suyo")
    kept = Conversation.objects.create(
        asset=theirs, interested=victim, owner=other, created_at=NOW
    )
    for sender in (victim, other):
        Message.objects.create(
            conversation=kept,
            sender=sender,
            text="hola",
            client_id=uuid.uuid4(),
            created_at=NOW,
        )
    assert mine.pk

    response = logged_in(boss).get(delete_url(victim.pk))
    body = response.content.decode()

    assert response.status_code == 200
    assert TITLE in body
    assert f"Cuenta: {EMAIL}" in body
    assert "1 bien" in body and "0 fotos" in body
    assert "1 mensaje de la cuenta" in body
    assert "0 conversaciones que se quedan sin mensajes" in body
    assert "Se conservará 1 conversación para la otra parte" in body
    assert FIGURES_NOTICE in body
    assert REMINDER in body
    assert CONFIRM in body and CANCEL in body
    assert "csrfmiddlewaretoken" in body
    assert "delete-confirmation" in body


def test_the_page_for_an_empty_account_uses_the_plural_for_zero(boss, victim):
    body = logged_in(boss).get(delete_url(victim.pk)).content.decode()

    assert "0 bienes" in body
    assert "0 mensajes de la cuenta" in body
    assert "Se conservarán 0 conversaciones" in body


def test_a_pending_account_can_be_deleted_too(boss):
    pending = make("pendiente@correo.es", is_active=False)

    assert logged_in(boss).get(delete_url(pending.pk)).status_code == 200


def test_opening_the_page_deletes_nothing(boss, victim):
    make_asset(victim)
    before = User.objects.count()

    logged_in(boss).get(delete_url(victim.pk))

    assert User.objects.count() == before
    assert not LogEntry.objects.exists()


@pytest.mark.parametrize("method", ["put", "patch", "delete"])
def test_other_methods_on_the_page_get_405(method, boss, victim):
    response = getattr(logged_in(boss), method)(delete_url(victim.pk))

    assert response.status_code == 405
    assert User.objects.filter(pk=victim.pk).exists()


# --- Quién no se borra y lo que no existe ---------------------------------------


@pytest.mark.parametrize("method", ["get", "post"])
def test_a_staff_account_gets_its_message_and_stays(method, boss, plain_staff):
    response = getattr(logged_in(boss), method)(delete_url(plain_staff.pk), follow=True)

    assert texts(response) == [STAFF]
    assert User.objects.filter(pk=plain_staff.pk).exists()


@pytest.mark.parametrize("method", ["get", "post"])
def test_a_superuser_account_gets_the_staff_message_and_stays(method, boss):
    other = make("otro-jefe@correo.es", is_staff=True, is_superuser=True)

    response = getattr(logged_in(boss), method)(delete_url(other.pk), follow=True)

    assert texts(response) == [STAFF]
    assert User.objects.filter(pk=other.pk).exists()


@pytest.mark.parametrize("method", ["get", "post"])
def test_the_own_account_is_never_deleted(method, boss):
    response = getattr(logged_in(boss), method)(delete_url(boss.pk), follow=True)

    assert texts(response) == [STAFF]
    assert User.objects.filter(pk=boss.pk).exists()


@pytest.mark.parametrize(
    "object_id",
    ["987654", "abc", "-1", "0", "٣", "99999999999", "2147483648", "1/2", "%00"],
)
@pytest.mark.parametrize("method", ["get", "post"])
def test_a_missing_or_malformed_id_says_the_account_is_gone(method, object_id, boss):
    response = getattr(logged_in(boss), method)(delete_url(object_id), follow=True)

    assert response.status_code == 200
    assert texts(response) == [GONE]


# --- El borrado ----------------------------------------------------------------


def test_confirming_deletes_the_account_and_says_so(boss, victim):
    make_asset(victim)

    response = logged_in(boss).post(delete_url(victim.pk), follow=True)

    assert texts(response) == ["Cuenta eliminada."]
    assert response.redirect_chain[-1][0] == LIST_URL
    assert not User.objects.filter(pk=victim.pk).exists()
    entry = LogEntry.objects.get(action_flag=DELETION)
    assert entry.user_id == boss.pk
    assert EMAIL not in entry.object_repr


def test_a_second_confirmation_says_the_account_is_gone(boss, victim):
    client = logged_in(boss)
    client.post(delete_url(victim.pk), follow=True)

    response = client.post(delete_url(victim.pk), follow=True)

    assert texts(response) == [GONE]
    assert LogEntry.objects.filter(action_flag=DELETION).count() == 1


def test_the_panel_hands_the_work_to_the_service_and_reports_its_files(
    boss, victim, monkeypatch
):
    calls = []

    def fake(*, user_id, actor_id, storage):
        calls.append((user_id, actor_id))
        return 2

    monkeypatch.setattr(user_admin, "delete_account", fake)

    response = logged_in(boss).post(delete_url(victim.pk), follow=True)

    assert calls == [(victim.pk, boss.pk)]
    assert texts(response) == [
        "Cuenta eliminada. No se han podido borrar 2 ficheros de fotos: "
        "quedan para la limpieza de ficheros huérfanos."
    ]


def test_a_failure_says_nothing_was_deleted_and_logs_only_the_class(
    boss, victim, monkeypatch, caplog
):
    def boom(**kwargs):
        raise DatabaseError(f"fallo con {EMAIL}")

    monkeypatch.setattr(deletion, "delete_owned_assets", boom)
    caplog.set_level(logging.DEBUG)

    response = logged_in(boss).post(delete_url(victim.pk), follow=True)

    assert texts(response) == [FAILURE]
    assert User.objects.filter(pk=victim.pk).exists()
    assert not LogEntry.objects.filter(action_flag=DELETION).exists()
    assert EMAIL not in caplog.text
    assert "DatabaseError" in caplog.text


def test_the_files_of_the_account_go_through_the_photo_storage(
    boss, victim, monkeypatch, tmp_path
):
    storages = []

    def storage():
        storages.append(FileSystemStorage(location=tmp_path))
        return storages[-1]

    monkeypatch.setattr(user_admin, "photo_storage", storage)

    logged_in(boss).post(delete_url(victim.pk))

    assert len(storages) == 1


# --- Los enlaces de la ficha ----------------------------------------------------


def test_the_form_of_a_normal_account_links_to_the_confirmation_for_a_superuser(
    boss, victim
):
    body = logged_in(boss).get(change_url(victim)).content.decode()

    assert ACTION in body
    assert f'href="{delete_url(victim.pk)}"' in body


def test_the_form_of_a_staff_account_has_no_link(boss, plain_staff):
    body = logged_in(boss).get(change_url(plain_staff)).content.decode()

    assert ACTION not in body


def test_staff_without_superuser_sees_no_link(plain_staff, victim):
    body = logged_in(plain_staff).get(change_url(victim)).content.decode()

    assert ACTION not in body
    assert "delete-account" not in body
