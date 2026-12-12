from datetime import UTC, datetime

import pytest

from apps.assets.models import Asset
from apps.messaging.errors import AssetNotOpenable, OwnAsset
from apps.messaging.models import Conversation
from apps.messaging.services import open_conversation
from apps.messaging.tests.conftest import MISSING, NOW
from apps.users.models import User

pytestmark = pytest.mark.django_db


def open_for(user, the_asset, clock):
    return open_conversation(
        user_id=user.pk, asset_public_id=the_asset.public_id, clock=clock
    )


def test_opening_creates_the_conversation_and_returns_the_row(
    asset, interested, owner, clock
):
    row, created = open_for(interested, asset, clock)

    assert created is True
    stored = Conversation.objects.get()
    assert row == {
        "pk": stored.pk,
        "public_id": stored.public_id,
        "interested_id": interested.pk,
        "owner_id": owner.pk,
        "role": "interested",
    }


def test_the_new_conversation_copies_the_owner_and_has_no_activity(
    asset, interested, owner, clock
):
    open_for(interested, asset, clock)

    stored = Conversation.objects.get()
    assert stored.asset_id == asset.pk
    assert stored.owner_id == owner.pk
    assert stored.created_at == NOW
    assert stored.last_message_at is None


def test_opening_again_returns_the_same_conversation(asset, interested, clock):
    first, created = open_for(interested, asset, clock)
    second, created_again = open_for(interested, asset, clock)

    assert created is True
    assert created_again is False
    assert second == first
    assert Conversation.objects.count() == 1


def test_another_interested_has_their_own_conversation(
    asset, interested, stranger, clock
):
    first, _ = open_for(interested, asset, clock)
    second, created = open_for(stranger, asset, clock)

    assert created is True
    assert second["public_id"] != first["public_id"]
    assert Conversation.objects.count() == 2


@pytest.mark.parametrize("status", ["active", "paused"])
def test_the_owner_cannot_open_their_own_asset(make_asset, owner, clock, status):
    own = make_asset(status=status)

    with pytest.raises(OwnAsset):
        open_for(owner, own, clock)

    assert Conversation.objects.count() == 0


def test_a_missing_asset_is_not_openable(interested, clock):
    with pytest.raises(AssetNotOpenable):
        open_for(interested, MISSING, clock)

    assert Conversation.objects.count() == 0


def test_a_paused_asset_is_not_openable(make_asset, interested, clock):
    paused = make_asset(status="paused")

    with pytest.raises(AssetNotOpenable):
        open_for(interested, paused, clock)

    assert Conversation.objects.count() == 0


def test_an_asset_of_an_inactive_owner_is_not_openable(asset, owner, interested, clock):
    User.objects.filter(pk=owner.pk).update(is_active=False)

    with pytest.raises(AssetNotOpenable):
        open_for(interested, asset, clock)

    assert Conversation.objects.count() == 0


def test_an_existing_conversation_reopens_on_a_paused_asset(asset, interested, clock):
    first, _ = open_for(interested, asset, clock)
    Asset.objects.filter(pk=asset.pk).update(status="paused")

    again, created = open_for(interested, asset, clock)

    assert created is False
    assert again == first


def test_an_existing_conversation_reopens_when_the_owner_is_inactive(
    asset, owner, interested, clock
):
    first, _ = open_for(interested, asset, clock)
    User.objects.filter(pk=owner.pk).update(is_active=False)

    again, created = open_for(interested, asset, clock)

    assert created is False
    assert again == first


def test_a_clock_without_a_time_zone_is_refused_and_creates_nothing(asset, interested):
    naive = datetime(2026, 12, 11, 12, 0)

    with pytest.raises(ValueError, match="now_not_aware"):
        open_conversation(
            user_id=interested.pk,
            asset_public_id=asset.public_id,
            clock=lambda: naive,
        )

    assert Conversation.objects.count() == 0


def test_the_time_comes_from_the_clock(asset, interested):
    moment = datetime(2026, 1, 2, 3, 4, tzinfo=UTC)

    open_conversation(
        user_id=interested.pk, asset_public_id=asset.public_id, clock=lambda: moment
    )

    assert Conversation.objects.get().created_at == moment
