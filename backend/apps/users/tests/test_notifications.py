import json
import logging
import time

import pytest
from django.core import mail

from apps.users import notifications
from apps.users.models import User
from apps.users.tests.helpers import skip_validation
from apps.users.tests.mail_backends import FAILURE_MARK, WaitingBackend

pytestmark = pytest.mark.django_db

URL = "/api/v1/auth/register/"
TOKEN = "a1B2c3D4" * 4
EMAIL = "ana@correo.es"
PASSWORD = "vela roja en el puerto"
ROOT = "root@correo.es"
BACKENDS = "apps.users.tests.mail_backends"


def register(client, email=EMAIL):
    client.cookies["csrftoken"] = TOKEN
    return client.post(
        URL,
        data=json.dumps({"email": email, "password": PASSWORD}),
        content_type="application/json",
        headers={"X-CSRFToken": TOKEN},
    )


@pytest.fixture
def staff():
    return User.objects.create(email=ROOT, is_staff=True, is_superuser=True)


def test_a_registration_sends_one_notice_to_the_active_superusers(csrf_client, staff):
    User.objects.create(email="otro@correo.es", is_staff=True)
    User.objects.create(
        email="baja@correo.es", is_staff=True, is_superuser=True, is_active=False
    )

    response = register(csrf_client)

    assert response.status_code == 201
    (notice,) = mail.outbox
    assert notice.to == [ROOT]
    assert notice.cc == notice.bcc == notice.reply_to == []
    assert notice.from_email == "RentRadar <avisos@rentradar.es>"


def test_the_notice_names_the_new_account_and_never_carries_the_password(
    csrf_client, staff
):
    register(csrf_client)

    (notice,) = mail.outbox
    assert EMAIL in notice.body
    assert EMAIL not in notice.subject
    assert notice.subject == notifications.NOTICE_SUBJECT
    text = notice.message().as_string()
    assert PASSWORD not in text
    assert PASSWORD not in notice.body


def test_the_notice_is_sent_once_per_account_and_never_on_a_rejection(
    csrf_client, staff
):
    register(csrf_client)
    rejected = register(csrf_client)
    register(csrf_client, email="no-es-un-email")

    assert rejected.status_code == 400
    assert len(mail.outbox) == 1


def test_a_race_for_the_same_email_notifies_once(csrf_client, staff, monkeypatch):
    # La segunda alta pasa la validación y la rechaza la restricción de la base de datos
    first = register(csrf_client)
    skip_validation(monkeypatch)
    second = register(csrf_client)

    assert (first.status_code, second.status_code) == (201, 400)
    assert len(mail.outbox) == 1


def test_without_an_active_superuser_nothing_is_sent_and_the_log_has_no_email(
    csrf_client, caplog
):
    caplog.set_level(logging.INFO)

    response = register(csrf_client)

    assert response.status_code == 201
    assert mail.outbox == []
    assert "registration_notice_skipped" in caplog.text
    assert EMAIL not in caplog.text
    assert User.objects.get(email=EMAIL).is_active is False


def test_a_failing_backend_still_creates_the_account_and_logs_only_the_class(
    csrf_client, staff, settings, caplog
):
    settings.EMAIL_BACKEND = f"{BACKENDS}.RefusingBackend"
    caplog.set_level(logging.INFO)

    response = register(csrf_client)

    assert response.status_code == 201
    assert response.json() == {"status": "pending_approval"}
    assert User.objects.get(email=EMAIL).is_active is False
    assert "registration_notice_failed: SMTPRecipientsRefused" in caplog.text
    for secret in (FAILURE_MARK, EMAIL, ROOT, PASSWORD):
        assert secret not in caplog.text


def test_the_real_smtp_backend_with_the_network_blocked_does_not_break_it(
    csrf_client, staff, settings, caplog
):
    from config.settings.base import smtp_email_settings

    for name, value in smtp_email_settings("clave-de-prueba").items():
        setattr(settings, name, value)
    caplog.set_level(logging.INFO)

    response = register(csrf_client)

    assert response.status_code == 201
    assert User.objects.get(email=EMAIL).is_active is False
    assert "registration_notice_failed: NetworkBlockedError" in caplog.text
    assert "clave-de-prueba" not in caplog.text


def test_a_slow_server_does_not_hold_the_response_past_the_deadline(
    csrf_client, staff, settings, caplog
):
    settings.EMAIL_BACKEND = f"{BACKENDS}.WaitingBackend"
    settings.EMAIL_TIMEOUT = 0.2
    WaitingBackend.release.clear()
    caplog.set_level(logging.INFO)

    started = time.monotonic()
    try:
        response = register(csrf_client)
        elapsed = time.monotonic() - started
    finally:
        WaitingBackend.release.set()

    assert response.status_code == 201
    assert elapsed < 5
    assert "registration_notice_pending" in caplog.text


def test_the_worker_is_a_daemon_thread_and_is_returned_for_the_tests(staff):
    worker = notifications.notify_pending_account(EMAIL)

    assert worker.daemon is True
    assert not worker.is_alive()
