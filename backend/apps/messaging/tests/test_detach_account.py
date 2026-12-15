from datetime import timedelta

import pytest
from django.db import connection

from apps.messaging import services
from apps.messaging.models import Conversation, Message
from apps.messaging.selectors import (
    conversation_detail,
    inbox_page,
    unread_conversation_count,
    unread_counts,
)
from apps.messaging.services import detach_account
from apps.messaging.tests.conftest import NOW

pytestmark = pytest.mark.django_db

SENTINEL = "texto-centinela-de-la-cuenta-borrada"


@pytest.fixture(autouse=True)
def no_notices(monkeypatch):
    def refuse(**kwargs):
        raise AssertionError("borrar una cuenta no avisa en tiempo real")

    monkeypatch.setattr(services, "announce_after_commit", refuse)


@pytest.fixture
def talk(conversation, make_message, interested, owner):
    # Escribe la interesada, responde la propietaria y vuelve a escribir la interesada
    first = make_message(sender=interested, text="hola", created_at=NOW)
    reply = make_message(
        sender=owner, text="te respondo", created_at=NOW + timedelta(minutes=1)
    )
    last = make_message(
        sender=interested, text=SENTINEL, created_at=NOW + timedelta(minutes=2)
    )
    return first, reply, last


def messages_of(conversation):
    return list(
        Message.objects.filter(conversation=conversation)
        .order_by("created_at")
        .values_list("text", flat=True)
    )


def test_the_survivor_keeps_the_conversation_with_only_her_own_messages(
    conversation, talk, interested, owner
):
    detach_account(user_id=interested.pk)

    conversation.refresh_from_db()
    assert conversation.interested_id is None
    assert conversation.owner_id == owner.pk
    assert conversation.asset_id is not None
    assert messages_of(conversation) == ["te respondo"]


def test_when_the_owner_is_deleted_the_conversation_loses_owner_and_asset(
    conversation, talk, interested, owner
):
    detach_account(user_id=owner.pk)

    conversation.refresh_from_db()
    assert conversation.owner_id is None
    assert conversation.asset_id is None
    assert conversation.interested_id == interested.pk
    assert messages_of(conversation) == ["hola", SENTINEL]


def test_the_activity_is_the_last_message_of_the_survivor(
    conversation, talk, interested, owner
):
    # La borrada escribió después que la superviviente
    detach_account(user_id=interested.pk)

    conversation.refresh_from_db()
    assert conversation.last_message_at == NOW + timedelta(minutes=1)


def test_the_activity_follows_the_remaining_messages_when_the_owner_goes(
    conversation, talk, make_message, owner
):
    # La propietaria escribió la última: sin sus mensajes la actividad retrocede
    make_message(sender=owner, text="adiós", created_at=NOW + timedelta(minutes=3))

    detach_account(user_id=owner.pk)

    conversation.refresh_from_db()
    assert conversation.last_message_at == NOW + timedelta(minutes=2)


def test_the_unread_counts_ignore_the_deleted_messages(
    conversation, talk, interested, owner
):
    assert unread_conversation_count(user_id=owner.pk) == 1

    detach_account(user_id=interested.pk)

    assert unread_conversation_count(user_id=owner.pk) == 0
    assert unread_counts(user_ids=[owner.pk]) == {owner.pk: 0}
    rows, _ = inbox_page(user_id=owner.pk, after=None, limit=30)
    assert rows[0]["unread_count"] == 0
    assert rows[0]["last_preview"] == "te respondo"


def test_a_conversation_where_only_the_deleted_account_wrote_is_deleted(
    conversation, make_message, interested, owner
):
    make_message(sender=interested, text=SENTINEL)

    detach_account(user_id=interested.pk)

    assert not Conversation.objects.filter(pk=conversation.pk).exists()
    assert not Message.objects.exists()


def test_a_conversation_opened_without_writing_goes_with_the_owner(conversation, owner):
    detach_account(user_id=owner.pk)

    assert not Conversation.objects.exists()


def test_two_conversations_of_the_same_pair_are_both_kept(
    conversation, make_asset, make_conversation, make_message, interested, owner
):
    other = make_conversation(the_asset=make_asset(title="Otro"))
    make_message(sender=interested, text="uno")
    make_message(the_conversation=other, sender=interested, text="dos")

    detach_account(user_id=owner.pk)

    kept = Conversation.objects.order_by("pk")
    assert [c.owner_id for c in kept] == [None, None]
    assert [c.asset_id for c in kept] == [None, None]
    assert [c.interested_id for c in kept] == [interested.pk, interested.pk]


def test_deleting_the_survivor_afterwards_deletes_the_conversation(
    conversation, talk, interested, owner
):
    detach_account(user_id=interested.pk)

    detach_account(user_id=owner.pk)

    assert not Conversation.objects.exists()
    assert not Message.objects.exists()


def test_nothing_of_the_account_is_left_in_the_messages_table(
    conversation, talk, interested
):
    detach_account(user_id=interested.pk)

    assert not Message.objects.filter(sender_id=interested.pk).exists()
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT count(*) FROM messaging_message WHERE text = %s", [SENTINEL]
        )
        assert cursor.fetchone()[0] == 0


def test_the_conversations_of_others_are_left_alone(
    conversation,
    talk,
    make_user,
    make_asset,
    make_conversation,
    make_message,
    interested,
):
    third = make_user()
    fourth = make_user()
    foreign = make_conversation(
        the_asset=make_asset(owner_user=fourth),
        the_interested=third,
        the_owner=fourth,
    )
    make_message(the_conversation=foreign, sender=third, text="ajena")

    detach_account(user_id=interested.pk)

    foreign.refresh_from_db()
    assert (foreign.interested_id, foreign.owner_id) == (third.pk, fourth.pk)
    assert foreign.asset_id is not None
    assert messages_of(foreign) == ["ajena"]


def test_the_survivor_reads_the_detached_conversation_as_deleted(
    conversation, talk, interested, owner
):
    detach_account(user_id=interested.pk)

    detail = conversation_detail(public_id=conversation.public_id, user_id=owner.pk)
    assert detail["interested_id"] is None
    assert detail["other_display_name"] is None


def test_an_account_without_conversations_changes_nothing(
    conversation, talk, make_user
):
    detach_account(user_id=make_user().pk)

    assert Conversation.objects.count() == 1
    assert Message.objects.count() == 3
