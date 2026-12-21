import pytest
from django.core.files.storage import FileSystemStorage
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.photos.models import Photo

pytestmark = pytest.mark.django_db


def ref(asset):
    return str(asset.public_id)


def statements_of_an_upload(owner_client, post_photo, asset):
    with CaptureQueriesContext(connection) as captured:
        response = post_photo(owner_client, ref(asset))
    assert response.status_code == 201
    return [query["sql"].strip() for query in captured.captured_queries]


def position(statements, matches, *, after=-1):
    return next(
        index for index, sql in enumerate(statements) if index > after and matches(sql)
    )


def locks_the_asset(sql):
    return '"assets_asset"' in sql and sql.endswith("FOR UPDATE")


def counts_the_photos(sql):
    return "COUNT(*)" in sql and '"photos_photo"' in sql


def inserts_the_photo(sql):
    return sql.startswith('INSERT INTO "photos_photo"')


def test_the_asset_is_locked_before_the_final_count_and_the_insert(
    owner_client, post_photo, asset, storage_root
):
    statements = statements_of_an_upload(owner_client, post_photo, asset)

    lock = position(statements, locks_the_asset)
    assert position(statements, counts_the_photos, after=lock) > lock
    assert position(statements, inserts_the_photo, after=lock) > lock


def test_the_quick_count_comes_first_and_without_a_lock(
    owner_client, post_photo, asset, storage_root
):
    statements = statements_of_an_upload(owner_client, post_photo, asset)

    quick_count = position(statements, counts_the_photos)
    assert quick_count < position(statements, locks_the_asset)
    assert not statements[quick_count].endswith("FOR UPDATE")


def test_the_lock_the_count_and_the_insert_share_one_savepoint(
    owner_client, post_photo, asset, storage_root
):
    statements = statements_of_an_upload(owner_client, post_photo, asset)

    lock = position(statements, locks_the_asset)
    insert = position(statements, inserts_the_photo, after=lock)
    opened = max(
        index for index in range(lock) if statements[index].startswith("SAVEPOINT")
    )
    released = position(
        statements, lambda sql: sql.startswith("RELEASE SAVEPOINT"), after=insert
    )
    between = statements[opened + 1 : released]
    assert not any(
        sql.startswith(("SAVEPOINT", "RELEASE", "ROLLBACK")) for sql in between
    )


def test_the_files_are_written_before_the_lock_is_taken(
    owner_client, post_photo, asset, storage_root, monkeypatch
):
    from apps.photos import services

    events = []
    real_save = FileSystemStorage.save

    def save(self, name, content, max_length=None):
        events.append("write")
        return real_save(self, name, content, max_length)

    monkeypatch.setattr(FileSystemStorage, "save", save)
    real_lock = services.lock_asset_row

    def lock(**kwargs):
        events.append("lock")
        return real_lock(**kwargs)

    monkeypatch.setattr("apps.photos.services.lock_asset_row", lock)

    post_photo(owner_client, ref(asset))

    assert events == ["write", "write", "lock"]


def test_the_loser_of_the_race_gets_409_and_leaves_no_file(
    owner_client, post_photo, asset, storage_root, stored_names, make_photo, monkeypatch
):
    # El recuento rápido ve 9 y, con el bien bloqueado, el recuento final ve 10
    from apps.photos.services import photo_count

    for _ in range(10):
        make_photo()
    answers = iter([9])

    def count(**kwargs):
        return next(answers, None) or photo_count(**kwargs)

    monkeypatch.setattr("apps.photos.services.photo_count", count)

    response = post_photo(owner_client, ref(asset))

    assert response.status_code == 409
    assert response.json() == {"code": "photo_limit_reached"}
    assert Photo.objects.filter(asset_id=asset.pk).count() == 10
    assert stored_names() == []


def locks_the_photo(sql):
    return '"photos_photo"' in sql and sql.endswith("FOR UPDATE")


def test_a_delete_locks_the_asset_before_the_photo(
    owner_client, delete_photo, asset, make_stored_photo
):
    # El mismo orden que la subida: bien y después foto, para que no se crucen
    photo = make_stored_photo()

    with CaptureQueriesContext(connection) as captured:
        response = delete_photo(owner_client, ref(asset), str(photo.public_id))

    assert response.status_code == 204
    statements = [query["sql"].strip() for query in captured.captured_queries]
    asset_lock = position(statements, locks_the_asset)
    assert position(statements, locks_the_photo) > asset_lock
