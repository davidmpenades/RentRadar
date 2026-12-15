import secrets
from datetime import timedelta

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.assets.models import Asset
from apps.categories.models import Category
from apps.messaging.models import Conversation
from apps.messaging.rules import encode_inbox_cursor
from apps.messaging.tests.conftest import NOW
from apps.messaging.tests.helpers import (
    CONVERSATIONS,
    MISSING_ID,
    NOT_FOUND,
    conversation_url,
    logged_in,
    messages_url,
    snapshot,
)
from apps.photos.models import Photo

pytestmark = pytest.mark.django_db

ITEM_KEYS = {
    "id",
    "role",
    "other_display_name",
    "other_party_deleted",
    "asset",
    "activity_at",
    "unread_count",
    "last_message",
}
LAST_MESSAGE_KEYS = {"preview", "created_at", "from_me"}
ASSET_KEYS = {"id", "title", "category_slug", "photo_id", "availability"}


@pytest.fixture
def several(conversation, make_asset, make_conversation, make_message):
    # La primera es la del fixture, que make_message ya crea
    def build(count):
        made = [conversation]
        for number in range(1, count):
            made.append(make_conversation(the_asset=make_asset(title=f"Bien {number}")))
        for number, one in enumerate(made):
            make_message(
                the_conversation=one, created_at=NOW + timedelta(minutes=number)
            )
        return made

    return build


def inbox(user, **query):
    return logged_in(user).get(CONVERSATIONS, query)


def ids_of(response):
    return [item["id"] for item in response.json()["results"]]


# Bandeja


def test_an_empty_inbox_is_an_empty_list_and_no_cursor(interested):
    response = inbox(interested)

    assert response.status_code == 200
    assert response.json() == {"results": [], "next_cursor": None}


def test_an_item_has_exactly_the_planned_keys(
    conversation, interested, owner, asset, make_message
):
    make_message(sender=owner, text="hola", created_at=NOW)

    response = inbox(interested)

    item = response.json()["results"][0]
    assert set(response.json()) == {"results", "next_cursor"}
    assert set(item) == ITEM_KEYS
    assert set(item["asset"]) == ASSET_KEYS
    assert set(item["last_message"]) == LAST_MESSAGE_KEYS
    assert item["id"] == str(conversation.public_id)
    assert item["role"] == "interested"
    assert item["unread_count"] == 1
    assert item["activity_at"] == "2026-12-11T12:00:00Z"
    assert item["last_message"] == {
        "preview": "hola",
        "created_at": "2026-12-11T12:00:00Z",
        "from_me": False,
    }
    assert item["asset"]["id"] == str(asset.public_id)


def test_the_last_message_is_from_me_when_the_reader_wrote_it(
    conversation, interested, make_message
):
    make_message(sender=interested, text="mío")

    item = inbox(interested).json()["results"][0]

    assert item["last_message"]["from_me"] is True
    assert item["unread_count"] == 0


def test_the_preview_is_cut_at_120_code_points(conversation, interested, make_message):
    make_message(text="\U0001f600" * 300)

    item = inbox(interested).json()["results"][0]

    assert item["last_message"]["preview"] == "\U0001f600" * 120


def test_nobody_sees_the_empty_conversation_until_the_first_message(
    conversation, owner, interested, make_message
):
    assert inbox(owner).json() == {"results": [], "next_cursor": None}
    assert inbox(interested).json() == {"results": [], "next_cursor": None}

    make_message()

    owner_item = inbox(owner).json()["results"][0]
    assert owner_item["role"] == "owner"
    assert owner_item["unread_count"] == 1
    interested_item = inbox(interested).json()["results"][0]
    assert interested_item["role"] == "interested"
    assert interested_item["last_message"]["preview"] == "hola"
    assert interested_item["activity_at"] == "2026-12-11T12:00:00Z"


def test_the_pages_skip_the_empty_conversations_without_repeating_or_losing_any(
    several, interested, owner, make_asset, make_conversation
):
    made = several(32)
    for number in range(3):
        make_conversation(the_asset=make_asset(title=f"Vacía {number}"))

    for user in (interested, owner):
        first = inbox(user)
        second = inbox(user, cursor=first.json()["next_cursor"])

        assert ids_of(first) + ids_of(second) == [
            str(one.public_id) for one in reversed(made)
        ]
        assert second.json()["next_cursor"] is None


def test_a_third_person_gets_an_empty_inbox(several, stranger):
    several(3)

    assert inbox(stranger).json() == {"results": [], "next_cursor": None}


def test_the_inbox_is_ordered_by_activity_from_the_most_recent(several, interested):
    made = several(3)

    assert ids_of(inbox(interested)) == [str(one.public_id) for one in reversed(made)]


def test_thirty_one_conversations_give_thirty_and_a_cursor(several, interested):
    made = several(31)

    first = inbox(interested)

    assert len(first.json()["results"]) == 30
    cursor = first.json()["next_cursor"]
    assert cursor == encode_inbox_cursor(NOW + timedelta(minutes=1), made[1].public_id)
    second = inbox(interested, cursor=cursor)
    assert ids_of(second) == [str(made[0].public_id)]
    assert second.json()["next_cursor"] is None


def test_messages_in_already_listed_conversations_between_pages_repeat_nothing(
    several, interested, owner, make_message
):
    made = several(35)
    first = inbox(interested)
    cursor = first.json()["next_cursor"]
    # Llega actividad a una conversación ya vista y a la del propio cursor
    for seen in (made[34], made[5]):
        make_message(
            the_conversation=seen, sender=owner, created_at=NOW + timedelta(days=1)
        )

    second = inbox(interested, cursor=cursor)

    assert ids_of(first) + ids_of(second) == [
        str(one.public_id) for one in reversed(made)
    ]
    assert second.json()["next_cursor"] is None


@pytest.mark.parametrize(
    "cursor",
    [
        "",
        "basura",
        "1.2.3",
        "1796990400123456.00000000-0000-4000-8000-000000000001",
        "1796990400123456." + "0" * 40,
        "9" * 61,
    ],
)
def test_a_cursor_that_is_malformed_or_unknown_is_a_400(
    interested, conversation, cursor
):
    response = inbox(interested, cursor=cursor)

    assert response.status_code == 400
    assert response.json() == {
        "code": "invalid_parameters",
        "params": {"cursor": "cursor_invalid"},
    }


def test_the_cursor_of_another_persons_conversation_is_a_400(
    several, interested, stranger
):
    made = several(2)
    foreign = encode_inbox_cursor(NOW, made[0].public_id)

    response = inbox(stranger, cursor=foreign)

    assert response.status_code == 400
    assert response.json()["params"] == {"cursor": "cursor_invalid"}


@pytest.mark.parametrize("who", ["owner", "interested"])
def test_the_cursor_of_an_empty_conversation_is_a_400_for_both(
    who, conversation, owner, interested
):
    user = {"owner": owner, "interested": interested}[who]

    response = inbox(user, cursor=encode_inbox_cursor(NOW, conversation.public_id))

    assert response.status_code == 400


def test_a_repeated_cursor_is_a_400(several, interested):
    made = several(2)
    cursor = encode_inbox_cursor(NOW, made[1].public_id)

    response = logged_in(interested).get(
        f"{CONVERSATIONS}?cursor={cursor}&cursor={cursor}"
    )

    assert response.status_code == 400


def test_the_photo_is_the_first_one_of_a_visible_asset_and_null_if_paused(
    several, interested
):
    made = several(2)
    shown = Photo.objects.create(
        asset=made[0].asset,
        storage_key=secrets.token_hex(16),
        width=1600,
        height=1200,
        created_at=NOW,
    )
    Photo.objects.create(
        asset=made[1].asset,
        storage_key=secrets.token_hex(16),
        width=1600,
        height=1200,
        created_at=NOW,
    )
    Asset.objects.filter(pk=made[1].asset_id).update(status="paused")

    items = {item["id"]: item for item in inbox(interested).json()["results"]}

    assert items[str(made[0].public_id)]["asset"]["photo_id"] == str(shown.public_id)
    assert items[str(made[1].public_id)]["asset"]["photo_id"] is None


def test_the_inbox_makes_the_same_queries_with_one_and_with_six_conversations(
    interested, owner, make_asset, make_conversation, make_message
):
    client = logged_in(interested)

    def queries():
        with CaptureQueriesContext(connection) as captured:
            assert client.get(CONVERSATIONS).status_code == 200
        return len(captured.captured_queries)

    other_category = Category.objects.exclude(slug="pool").first()
    for number in range(6):
        the_asset = make_asset(title=f"Bien {number}")
        if number % 2:
            Asset.objects.filter(pk=the_asset.pk).update(category=other_category)
        made = make_conversation(the_asset=the_asset)
        make_message(the_conversation=made, sender=owner)
        if number == 0:
            first_count = queries()

    assert queries() == first_count


# Disponibilidad según el papel


def test_a_paused_asset_is_paused_for_the_owner_and_unavailable_for_the_interested(
    conversation, interested, owner, asset, make_message
):
    make_message()
    Asset.objects.filter(pk=asset.pk).update(status="paused")

    for_owner = inbox(owner).json()["results"][0]["asset"]["availability"]
    for_interested = inbox(interested).json()["results"][0]["asset"]["availability"]

    assert (for_owner, for_interested) == ("paused", "unavailable")


def test_the_interested_gets_the_same_bytes_for_a_paused_asset_and_an_inactive_owner(
    make_asset, make_user, make_conversation, interested
):
    paused_asset = make_asset(status="paused")
    other_owner = make_user()
    gone_asset = make_asset(owner_user=other_owner, title="Otro")
    paused = make_conversation(the_asset=paused_asset)
    gone = make_conversation(the_asset=gone_asset, the_owner=other_owner)
    other_owner.is_active = False
    other_owner.save()
    client = logged_in(interested)

    one = client.get(conversation_url(paused.public_id)).json()["asset"]
    other = client.get(conversation_url(gone.public_id)).json()["asset"]

    assert one["availability"] == other["availability"] == "unavailable"
    assert one["photo_id"] is None
    assert other["photo_id"] is None


# Detalle


def test_the_detail_has_the_shape_of_a_conversation(
    conversation, interested, owner, asset, make_message
):
    make_message()

    response = logged_in(owner).get(conversation_url(conversation.public_id))

    assert response.status_code == 200
    assert response.json() == {
        "id": str(conversation.public_id),
        "role": "owner",
        "other_display_name": None,
        "other_party_deleted": False,
        "asset": {
            "id": str(asset.public_id),
            "title": asset.title,
            "category_slug": "pool",
            "photo_id": None,
            "availability": "active",
        },
    }


def test_the_interested_opens_by_id_a_conversation_the_inbox_does_not_list(
    conversation, interested
):
    client = logged_in(interested)

    response = client.get(conversation_url(conversation.public_id))
    history = client.get(messages_url(conversation.public_id))

    assert response.status_code == 200
    assert response.json()["role"] == "interested"
    assert history.status_code == 200
    assert history.json() == {"results": [], "has_more": False}
    assert inbox(interested).json() == {"results": [], "next_cursor": None}


def test_the_owner_gets_a_404_for_a_conversation_without_messages(conversation, owner):
    missing = logged_in(owner).get(conversation_url(MISSING_ID))

    response = logged_in(owner).get(conversation_url(conversation.public_id))

    assert response.status_code == 404
    assert response.json() == NOT_FOUND
    assert snapshot(response) == snapshot(missing)


def test_the_detail_follows_the_asset_state_when_asked_again(
    conversation, interested, asset
):
    client = logged_in(interested)
    before = client.get(conversation_url(conversation.public_id)).json()
    Asset.objects.filter(pk=asset.pk).update(status="paused")

    after = client.get(conversation_url(conversation.public_id)).json()

    assert before["asset"]["availability"] == "available"
    assert after["asset"]["availability"] == "unavailable"
    assert Conversation.objects.count() == 1
