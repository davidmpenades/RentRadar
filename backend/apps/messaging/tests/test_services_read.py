from datetime import datetime, timedelta

import pytest

from apps.messaging.errors import ConversationNotFound, ReadMarkInvalid
from apps.messaging.models import Conversation, Message
from apps.messaging.services import mark_read
from apps.messaging.tests.conftest import MISSING, NOW

pytestmark = pytest.mark.django_db


def mark(user, the_conversation, up_to, clock):
    return mark_read(
        user_id=user.pk,
        conversation_public_id=the_conversation.public_id,
        up_to_public_id=up_to.public_id,
        clock=clock,
    )


def read_state():
    return {m.pk: m.read_at for m in Message.objects.all()}


def test_it_marks_only_what_the_reader_received_up_to_the_message(
    conversation, interested, owner, make_message, clock
):
    first = make_message(sender=owner)
    second = make_message(sender=owner)
    third = make_message(sender=owner)

    mark(interested, conversation, second, clock)

    state = read_state()
    assert state[first.pk] == NOW
    assert state[second.pk] == NOW
    assert state[third.pk] is None


def test_the_messages_of_the_reader_do_not_change(
    conversation, interested, owner, make_message, clock
):
    own = make_message(sender=interested)
    received = make_message(sender=owner)
    last = make_message(sender=owner)

    mark(interested, conversation, last, clock)

    state = read_state()
    assert state[own.pk] is None
    assert state[received.pk] == NOW


def test_the_other_participant_is_not_affected(
    conversation, interested, owner, make_message, clock
):
    sent_by_reader = make_message(sender=interested)
    received = make_message(sender=owner)

    mark(owner, conversation, received, clock)

    state = read_state()
    assert state[sent_by_reader.pk] == NOW
    assert state[received.pk] is None


def test_marking_again_changes_nothing_and_keeps_the_first_time(
    conversation, interested, owner, make_message, clock
):
    last = make_message(sender=owner)
    mark(interested, conversation, last, clock)
    clock.advance(minutes=10)

    unread = mark(interested, conversation, last, clock)

    assert unread == 0
    assert read_state() == {last.pk: NOW}


def test_a_message_that_arrives_after_the_one_marked_stays_unread(
    conversation, interested, owner, make_message, clock
):
    shown = make_message(sender=owner)
    arrived_later = make_message(sender=owner)

    unread = mark(interested, conversation, shown, clock)

    assert read_state()[arrived_later.pk] is None
    assert unread == 1


def test_it_returns_the_number_of_conversations_with_unread_messages(
    conversation, make_asset, make_conversation, interested, owner, make_message, clock
):
    shown = make_message(sender=owner)
    other = make_conversation(the_asset=make_asset(title="Martillo"))
    make_message(the_conversation=other, sender=owner)

    assert mark(interested, conversation, shown, clock) == 1


def test_the_time_comes_from_the_clock(
    conversation, interested, owner, make_message, clock
):
    last = make_message(sender=owner)
    clock.advance(hours=1)

    mark(interested, conversation, last, clock)

    assert read_state()[last.pk] == NOW + timedelta(hours=1)


def test_a_message_of_another_conversation_is_invalid(
    conversation, make_conversation, interested, stranger, owner, make_message, clock
):
    other = make_conversation(the_interested=stranger)
    foreign_message = make_message(the_conversation=other, sender=stranger)
    make_message(sender=owner)

    with pytest.raises(ReadMarkInvalid):
        mark(interested, conversation, foreign_message, clock)

    assert all(read_at is None for read_at in read_state().values())


def test_a_missing_message_is_invalid_like_a_foreign_one(
    conversation, interested, owner, make_message, clock
):
    make_message(sender=owner)

    with pytest.raises(ReadMarkInvalid):
        mark(interested, conversation, MISSING, clock)


def test_a_third_person_gets_not_found_before_anything_else(
    conversation, stranger, owner, make_message, clock
):
    message = make_message(sender=owner)

    with pytest.raises(ConversationNotFound):
        mark(stranger, conversation, message, clock)

    assert read_state() == {message.pk: None}


def test_a_clock_without_a_time_zone_is_refused(
    conversation, interested, owner, make_message
):
    last = make_message(sender=owner)

    with pytest.raises(ValueError, match="now_not_aware"):
        mark_read(
            user_id=interested.pk,
            conversation_public_id=conversation.public_id,
            up_to_public_id=last.public_id,
            clock=lambda: datetime(2026, 12, 11, 12, 0),
        )

    assert read_state() == {last.pk: None}


def test_marking_does_not_touch_the_activity_of_the_conversation(
    conversation, interested, owner, make_message, clock
):
    last = make_message(sender=owner)

    mark(interested, conversation, last, clock)

    assert Conversation.objects.get().last_message_at == NOW
