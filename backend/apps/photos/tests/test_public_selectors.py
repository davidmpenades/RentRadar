import uuid
from datetime import timedelta

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.assets.models import Asset, AssetStatus
from apps.assets.tests.conftest import NOW
from apps.photos.selectors import (
    first_photo_public_id,
    photos_of_visible_asset,
    visible_photo_key,
)
from apps.users.models import User


@pytest.fixture
def pause(asset):
    return lambda: Asset.objects.filter(pk=asset.pk).update(status=AssetStatus.PAUSED)


def test_the_photos_come_in_upload_order_and_the_id_breaks_ties(
    active_asset, make_photo
):
    later = make_photo(created_at=NOW + timedelta(seconds=5))
    tie_first = make_photo(created_at=NOW)
    tie_second = make_photo(created_at=NOW)

    rows = photos_of_visible_asset(asset_public_id=active_asset.public_id)

    assert [row["public_id"] for row in rows] == [
        tie_first.public_id,
        tie_second.public_id,
        later.public_id,
    ]


def test_a_photo_row_has_exactly_the_public_id_and_the_size(active_asset, make_photo):
    photo = make_photo(width=1200, height=900)

    [row] = photos_of_visible_asset(asset_public_id=active_asset.public_id)

    assert row == {"public_id": photo.public_id, "width": 1200, "height": 900}


def test_an_asset_without_photos_has_an_empty_list(active_asset):
    assert photos_of_visible_asset(asset_public_id=active_asset.public_id) == []


def test_a_paused_assets_photos_are_not_visible(asset, make_photo):
    make_photo()
    assert asset.status == AssetStatus.PAUSED

    assert photos_of_visible_asset(asset_public_id=asset.public_id) == []


def test_an_inactive_owners_photos_are_not_visible(owner, active_asset, make_photo):
    make_photo()
    User.objects.filter(pk=owner.pk).update(is_active=False)

    assert photos_of_visible_asset(asset_public_id=active_asset.public_id) == []


def test_the_photos_of_another_asset_are_not_listed(
    active_asset, make_asset, make_photo
):
    other = make_asset(title="Martillo")
    Asset.objects.filter(pk=other.pk).update(status=AssetStatus.ACTIVE)
    make_photo()
    make_photo(asset_id=other.pk)

    rows = photos_of_visible_asset(asset_public_id=active_asset.public_id)

    assert len(rows) == 1


def test_the_list_is_one_read(active_asset, make_photo):
    for _ in range(3):
        make_photo()

    with CaptureQueriesContext(connection) as captured:
        photos_of_visible_asset(asset_public_id=active_asset.public_id)

    assert len(captured.captured_queries) == 1


def test_a_visible_photo_gives_its_storage_key(active_asset, make_photo):
    photo = make_photo(storage_key="a" * 32)

    key = visible_photo_key(
        asset_public_id=active_asset.public_id, photo_public_id=photo.public_id
    )

    assert key == "a" * 32


def test_a_paused_assets_photo_is_not_visible(asset, make_photo):
    photo = make_photo()

    key = visible_photo_key(
        asset_public_id=asset.public_id, photo_public_id=photo.public_id
    )

    assert key is None


def test_an_inactive_owners_photo_is_not_visible(owner, active_asset, make_photo):
    photo = make_photo()
    User.objects.filter(pk=owner.pk).update(is_active=False)

    key = visible_photo_key(
        asset_public_id=active_asset.public_id, photo_public_id=photo.public_id
    )

    assert key is None


def test_a_photo_asked_with_another_assets_id_is_not_found(
    active_asset, make_asset, make_photo
):
    other = make_asset(title="Martillo")
    Asset.objects.filter(pk=other.pk).update(status=AssetStatus.ACTIVE)
    other.refresh_from_db()
    photo = make_photo()

    key = visible_photo_key(
        asset_public_id=other.public_id, photo_public_id=photo.public_id
    )

    assert key is None


def test_an_unknown_photo_is_not_found(active_asset):
    key = visible_photo_key(
        asset_public_id=active_asset.public_id, photo_public_id=uuid.uuid4()
    )

    assert key is None


# --- Primera foto de cada bien ---------------------------------------------------


def first_photo_of(asset):
    return (
        Asset.objects.filter(pk=asset.pk)
        .annotate(first=first_photo_public_id())
        .values_list("first", flat=True)
        .get()
    )


def test_the_first_photo_is_the_oldest_and_the_id_breaks_ties(active_asset, make_photo):
    make_photo(created_at=NOW + timedelta(seconds=5))
    tie_first = make_photo(created_at=NOW)
    make_photo(created_at=NOW)

    assert first_photo_of(active_asset) == tie_first.public_id


def test_an_asset_without_photos_has_no_first_photo(active_asset):
    assert first_photo_of(active_asset) is None


def test_the_first_photo_of_a_paused_asset_is_not_visible(asset, make_photo):
    make_photo()
    assert asset.status == AssetStatus.PAUSED

    assert first_photo_of(asset) is None


def test_the_first_photo_of_an_inactive_owner_is_not_visible(
    owner, active_asset, make_photo
):
    make_photo()
    User.objects.filter(pk=owner.pk).update(is_active=False)

    assert first_photo_of(active_asset) is None
