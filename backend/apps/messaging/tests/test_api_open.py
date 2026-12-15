import pytest
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext

from apps.assets.models import Asset
from apps.messaging.models import Conversation
from apps.messaging.rules import CONVERSATIONS_PER_WINDOW
from apps.messaging.tests.helpers import (
    CONVERSATIONS,
    MISSING_ID,
    NOT_AUTHENTICATED,
    NOT_FOUND,
    logged_in,
    messaging_queries,
    post_json,
    snapshot,
    use_timer,
)

pytestmark = pytest.mark.django_db

CONVERSATION_KEYS = {"id", "role", "asset"}
ASSET_KEYS = {"id", "title", "category_slug", "photo_id", "availability"}


def open_for(user, asset_id):
    return post_json(logged_in(user), CONVERSATIONS, {"asset_id": str(asset_id)})


def test_opening_creates_the_conversation_with_the_planned_shape(asset, interested):
    response = open_for(interested, asset.public_id)

    assert response.status_code == 201
    stored = Conversation.objects.get()
    assert response.json() == {
        "id": str(stored.public_id),
        "role": "interested",
        "other_display_name": None,
        "other_party_deleted": False,
        "asset": {
            "id": str(asset.public_id),
            "title": asset.title,
            "category_slug": "pool",
            "photo_id": None,
            "availability": "available",
        },
    }


def test_opening_again_reopens_the_same_conversation_with_a_200(asset, interested):
    first = open_for(interested, asset.public_id)
    second = open_for(interested, asset.public_id)

    assert (first.status_code, second.status_code) == (201, 200)
    assert second.json() == first.json()
    assert Conversation.objects.count() == 1


def test_a_second_interested_gets_their_own_conversation(asset, interested, stranger):
    first = open_for(interested, asset.public_id)
    second = open_for(stranger, asset.public_id)

    assert second.status_code == 201
    assert second.json()["id"] != first.json()["id"]
    assert Conversation.objects.count() == 2


@pytest.mark.parametrize("status", ["active", "paused"])
def test_the_owner_cannot_open_on_their_own_asset(status, make_asset, owner):
    own = make_asset(status=status)

    response = open_for(owner, own.public_id)

    assert response.status_code == 400
    assert response.json() == {
        "code": "invalid_fields",
        "params": {"asset_id": ["asset_is_own"]},
    }
    assert not Conversation.objects.exists()


def test_a_missing_a_paused_and_an_inactive_owners_asset_answer_the_same(
    make_asset, make_user, interested
):
    paused = make_asset(status="paused")
    other_owner = make_user()
    hidden = make_asset(owner_user=other_owner)
    other_owner.is_active = False
    other_owner.save()

    responses = [
        open_for(interested, public_id)
        for public_id in (MISSING_ID, paused.public_id, hidden.public_id)
    ]

    assert {response.status_code for response in responses} == {404}
    assert len({snapshot(response) for response in responses}) == 1
    assert responses[0].json() == NOT_FOUND
    assert not Conversation.objects.exists()


def test_a_malformed_asset_id_is_a_400_with_its_reason(interested):
    response = open_for(interested, "no-es-un-uuid")

    assert response.status_code == 400
    assert response.json() == {
        "code": "invalid_fields",
        "params": {"asset_id": ["asset_id_invalid"]},
    }


@pytest.mark.parametrize("body", [{}, {"asset_id": None}])
def test_a_missing_asset_id_is_the_same_400(interested, body):
    response = post_json(logged_in(interested), CONVERSATIONS, body)

    assert response.status_code == 400
    assert response.json()["params"] == {"asset_id": ["asset_id_invalid"]}


def test_an_uppercase_asset_id_is_not_canonical(asset, interested):
    response = open_for(interested, str(asset.public_id).upper())

    assert response.status_code == 400
    assert not Conversation.objects.exists()


@pytest.mark.parametrize("body", ['{"asset_id": 5}', "[]", "no es json", '"texto"'])
def test_a_body_of_the_wrong_type_is_an_invalid_request(interested, body):
    response = post_json(logged_in(interested), CONVERSATIONS, body)

    assert response.status_code == 400
    assert response.json() == {"code": "invalid_request"}


def test_a_body_that_is_not_json_is_an_invalid_request(asset, interested):
    response = logged_in(interested).post(
        CONVERSATIONS, f"asset_id={asset.public_id}", content_type="text/plain"
    )

    assert response.status_code == 400
    assert response.json() == {"code": "invalid_request"}
    assert not Conversation.objects.exists()


def test_a_body_over_1024_bytes_is_a_413_without_being_read(asset, interested):
    response = logged_in(interested).post(
        CONVERSATIONS,
        '{"asset_id": "x"}',
        content_type="application/json",
        CONTENT_LENGTH="1025",
    )

    assert response.status_code == 413
    assert response.json() == {"code": "payload_too_large"}


def test_a_body_of_exactly_1024_bytes_is_read(asset, interested):
    padding = " " * (1024 - len(f'{{"asset_id": "{asset.public_id}"}}'))
    body = f'{{"asset_id": "{asset.public_id}"{padding}}}'
    assert len(body) == 1024

    response = post_json(logged_in(interested), CONVERSATIONS, body)

    assert response.status_code == 201


def test_a_foreign_field_in_the_body_changes_nothing(asset, interested, stranger):
    response = post_json(
        logged_in(interested),
        CONVERSATIONS,
        {
            "asset_id": str(asset.public_id),
            "interested_id": stranger.pk,
            "owner_id": stranger.pk,
        },
    )

    assert response.status_code == 201
    stored = Conversation.objects.get()
    assert (stored.interested_id, stored.owner_id) == (interested.pk, asset.owner_id)


def test_the_eleventh_new_conversation_in_a_day_is_a_429(make_asset, interested, owner):
    assets = [make_asset(title=f"Bien {number}") for number in range(11)]
    for one in assets[:CONVERSATIONS_PER_WINDOW]:
        assert open_for(interested, one.public_id).status_code == 201

    response = open_for(interested, assets[-1].public_id)

    assert response.status_code == 429
    body = response.json()
    assert body["code"] == "throttled"
    assert body["retry_after"] >= 1
    assert response["Retry-After"] == str(body["retry_after"])
    assert Conversation.objects.count() == CONVERSATIONS_PER_WINDOW


def test_reopening_at_the_limit_still_answers_200(make_asset, interested):
    assets = [make_asset(title=f"Bien {number}") for number in range(10)]
    for one in assets:
        open_for(interested, one.public_id)

    response = open_for(interested, assets[0].public_id)

    assert response.status_code == 200


def test_reopening_a_paused_asset_with_a_conversation_answers_200_unavailable(
    asset, interested
):
    open_for(interested, asset.public_id)
    Asset.objects.filter(pk=asset.pk).update(status="paused")

    response = open_for(interested, asset.public_id)

    assert response.status_code == 200
    assert response.json()["asset"]["availability"] == "unavailable"


def test_the_visitor_gets_a_401_without_touching_messaging(asset):
    with CaptureQueriesContext(connection) as captured:
        response = post_json(
            Client(), CONVERSATIONS, {"asset_id": str(asset.public_id)}
        )

    assert response.status_code == 401
    assert response.json() == NOT_AUTHENTICATED
    assert response["WWW-Authenticate"] == "Session"
    assert not messaging_queries(captured)
    assert not Conversation.objects.exists()


def test_a_deactivated_account_with_an_open_session_gets_the_same_401(
    asset, interested
):
    client = logged_in(interested)
    visitor = post_json(Client(), CONVERSATIONS, {"asset_id": str(asset.public_id)})
    interested.is_active = False
    interested.save()

    with CaptureQueriesContext(connection) as captured:
        response = post_json(client, CONVERSATIONS, {"asset_id": str(asset.public_id)})

    assert snapshot(response) == snapshot(visitor)
    assert not messaging_queries(captured)
    assert not Conversation.objects.exists()


def test_without_the_csrf_token_nothing_is_created(asset, interested, csrf_client):
    csrf_client.force_login(interested)

    response = post_json(csrf_client, CONVERSATIONS, {"asset_id": str(asset.public_id)})

    assert response.status_code == 403
    assert response.json() == {"code": "csrf_failed"}
    assert not Conversation.objects.exists()


def test_the_csrf_check_comes_before_the_session_check(asset, csrf_client):
    response = post_json(csrf_client, CONVERSATIONS, {"asset_id": str(asset.public_id)})

    assert response.status_code == 403
    assert response.json() == {"code": "csrf_failed"}


def test_a_404_does_not_spend_the_read_allowance(monkeypatch, interested):
    use_timer(monkeypatch)
    for _ in range(130):
        assert open_for(interested, MISSING_ID).status_code == 404

    assert open_for(interested, MISSING_ID).status_code == 404


def test_the_reads_allowance_ends_with_a_429_and_a_retry_after(
    monkeypatch, asset, interested
):
    timer = use_timer(monkeypatch)
    client = logged_in(interested)
    for _ in range(120):
        assert post_json(
            client, CONVERSATIONS, {"asset_id": str(asset.public_id)}
        ).status_code in (200, 201)

    response = post_json(client, CONVERSATIONS, {"asset_id": str(asset.public_id)})

    assert response.status_code == 429
    assert response.json()["code"] == "throttled"
    assert response["Retry-After"] == str(response.json()["retry_after"])
    timer.advance(61)
    assert (
        post_json(client, CONVERSATIONS, {"asset_id": str(asset.public_id)}).status_code
        == 200
    )
