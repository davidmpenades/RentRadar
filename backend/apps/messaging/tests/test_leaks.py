import logging
import traceback
import uuid

import pytest
from django.db import connection
from django.views.debug import SafeExceptionReporterFilter

from apps.messaging import services, views
from apps.messaging.errors import LimitReached, MessageInputError, OwnAsset
from apps.messaging.rules import MESSAGES_PER_WINDOW
from apps.messaging.services import mark_read, open_conversation, send_message
from apps.messaging.tests.helpers import logged_in, messages_url, post_json

pytestmark = pytest.mark.django_db

# Una marca que no aparece en ningún identificador ni línea del código
SENTINEL = "zq7k-sentinel-text-4f1a"
OTHER_SENTINEL = "zq7k-sentinel-other-9c2b"


def send(user, conversation, text, clock, client_id=None):
    return send_message(
        user_id=user.pk,
        conversation_public_id=conversation.public_id,
        client_id=client_id or str(uuid.uuid4()),
        raw_text=text,
        clock=clock,
    )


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


def assert_text_free(error, caplog, *marks):
    report = [
        str(error),
        repr(error),
        "".join(traceback.format_exception(error)),
        caplog.text,
        frame_variables(error),
    ]
    assert error.__context__ is None
    assert error.__cause__ is None
    for mark in marks:
        assert not any(mark in text for text in report)


def test_a_successful_send_logs_nothing_with_the_text(
    conversation, interested, clock, monkeypatch, caplog
):
    watch_logs(monkeypatch, caplog)

    send(interested, conversation, SENTINEL, clock)

    assert SENTINEL not in caplog.text


def test_the_other_services_log_nothing_with_the_text(
    conversation, interested, owner, clock, monkeypatch, caplog
):
    row, _ = send(interested, conversation, SENTINEL, clock)
    watch_logs(monkeypatch, caplog)

    mark_read(
        user_id=owner.pk,
        conversation_public_id=conversation.public_id,
        up_to_public_id=row["public_id"],
        clock=clock,
    )

    assert SENTINEL not in caplog.text


def test_a_rejected_text_leaves_no_trace_of_it(
    conversation, interested, clock, caplog, monkeypatch
):
    watch_logs(monkeypatch, caplog)

    with pytest.raises(MessageInputError) as refused:
        send(interested, conversation, SENTINEL + "\x00", clock)

    assert_text_free(refused.value, caplog, SENTINEL)


def test_the_limit_error_leaves_no_trace_of_the_text(
    conversation, interested, clock, caplog, monkeypatch
):
    for number in range(MESSAGES_PER_WINDOW):
        send(interested, conversation, f"mensaje {number}", clock)
    watch_logs(monkeypatch, caplog)

    with pytest.raises(LimitReached) as refused:
        send(interested, conversation, SENTINEL, clock)

    assert_text_free(refused.value, caplog, SENTINEL)


def test_a_reused_attempt_id_leaves_no_trace_of_either_text(
    conversation, interested, clock, caplog, monkeypatch
):
    client_id = str(uuid.uuid4())
    send(interested, conversation, OTHER_SENTINEL, clock, client_id)
    watch_logs(monkeypatch, caplog)

    with pytest.raises(MessageInputError) as refused:
        send(interested, conversation, SENTINEL, clock, client_id)

    assert_text_free(refused.value, caplog, SENTINEL, OTHER_SENTINEL)


def test_an_unexpected_failure_does_not_show_the_text_in_its_report(
    conversation, interested, clock, monkeypatch
):
    def boom(**kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(services, "recent_message_count", boom)

    with pytest.raises(RuntimeError) as failed:
        send(interested, conversation, SENTINEL, clock)

    assert SENTINEL not in frame_variables(failed.value)


def test_a_failure_in_the_send_view_does_not_show_the_text_in_its_report(
    conversation, interested, monkeypatch
):
    def boom(**kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(views, "send_message", boom)
    body = {"client_id": str(uuid.uuid4()), "text": SENTINEL}

    with pytest.raises(RuntimeError) as failed:
        post_json(logged_in(interested), messages_url(conversation.public_id), body)

    assert SENTINEL not in frame_variables(failed.value)


def test_the_send_service_hides_every_variable_from_the_error_report():
    assert send_message.sensitive_variables == "__ALL__"


def test_opening_does_not_log_the_asset_in_the_error(
    asset, owner, clock, caplog, monkeypatch
):
    watch_logs(monkeypatch, caplog)

    with pytest.raises(OwnAsset) as refused:
        open_conversation(
            user_id=owner.pk, asset_public_id=asset.public_id, clock=clock
        )

    assert str(asset.public_id) not in str(refused.value)
    assert refused.value.__context__ is None
