import pytest
from django.core.management import call_command
from django.db import connection, transaction

from apps.messaging.models import Conversation, Message

pytestmark = pytest.mark.django_db

KEY_COLUMNS = ("asset_id", "interested_id", "owner_id")


def nullable_columns():
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT column_name FROM information_schema.columns"
            " WHERE table_name = 'messaging_conversation'"
            " AND column_name = ANY(%s) AND is_nullable = 'YES'",
            [list(KEY_COLUMNS)],
        )
        return {row[0] for row in cursor.fetchall()}


def test_reverting_deletes_detached_conversations_and_keeps_the_intact_ones(
    conversation, make_conversation, make_message, stranger
):
    intact = conversation
    make_message()
    detached = make_conversation(the_interested=stranger)
    make_message(the_conversation=detached, sender=stranger)
    Conversation.objects.filter(pk=detached.pk).update(owner=None)
    assert nullable_columns() == set(KEY_COLUMNS)

    with transaction.atomic():
        call_command("migrate", "messaging", "0001_initial", verbosity=0)

        assert nullable_columns() == set()
        assert not Conversation.objects.filter(pk=detached.pk).exists()
        assert not Message.objects.filter(conversation_id=detached.pk).exists()
        assert Conversation.objects.filter(pk=intact.pk).exists()
        assert Message.objects.filter(conversation_id=intact.pk).count() == 1
        # Esto deshace la reversión para los demás tests
        transaction.set_rollback(True)

    assert nullable_columns() == set(KEY_COLUMNS)
    assert Conversation.objects.filter(pk=detached.pk).exists()
