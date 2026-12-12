import uuid

import pytest

from apps.assets.models import Asset
from apps.messaging.errors import ConversationNotFound, MessageInputError
from apps.messaging.models import Conversation, Message
from apps.messaging.services import send_message
from apps.messaging.tests.conftest import MISSING, NOW
from apps.users.models import User

pytestmark = pytest.mark.django_db


def send(user, the_conversation, *, text="hola", client_id=None, clock):
    return send_message(
        user_id=user.pk,
        conversation_public_id=the_conversation.public_id,
        client_id=client_id or str(uuid.uuid4()),
        raw_text=text,
        clock=clock,
    )


def test_sending_stores_the_message_and_returns_its_row(
    conversation, interested, clock
):
    client_id = str(uuid.uuid4())

    row, created = send(
        interested, conversation, text="hola", client_id=client_id, clock=clock
    )

    assert created is True
    stored = Message.objects.get()
    assert row == {
        "pk": stored.pk,
        "public_id": stored.public_id,
        "text": "hola",
        "created_at": NOW,
        "sender_id": interested.pk,
    }
    assert stored.conversation_id == conversation.pk
    assert str(stored.client_id) == client_id
    assert stored.read_at is None


def test_the_conversation_takes_the_time_of_its_last_message(
    conversation, interested, clock
):
    send(interested, conversation, clock=clock)
    clock.advance(minutes=5)
    send(interested, conversation, clock=clock)

    conversation.refresh_from_db()
    assert conversation.last_message_at == clock.now


def test_the_text_is_stored_normalized(conversation, interested, clock):
    row, _ = send(interested, conversation, text="  uno\r\ndos\rtres \n", clock=clock)

    assert row["text"] == "uno\ndos\ntres"
    assert Message.objects.get().text == "uno\ndos\ntres"


def test_html_is_stored_as_it_came(conversation, interested, clock):
    send(interested, conversation, text="<b>x</b> & <script>", clock=clock)

    assert Message.objects.get().text == "<b>x</b> & <script>"


def test_retrying_the_same_attempt_stores_a_single_message(
    conversation, interested, clock
):
    client_id = str(uuid.uuid4())

    first, created = send(interested, conversation, client_id=client_id, clock=clock)
    clock.advance(seconds=3)
    again, created_again = send(
        interested, conversation, client_id=client_id, clock=clock
    )

    assert created is True
    assert created_again is False
    assert again == first
    assert Message.objects.count() == 1


def test_the_retry_does_not_move_the_last_message_time(conversation, interested, clock):
    client_id = str(uuid.uuid4())
    send(interested, conversation, client_id=client_id, clock=clock)
    clock.advance(seconds=30)

    send(interested, conversation, client_id=client_id, clock=clock)

    conversation.refresh_from_db()
    assert conversation.last_message_at == NOW


def test_a_retry_compares_the_normalized_text(conversation, interested, clock):
    client_id = str(uuid.uuid4())
    send(interested, conversation, text="uno\ndos", client_id=client_id, clock=clock)

    _, created = send(
        interested, conversation, text=" uno\r\ndos ", client_id=client_id, clock=clock
    )

    assert created is False


def test_the_same_attempt_id_with_another_text_is_refused(
    conversation, interested, clock
):
    client_id = str(uuid.uuid4())
    send(interested, conversation, text="uno", client_id=client_id, clock=clock)

    with pytest.raises(MessageInputError) as refused:
        send(interested, conversation, text="dos", client_id=client_id, clock=clock)

    assert (refused.value.field, refused.value.code) == (
        "client_id",
        "client_id_reused",
    )
    assert list(Message.objects.values_list("text", flat=True)) == ["uno"]


def test_the_same_attempt_id_of_another_sender_is_a_new_message(
    conversation, interested, owner, clock
):
    client_id = str(uuid.uuid4())
    send(interested, conversation, client_id=client_id, clock=clock)

    row, created = send(
        owner, conversation, text="respuesta", client_id=client_id, clock=clock
    )

    assert created is True
    assert row["sender_id"] == owner.pk
    assert Message.objects.count() == 2


@pytest.mark.parametrize(
    "client_id",
    [
        "not-a-uuid",
        "",
        str(uuid.uuid4()).upper(),
        uuid.uuid4().hex,
        "{" + str(uuid.uuid4()) + "}",
        str(uuid.uuid4()) + "0",
        None,
        12,
        uuid.uuid4(),
    ],
    ids=[
        "text",
        "empty",
        "upper",
        "no_dashes",
        "braces",
        "long",
        "none",
        "int",
        "uuid",
    ],
)
def test_a_malformed_attempt_id_is_refused(conversation, interested, clock, client_id):
    with pytest.raises(MessageInputError) as refused:
        send_message(
            user_id=interested.pk,
            conversation_public_id=conversation.public_id,
            client_id=client_id,
            raw_text="hola",
            clock=clock,
        )

    assert (refused.value.field, refused.value.code) == (
        "client_id",
        "client_id_invalid",
    )
    assert Message.objects.count() == 0


@pytest.mark.parametrize(
    ("text", "code"),
    [
        ("", "text_empty"),
        ("   \n ", "text_empty"),
        ("\U0000200b", "text_invisible"),
        ("a" * 2001, "text_too_long"),
        ("a\x00b", "text_forbidden_character"),
        ("\U0000202e", "text_forbidden_character"),
    ],
)
def test_an_invalid_text_stores_nothing(conversation, interested, clock, text, code):
    with pytest.raises(MessageInputError) as refused:
        send(interested, conversation, text=text, clock=clock)

    assert (refused.value.field, refused.value.code) == ("text", code)
    assert Message.objects.count() == 0
    conversation.refresh_from_db()
    assert conversation.last_message_at is None


def test_the_text_is_refused_before_the_attempt_id_is_looked_at(
    conversation, interested, clock
):
    with pytest.raises(MessageInputError) as refused:
        send_message(
            user_id=interested.pk,
            conversation_public_id=conversation.public_id,
            client_id="malformed",
            raw_text="",
            clock=clock,
        )

    assert refused.value.field == "text"


def test_the_owner_answers_once_the_conversation_has_a_message(
    conversation, interested, owner, clock
):
    send(interested, conversation, clock=clock)

    row, created = send(owner, conversation, text="claro", clock=clock)

    assert created is True
    assert row["sender_id"] == owner.pk


def test_the_owner_cannot_write_first_in_an_empty_conversation(
    conversation, owner, clock
):
    with pytest.raises(ConversationNotFound):
        send(owner, conversation, clock=clock)

    assert Message.objects.count() == 0


def test_a_third_person_gets_the_same_error_as_a_missing_conversation(
    conversation, interested, stranger, clock
):
    send(interested, conversation, clock=clock)

    with pytest.raises(ConversationNotFound) as foreign:
        send(stranger, conversation, clock=clock)
    with pytest.raises(ConversationNotFound) as missing:
        send(stranger, MISSING, clock=clock)

    assert type(foreign.value) is type(missing.value)
    assert foreign.value.args == missing.value.args
    assert Message.objects.count() == 1


def test_the_participant_check_comes_before_the_text_check(
    conversation, stranger, clock
):
    with pytest.raises(ConversationNotFound):
        send(stranger, conversation, text="", clock=clock)


def test_sending_works_on_a_paused_asset(conversation, asset, interested, clock):
    Asset.objects.filter(pk=asset.pk).update(status="paused")

    _, created = send(interested, conversation, clock=clock)

    assert created is True


def test_sending_works_when_the_owner_is_inactive(
    conversation, owner, interested, clock
):
    User.objects.filter(pk=owner.pk).update(is_active=False)

    _, created = send(interested, conversation, clock=clock)

    assert created is True
    assert Conversation.objects.get().pk == conversation.pk
