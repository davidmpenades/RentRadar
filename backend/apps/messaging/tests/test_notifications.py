import asyncio
import logging
import uuid

import pytest
from asgiref.sync import async_to_sync
from channels.layers import InMemoryChannelLayer, get_channel_layer

from apps.messaging import notifications
from apps.messaging.errors import MessageInputError
from apps.messaging.models import Message
from apps.messaging.notifications import publish, user_group
from apps.messaging.services import mark_read, open_conversation, send_message
from apps.messaging.tests.helpers import (
    logged_in,
    messages_url,
    post_json,
)

pytestmark = pytest.mark.django_db

SENTINEL = "zq7k-sentinel-text-4f1a"
NOTICE_KEYS = {"type", "conversation_id", "unread_conversations"}


def listen(layer, user, channel):
    async_to_sync(layer.group_add)(user_group(user.pk), channel)


def receive_all(layer, channel):
    async def drain():
        found = []
        while True:
            try:
                found.append(await asyncio.wait_for(layer.receive(channel), 0.02))
            except TimeoutError:
                return found

    return async_to_sync(drain)()


def send(user, conversation, clock, text="hola"):
    return send_message(
        user_id=user.pk,
        conversation_public_id=conversation.public_id,
        client_id=str(uuid.uuid4()),
        raw_text=text,
        clock=clock,
    )


def read(user, conversation, up_to, clock):
    return mark_read(
        user_id=user.pk,
        conversation_public_id=conversation.public_id,
        up_to_public_id=up_to.public_id,
        clock=clock,
    )


def test_the_test_channel_layer_is_the_one_in_memory(layer):
    # Sin esto, los tests escribirían en un Redis real
    assert isinstance(get_channel_layer(), InMemoryChannelLayer)


def test_the_group_of_an_account_is_ascii_and_short():
    assert user_group(7) == "u.7"
    assert len(user_group(2**31 - 1)) < 100


# Cuándo se publica


def test_nothing_is_published_before_the_commit(
    layer, conversation, interested, owner, clock, django_capture_on_commit_callbacks
):
    listen(layer, owner, "owner-tab")

    with django_capture_on_commit_callbacks(execute=False) as callbacks:
        send(interested, conversation, clock)

    assert len(callbacks) == 1
    assert receive_all(layer, "owner-tab") == []
    callbacks[0]()
    assert len(receive_all(layer, "owner-tab")) == 1


def test_a_new_message_reaches_the_recipient_and_the_sender_with_their_own_count(
    layer, conversation, interested, owner, clock, django_capture_on_commit_callbacks
):
    listen(layer, owner, "owner-tab")
    listen(layer, interested, "interested-tab")

    with django_capture_on_commit_callbacks(execute=True):
        send(interested, conversation, clock)

    (to_owner,) = receive_all(layer, "owner-tab")
    (to_interested,) = receive_all(layer, "interested-tab")
    assert to_owner["unread_conversations"] == 1
    assert to_interested["unread_conversations"] == 0
    for delivered in (to_owner, to_interested):
        assert delivered["type"] == "conversation.changed"
        assert delivered["conversation_id"] == str(conversation.public_id)


def test_the_notice_has_exactly_three_keys_and_no_text(
    layer, conversation, interested, owner, clock, django_capture_on_commit_callbacks
):
    listen(layer, owner, "owner-tab")
    listen(layer, interested, "interested-tab")

    with django_capture_on_commit_callbacks(execute=True):
        send(interested, conversation, clock, text=SENTINEL)

    delivered = receive_all(layer, "owner-tab") + receive_all(layer, "interested-tab")
    assert len(delivered) == 2
    for notice in delivered:
        assert set(notice) == NOTICE_KEYS
        assert SENTINEL not in repr(notice)


def test_the_account_of_a_third_person_receives_nothing(
    layer,
    conversation,
    interested,
    stranger,
    clock,
    django_capture_on_commit_callbacks,
):
    listen(layer, stranger, "stranger-tab")

    with django_capture_on_commit_callbacks(execute=True):
        send(interested, conversation, clock)

    assert receive_all(layer, "stranger-tab") == []


def test_a_retry_with_the_same_attempt_publishes_nothing_more(
    layer, conversation, interested, owner, clock, django_capture_on_commit_callbacks
):
    listen(layer, owner, "owner-tab")
    attempt = str(uuid.uuid4())
    kwargs = {
        "user_id": interested.pk,
        "conversation_public_id": conversation.public_id,
        "client_id": attempt,
        "raw_text": "hola",
        "clock": clock,
    }
    with django_capture_on_commit_callbacks(execute=True):
        send_message(**kwargs)
    receive_all(layer, "owner-tab")

    with django_capture_on_commit_callbacks(execute=True) as callbacks:
        send_message(**kwargs)

    assert callbacks == []
    assert receive_all(layer, "owner-tab") == []


def test_a_rejected_message_publishes_nothing(
    layer, conversation, interested, owner, clock, django_capture_on_commit_callbacks
):
    listen(layer, owner, "owner-tab")

    with (
        django_capture_on_commit_callbacks(execute=True) as callbacks,
        pytest.raises(MessageInputError),
    ):
        send(interested, conversation, clock, text="")

    assert callbacks == []
    assert receive_all(layer, "owner-tab") == []


def test_marking_as_read_notifies_only_who_marks_with_the_new_count(
    layer,
    conversation,
    interested,
    owner,
    make_message,
    clock,
    django_capture_on_commit_callbacks,
):
    message = make_message(sender=owner)
    listen(layer, interested, "interested-tab")
    listen(layer, owner, "owner-tab")

    with django_capture_on_commit_callbacks(execute=True):
        read(interested, conversation, message, clock)

    (own,) = receive_all(layer, "interested-tab")
    assert own["unread_conversations"] == 0
    assert set(own) == NOTICE_KEYS
    assert receive_all(layer, "owner-tab") == []


def test_marking_again_changes_nothing_and_publishes_nothing(
    layer,
    conversation,
    interested,
    owner,
    make_message,
    clock,
    django_capture_on_commit_callbacks,
):
    message = make_message(sender=owner)
    with django_capture_on_commit_callbacks(execute=True):
        read(interested, conversation, message, clock)
    listen(layer, interested, "interested-tab")

    with django_capture_on_commit_callbacks(execute=True) as callbacks:
        read(interested, conversation, message, clock)

    assert callbacks == []
    assert receive_all(layer, "interested-tab") == []


def test_marking_only_the_own_messages_publishes_nothing(
    layer,
    conversation,
    interested,
    make_message,
    clock,
    django_capture_on_commit_callbacks,
):
    mine = make_message(sender=interested)

    with django_capture_on_commit_callbacks(execute=True) as callbacks:
        read(interested, conversation, mine, clock)

    assert callbacks == []


def test_opening_a_conversation_publishes_nothing(
    layer, asset, interested, clock, django_capture_on_commit_callbacks
):
    with django_capture_on_commit_callbacks(execute=True) as callbacks:
        open_conversation(
            user_id=interested.pk, asset_public_id=asset.public_id, clock=clock
        )

    assert callbacks == []


# Sin capa o con una capa que falla


def test_without_a_channel_layer_it_publishes_nothing_and_asks_nothing(
    conversation,
    interested,
    clock,
    monkeypatch,
    django_capture_on_commit_callbacks,
    django_assert_num_queries,
):
    monkeypatch.setattr(notifications, "get_channel_layer", lambda: None)

    with django_capture_on_commit_callbacks(execute=False) as callbacks:
        send(interested, conversation, clock)

    with django_assert_num_queries(0):
        callbacks[0]()


class FailingLayer:
    async def group_send(self, group, message):
        raise RuntimeError(SENTINEL)


class HangingLayer:
    async def group_send(self, group, message):
        await asyncio.sleep(30)


def post_message(user, conversation, text):
    body = {"client_id": str(uuid.uuid4()), "text": text}
    return post_json(logged_in(user), messages_url(conversation.public_id), body)


@pytest.mark.parametrize(
    "broken, error_name",
    [(FailingLayer, "RuntimeError"), (HangingLayer, "TimeoutError")],
)
def test_a_layer_that_fails_or_hangs_keeps_the_message_and_logs_no_text(
    conversation,
    interested,
    owner,
    monkeypatch,
    caplog,
    django_capture_on_commit_callbacks,
    broken,
    error_name,
):
    monkeypatch.setattr(notifications, "get_channel_layer", broken)
    monkeypatch.setattr(notifications, "PUBLISH_TIMEOUT", 0.05)
    caplog.set_level(logging.DEBUG)

    with django_capture_on_commit_callbacks(execute=True):
        response = post_message(interested, conversation, SENTINEL)

    assert response.status_code == 201
    assert Message.objects.filter(conversation=conversation).count() == 1
    failures = [
        r for r in caplog.records if "realtime publish failed" in r.getMessage()
    ]
    assert len(failures) == 2
    assert {r.getMessage() for r in failures} == {
        f"realtime publish failed: {error_name} {user_group(owner.pk)}",
        f"realtime publish failed: {error_name} {user_group(interested.pk)}",
    }
    assert SENTINEL not in caplog.text
    assert all(r.exc_info is None for r in failures)


def test_publish_fails_quietly_with_the_type_and_the_group(caplog):
    caplog.set_level(logging.DEBUG)

    publish(
        "u.1",
        {"type": "conversation.changed"},
        get_layer=FailingLayer,
        timeout=1.0,
    )

    assert "realtime publish failed: RuntimeError u.1" in caplog.text
    assert SENTINEL not in caplog.text


def test_publish_with_no_layer_does_nothing():
    publish("u.1", {}, get_layer=lambda: None, timeout=1.0)
