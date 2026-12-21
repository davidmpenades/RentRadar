from datetime import timedelta

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.assets.models import Asset
from apps.assets.services import ERROR_CODES, publish_asset
from apps.assets.tests.conftest import NOW
from apps.core.errors import DomainValidationError
from apps.photos.models import Photo

pytestmark = pytest.mark.django_db

LATER = NOW + timedelta(hours=1)


def add_photo(asset, key="a" * 32):
    return Photo.objects.create(
        asset_id=asset.pk, storage_key=key, width=1600, height=1200, created_at=NOW
    )


def statements_of(action):
    with CaptureQueriesContext(connection) as captured:
        action()
    return [query["sql"].strip() for query in captured.captured_queries]


def index_of(statements, matches):
    return next(index for index, sql in enumerate(statements) if matches(sql))


def rejection_of(asset_id):
    with pytest.raises(DomainValidationError) as caught:
        publish_asset(now=LATER, asset_id=asset_id)
    errors = caught.value.message_dict
    assert {code for codes in errors.values() for code in codes} <= ERROR_CODES
    return errors


def test_a_paused_asset_with_a_photo_becomes_active_and_is_touched(stored_asset):
    add_photo(stored_asset)

    publish_asset(now=LATER, asset_id=stored_asset.pk)

    stored_asset.refresh_from_db()
    assert (stored_asset.status, stored_asset.updated_at) == ("active", LATER)


def test_an_asset_without_photos_is_not_published(stored_asset):
    errors = rejection_of(stored_asset.pk)

    stored_asset.refresh_from_db()
    assert errors == {"__all__": ["photos_required"]}
    assert (stored_asset.status, stored_asset.updated_at) == ("paused", NOW)


def test_only_the_photos_of_the_asset_count(stored_asset, ski_asset):
    add_photo(ski_asset)

    errors = rejection_of(stored_asset.pk)

    assert errors == {"__all__": ["photos_required"]}


def test_a_missing_asset_is_reported_as_not_found():
    assert rejection_of(999_999) == {"asset": ["asset_not_found"]}


def test_an_active_asset_is_left_as_it_is_and_nothing_is_written(stored_asset):
    add_photo(stored_asset)
    publish_asset(now=LATER, asset_id=stored_asset.pk)

    statements = statements_of(
        lambda: publish_asset(now=LATER + timedelta(hours=1), asset_id=stored_asset.pk)
    )

    stored_asset.refresh_from_db()
    assert stored_asset.updated_at == LATER
    assert not [sql for sql in statements if sql.startswith(("UPDATE", "INSERT"))]


def test_an_active_asset_without_photos_is_still_a_silent_success(stored_asset):
    # Se puede borrar la última foto de un bien activo: publicar de nuevo no falla
    Asset.objects.filter(pk=stored_asset.pk).update(status="active")

    publish_asset(now=LATER, asset_id=stored_asset.pk)

    stored_asset.refresh_from_db()
    assert (stored_asset.status, stored_asset.updated_at) == ("active", NOW)


def test_publishing_changes_neither_the_location_nor_the_radius(stored_asset):
    add_photo(stored_asset)
    before = Asset.objects.values(
        "exact_location", "public_location", "privacy_radius", "title", "price"
    ).get(pk=stored_asset.pk)

    publish_asset(now=LATER, asset_id=stored_asset.pk)

    after = Asset.objects.values(
        "exact_location", "public_location", "privacy_radius", "title", "price"
    ).get(pk=stored_asset.pk)
    assert after == before


def test_the_asset_is_locked_before_the_photos_are_counted_and_before_the_update(
    stored_asset,
):
    add_photo(stored_asset)

    statements = statements_of(
        lambda: publish_asset(now=LATER, asset_id=stored_asset.pk)
    )

    savepoint = index_of(statements, lambda sql: sql.startswith("SAVEPOINT"))
    lock = index_of(
        statements, lambda sql: '"assets_asset"' in sql and sql.endswith("FOR UPDATE")
    )
    count = index_of(
        statements, lambda sql: "COUNT(*)" in sql and '"photos_photo"' in sql
    )
    update = index_of(statements, lambda sql: sql.startswith('UPDATE "assets_asset"'))
    release = index_of(statements, lambda sql: sql.startswith("RELEASE SAVEPOINT"))
    assert savepoint < lock < count < update < release
