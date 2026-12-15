import uuid

import pytest
from django.contrib import admin
from django.db import IntegrityError, connection, transaction
from django.db.models import ProtectedError

from apps.messaging.models import Conversation, Message
from apps.messaging.tests.conftest import NOW

pytestmark = pytest.mark.django_db


def violated(action):
    with pytest.raises(IntegrityError) as caught, transaction.atomic():
        action()
    return caught.value.__cause__.diag.constraint_name


def new_message(conversation, sender, text="hola", client_id=None):
    return Message(
        conversation=conversation,
        sender=sender,
        client_id=client_id or uuid.uuid4(),
        text=text,
        created_at=NOW,
    )


def test_a_pair_of_asset_and_interested_has_a_single_conversation(
    conversation, asset, interested, owner
):
    name = violated(
        lambda: Conversation.objects.create(
            asset=asset, interested=interested, owner=owner, created_at=NOW
        )
    )

    assert name == "messaging_conversation_unique_pair"


def test_another_interested_can_open_the_same_asset(
    conversation, asset, stranger, owner
):
    other = Conversation.objects.create(
        asset=asset, interested=stranger, owner=owner, created_at=NOW
    )

    assert other.pk != conversation.pk


def test_the_owner_cannot_be_the_interested(asset, owner):
    name = violated(
        lambda: Conversation.objects.create(
            asset=asset, interested=owner, owner=owner, created_at=NOW
        )
    )

    assert name == "messaging_conversation_not_self"


def test_a_conversation_starts_without_activity_and_with_a_public_id(conversation):
    assert conversation.last_message_at is None
    assert isinstance(conversation.public_id, uuid.UUID)


def test_the_public_id_of_a_conversation_is_unique(
    conversation, asset, stranger, owner
):
    name = violated(
        lambda: Conversation.objects.create(
            public_id=conversation.public_id,
            asset=asset,
            interested=stranger,
            owner=owner,
            created_at=NOW,
        )
    )

    assert name == "messaging_conversation_public_id_key"


def test_an_attempt_id_is_unique_per_conversation_and_sender(
    conversation, interested, make_message
):
    first = make_message()

    name = violated(
        lambda: new_message(conversation, interested, client_id=first.client_id).save()
    )

    assert name == "messaging_message_unique_attempt"


def test_the_same_attempt_id_is_allowed_for_the_other_sender(
    conversation, owner, make_message
):
    first = make_message()

    new_message(conversation, owner, client_id=first.client_id).save()

    assert Message.objects.count() == 2


def test_the_same_attempt_id_is_allowed_in_another_conversation(
    conversation, make_conversation, make_message, stranger, interested
):
    first = make_message()
    other = make_conversation(the_interested=stranger)

    new_message(other, stranger, client_id=first.client_id).save()

    assert Message.objects.count() == 2


@pytest.mark.parametrize("length", [1, 2000])
def test_the_text_length_limits_are_accepted(conversation, interested, length):
    new_message(conversation, interested, text="a" * length).save()

    assert Message.objects.get().text == "a" * length


@pytest.mark.parametrize("length", [0, 2001])
def test_the_database_rejects_a_text_out_of_range(conversation, interested, length):
    name = violated(
        lambda: new_message(conversation, interested, text="a" * length).save()
    )

    assert name == "messaging_message_text_length"


def test_the_length_counts_code_points_in_the_database(conversation, interested):
    new_message(conversation, interested, text="\U0001f600" * 2000).save()

    assert Message.objects.count() == 1


def test_a_new_message_is_unread(make_message):
    assert make_message().read_at is None


def protected(instance):
    with pytest.raises(ProtectedError), transaction.atomic():
        instance.delete()


def test_deleting_the_interested_account_is_protected(conversation, interested):
    protected(interested)


def test_deleting_the_conversation_owner_copy_is_protected(
    asset, interested, stranger, make_user
):
    # El dueño de la conversación solo aparece en ella: no lo protege ningún bien
    sole_owner = make_user()
    Conversation.objects.create(
        asset=asset, interested=stranger, owner=sole_owner, created_at=NOW
    )

    protected(sole_owner)


def test_deleting_the_asset_is_protected(conversation, asset):
    protected(asset)


def test_deleting_a_conversation_with_messages_is_protected(conversation, make_message):
    make_message()

    protected(conversation)


def test_deleting_the_sender_of_a_message_is_protected(make_message, make_user):
    # El remitente solo aparece en el mensaje: ninguna otra clave lo protege
    sole_sender = make_user()
    make_message(sender=sole_sender)

    protected(sole_sender)


@pytest.mark.parametrize("key", ["asset", "interested", "owner"])
def test_each_key_of_a_conversation_can_become_null(conversation, key):
    Conversation.objects.filter(pk=conversation.pk).update(**{key: None})

    conversation.refresh_from_db()
    assert getattr(conversation, f"{key}_id") is None


def test_the_unique_pair_does_not_hold_rows_whose_asset_is_null(
    asset, interested, owner
):
    for _ in range(2):
        Conversation.objects.create(
            asset=None, interested=interested, owner=owner, created_at=NOW
        )

    assert Conversation.objects.filter(asset__isnull=True).count() == 2


def test_the_remaining_keys_stay_protected_after_one_becomes_null(
    conversation, interested
):
    Conversation.objects.filter(pk=conversation.pk).update(owner=None)

    protected(interested)


def test_no_messaging_model_is_in_the_admin_site():
    registered = {model._meta.app_label for model in admin.site._registry}

    assert "messaging" not in registered


def test_the_expected_indexes_exist_with_their_exact_names(conversation):
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT indexname, indexdef FROM pg_indexes "
            "WHERE tablename IN ('messaging_conversation', 'messaging_message')"
        )
        indexes = dict(cursor.fetchall())

    expected = {
        "messaging_conv_interested_open",
        "messaging_conv_owner_activity",
        "messaging_msg_conversation_id",
        "messaging_msg_sender_recent",
        "messaging_msg_unread",
    }
    assert expected <= set(indexes)
    assert "WHERE (read_at IS NULL)" in indexes["messaging_msg_unread"]
