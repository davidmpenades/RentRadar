from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.photos.selectors import photo_count


def test_an_asset_without_photos_has_none(asset):
    assert photo_count(asset_id=asset.pk) == 0


def test_the_photos_of_the_asset_are_counted(asset, make_photo):
    for _ in range(3):
        make_photo()

    assert photo_count(asset_id=asset.pk) == 3


def test_the_photos_of_another_asset_are_not_counted(asset, make_asset, make_photo):
    other = make_asset(title="Martillo")
    make_photo()
    make_photo(asset_id=other.pk)
    make_photo(asset_id=other.pk)

    assert photo_count(asset_id=asset.pk) == 1
    assert photo_count(asset_id=other.pk) == 2


def test_the_count_is_a_single_read_that_does_not_lock(asset, make_photo):
    make_photo()

    with CaptureQueriesContext(connection) as captured:
        photo_count(asset_id=asset.pk)

    statements = [query["sql"] for query in captured.captured_queries]
    assert len(statements) == 1
    assert statements[0].startswith("SELECT COUNT")
    assert "FOR UPDATE" not in statements[0]
