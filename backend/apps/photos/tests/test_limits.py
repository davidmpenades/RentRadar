import pytest
from django.conf import settings as django_settings

from apps.photos.models import Photo, PhotoUploadWindow
from apps.photos.tests.conftest import TOKEN, upload_file

pytestmark = pytest.mark.django_db

MAX_FILE_BYTES = 15_728_640
BODY_CAP = 15_745_024


def ref(asset):
    return str(asset.public_id)


def oversized_post(client, asset, size, *, token=TOKEN):
    headers = {} if token is None else {"X-CSRFToken": token}
    return client.generic(
        "POST",
        f"/api/v1/assets/{ref(asset)}/photos/",
        data=bytes(size),
        content_type="multipart/form-data; boundary=x",
        headers=headers,
    )


# Peso del fichero


def test_a_file_of_exactly_15_728_640_bytes_is_accepted(
    owner_client, post_photo, asset, storage_root, padded_png
):
    fields = {"file": upload_file(padded_png(MAX_FILE_BYTES))}

    response = post_photo(owner_client, ref(asset), fields)

    assert response.status_code == 201


def test_a_file_of_15_728_641_bytes_is_too_large(
    owner_client, post_photo, asset, storage_root, stored_names, padded_png
):
    fields = {"file": upload_file(padded_png(MAX_FILE_BYTES + 1))}

    response = post_photo(owner_client, ref(asset), fields)

    assert response.status_code == 400
    assert response.json() == {
        "code": "invalid_fields",
        "params": {"file": ["file_too_large"]},
    }
    assert Photo.objects.count() == 0
    assert stored_names() == []


def test_two_files_in_the_request_are_too_many(
    owner_client, post_photo, asset, storage_root, jpeg
):
    fields = {"file": [upload_file(jpeg), upload_file(jpeg)]}

    response = post_photo(owner_client, ref(asset), fields)

    assert response.status_code == 400
    assert response.json() == {
        "code": "invalid_fields",
        "params": {"file": ["file_too_many"]},
    }
    assert Photo.objects.count() == 0


# Tope del cuerpo


def test_the_body_cap_is_the_one_in_the_settings():
    assert django_settings.PHOTO_REQUEST_MAX_BYTES == BODY_CAP


def test_a_body_over_the_cap_gets_413_before_anything_is_read(
    owner_client, asset, storage_root, watch
):
    reads = watch("apps.photos.views.read_photo_form")

    response = oversized_post(owner_client, asset, BODY_CAP + 1)

    assert response.status_code == 413
    assert response.json() == {"code": "payload_too_large"}
    assert response["Cache-Control"] == "no-store"
    assert reads == []
    assert PhotoUploadWindow.objects.count() == 0


def test_the_anonymous_without_a_token_gets_413_too(client_of, asset, storage_root):
    response = oversized_post(client_of(), asset, BODY_CAP + 1, token=None)

    assert response.status_code == 413
    assert response.json() == {"code": "payload_too_large"}


def test_a_body_of_exactly_the_cap_passes_the_cap_check(client_of, asset, storage_root):
    response = oversized_post(client_of(), asset, BODY_CAP)

    assert response.status_code == 401


# Límite de 10 fotos por bien


def test_the_tenth_photo_is_accepted(
    owner_client, post_photo, asset, storage_root, make_photo
):
    for _ in range(9):
        make_photo()

    response = post_photo(owner_client, ref(asset))

    assert response.status_code == 201
    assert Photo.objects.filter(asset_id=asset.pk).count() == 10


def test_the_eleventh_photo_gets_409(
    owner_client, post_photo, asset, storage_root, stored_names, make_photo
):
    for _ in range(10):
        make_photo()

    response = post_photo(owner_client, ref(asset))

    assert response.status_code == 409
    assert response.json() == {"code": "photo_limit_reached"}
    assert response["Cache-Control"] == "no-store"
    assert Photo.objects.filter(asset_id=asset.pk).count() == 10
    assert stored_names() == []


def test_with_ten_photos_a_corrupt_file_gets_409_without_reading_the_form(
    owner_client, post_photo, asset, storage_root, make_photo, watch
):
    for _ in range(10):
        make_photo()
    reads = watch("apps.photos.views.read_photo_form")

    response = post_photo(
        owner_client, ref(asset), {"file": upload_file(b"not an image")}
    )

    assert response.status_code == 409
    assert response.json() == {"code": "photo_limit_reached"}
    assert reads == []


def test_the_attempt_over_the_limit_still_counts_as_an_upload(
    owner, owner_client, post_photo, asset, storage_root, make_photo
):
    for _ in range(10):
        make_photo()

    post_photo(owner_client, ref(asset))

    assert PhotoUploadWindow.objects.get(user=owner).count == 1


def test_after_deleting_one_photo_another_one_is_accepted(
    owner_client, post_photo, asset, storage_root, make_photo
):
    photos = [make_photo() for _ in range(10)]
    photos[0].delete()

    response = post_photo(owner_client, ref(asset))

    assert response.status_code == 201


def test_the_limit_is_per_asset(
    owner_client, post_photo, asset, make_asset, storage_root, make_photo
):
    for _ in range(10):
        make_photo()
    other = make_asset("Otro bien")

    response = post_photo(owner_client, ref(other))

    assert response.status_code == 201
