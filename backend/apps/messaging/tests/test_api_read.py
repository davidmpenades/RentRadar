import uuid
from datetime import timedelta

import pytest

from apps.messaging.models import Message
from apps.messaging.tests.conftest import NOW
from apps.messaging.tests.helpers import (
    logged_in,
    post_json,
    read_url,
    use_timer,
)

pytestmark = pytest.mark.django_db


def mark(user, conversation, up_to, **extra):
    return post_json(
        logged_in(user),
        read_url(conversation.public_id),
        {"up_to": str(up_to)},
        **extra,
    )


def read_state():
    return {
        message.text: message.read_at is not None
        for message in Message.objects.order_by("pk")
    }


@pytest.fixture
def received(conversation, owner, make_message):
    # Tres mensajes del propietario para el interesado
    return [
        make_message(
            sender=owner, text=f"r{number}", created_at=NOW + timedelta(seconds=number)
        )
        for number in range(3)
    ]


def test_marking_reads_what_was_received_up_to_the_message(
    conversation, interested, received
):
    response = mark(interested, conversation, received[1].public_id)

    assert response.status_code == 200
    assert response.json() == {"unread_conversations": 1}
    assert read_state() == {"r0": True, "r1": True, "r2": False}


def test_marking_the_last_one_leaves_no_unread_conversation(
    conversation, interested, received
):
    response = mark(interested, conversation, received[2].public_id)

    assert response.json() == {"unread_conversations": 0}


def test_marking_is_idempotent(conversation, interested, received):
    first = mark(interested, conversation, received[2].public_id)
    state = read_state()
    stamps = list(Message.objects.order_by("pk").values_list("read_at", flat=True))

    second = mark(interested, conversation, received[2].public_id)

    assert first.json() == second.json()
    assert read_state() == state
    assert (
        list(Message.objects.order_by("pk").values_list("read_at", flat=True)) == stamps
    )


def test_the_own_messages_of_the_reader_do_not_change(
    conversation, interested, make_message, received
):
    own = make_message(sender=interested, text="mío", created_at=NOW)

    mark(interested, conversation, own.public_id)

    assert read_state() == {"r0": True, "r1": True, "r2": True, "mío": False}
    assert Message.objects.get(pk=own.pk).read_at is None


def test_the_response_counts_conversations_with_unread_messages(
    conversation,
    interested,
    owner,
    make_asset,
    make_conversation,
    make_message,
    received,
):
    other = make_conversation(the_asset=make_asset(title="Otro"))
    make_message(the_conversation=other, sender=owner)

    response = mark(interested, conversation, received[2].public_id)

    assert response.json() == {"unread_conversations": 1}


@pytest.mark.parametrize("up_to", ["no-es-un-uuid", "", "A" * 36, str(uuid.uuid4())])
def test_an_up_to_that_is_malformed_or_unknown_is_the_same_400(
    conversation, interested, received, up_to
):
    response = post_json(
        logged_in(interested), read_url(conversation.public_id), {"up_to": up_to}
    )

    assert response.status_code == 400
    assert response.json() == {
        "code": "invalid_fields",
        "params": {"up_to": ["message_invalid"]},
    }
    assert read_state() == {"r0": False, "r1": False, "r2": False}


def test_a_missing_up_to_is_the_same_400(conversation, interested, received):
    response = post_json(logged_in(interested), read_url(conversation.public_id), {})

    assert response.status_code == 400
    assert response.json()["params"] == {"up_to": ["message_invalid"]}


def test_an_up_to_of_another_conversation_is_the_same_400(
    conversation,
    interested,
    owner,
    received,
    make_conversation,
    make_asset,
    make_message,
):
    other = make_conversation(the_asset=make_asset(title="Otro"))
    foreign = make_message(the_conversation=other, sender=owner)

    response = mark(interested, conversation, foreign.public_id)

    assert response.status_code == 400
    assert response.json()["params"] == {"up_to": ["message_invalid"]}
    assert Message.objects.get(pk=foreign.pk).read_at is None


def test_an_up_to_of_the_wrong_type_is_an_invalid_request(
    conversation, interested, received
):
    response = post_json(
        logged_in(interested), read_url(conversation.public_id), {"up_to": 5}
    )

    assert response.status_code == 400
    assert response.json() == {"code": "invalid_request"}


def test_a_body_over_1024_bytes_is_a_413(conversation, interested, received):
    response = logged_in(interested).post(
        read_url(conversation.public_id),
        "{}",
        content_type="application/json",
        CONTENT_LENGTH="1025",
    )

    assert response.status_code == 413
    assert read_state() == {"r0": False, "r1": False, "r2": False}


def test_marking_counts_against_the_read_allowance(
    monkeypatch, conversation, interested, received
):
    use_timer(monkeypatch)
    for _ in range(120):
        assert mark(interested, conversation, received[0].public_id).status_code == 200

    response = mark(interested, conversation, received[0].public_id)

    assert response.status_code == 429
    assert response["Retry-After"] == str(response.json()["retry_after"])
