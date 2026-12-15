import uuid
from types import SimpleNamespace

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.assets.models import Asset
from apps.messaging import services
from apps.messaging.errors import ConversationNotFound
from apps.messaging.models import Conversation, Message
from apps.messaging.rules import encode_inbox_cursor, other_party_gone
from apps.messaging.selectors import (
    conversation_detail,
    inbox_page,
    unread_conversation_count,
)
from apps.messaging.tests.conftest import NOW
from apps.messaging.tests.helpers import (
    CONVERSATIONS,
    MISSING_ID,
    UNREAD,
    conversation_url,
    logged_in,
    messages_url,
    post_json,
    read_url,
    snapshot,
)
from apps.messaging.text import MESSAGE_MAX_CODE_POINTS

pytestmark = pytest.mark.django_db


def detach(conversation, **keys):
    # Lo que deja el borrado de una cuenta: claves nulas, sin pasar por el servicio
    Conversation.objects.filter(pk=conversation.pk).update(**keys)


@pytest.fixture
def owner_gone(conversation, make_message, interested, owner):
    owner.display_name = "Marta"
    owner.save()
    make_message(sender=owner, text="hola desde el propietario")
    make_message(sender=interested, text="gracias")
    detach(conversation, owner=None, asset=None)
    return conversation


@pytest.fixture
def interested_gone(conversation, make_message, interested, owner):
    interested.display_name = "Pablo"
    interested.save()
    make_message(sender=interested, text="hola")
    make_message(sender=owner, text="te respondo")
    detach(conversation, interested=None)
    return conversation


def test_the_rule_says_the_other_party_is_gone_when_either_key_is_null():
    assert other_party_gone(interested_id=None, owner_id=3)
    assert other_party_gone(interested_id=3, owner_id=None)
    assert not other_party_gone(interested_id=3, owner_id=4)


# Lecturas de la parte superviviente


def test_the_interested_survivor_reads_a_conversation_without_owner_and_asset(
    owner_gone, interested
):
    rows, has_more = inbox_page(user_id=interested.pk, after=None, limit=30)

    assert not has_more
    assert [row["public_id"] for row in rows] == [owner_gone.public_id]
    row = rows[0]
    assert row["role"] == "interested"
    assert row["interested_id"] == interested.pk
    assert row["owner_id"] is None
    assert row["asset_public_id"] is None
    assert row["photo_id"] is None
    # El alias de quien se fue no sale aunque hubiera escrito
    assert row["other_display_name"] is None


def test_the_owner_survivor_reads_a_conversation_without_interested(
    interested_gone, owner, asset
):
    rows, _ = inbox_page(user_id=owner.pk, after=None, limit=30)

    assert [row["public_id"] for row in rows] == [interested_gone.public_id]
    row = rows[0]
    assert row["role"] == "owner"
    assert row["owner_id"] == owner.pk
    assert row["interested_id"] is None
    # El bien sigue y se ve como hoy
    assert row["asset_public_id"] == asset.public_id
    assert row["other_display_name"] is None


def test_the_detail_for_the_interested_survivor_has_no_owner_nor_asset(
    owner_gone, interested
):
    detail = conversation_detail(public_id=owner_gone.public_id, user_id=interested.pk)

    assert detail["owner_id"] is None
    assert detail["interested_id"] == interested.pk
    assert detail["asset_public_id"] is None
    assert detail["other_display_name"] is None


def test_the_detail_for_the_owner_survivor_keeps_the_asset(
    interested_gone, owner, asset
):
    detail = conversation_detail(public_id=interested_gone.public_id, user_id=owner.pk)

    assert detail["interested_id"] is None
    assert detail["owner_id"] == owner.pk
    assert detail["asset_public_id"] == asset.public_id


def test_the_inbox_query_count_does_not_grow_with_detached_conversations(
    conversation, make_conversation, make_message, make_asset, make_user, interested
):
    def inbox_queries():
        with CaptureQueriesContext(connection) as captured:
            inbox_page(user_id=interested.pk, after=None, limit=30)
        return len(captured)

    make_message()
    one = inbox_queries()
    for _ in range(5):
        other_owner = make_user()
        other_asset = make_asset(owner_user=other_owner)
        extra = make_conversation(the_asset=other_asset, the_owner=other_owner)
        make_message(the_conversation=extra, sender=interested)
        detach(extra, owner=None, asset=None)
    six = inbox_queries()

    assert one == six


def test_the_unread_count_of_the_survivor_still_counts_what_is_left(
    owner_gone, interested
):
    # El mensaje del propietario sigue sin leer para la interesada
    assert unread_conversation_count(user_id=interested.pk) == 1


# Escribir a una conversación cuya otra parte ya no existe


def send(client, conversation):
    return post_json(
        client,
        messages_url(conversation.public_id),
        {"client_id": str(uuid.uuid4()), "text": "¿sigues ahí?"},
    )


@pytest.fixture
def forbid_notices(monkeypatch):
    def refuse(**kwargs):
        raise AssertionError("no debe avisar")

    monkeypatch.setattr(services, "announce_after_commit", refuse)


def test_the_interested_survivor_sending_gets_the_uniform_404(
    owner_gone, interested, forbid_notices
):
    before = Message.objects.count()
    client = logged_in(interested)

    response = send(client, owner_gone)
    missing = send(client, SimpleNamespace(public_id=MISSING_ID))

    assert response.status_code == 404
    assert snapshot(response) == snapshot(missing)
    assert Message.objects.count() == before


def test_the_owner_survivor_sending_gets_the_uniform_404(
    interested_gone, owner, forbid_notices
):
    before = Message.objects.count()
    client = logged_in(owner)

    response = send(client, interested_gone)
    missing = send(client, SimpleNamespace(public_id=MISSING_ID))

    assert response.status_code == 404
    assert snapshot(response) == snapshot(missing)
    assert Message.objects.count() == before


def test_the_conversation_read_again_under_the_lock_decides(
    owner_gone, interested, clock, monkeypatch
):
    # La lectura de fuera pudo ver la conversación entera: la de dentro es la que vale
    real = services.conversation_for_participant
    row = real(public_id=owner_gone.public_id, user_id=interested.pk)
    stale = {**row}
    stale["owner_id"] = 99999
    monkeypatch.setattr(
        services, "conversation_for_participant", lambda **kwargs: stale
    )

    with pytest.raises(ConversationNotFound):
        services.send_message(
            user_id=interested.pk,
            conversation_public_id=owner_gone.public_id,
            client_id=str(uuid.uuid4()),
            raw_text="hola",
            clock=clock,
        )

    assert Message.objects.filter(text="hola").count() == 0


def test_an_oversized_text_still_gets_the_survivors_404_without_saving(
    owner_gone, interested
):
    response = post_json(
        logged_in(interested),
        messages_url(owner_gone.public_id),
        {"client_id": str(uuid.uuid4()), "text": "x" * (MESSAGE_MAX_CODE_POINTS + 1)},
    )

    assert response.status_code == 404


# Un tercero


@pytest.mark.parametrize(
    ("method", "build", "body"),
    [
        ("get", conversation_url, None),
        ("get", messages_url, None),
        ("post", messages_url, {"client_id": "x", "text": "hola"}),
        ("post", read_url, {"up_to": MISSING_ID}),
    ],
    ids=["detail", "history", "send", "read"],
)
@pytest.mark.parametrize("which", ["owner_gone", "interested_gone"])
def test_a_third_person_gets_the_uniform_404_on_a_detached_conversation(
    method, build, body, which, request, stranger
):
    detached = request.getfixturevalue(which)
    client = logged_in(stranger)

    def call(identifier):
        if method == "get":
            return client.get(build(identifier))
        return post_json(client, build(identifier), body)

    response = call(detached.public_id)
    missing = call(MISSING_ID)

    assert response.status_code == 404
    assert snapshot(response) == snapshot(missing)


def test_a_visitor_gets_no_data_from_a_detached_conversation(owner_gone, client):
    response = client.get(conversation_url(owner_gone.public_id))

    assert response.status_code in (401, 403)
    assert b"hola" not in response.content


# Lo que sigue funcionando para la superviviente


def test_the_survivor_lists_the_remaining_messages(owner_gone, interested):
    response = logged_in(interested).get(messages_url(owner_gone.public_id))

    assert response.status_code == 200
    texts = [item["text"] for item in response.json()["results"]]
    assert texts == ["hola desde el propietario", "gracias"]


def test_the_survivor_marks_the_conversation_as_read(owner_gone, interested):
    last = Message.objects.filter(conversation=owner_gone).order_by("-pk").first()
    client = logged_in(interested)

    response = post_json(
        client, read_url(owner_gone.public_id), {"up_to": str(last.public_id)}
    )

    assert response.status_code == 200
    assert unread_conversation_count(user_id=interested.pk) == 0
    assert client.get(UNREAD).status_code == 200


def test_the_survivor_still_gets_the_conversation_in_the_inbox_endpoint(
    owner_gone, interested
):
    response = logged_in(interested).get(CONVERSATIONS)

    assert response.status_code == 200
    assert len(response.json()["results"]) == 1


def test_contacting_a_deleted_asset_answers_as_for_a_missing_one(
    owner_gone, interested, asset
):
    public_id = str(asset.public_id)
    Asset.objects.filter(pk=asset.pk).delete()
    client = logged_in(interested)

    gone = post_json(client, CONVERSATIONS, {"asset_id": public_id})
    missing = post_json(client, CONVERSATIONS, {"asset_id": MISSING_ID})

    assert gone.status_code == 404
    assert snapshot(gone) == snapshot(missing)


def test_a_cursor_that_points_to_a_deleted_conversation_is_invalid(
    conversation, make_message, interested
):
    make_message()
    cursor = encode_inbox_cursor(NOW, conversation.public_id)
    Message.objects.all().delete()
    Conversation.objects.filter(pk=conversation.pk).delete()

    response = logged_in(interested).get(CONVERSATIONS, {"cursor": cursor})

    assert response.status_code == 400
    assert response.json()["params"] == {"cursor": "cursor_invalid"}
