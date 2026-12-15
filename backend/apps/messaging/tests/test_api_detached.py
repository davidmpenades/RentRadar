import pytest

from apps.messaging.serializers import conversation_data
from apps.messaging.tests.helpers import (
    CONVERSATIONS,
    conversation_url,
    logged_in,
    messages_url,
)

pytestmark = pytest.mark.django_db


def test_the_interested_survivor_sees_no_asset_and_no_alias(owner_gone, interested):
    response = logged_in(interested).get(conversation_url(owner_gone.public_id))

    assert response.status_code == 200
    assert response.json() == {
        "id": str(owner_gone.public_id),
        "role": "interested",
        "other_display_name": None,
        "other_party_deleted": True,
        "asset": None,
    }


def test_the_owner_survivor_keeps_the_asset_and_sees_no_alias(
    interested_gone, owner, asset
):
    response = logged_in(owner).get(conversation_url(interested_gone.public_id))

    assert response.status_code == 200
    body = response.json()
    assert body["other_party_deleted"] is True
    assert body["other_display_name"] is None
    assert body["role"] == "owner"
    assert body["asset"]["id"] == str(asset.public_id)
    assert body["asset"]["availability"] == "active"


def test_the_inbox_item_carries_the_same_marks(owner_gone, interested):
    response = logged_in(interested).get(CONVERSATIONS)

    item = response.json()["results"][0]
    assert item["other_party_deleted"] is True
    assert item["asset"] is None
    assert item["other_display_name"] is None
    assert item["last_message"]["preview"] == "gracias"
    assert item["last_message"]["from_me"] is True


def test_a_live_conversation_says_the_other_party_is_not_deleted(
    conversation, make_message, interested
):
    make_message()

    item = logged_in(interested).get(CONVERSATIONS).json()["results"][0]

    assert item["other_party_deleted"] is False
    assert item["asset"] is not None


def test_the_alias_is_dropped_even_if_the_row_still_carried_one(owner_gone, interested):
    # Aunque la fila trajera el alias, con la otra parte eliminada no sale
    row = {
        "public_id": owner_gone.public_id,
        "role": "interested",
        "interested_id": interested.pk,
        "owner_id": None,
        "other_display_name": "Marta",
        "asset_public_id": None,
        "asset_title": None,
        "asset_category_slug": None,
        "photo_id": None,
        "asset_status": None,
        "asset_owner_active": None,
    }

    data = conversation_data(row)

    assert data["other_display_name"] is None
    assert data["other_party_deleted"] is True
    assert data["asset"] is None


def test_the_history_of_a_survivor_has_no_trace_of_the_deleted_account(
    owner_gone, interested
):
    body = logged_in(interested).get(messages_url(owner_gone.public_id)).json()

    assert set(body) == {"results", "has_more"}
    assert all(
        set(item) == {"id", "text", "created_at", "from_me"} for item in body["results"]
    )
