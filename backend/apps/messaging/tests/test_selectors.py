import uuid
from datetime import timedelta

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.messaging.models import Conversation, Message
from apps.messaging.selectors import (
    conversation_for_participant,
    conversations_opened_since,
    interested_conversation,
    message_by_attempt,
    message_id_in,
    participant_condition,
    recent_message_count,
    unread_conversation_count,
    unread_counts,
)
from apps.messaging.tests.conftest import NOW

pytestmark = pytest.mark.django_db

MISSING = uuid.UUID(int=1)


def visible_to(user):
    return set(
        Conversation.objects.filter(participant_condition(user.pk)).values_list(
            "pk", flat=True
        )
    )


def test_the_interested_sees_their_conversation_even_without_messages(
    conversation, interested
):
    assert visible_to(interested) == {conversation.pk}


def test_the_owner_does_not_see_a_conversation_without_messages(conversation, owner):
    assert visible_to(owner) == set()


def test_the_owner_sees_it_from_the_first_message(conversation, owner, make_message):
    make_message()

    assert visible_to(owner) == {conversation.pk}


def test_a_third_person_never_sees_it(conversation, stranger, make_message):
    make_message()

    assert visible_to(stranger) == set()


def test_the_interested_who_owns_other_assets_sees_both_roles(
    conversation, make_asset, make_conversation, interested, owner, make_message
):
    own_asset = make_asset(owner_user=interested)
    received = make_conversation(
        the_asset=own_asset, the_interested=owner, the_owner=interested
    )
    make_message(the_conversation=received, sender=owner)

    assert visible_to(interested) == {conversation.pk, received.pk}


def test_the_row_of_a_participant_carries_the_role_and_the_ids(
    conversation, interested, owner, make_message
):
    make_message()

    as_interested = conversation_for_participant(
        public_id=conversation.public_id, user_id=interested.pk
    )
    as_owner = conversation_for_participant(
        public_id=conversation.public_id, user_id=owner.pk
    )

    assert as_interested == {
        "pk": conversation.pk,
        "public_id": conversation.public_id,
        "interested_id": interested.pk,
        "owner_id": owner.pk,
        "role": "interested",
    }
    assert as_owner == {**as_interested, "role": "owner"}


def test_a_third_person_and_a_missing_id_get_the_same_none(
    conversation, stranger, make_message
):
    make_message()

    foreign = conversation_for_participant(
        public_id=conversation.public_id, user_id=stranger.pk
    )
    missing = conversation_for_participant(public_id=MISSING, user_id=stranger.pk)

    assert foreign is None
    assert missing is None


def test_the_owner_gets_none_for_a_conversation_without_messages(conversation, owner):
    row = conversation_for_participant(
        public_id=conversation.public_id, user_id=owner.pk
    )

    assert row is None


def test_the_conversation_of_a_pair_is_found_by_the_asset_and_the_interested(
    conversation, asset, interested, stranger
):
    row = interested_conversation(
        asset_public_id=asset.public_id, interested_id=interested.pk
    )

    assert row["pk"] == conversation.pk
    assert row["role"] == "interested"
    assert (
        interested_conversation(
            asset_public_id=asset.public_id, interested_id=stranger.pk
        )
        is None
    )


def test_the_attempt_of_a_sender_is_found_only_in_its_conversation(
    conversation, interested, owner, make_message
):
    message = make_message()
    found = message_by_attempt(
        conversation_id=conversation.pk,
        sender_id=interested.pk,
        client_id=message.client_id,
    )

    assert found["pk"] == message.pk
    assert found["text"] == "hola"
    assert (
        message_by_attempt(
            conversation_id=conversation.pk,
            sender_id=owner.pk,
            client_id=message.client_id,
        )
        is None
    )


def test_a_message_id_is_resolved_only_inside_its_conversation(
    conversation, make_conversation, stranger, make_message
):
    message = make_message()
    other = make_conversation(the_interested=stranger)

    assert (
        message_id_in(conversation_id=conversation.pk, public_id=message.public_id)
        == message.pk
    )
    assert message_id_in(conversation_id=other.pk, public_id=message.public_id) is None
    assert message_id_in(conversation_id=conversation.pk, public_id=MISSING) is None


def test_the_recent_count_returns_the_count_and_the_oldest_of_the_window(
    interested, make_message
):
    old = make_message(created_at=NOW - timedelta(seconds=90))
    first = make_message(created_at=NOW - timedelta(seconds=40))
    make_message(created_at=NOW - timedelta(seconds=10))

    count, oldest = recent_message_count(
        sender_id=interested.pk, since=NOW - timedelta(seconds=60)
    )

    assert count == 2
    assert oldest == first.created_at
    assert old.created_at < NOW - timedelta(seconds=60)


def test_a_message_exactly_at_the_start_of_the_window_is_outside_it(
    interested, make_message
):
    make_message(created_at=NOW - timedelta(seconds=60))

    count, oldest = recent_message_count(
        sender_id=interested.pk, since=NOW - timedelta(seconds=60)
    )

    assert (count, oldest) == (0, None)


def test_the_recent_count_ignores_the_messages_of_other_senders(owner, make_message):
    make_message()

    count, _ = recent_message_count(sender_id=owner.pk, since=NOW - timedelta(days=1))

    assert count == 0


def test_the_opened_count_returns_the_count_and_the_oldest_of_the_window(
    interested, make_conversation, make_asset
):
    first = make_conversation()
    Conversation.objects.filter(pk=first.pk).update(created_at=NOW - timedelta(hours=5))
    second = make_asset(title="Martillo")
    make_conversation(the_asset=second)

    count, oldest = conversations_opened_since(
        interested_id=interested.pk, since=NOW - timedelta(hours=24)
    )

    assert count == 2
    assert oldest == NOW - timedelta(hours=5)


def test_the_unread_count_counts_conversations_not_messages(
    conversation, make_asset, make_conversation, owner, interested, make_message
):
    make_message(sender=owner)
    make_message(sender=owner)
    other = make_conversation(the_asset=make_asset(title="Martillo"))
    make_message(the_conversation=other, sender=owner)

    assert unread_conversation_count(user_id=interested.pk) == 2


def test_the_own_messages_never_count_as_unread(conversation, interested, make_message):
    make_message(sender=interested)

    assert unread_conversation_count(user_id=interested.pk) == 0


def test_the_owner_counts_what_the_interested_wrote(conversation, owner, make_message):
    make_message()

    assert unread_conversation_count(user_id=owner.pk) == 1


def test_a_read_message_does_not_count(conversation, interested, owner, make_message):
    make_message(sender=owner, read_at=NOW)

    assert unread_conversation_count(user_id=interested.pk) == 0


def test_a_conversation_without_messages_does_not_count(conversation, interested):
    assert unread_conversation_count(user_id=interested.pk) == 0


def test_a_third_person_has_no_unread_conversations(
    conversation, stranger, make_message
):
    make_message()

    assert unread_conversation_count(user_id=stranger.pk) == 0


def test_the_unread_count_is_one_query_whatever_the_number_of_conversations(
    conversation, make_asset, make_conversation, owner, interested, make_message
):
    def queries():
        with CaptureQueriesContext(connection) as captured:
            unread_conversation_count(user_id=interested.pk)
        return len(captured.captured_queries)

    make_message(sender=owner)
    one = queries()
    for number in range(5):
        other = make_conversation(the_asset=make_asset(title=f"Bien {number}"))
        make_message(the_conversation=other, sender=owner)

    assert queries() == one == 1
    assert Message.objects.count() == 6


def test_the_counts_of_several_accounts_come_from_one_query(
    conversation,
    make_asset,
    make_conversation,
    owner,
    interested,
    stranger,
    make_message,
):
    make_message(sender=owner)
    second = make_conversation(the_asset=make_asset(title="Martillo"))
    make_message(the_conversation=second, sender=interested)
    make_message(the_conversation=second, sender=interested)

    with CaptureQueriesContext(connection) as captured:
        counts = unread_counts(user_ids=[interested.pk, owner.pk, stranger.pk])

    assert counts == {interested.pk: 1, owner.pk: 1, stranger.pk: 0}
    assert len(captured.captured_queries) == 1


def test_the_counts_agree_with_the_count_of_one_account(
    conversation, make_asset, make_conversation, owner, interested, make_message
):
    make_message(sender=owner, read_at=NOW)
    make_message(sender=owner)
    other = make_conversation(the_asset=make_asset(title="Martillo"))
    make_message(the_conversation=other, sender=owner)

    counts = unread_counts(user_ids={interested.pk, owner.pk})

    assert counts == {
        user.pk: unread_conversation_count(user_id=user.pk)
        for user in (interested, owner)
    }
