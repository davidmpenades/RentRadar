import logging

import pytest

from apps.photos.models import Photo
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


# El procesado falla

FAILURES = {
    "a memory error": MemoryError,
    "an unexpected error": lambda: RuntimeError(f"boom {SENTINEL_NAME}"),
    "an os error": lambda: OSError(f"/secret/path/{SENTINEL_NAME}"),
}


@pytest.mark.parametrize("case", FAILURES)
def test_a_failure_while_rendering_gives_the_generic_error_and_stores_nothing(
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
    error = FAILURES[case]

    def failing_render(*args, **kwargs):
        raise error()

    monkeypatch.setattr("apps.photos.services.render_photo", failing_render)

    response = post_photo(owner_client, ref(asset))

    assert response.status_code == 500
    assert response.json() == INTERNAL_ERROR
    assert Photo.objects.count() == 0
    assert stored_names() == []
    assert SENTINEL_NAME not in response.content.decode() + caplog.text
    assert "/secret/path" not in response.content.decode() + caplog.text


def test_a_memory_error_while_identifying_gives_the_generic_error(
    owner_client, post_photo, asset, storage_root, monkeypatch
):
    def out_of_memory(*args, **kwargs):
        raise MemoryError

    monkeypatch.setattr("apps.photos.services.identify", out_of_memory)

    response = post_photo(owner_client, ref(asset))

    assert response.status_code == 500
    assert response.json() == INTERNAL_ERROR


def test_an_error_of_the_input_is_not_turned_into_a_server_error(
    owner_client, post_photo, asset, storage_root, monkeypatch
):
    from apps.photos.errors import PhotoInputError

    def bad_input(*args, **kwargs):
        raise PhotoInputError("file", "file_corrupt")

    monkeypatch.setattr("apps.photos.services.render_photo", bad_input)

    response = post_photo(owner_client, ref(asset))

    assert response.status_code == 400
    assert response.json() == {
        "code": "invalid_fields",
        "params": {"file": ["file_corrupt"]},
    }


def test_after_a_failure_the_asset_keeps_the_same_photos_and_a_new_upload_works(
    owner_client, post_photo, asset, storage_root, monkeypatch, make_photo
):
    make_photo()

    def failing_render(*args, **kwargs):
        raise RuntimeError

    from apps.photos import services

    real_render = services.render_photo
    monkeypatch.setattr(services, "render_photo", failing_render)
    assert post_photo(owner_client, ref(asset)).status_code == 500
    assert Photo.objects.filter(asset_id=asset.pk).count() == 1
    monkeypatch.setattr(services, "render_photo", real_render)

    assert post_photo(owner_client, ref(asset)).status_code == 201
    assert Photo.objects.filter(asset_id=asset.pk).count() == 2


# La vista previa falla (T8a)


@pytest.mark.parametrize("case", FAILURES)
def test_preview_a_failure_while_rendering_gives_the_generic_error_and_stores_nothing(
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
    error = FAILURES[case]

    def failing_render(*args, **kwargs):
        raise error()

    monkeypatch.setattr("apps.photos.services.render_preview", failing_render)

    response = post_preview(owner_client, ref(asset))

    assert response.status_code == 500
    assert response.json() == INTERNAL_ERROR
    assert response["Cache-Control"] == "no-store"
    assert Photo.objects.count() == 0
    assert stored_names() == []
    assert SENTINEL_NAME not in response.content.decode() + caplog.text
    assert "/secret/path" not in response.content.decode() + caplog.text


def test_preview_a_memory_error_while_identifying_gives_the_generic_error(
    owner_client, post_preview, asset, storage_root, monkeypatch
):
    def out_of_memory(*args, **kwargs):
        raise MemoryError

    monkeypatch.setattr("apps.photos.services.identify", out_of_memory)

    response = post_preview(owner_client, ref(asset))

    assert response.status_code == 500
    assert response.json() == INTERNAL_ERROR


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
    assert post_preview(owner_client, ref(asset)).status_code == 500
    monkeypatch.setattr(services, "render_preview", real_render)

    assert post_preview(owner_client, ref(asset)).status_code == 200
