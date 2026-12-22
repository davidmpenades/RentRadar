import uuid
from datetime import timedelta

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.assets.models import Asset, AssetStatus
from apps.assets.tests.conftest import NOW
from apps.photos.rules import MAX_PHOTOS_PER_ASSET
from apps.photos.selectors import owned_photo_key, photos_of_owned_assets

pytestmark = pytest.mark.django_db


@pytest.fixture
def other_asset(make_asset):
    # Otro bien de la misma cuenta
    return make_asset(title="Martillo")


# photos_of_owned_assets


def test_the_photos_of_each_asset_come_in_upload_order_and_the_id_breaks_ties(
    owner, asset, other_asset, make_photo
):
    later = make_photo(created_at=NOW + timedelta(seconds=5))
    tie_first = make_photo(created_at=NOW)
    tie_second = make_photo(created_at=NOW)
    elsewhere = make_photo(asset_id=other_asset.pk)

    grouped = photos_of_owned_assets(
        owner_id=owner.pk, asset_public_ids=[asset.public_id, other_asset.public_id]
    )

    assert [row["public_id"] for row in grouped[asset.public_id]] == [
        tie_first.public_id,
        tie_second.public_id,
        later.public_id,
    ]
    assert [row["public_id"] for row in grouped[other_asset.public_id]] == [
        elsewhere.public_id
    ]


def test_a_row_has_exactly_the_public_id_and_the_size(owner, asset, make_photo):
    photo = make_photo(width=1200, height=900, storage_key="f" * 32)

    grouped = photos_of_owned_assets(
        owner_id=owner.pk, asset_public_ids=[asset.public_id]
    )

    assert grouped[asset.public_id] == [
        {"public_id": photo.public_id, "width": 1200, "height": 900}
    ]


def test_a_paused_asset_shows_its_photos_to_its_owner(owner, asset, make_photo):
    make_photo()
    assert asset.status == AssetStatus.PAUSED

    grouped = photos_of_owned_assets(
        owner_id=owner.pk, asset_public_ids=[asset.public_id]
    )

    assert len(grouped[asset.public_id]) == 1


def test_an_asset_without_photos_has_no_entry(owner, asset):
    grouped = photos_of_owned_assets(
        owner_id=owner.pk, asset_public_ids=[asset.public_id]
    )

    assert grouped == {}


def test_the_id_of_an_asset_of_another_account_passed_on_purpose_gets_nothing(
    owner, stranger, asset, make_photo
):
    make_photo()

    grouped = photos_of_owned_assets(
        owner_id=stranger.pk, asset_public_ids=[asset.public_id]
    )

    assert grouped == {}


def test_an_unknown_id_gets_nothing(owner):
    assert (
        photos_of_owned_assets(owner_id=owner.pk, asset_public_ids=[uuid.uuid4()]) == {}
    )


def test_an_asset_gives_at_most_ten_photos(owner, asset, make_photo):
    photos = [
        make_photo(created_at=NOW + timedelta(seconds=index))
        for index in range(MAX_PHOTOS_PER_ASSET + 2)
    ]

    grouped = photos_of_owned_assets(
        owner_id=owner.pk, asset_public_ids=[asset.public_id]
    )

    assert [row["public_id"] for row in grouped[asset.public_id]] == [
        photo.public_id for photo in photos[:MAX_PHOTOS_PER_ASSET]
    ]


def test_all_the_assets_are_one_read_and_the_owner_is_filtered_in_it(
    owner, asset, other_asset, make_photo
):
    make_photo()
    make_photo(asset_id=other_asset.pk)

    with CaptureQueriesContext(connection) as captured:
        photos_of_owned_assets(
            owner_id=owner.pk,
            asset_public_ids=[asset.public_id, other_asset.public_id],
        )

    assert len(captured.captured_queries) == 1
    assert "owner_id" in captured.captured_queries[0]["sql"]
    assert "storage_key" not in captured.captured_queries[0]["sql"]


# owned_photo_key


def test_the_owner_gets_the_key_of_a_photo_of_a_paused_asset(owner, asset, make_photo):
    photo = make_photo(storage_key="a" * 32)

    key = owned_photo_key(
        owner_id=owner.pk,
        asset_public_id=asset.public_id,
        photo_public_id=photo.public_id,
    )

    assert key == "a" * 32


def test_the_owner_gets_the_key_of_a_photo_of_an_active_asset(owner, asset, make_photo):
    Asset.objects.filter(pk=asset.pk).update(status=AssetStatus.ACTIVE)
    photo = make_photo(storage_key="b" * 32)

    key = owned_photo_key(
        owner_id=owner.pk,
        asset_public_id=asset.public_id,
        photo_public_id=photo.public_id,
    )

    assert key == "b" * 32


def test_the_photo_of_another_asset_of_the_same_owner_is_not_found(
    owner, asset, other_asset, make_photo
):
    photo = make_photo(asset_id=other_asset.pk)

    key = owned_photo_key(
        owner_id=owner.pk,
        asset_public_id=asset.public_id,
        photo_public_id=photo.public_id,
    )

    assert key is None


def test_another_accounts_photo_is_not_found(owner, stranger, asset, make_photo):
    photo = make_photo()

    key = owned_photo_key(
        owner_id=stranger.pk,
        asset_public_id=asset.public_id,
        photo_public_id=photo.public_id,
    )

    assert key is None


def test_an_unknown_photo_is_not_found(owner, asset):
    key = owned_photo_key(
        owner_id=owner.pk,
        asset_public_id=asset.public_id,
        photo_public_id=uuid.uuid4(),
    )

    assert key is None
