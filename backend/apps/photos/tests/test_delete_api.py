import logging
import uuid

import pytest
from django.core.files.storage import FileSystemStorage
from django.db import connection, transaction
from django.test.utils import CaptureQueriesContext

from apps.assets.models import Asset, AssetStatus
from apps.photos.models import Photo, PhotoUploadWindow
from apps.photos.storage import file_names
from apps.photos.tests.conftest import SENTINEL_NAME

pytestmark = pytest.mark.django_db

NOT_FOUND = {"code": "not_found"}


def ref(model):
    return str(model.public_id)


def comparable(response):
    return (
        response.status_code,
        response.content,
        dict(response.headers),
        response.cookies.output(),
    )


def assert_deleted_ok(response):
    assert response.status_code == 204
    assert response.content == b""
    assert response["Cache-Control"] == "no-store"


def assert_not_found(response):
    assert response.status_code == 404
    assert response.json() == NOT_FOUND
    assert response["Cache-Control"] == "no-store"


def names_of(*photos):
    return sorted(name for photo in photos for name in file_names(photo.storage_key))


# Tras borrar no quedan el registro ni los ficheros


@pytest.mark.parametrize("status", [AssetStatus.PAUSED, AssetStatus.ACTIVE])
def test_the_owner_deletes_the_record_and_both_files_and_gets_204(
    owner_client, delete_photo, asset, make_stored_photo, stored_names, status
):
    Asset.objects.filter(pk=asset.pk).update(status=status)
    photo = make_stored_photo()
    assert stored_names() == names_of(photo)

    response = delete_photo(owner_client, ref(asset), ref(photo))

    assert_deleted_ok(response)
    assert not Photo.objects.filter(pk=photo.pk).exists()
    assert stored_names() == []


def test_only_the_photo_that_was_asked_for_is_deleted(
    owner_client, delete_photo, asset, make_stored_photo, stored_names
):
    doomed = make_stored_photo()
    kept = make_stored_photo()

    response = delete_photo(owner_client, ref(asset), ref(doomed))

    assert_deleted_ok(response)
    assert list(Photo.objects.values_list("pk", flat=True)) == [kept.pk]
    assert stored_names() == names_of(kept)


def test_with_ten_photos_the_upload_is_refused_until_one_is_deleted(
    owner_client, post_photo, delete_photo, asset, make_stored_photo, stored_names
):
    photos = [make_stored_photo() for _ in range(10)]
    assert post_photo(owner_client, ref(asset)).status_code == 409

    assert_deleted_ok(delete_photo(owner_client, ref(asset), ref(photos[0])))
    response = post_photo(owner_client, ref(asset))

    assert response.status_code == 201
    assert Photo.objects.filter(asset_id=asset.pk).count() == 10


def test_deleting_the_same_photo_twice_gives_404_the_second_time(
    owner_client, delete_photo, asset, make_stored_photo
):
    photo = make_stored_photo()

    assert_deleted_ok(delete_photo(owner_client, ref(asset), ref(photo)))
    second = delete_photo(owner_client, ref(asset), ref(photo))

    assert_not_found(second)


def test_a_photo_of_another_asset_with_this_assets_id_gives_404_and_is_not_deleted(
    owner_client, delete_photo, asset, make_asset, make_stored_photo, stored_names
):
    other_asset = make_asset("Otro bien")
    elsewhere = make_stored_photo(asset_id=other_asset.pk)

    response = delete_photo(owner_client, ref(asset), ref(elsewhere))

    assert_not_found(response)
    assert Photo.objects.filter(pk=elsewhere.pk).exists()
    assert stored_names() == names_of(elsewhere)


def test_the_same_photo_is_deleted_through_its_own_asset(
    owner_client, delete_photo, make_asset, make_stored_photo, stored_names
):
    other_asset = make_asset("Otro bien")
    elsewhere = make_stored_photo(asset_id=other_asset.pk)

    response = delete_photo(owner_client, ref(other_asset), ref(elsewhere))

    assert_deleted_ok(response)
    assert stored_names() == []


def test_a_photo_that_does_not_exist_gives_404_and_deletes_nothing(
    owner_client, delete_photo, asset, make_stored_photo, stored_names
):
    kept = make_stored_photo()

    response = delete_photo(owner_client, ref(asset), str(uuid.uuid4()))

    assert_not_found(response)
    assert Photo.objects.filter(pk=kept.pk).exists()
    assert stored_names() == names_of(kept)


def test_a_missing_photo_and_a_non_visible_asset_are_the_same_404_byte_for_byte(
    owner_client,
    stranger_client,
    delete_photo,
    asset,
    make_stored_photo,
):
    # El bien de otra cuenta, pausado, tiene una foto de verdad: no debe notarse
    photo = make_stored_photo()
    Asset.objects.filter(pk=asset.pk).update(status=AssetStatus.PAUSED)

    missing_photo = delete_photo(owner_client, ref(asset), str(uuid.uuid4()))
    foreign_paused = delete_photo(stranger_client, ref(asset), ref(photo))
    missing_asset = delete_photo(stranger_client, str(uuid.uuid4()), ref(photo))

    assert_not_found(missing_photo)
    assert comparable(missing_photo) == comparable(foreign_paused)
    assert comparable(missing_photo) == comparable(missing_asset)
    assert Photo.objects.filter(pk=photo.pk).exists()


# El borrado no cuenta para el límite horario


def test_a_delete_does_not_open_or_change_the_hourly_window(
    owner, owner_client, delete_photo, asset, make_stored_photo
):
    photo = make_stored_photo()

    response = delete_photo(owner_client, ref(asset), ref(photo))

    assert_deleted_ok(response)
    assert PhotoUploadWindow.objects.filter(user=owner).count() == 0


def test_a_delete_works_with_the_hourly_window_exhausted_and_leaves_it_as_it_was(
    owner, owner_client, delete_photo, asset, make_stored_photo, window_of, clock
):
    photo = make_stored_photo()
    window_of(30, start=clock.now)

    response = delete_photo(owner_client, ref(asset), ref(photo))

    assert_deleted_ok(response)
    assert PhotoUploadWindow.objects.get(user=owner).count == 30


def test_a_delete_that_gives_404_does_not_count_either(
    owner, owner_client, delete_photo, asset
):
    response = delete_photo(owner_client, ref(asset), str(uuid.uuid4()))

    assert_not_found(response)
    assert PhotoUploadWindow.objects.filter(user=owner).count() == 0


# El borrado no lee el cuerpo


def test_a_delete_never_reads_or_parses_the_body(
    owner_client, delete_photo, asset, make_stored_photo, watch, monkeypatch
):
    from django.http import HttpRequest

    reads = watch("apps.photos.views.read_photo_form")

    def forbidden(self):
        raise AssertionError("el borrado no analiza el cuerpo")

    monkeypatch.setattr(HttpRequest, "_load_post_and_files", forbidden)
    photo = make_stored_photo()

    response = delete_photo(
        owner_client,
        ref(asset),
        ref(photo),
        data=b"--x\r\nnot a form\r\n--x--\r\n",
        content_type="multipart/form-data; boundary=x",
    )

    assert_deleted_ok(response)
    assert reads == []


# Transacciones y bloqueo


def test_the_service_cannot_run_inside_another_transaction(
    owner, asset, make_stored_photo, stored_names, storage_root, caplog
):
    from apps.photos.errors import InternalPhotoError
    from apps.photos.services import delete_photo
    from apps.photos.storage import photo_storage

    caplog.set_level(logging.DEBUG)
    photo = make_stored_photo()

    with transaction.atomic():
        # El mensaje que Django da al anidar un bloque duradero
        with pytest.raises(RuntimeError) as probe, transaction.atomic(durable=True):
            pass
        with pytest.raises(Exception) as caught:
            delete_photo(
                user_id=owner.pk,
                asset_ref=ref(asset),
                photo_ref=ref(photo),
                storage=photo_storage(),
            )

    # Anidar es un fallo interno más: sale como error de dominio, sin valores
    assert caught.type is InternalPhotoError
    assert Photo.objects.filter(pk=photo.pk).exists()
    assert stored_names() == names_of(photo)
    messages = logged_failures(caplog)
    assert len(messages) == 1
    assert "RuntimeError" in messages[0]
    assert str(probe.value) not in caplog.text


def statements_of_a_delete(client, delete_photo, asset, photo):
    with CaptureQueriesContext(connection) as captured:
        response = delete_photo(client, ref(asset), ref(photo))
    assert_deleted_ok(response)
    return [query["sql"].strip() for query in captured.captured_queries]


def index_of(statements, matches, *, after=-1):
    for index, sql in enumerate(statements):
        if index > after and matches(sql):
            return index
    return None


def locks_the_photo(sql):
    return '"photos_photo"' in sql and sql.endswith("FOR UPDATE")


def deletes_the_photo(sql):
    return sql.startswith('DELETE FROM "photos_photo"')


def test_the_photo_is_locked_before_it_is_deleted(
    owner_client, delete_photo, asset, make_stored_photo
):
    photo = make_stored_photo()

    statements = statements_of_a_delete(owner_client, delete_photo, asset, photo)

    lock = index_of(statements, locks_the_photo)
    assert lock is not None
    assert index_of(statements, deletes_the_photo, after=lock) is not None


def test_the_lock_and_the_delete_share_one_savepoint(
    owner_client, delete_photo, asset, make_stored_photo
):
    photo = make_stored_photo()

    statements = statements_of_a_delete(owner_client, delete_photo, asset, photo)

    lock = index_of(statements, locks_the_photo)
    delete = index_of(statements, deletes_the_photo, after=lock)
    opened = max(
        index for index in range(lock) if statements[index].startswith("SAVEPOINT")
    )
    released = index_of(
        statements, lambda sql: sql.startswith("RELEASE SAVEPOINT"), after=delete
    )
    between = statements[opened + 1 : released]
    assert not any(
        sql.startswith(("SAVEPOINT", "RELEASE", "ROLLBACK")) for sql in between
    )


class RecordingStorage(FileSystemStorage):
    # Apunta, en cada borrado de fichero, si el registro ya no existe y si ya no hay
    # ninguna transacción propia abierta
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.deletions = []

    def delete(self, name):
        key = name.split("-")[0]
        self.deletions.append(
            (
                name,
                Photo.objects.filter(storage_key=key).exists(),
                len(connection.savepoint_ids),
            )
        )
        super().delete(name)


def test_the_files_are_deleted_after_the_record_is_gone_and_outside_the_transaction(
    owner_client,
    delete_photo,
    asset,
    make_stored_photo,
    storage_root,
    monkeypatch,
):
    storage = RecordingStorage(location=storage_root)
    monkeypatch.setattr("apps.photos.views.photo_storage", lambda: storage)
    photo = make_stored_photo()

    response = delete_photo(owner_client, ref(asset), ref(photo))

    assert_deleted_ok(response)
    assert sorted(name for name, _, _ in storage.deletions) == names_of(photo)
    assert [
        (exists, open_savepoints) for _, exists, open_savepoints in storage.deletions
    ] == [
        (False, 0),
        (False, 0),
    ]


# Los ficheros que no se pueden borrar quedan huérfanos y la respuesta es 204


def logged_failures(caplog):
    return [
        record.getMessage()
        for record in caplog.records
        if record.name == "apps.photos" and record.levelno >= logging.ERROR
    ]


def test_a_file_that_cannot_be_deleted_leaves_an_orphan_and_the_answer_is_204(
    owner_client,
    delete_photo,
    asset,
    make_stored_photo,
    stored_names,
    storage_root,
    failing_delete_storage,
    caplog,
):
    caplog.set_level(logging.DEBUG)
    photo = make_stored_photo()
    large, thumbnail = file_names(photo.storage_key)
    failing_delete_storage(lambda name: name == large)

    response = delete_photo(owner_client, ref(asset), ref(photo))

    assert_deleted_ok(response)
    assert not Photo.objects.filter(pk=photo.pk).exists()
    # La miniatura se borra aunque falle la versión grande
    assert stored_names() == [large]
    messages = logged_failures(caplog)
    assert len(messages) == 1
    assert "OSError" in messages[0]
    for secret in (SENTINEL_NAME, str(storage_root), "disk failure", large):
        assert secret not in messages[0]
        assert secret not in response.content.decode()


def test_when_both_files_fail_the_answer_is_still_204_and_each_failure_logs_its_class(
    owner_client,
    delete_photo,
    asset,
    make_stored_photo,
    stored_names,
    storage_root,
    failing_delete_storage,
    caplog,
):
    caplog.set_level(logging.DEBUG)
    photo = make_stored_photo()
    failing_delete_storage()

    response = delete_photo(owner_client, ref(asset), ref(photo))

    assert_deleted_ok(response)
    assert not Photo.objects.filter(pk=photo.pk).exists()
    assert stored_names() == names_of(photo)
    messages = logged_failures(caplog)
    assert len(messages) == 2
    for message in messages:
        assert "OSError" in message
        for secret in (
            SENTINEL_NAME,
            str(storage_root),
            "disk failure",
            photo.storage_key,
        ):
            assert secret not in message


def test_the_slot_is_free_after_a_delete_whose_file_failed(
    owner_client,
    post_photo,
    delete_photo,
    asset,
    make_stored_photo,
    failing_delete_storage,
):
    photos = [make_stored_photo() for _ in range(10)]
    failing_delete_storage()
    assert_deleted_ok(delete_photo(owner_client, ref(asset), ref(photos[0])))

    assert Photo.objects.filter(asset_id=asset.pk).count() == 9
    response = post_photo(owner_client, ref(asset))

    assert response.status_code == 201


def test_a_file_that_is_already_missing_is_not_an_error(
    owner_client,
    delete_photo,
    asset,
    make_stored_photo,
    storage_root,
    stored_names,
    caplog,
):
    caplog.set_level(logging.DEBUG)
    photo = make_stored_photo()
    large, _ = file_names(photo.storage_key)
    (storage_root / large).unlink()

    response = delete_photo(owner_client, ref(asset), ref(photo))

    assert_deleted_ok(response)
    assert stored_names() == []
    assert logged_failures(caplog) == []
