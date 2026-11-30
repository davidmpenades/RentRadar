import uuid

import pytest
from PIL import Image

from apps.photos.models import PhotoUploadWindow
from apps.photos.tests.conftest import TOKEN, upload_file
from apps.photos.tests.images import encode, png_declaring

pytestmark = pytest.mark.django_db

# Orden de la spec: tope del cuerpo, CSRF, autenticación, identificador, permiso,
# límite horario, límite de 10, cuerpo ilegible, campos y fichero, rectángulo, servicio
# ocupado y descodificación. Cada test pone dos fallos a la vez y espera el primero.


def ref(asset):
    return str(asset.public_id)


def fields_error(field, code):
    return {"code": "invalid_fields", "params": {field: [code]}}


def assert_error(response, status_code, body):
    assert response.status_code == status_code
    assert response.json() == body


def test_the_body_cap_wins_over_csrf(owner_client, asset, storage_root):
    response = owner_client.generic(
        "POST",
        f"/api/v1/assets/{ref(asset)}/photos/",
        data=bytes(15_745_025),
        content_type="multipart/form-data; boundary=x",
    )

    assert_error(response, 413, {"code": "payload_too_large"})


def test_csrf_wins_over_authentication(client_of, post_photo, asset, storage_root):
    response = post_photo(client_of(), ref(asset), token=None)

    assert_error(response, 403, {"code": "csrf_failed"})


def test_authentication_wins_over_a_malformed_id(client_of, post_photo, storage_root):
    response = post_photo(client_of(), "not-an-id")

    assert_error(response, 401, {"code": "not_authenticated"})


def test_a_malformed_id_wins_over_the_permission_check(
    stranger_client, post_photo, active_asset, storage_root
):
    response = post_photo(stranger_client, ref(active_asset).upper())

    assert_error(response, 400, fields_error("asset", "asset_id_invalid"))


def test_the_permission_check_wins_over_the_hourly_limit(
    stranger, stranger_client, post_photo, active_asset, storage_root, window_of
):
    window_of(30, user=stranger)

    response = post_photo(stranger_client, ref(active_asset))

    assert_error(response, 403, {"code": "forbidden"})
    assert PhotoUploadWindow.objects.get(user=stranger).count == 30


def test_the_hourly_limit_wins_over_the_photo_limit(
    owner_client, post_photo, asset, storage_root, window_of, make_photo, clock
):
    window_of(30)
    for _ in range(10):
        make_photo()

    response = post_photo(owner_client, ref(asset))

    assert response.status_code == 429


def test_the_photo_limit_wins_over_an_unreadable_body(
    owner_client, asset, storage_root, make_photo
):
    for _ in range(10):
        make_photo()

    response = owner_client.post(
        f"/api/v1/assets/{ref(asset)}/photos/",
        data="{}",
        content_type="application/json",
        headers={"X-CSRFToken": TOKEN},
    )

    assert_error(response, 409, {"code": "photo_limit_reached"})


def test_an_unreadable_body_wins_over_the_field_errors(
    owner_client, post_photo, asset, storage_root
):
    fields = {f"field{index}": "v" for index in range(1001)}
    fields["owner"] = "1"

    response = post_photo(owner_client, ref(asset), fields)

    assert_error(response, 400, {"code": "invalid_request"})


# Errores de campo y de fichero, en el orden del plan


def test_a_missing_file_wins_over_the_crop_errors(
    owner_client, post_photo, asset, storage_root
):
    response = post_photo(owner_client, ref(asset), {"file": None, "crop_left": None})

    assert_error(response, 400, fields_error("file", "file_required"))


def test_an_unknown_field_wins_over_a_file_that_is_not_an_image(
    owner_client, post_photo, asset, storage_root
):
    response = post_photo(
        owner_client, ref(asset), {"owner": "1", "file": upload_file(b"text")}
    )

    assert_error(response, 400, fields_error("non_field", "field_unknown"))


def test_a_file_too_large_wins_over_its_format(
    owner_client, post_photo, asset, storage_root
):
    response = post_photo(
        owner_client, ref(asset), {"file": upload_file(bytes(15_728_641))}
    )

    assert_error(response, 400, fields_error("file", "file_too_large"))


def test_the_format_wins_over_a_missing_crop(
    owner_client, post_photo, asset, storage_root
):
    response = post_photo(
        owner_client, ref(asset), {"file": upload_file(b"text"), "crop_left": None}
    )

    assert_error(response, 400, fields_error("file", "file_format_unsupported"))


def test_the_declared_size_wins_over_a_missing_crop(
    owner_client, post_photo, asset, storage_root
):
    fields = {"file": upload_file(png_declaring(20_000, 20_000)), "crop_left": None}

    response = post_photo(owner_client, ref(asset), fields)

    assert_error(response, 400, fields_error("file", "image_too_large"))


# Rectángulo


def test_the_first_crop_field_with_a_problem_wins(
    owner_client, post_photo, asset, storage_root
):
    fields = {"crop_top": "x", "crop_width": None}

    response = post_photo(owner_client, ref(asset), fields)

    assert_error(response, 400, fields_error("crop_top", "crop_not_integer"))


def test_a_crop_field_error_wins_over_the_crop_geometry(
    owner_client, post_photo, asset, storage_root
):
    fields = {"crop_left": None, "crop_width": "9999"}

    response = post_photo(owner_client, ref(asset), fields)

    assert_error(response, 400, fields_error("crop_left", "crop_required"))


def test_a_crop_outside_the_image_wins_over_its_aspect(
    owner_client, post_photo, asset, storage_root
):
    fields = {"crop_left": "500", "crop_height": "400"}

    response = post_photo(owner_client, ref(asset), fields)

    assert_error(response, 400, fields_error("crop", "crop_outside_image"))


def test_a_wrong_aspect_wins_over_a_crop_that_is_too_small(
    owner_client, post_photo, asset, storage_root
):
    fields = {"crop_width": "100", "crop_height": "100"}

    response = post_photo(owner_client, ref(asset), fields)

    assert_error(response, 400, fields_error("crop", "crop_aspect_invalid"))


def test_a_crop_error_wins_over_a_file_that_would_not_decode(
    owner_client, post_photo, asset, storage_root
):
    data = encode(Image.new("RGB", (800, 600), "red"), "JPEG")
    truncated = data[: len(data) // 2]
    fields = {"file": upload_file(truncated), "crop_left": "500"}

    response = post_photo(owner_client, ref(asset), fields)

    assert_error(response, 400, fields_error("crop", "crop_outside_image"))


def test_nothing_is_stored_by_any_of_these_rejections(
    owner_client, post_photo, asset, storage_root, stored_names
):
    outside = post_photo(
        owner_client, ref(asset), {"crop_left": "500", "crop_height": "400"}
    )
    missing = post_photo(owner_client, str(uuid.uuid4()))

    assert (outside.status_code, missing.status_code) == (400, 404)
    assert stored_names() == []
