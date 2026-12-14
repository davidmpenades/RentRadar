import json
import uuid
from datetime import timedelta

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.messaging.models import Conversation, Message
from apps.messaging.selectors import conversation_detail, inbox_page
from apps.messaging.services import send_message
from apps.messaging.tests.conftest import NOW
from apps.messaging.tests.helpers import (
    CONVERSATIONS,
    NOT_FOUND,
    conversation_url,
    logged_in,
    messages_url,
    post_json,
)
from apps.messaging.tests.test_notifications import (
    NOTICE_KEYS,
    listen,
    receive_all,
)
from apps.users.models import User

pytestmark = pytest.mark.django_db

OWNER_ALIAS = "Kqzv Centinela"
INTERESTED_ALIAS = "Wxyz Interesada"


def set_alias(user, value):
    User.objects.filter(pk=user.pk).update(display_name=value)


@pytest.fixture
def aliased(owner, interested):
    set_alias(owner, OWNER_ALIAS)
    set_alias(interested, INTERESTED_ALIAS)


def other_name_of(client, conversation):
    return client.get(conversation_url(conversation.public_id)).json()[
        "other_display_name"
    ]


def inbox_names(user):
    rows, _ = inbox_page(user_id=user.pk, after=None, limit=30)
    return {row["public_id"]: row["other_display_name"] for row in rows}


def detail_name(user, conversation):
    row = conversation_detail(public_id=conversation.public_id, user_id=user.pk)
    return row["other_display_name"]


# --- La otra parte no entrega su alias hasta su primer mensaje ---------------


def test_opening_gives_null_both_when_created_and_when_reopened(
    aliased, asset, interested
):
    first = post_json(
        logged_in(interested), CONVERSATIONS, {"asset_id": str(asset.public_id)}
    )
    again = post_json(
        logged_in(interested), CONVERSATIONS, {"asset_id": str(asset.public_id)}
    )

    assert (first.status_code, again.status_code) == (201, 200)
    assert first.json()["other_display_name"] is None
    assert again.json()["other_display_name"] is None
    assert OWNER_ALIAS not in first.content.decode() + again.content.decode()


def test_the_detail_of_the_interested_hides_the_owner_alias_after_writing_alone(
    aliased, conversation, interested, make_message
):
    make_message(sender=interested)

    response = logged_in(interested).get(conversation_url(conversation.public_id))

    assert response.json()["other_display_name"] is None
    assert OWNER_ALIAS not in response.content.decode()
    assert detail_name(interested, conversation) is None


def test_the_inbox_of_the_interested_hides_the_owner_alias_after_writing_alone(
    aliased, conversation, interested, make_message
):
    make_message(sender=interested)

    response = logged_in(interested).get(CONVERSATIONS)

    assert response.json()["results"][0]["other_display_name"] is None
    assert OWNER_ALIAS not in response.content.decode()
    assert inbox_names(interested) == {conversation.public_id: None}


def test_the_owner_gets_the_alias_of_the_interested_after_the_first_message(
    aliased, conversation, owner, interested, make_message
):
    make_message(sender=interested)

    assert other_name_of(logged_in(owner), conversation) == INTERESTED_ALIAS
    assert detail_name(owner, conversation) == INTERESTED_ALIAS
    assert inbox_names(owner) == {conversation.public_id: INTERESTED_ALIAS}


def test_each_side_gets_the_alias_of_the_other_once_both_have_written(
    aliased, conversation, owner, interested, make_message
):
    make_message(sender=interested)
    make_message(sender=owner)

    assert other_name_of(logged_in(interested), conversation) == OWNER_ALIAS
    assert other_name_of(logged_in(owner), conversation) == INTERESTED_ALIAS
    assert inbox_names(interested) == {conversation.public_id: OWNER_ALIAS}
    assert inbox_names(owner) == {conversation.public_id: INTERESTED_ALIAS}


def test_the_message_pages_never_carry_an_alias(
    aliased, conversation, owner, interested, make_message
):
    make_message(sender=interested)
    make_message(sender=owner)

    body = logged_in(interested).get(messages_url(conversation.public_id)).content

    assert OWNER_ALIAS.encode() not in body
    assert INTERESTED_ALIAS.encode() not in body


# --- Alias vigente: puesto, cambiado y quitado después -----------------------


def test_an_alias_set_after_writing_is_seen_with_its_current_value(
    conversation, owner, interested, make_message
):
    make_message(sender=owner)
    assert detail_name(interested, conversation) is None

    set_alias(owner, "Primero")
    assert detail_name(interested, conversation) == "Primero"
    set_alias(owner, "Segundo")
    assert detail_name(interested, conversation) == "Segundo"
    assert inbox_names(interested) == {conversation.public_id: "Segundo"}


def test_removing_the_alias_gives_null_and_never_an_empty_text(
    aliased, conversation, owner, interested, make_message
):
    make_message(sender=owner)
    set_alias(owner, "")

    assert detail_name(interested, conversation) is None
    assert inbox_names(interested) == {conversation.public_id: None}
    assert other_name_of(logged_in(interested), conversation) is None


def test_a_hidden_alias_and_no_alias_look_the_same(
    conversation, owner, interested, make_message
):
    # Sin alias y alias oculto por RF-6 dan la misma respuesta completa
    make_message(sender=interested)
    hidden_set = logged_in(interested).get(conversation_url(conversation.public_id))
    set_alias(owner, OWNER_ALIAS)
    hidden = logged_in(interested).get(conversation_url(conversation.public_id))
    set_alias(owner, "")
    unset = logged_in(interested).get(conversation_url(conversation.public_id))

    assert hidden.content == unset.content == hidden_set.content


def test_a_deactivated_other_party_keeps_the_alias_it_had(
    aliased, conversation, owner, interested, make_message
):
    make_message(sender=owner)
    User.objects.filter(pk=owner.pk).update(is_active=False)

    row = conversation_detail(public_id=conversation.public_id, user_id=interested.pk)

    assert row["other_display_name"] == OWNER_ALIAS
    assert row["asset_owner_active"] is False


# --- Terceros -----------------------------------------------------------------


def test_a_third_person_gets_the_usual_404_without_any_alias(
    aliased, conversation, stranger, make_message, owner
):
    make_message(sender=conversation.interested)
    make_message(sender=owner)

    response = logged_in(stranger).get(conversation_url(conversation.public_id))

    assert response.status_code == 404
    assert response.json() == NOT_FOUND
    assert OWNER_ALIAS not in response.content.decode()
    assert INTERESTED_ALIAS not in response.content.decode()
    assert detail_name_or_none(stranger, conversation) is None


def detail_name_or_none(user, conversation):
    row = conversation_detail(public_id=conversation.public_id, user_id=user.pk)
    return None if row is None else row["other_display_name"]


def test_the_alias_of_a_party_is_not_in_the_conversation_between_two_others(
    aliased, conversation, owner, interested, stranger, make_conversation, make_asset
):
    set_alias(stranger, "Tercera Persona")
    elsewhere = make_conversation(
        the_asset=make_asset(owner_user=stranger),
        the_interested=interested,
        the_owner=stranger,
    )
    for sender in (interested, stranger):
        Message.objects.create(
            conversation=elsewhere,
            sender=sender,
            text="hola",
            client_id=uuid.uuid4(),
            created_at=NOW,
        )
    Conversation.objects.filter(pk=elsewhere.pk).update(last_message_at=NOW)

    names = inbox_names(interested)

    assert names == {elsewhere.public_id: "Tercera Persona"}
    assert OWNER_ALIAS not in json.dumps(list(names.values()))


# --- Consultas ----------------------------------------------------------------


def count_queries(action):
    with CaptureQueriesContext(connection) as captured:
        action()
    return len(captured)


def test_the_inbox_makes_the_same_queries_with_one_and_with_six_conversations(
    aliased,
    conversation,
    owner,
    interested,
    make_asset,
    make_conversation,
    make_message,
):
    make_message(sender=interested)
    make_message(sender=owner)
    one = count_queries(lambda: inbox_names(interested))

    # Una mezcla: la otra parte escribe solo en las conversaciones pares
    for number in range(1, 6):
        extra = make_conversation(the_asset=make_asset(title=f"Bien {number}"))
        make_message(
            the_conversation=extra,
            sender=interested,
            created_at=NOW + timedelta(minutes=number),
        )
        if number % 2 == 0:
            make_message(
                the_conversation=extra,
                sender=owner,
                created_at=NOW + timedelta(minutes=number, seconds=30),
            )
    six = count_queries(lambda: inbox_names(interested))

    assert len(inbox_names(interested)) == 6
    assert one == six


def test_the_alias_adds_no_query_to_the_detail_nor_to_the_opening(
    conversation, owner, interested, asset, make_message
):
    make_message(sender=interested)
    make_message(sender=owner)
    client = logged_in(interested)
    body = {"asset_id": str(asset.public_id)}

    def detail():
        return client.get(conversation_url(conversation.public_id))

    def opening():
        return post_json(client, CONVERSATIONS, body)

    detail()
    opening()
    without_detail = count_queries(detail)
    without_opening = count_queries(opening)
    set_alias(owner, OWNER_ALIAS)
    with_detail = count_queries(detail)
    with_opening = count_queries(opening)

    assert detail().json()["other_display_name"] == OWNER_ALIAS
    assert with_detail == without_detail
    assert with_opening == without_opening


# --- Canal de avisos ----------------------------------------------------------


def test_the_notice_keeps_its_three_keys_and_carries_no_alias(
    aliased,
    layer,
    conversation,
    owner,
    interested,
    clock,
    django_capture_on_commit_callbacks,
):
    listen(layer, owner, "owner-tab")
    listen(layer, interested, "interested-tab")

    with django_capture_on_commit_callbacks(execute=True):
        send_message(
            user_id=interested.pk,
            conversation_public_id=conversation.public_id,
            client_id=str(uuid.uuid4()),
            raw_text="hola",
            clock=clock,
        )

    delivered = receive_all(layer, "owner-tab") + receive_all(layer, "interested-tab")
    assert len(delivered) == 2
    for notice in delivered:
        assert set(notice) == NOTICE_KEYS
        assert OWNER_ALIAS not in repr(notice)
        assert INTERESTED_ALIAS not in repr(notice)
