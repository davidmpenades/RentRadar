import logging

import pytest
from django.core.files.storage import FileSystemStorage
from django.db import OperationalError
from django.db.backends.base.base import BaseDatabaseWrapper
from django.db.models.deletion import Collector

from apps.photos.models import Photo
from apps.photos.storage import file_names
from apps.photos.tests.conftest import SENTINEL_NAME, upload_file

pytestmark = pytest.mark.django_db

INTERNAL_ERROR = {"code": "internal_error"}


def ref(asset):
    return str(asset.public_id)


def assert_nothing_leaks(response, caplog, storage_root):
    text = response.content.decode() + caplog.text
    assert SENTINEL_NAME not in text
    assert str(storage_root) not in text
    assert "disk failure" not in text


# El almacenamiento falla


def test_a_failure_saving_the_thumbnail_leaves_no_half_photo_and_no_file(
    owner_client,
    post_photo,
    asset,
    storage_root,
    stored_names,
    failing_storage,
    make_photo,
    caplog,
):
    caplog.set_level(logging.DEBUG)
    make_photo()
    make_photo()
    failing_storage(lambda name: name.endswith("-thumb.webp"))

    response = post_photo(owner_client, ref(asset))

    assert response.status_code == 500
    assert response.json() == INTERNAL_ERROR
    assert response["Cache-Control"] == "no-store"
    assert Photo.objects.filter(asset_id=asset.pk).count() == 2
    assert stored_names() == []
    assert_nothing_leaks(response, caplog, storage_root)


def test_a_failure_saving_the_large_version_stores_nothing(
    owner_client, post_photo, asset, storage_root, stored_names, failing_storage
):
    failing_storage(lambda name: name.endswith("-large.webp"))

    response = post_photo(owner_client, ref(asset))

    assert response.status_code == 500
    assert Photo.objects.count() == 0
    assert stored_names() == []


def test_the_upload_can_be_retried_after_a_storage_failure(
    owner_client, post_photo, asset, storage_root, stored_names, failing_storage
):
    state = failing_storage(lambda name: name.endswith("-thumb.webp"))
    assert post_photo(owner_client, ref(asset)).status_code == 500
    state["fail"] = False

    response = post_photo(owner_client, ref(asset))

    assert response.status_code == 201
    assert Photo.objects.count() == 1
    assert len(stored_names()) == 2


def test_a_failure_in_the_insert_deletes_the_files_that_were_written(
    owner_client, post_photo, asset, storage_root, stored_names, monkeypatch, caplog
):
    caplog.set_level(logging.DEBUG)

    def broken_save(self, *args, **kwargs):
        raise RuntimeError(f"insert failed for {SENTINEL_NAME}")

    monkeypatch.setattr(Photo, "save", broken_save)

    response = post_photo(owner_client, ref(asset))

    assert response.status_code == 500
    assert response.json() == INTERNAL_ERROR
    assert Photo.objects.count() == 0
    assert stored_names() == []
    assert_nothing_leaks(response, caplog, storage_root)


def error_records(caplog):
    return [
        record
        for record in caplog.records
        if record.name == "apps.photos" and record.levelno >= logging.ERROR
    ]


def test_a_failure_in_the_insert_logs_only_the_class_of_the_exception(
    owner_client, post_photo, asset, storage_root, monkeypatch, caplog
):
    caplog.set_level(logging.DEBUG)

    def broken_save(self, *args, **kwargs):
        raise RuntimeError(f"insert failed for {SENTINEL_NAME} at {storage_root}")

    monkeypatch.setattr(Photo, "save", broken_save)

    response = post_photo(owner_client, ref(asset))

    assert response.status_code == 500
    assert response.json() == INTERNAL_ERROR
    records = error_records(caplog)
    assert len(records) == 1
    assert "RuntimeError" in records[0].getMessage()
    assert records[0].exc_info is None
    assert_nothing_leaks(response, caplog, storage_root)


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_a_failure_confirming_the_insert_keeps_the_files_whose_outcome_is_unknown(
    owner_client, post_photo, asset, storage_root, stored_names, monkeypatch, caplog
):
    caplog.set_level(logging.DEBUG)
    # El cliente de prueba devolvería la excepción en vez de la respuesta de Django
    owner_client.raise_request_exception = False
    armed = {"on": False}
    real_save = Photo.save
    real_commit = BaseDatabaseWrapper.commit

    def save_then_arm(self, *args, **kwargs):
        result = real_save(self, *args, **kwargs)
        armed["on"] = True
        return result

    def failing_commit(self):
        # Solo la confirmación de la transacción de la subida
        if armed["on"]:
            armed["on"] = False
            raise OperationalError(
                f"commit failed at {storage_root} for {SENTINEL_NAME}"
            )
        return real_commit(self)

    monkeypatch.setattr(Photo, "save", save_then_arm)
    monkeypatch.setattr(BaseDatabaseWrapper, "commit", failing_commit)

    response = post_photo(owner_client, ref(asset))

    assert response.status_code == 500
    assert response["Content-Type"] == "application/json"
    assert response.json() == INTERNAL_ERROR
    assert response["Cache-Control"] == "no-store"
    # Se ignora si la base de datos la aplicó: mejor un huérfano que un registro roto
    names = stored_names()
    assert len(names) == 2
    assert sorted(name.split("-", 1)[1] for name in names) == [
        "large.webp",
        "thumb.webp",
    ]
    assert len({name.split("-", 1)[0] for name in names}) == 1
    records = error_records(caplog)
    assert len(records) == 1
    assert "OperationalError" in records[0].getMessage()
    assert records[0].exc_info is None
    assert_nothing_leaks(response, caplog, storage_root)


# El procesado falla

FAILURES = {
    "a memory error": MemoryError,
    "an unexpected error": lambda: RuntimeError(f"boom {SENTINEL_NAME}"),
    "an os error": lambda: OSError(f"/secret/path/{SENTINEL_NAME}"),
}


UNCLASSIFIED = {
    name: error for name, error in FAILURES.items() if name != "a memory error"
}
UNPROCESSABLE = {
    "code": "invalid_fields",
    "params": {"file": ["file_unprocessable"]},
}
BUSY = {"code": "service_busy"}
EXCEPTION_SENTINEL = "exception-secret-9c1d4b"


def warnings_of(caplog):
    return [
        record
        for record in caplog.records
        if record.name == "apps.photos" and record.levelno == logging.WARNING
    ]


def assert_one_warning_with_only(caplog, type_name):
    records = warnings_of(caplog)
    assert len(records) == 1
    assert type_name in records[0].getMessage()
    assert records[0].exc_info is None
    assert error_records(caplog) == []


@pytest.mark.parametrize("case", UNCLASSIFIED)
def test_an_unclassified_failure_while_rendering_gives_400_and_stores_nothing(
    owner_client,
    post_photo,
    asset,
    storage_root,
    stored_names,
    monkeypatch,
    caplog,
    case,
):
    caplog.set_level(logging.DEBUG)
    error = UNCLASSIFIED[case]

    def failing_render(*args, **kwargs):
        raise error()

    monkeypatch.setattr("apps.photos.services.render_photo", failing_render)

    response = post_photo(owner_client, ref(asset))

    assert response.status_code == 400
    assert response.json() == UNPROCESSABLE
    assert response["Cache-Control"] == "no-store"
    assert Photo.objects.count() == 0
    assert stored_names() == []
    assert SENTINEL_NAME not in response.content.decode() + caplog.text
    assert "/secret/path" not in response.content.decode() + caplog.text


@pytest.mark.parametrize("step", ["identify", "render_photo"])
@pytest.mark.parametrize(
    "error", [RuntimeError, OSError, ValueError], ids=lambda error: error.__name__
)
def test_the_image_failure_logs_one_warning_with_only_the_type_of_the_exception(
    owner_client, post_photo, asset, storage_root, monkeypatch, caplog, step, error
):
    caplog.set_level(logging.DEBUG)

    def failing(*args, **kwargs):
        raise error(f"{EXCEPTION_SENTINEL} in /secret/path")

    monkeypatch.setattr(f"apps.photos.services.{step}", failing)

    response = post_photo(owner_client, ref(asset))

    assert response.status_code == 400
    assert response.json() == UNPROCESSABLE
    assert_one_warning_with_only(caplog, error.__name__)
    assert EXCEPTION_SENTINEL not in response.content.decode() + caplog.text
    assert "/secret/path" not in response.content.decode() + caplog.text


def test_the_unprocessable_error_does_not_chain_the_original_exception():
    from apps.photos import services
    from apps.photos.errors import PhotoInputError

    def failing(*args, **kwargs):
        raise RuntimeError(EXCEPTION_SENTINEL)

    with pytest.raises(PhotoInputError) as raised:
        services._image_guarded(failing)

    assert raised.value.__cause__ is None
    assert raised.value.__context__ is None
    assert raised.value.__suppress_context__ is False


@pytest.mark.parametrize("step", ["identify", "render_photo"])
def test_a_memory_error_while_processing_gives_503_and_stores_nothing(
    owner_client,
    post_photo,
    asset,
    storage_root,
    stored_names,
    monkeypatch,
    caplog,
    step,
):
    caplog.set_level(logging.DEBUG)

    def out_of_memory(*args, **kwargs):
        raise MemoryError(EXCEPTION_SENTINEL)

    monkeypatch.setattr(f"apps.photos.services.{step}", out_of_memory)

    response = post_photo(owner_client, ref(asset))

    assert response.status_code == 503
    assert response.json() == BUSY
    assert response["Cache-Control"] == "no-store"
    assert Photo.objects.count() == 0
    assert stored_names() == []
    assert_one_warning_with_only(caplog, "MemoryError")
    assert EXCEPTION_SENTINEL not in response.content.decode() + caplog.text


def test_a_busy_service_inside_the_image_path_stays_a_503_without_a_warning(
    owner_client, post_photo, asset, storage_root, monkeypatch, caplog
):
    from apps.photos.errors import ServiceBusy

    caplog.set_level(logging.DEBUG)

    def busy(*args, **kwargs):
        raise ServiceBusy

    monkeypatch.setattr("apps.photos.services.render_photo", busy)

    response = post_photo(owner_client, ref(asset))

    assert response.status_code == 503
    assert response.json() == BUSY
    assert warnings_of(caplog) == []


def test_a_memory_error_after_the_storage_is_still_a_server_error(
    owner_client, post_photo, asset, storage_root, stored_names, monkeypatch
):
    # La memoria que se agota al guardar no es la de la imagen: sigue siendo un 500
    def out_of_memory(self, *args, **kwargs):
        raise MemoryError

    monkeypatch.setattr(Photo, "save", out_of_memory)

    response = post_photo(owner_client, ref(asset))

    assert response.status_code == 500
    assert response.json() == INTERNAL_ERROR
    assert stored_names() == []


def test_an_error_of_the_input_is_not_turned_into_a_server_error(
    owner_client, post_photo, asset, storage_root, monkeypatch, caplog
):
    from apps.photos.errors import PhotoInputError

    caplog.set_level(logging.DEBUG)

    def bad_input(*args, **kwargs):
        raise PhotoInputError("file", "file_corrupt")

    monkeypatch.setattr("apps.photos.services.render_photo", bad_input)

    response = post_photo(owner_client, ref(asset))

    assert response.status_code == 400
    assert response.json() == {
        "code": "invalid_fields",
        "params": {"file": ["file_corrupt"]},
    }
    assert warnings_of(caplog) == []


def test_after_a_failure_the_asset_keeps_the_same_photos_and_a_new_upload_works(
    owner_client, post_photo, asset, storage_root, monkeypatch, make_photo
):
    make_photo()

    def failing_render(*args, **kwargs):
        raise RuntimeError

    from apps.photos import services

    real_render = services.render_photo
    monkeypatch.setattr(services, "render_photo", failing_render)
    assert post_photo(owner_client, ref(asset)).status_code == 400
    assert Photo.objects.filter(asset_id=asset.pk).count() == 1
    monkeypatch.setattr(services, "render_photo", real_render)

    assert post_photo(owner_client, ref(asset)).status_code == 201
    assert Photo.objects.filter(asset_id=asset.pk).count() == 2


# La vista previa falla


@pytest.mark.parametrize("case", UNCLASSIFIED)
def test_preview_an_unclassified_failure_while_rendering_gives_400_and_stores_nothing(
    owner_client,
    post_preview,
    asset,
    storage_root,
    stored_names,
    monkeypatch,
    caplog,
    case,
):
    caplog.set_level(logging.DEBUG)
    error = UNCLASSIFIED[case]

    def failing_render(*args, **kwargs):
        raise error()

    monkeypatch.setattr("apps.photos.services.render_preview", failing_render)

    response = post_preview(owner_client, ref(asset))

    assert response.status_code == 400
    assert response.json() == UNPROCESSABLE
    assert response["Cache-Control"] == "no-store"
    assert Photo.objects.count() == 0
    assert stored_names() == []
    assert SENTINEL_NAME not in response.content.decode() + caplog.text
    assert "/secret/path" not in response.content.decode() + caplog.text


@pytest.mark.parametrize("step", ["identify", "render_preview"])
def test_preview_the_image_failure_logs_one_warning_with_only_the_type(
    owner_client, post_preview, asset, storage_root, monkeypatch, caplog, step
):
    caplog.set_level(logging.DEBUG)

    def failing(*args, **kwargs):
        raise RuntimeError(f"{EXCEPTION_SENTINEL} in /secret/path")

    monkeypatch.setattr(f"apps.photos.services.{step}", failing)

    response = post_preview(owner_client, ref(asset))

    assert response.status_code == 400
    assert response.json() == UNPROCESSABLE
    assert_one_warning_with_only(caplog, "RuntimeError")
    assert EXCEPTION_SENTINEL not in response.content.decode() + caplog.text


@pytest.mark.parametrize("step", ["identify", "render_preview"])
def test_preview_a_memory_error_gives_503(
    owner_client, post_preview, asset, storage_root, monkeypatch, caplog, step
):
    caplog.set_level(logging.DEBUG)

    def out_of_memory(*args, **kwargs):
        raise MemoryError(EXCEPTION_SENTINEL)

    monkeypatch.setattr(f"apps.photos.services.{step}", out_of_memory)

    response = post_preview(owner_client, ref(asset))

    assert response.status_code == 503
    assert response.json() == BUSY
    assert response["Cache-Control"] == "no-store"
    assert_one_warning_with_only(caplog, "MemoryError")
    assert EXCEPTION_SENTINEL not in response.content.decode() + caplog.text


def test_preview_an_error_of_the_input_is_not_turned_into_a_server_error(
    owner_client, post_preview, asset, storage_root, monkeypatch
):
    from apps.photos.errors import PhotoInputError

    def bad_input(*args, **kwargs):
        raise PhotoInputError("file", "file_corrupt")

    monkeypatch.setattr("apps.photos.services.render_preview", bad_input)

    response = post_preview(owner_client, ref(asset))

    assert response.status_code == 400
    assert response.json() == {
        "code": "invalid_fields",
        "params": {"file": ["file_corrupt"]},
    }


def test_preview_a_truncated_file_is_corrupt_and_stores_nothing(
    owner_client, post_preview, asset, storage_root, stored_names, bmp
):
    truncated = bmp[: len(bmp) // 2]

    response = post_preview(owner_client, ref(asset), {"file": upload_file(truncated)})

    assert response.status_code == 400
    assert response.json() == {
        "code": "invalid_fields",
        "params": {"file": ["file_corrupt"]},
    }
    assert stored_names() == []


def test_preview_after_a_failure_the_next_request_works(
    owner_client, post_preview, asset, storage_root, monkeypatch
):
    from apps.photos import services

    real_render = services.render_preview

    def failing_render(*args, **kwargs):
        raise RuntimeError

    monkeypatch.setattr(services, "render_preview", failing_render)
    assert post_preview(owner_client, ref(asset)).status_code == 400
    monkeypatch.setattr(services, "render_preview", real_render)

    assert post_preview(owner_client, ref(asset)).status_code == 200


# El borrado falla


def break_the_record_deletion(monkeypatch, error):
    # Collector.delete es por donde pasa el borrado de una instancia y el de un queryset
    def failing_delete(self, *args, **kwargs):
        raise error()

    monkeypatch.setattr("django.db.models.deletion.Collector.delete", failing_delete)


@pytest.mark.parametrize("case", FAILURES)
def test_delete_a_failure_deleting_the_record_gives_500_and_deletes_nothing(
    owner_client,
    delete_photo,
    asset,
    make_stored_photo,
    stored_names,
    monkeypatch,
    caplog,
    case,
):
    caplog.set_level(logging.DEBUG)
    photo = make_stored_photo()
    break_the_record_deletion(monkeypatch, FAILURES[case])

    response = delete_photo(owner_client, ref(asset), str(photo.public_id))

    assert response.status_code == 500
    assert response.json() == INTERNAL_ERROR
    assert response["Cache-Control"] == "no-store"
    assert Photo.objects.filter(pk=photo.pk).exists()
    assert stored_names() == sorted(file_names(photo.storage_key))
    text = response.content.decode() + caplog.text
    assert SENTINEL_NAME not in text
    assert "/secret/path" not in text


def test_delete_a_failure_deleting_the_record_never_touches_the_files(
    owner_client, delete_photo, asset, make_stored_photo, monkeypatch, storage_root
):
    deletions = []
    real_delete = FileSystemStorage.delete

    def recording_delete(self, name):
        deletions.append(name)
        real_delete(self, name)

    monkeypatch.setattr(FileSystemStorage, "delete", recording_delete)
    photo = make_stored_photo()
    break_the_record_deletion(monkeypatch, RuntimeError)

    response = delete_photo(owner_client, ref(asset), str(photo.public_id))

    assert response.status_code == 500
    assert deletions == []


def test_delete_after_a_failure_the_same_delete_can_be_retried(
    owner_client, delete_photo, asset, make_stored_photo, stored_names, monkeypatch
):
    photo = make_stored_photo()
    with monkeypatch.context() as patched:
        break_the_record_deletion(patched, RuntimeError)
        assert (
            delete_photo(owner_client, ref(asset), str(photo.public_id)).status_code
            == 500
        )

    response = delete_photo(owner_client, ref(asset), str(photo.public_id))

    assert response.status_code == 204
    assert not Photo.objects.filter(pk=photo.pk).exists()
    assert stored_names() == []


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_delete_a_failure_confirming_the_transaction_gives_500_json_and_deletes_nothing(
    owner_client,
    delete_photo,
    asset,
    make_stored_photo,
    stored_names,
    storage_root,
    monkeypatch,
    caplog,
):
    caplog.set_level(logging.DEBUG)
    # El cliente de prueba devolvería la excepción en vez de la respuesta de Django
    owner_client.raise_request_exception = False
    photo = make_stored_photo()
    armed = {"on": False}
    real_delete = Collector.delete
    real_commit = BaseDatabaseWrapper.commit

    def delete_then_arm(self, *args, **kwargs):
        result = real_delete(self, *args, **kwargs)
        armed["on"] = True
        return result

    def failing_commit(self):
        # Solo la confirmación de la transacción del borrado
        if armed["on"]:
            armed["on"] = False
            raise OperationalError(
                f"commit failed at {storage_root} for {SENTINEL_NAME}"
            )
        return real_commit(self)

    monkeypatch.setattr(Collector, "delete", delete_then_arm)
    monkeypatch.setattr(BaseDatabaseWrapper, "commit", failing_commit)

    response = delete_photo(owner_client, ref(asset), str(photo.public_id))

    assert response.status_code == 500
    assert response["Content-Type"] == "application/json"
    assert response.json() == INTERNAL_ERROR
    assert response["Cache-Control"] == "no-store"
    assert Photo.objects.filter(pk=photo.pk).exists()
    assert stored_names() == sorted(file_names(photo.storage_key))
    text = response.content.decode() + caplog.text
    assert SENTINEL_NAME not in text
    assert str(storage_root) not in text
    failures = [
        record.getMessage()
        for record in caplog.records
        if record.name == "apps.photos" and record.levelno >= logging.ERROR
    ]
    assert len(failures) == 1
    assert "OperationalError" in failures[0]
