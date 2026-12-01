import uuid
from contextlib import ExitStack

import pytest
from PIL import Image

from apps.photos.models import Photo, PhotoUploadWindow
from apps.photos.tests.conftest import TOKEN, upload_file
from apps.photos.tests.images import bmp_declaring, encode, png_declaring, quadrants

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


# La vista previa (T8a): el mismo orden, sin el límite de 10 fotos ni el rectángulo,
# y con el tamaño pedido en el lugar del rectángulo. Tras el lector:
# file_format_unsupported, file_preview_unsupported, image_too_large, size_invalid,
# service_busy y la descodificación.

IGNORE_BOMB_WARNING = pytest.mark.filterwarnings(
    "ignore::PIL.Image.DecompressionBombWarning"
)
UNSUPPORTED = fields_error("file", "file_preview_unsupported")
TOO_LARGE = fields_error("file", "image_too_large")
INVALID_SIZE = fields_error("size", "size_invalid")


def hold(slots):
    # Deja tomados los dos huecos, como dos descodificaciones en curso
    stack = ExitStack()
    for _ in range(2):
        stack.enter_context(slots.reserve())
    return stack


def test_preview_the_body_cap_wins_over_csrf(owner_client, asset, storage_root):
    response = owner_client.generic(
        "POST",
        f"/api/v1/assets/{ref(asset)}/photo-preview/",
        data=bytes(15_745_025),
        content_type="multipart/form-data; boundary=x",
    )

    assert_error(response, 413, {"code": "payload_too_large"})


def test_preview_csrf_wins_over_authentication(
    client_of, post_preview, asset, storage_root
):
    response = post_preview(client_of(), ref(asset), token=None)

    assert_error(response, 403, {"code": "csrf_failed"})


def test_preview_authentication_wins_over_a_malformed_id(
    client_of, post_preview, storage_root
):
    response = post_preview(client_of(), "not-an-id")

    assert_error(response, 401, {"code": "not_authenticated"})


def test_preview_a_malformed_id_wins_over_the_permission_check(
    stranger_client, post_preview, active_asset, storage_root
):
    response = post_preview(stranger_client, ref(active_asset).upper())

    assert_error(response, 400, fields_error("asset", "asset_id_invalid"))


def test_preview_the_permission_check_wins_over_the_hourly_limit(
    stranger, stranger_client, post_preview, active_asset, storage_root, window_of
):
    window_of(30, user=stranger)

    response = post_preview(stranger_client, ref(active_asset))

    assert_error(response, 403, {"code": "forbidden"})
    assert PhotoUploadWindow.objects.get(user=stranger).count == 30


def test_preview_the_hourly_limit_wins_over_an_unreadable_body(
    owner_client, asset, storage_root, window_of, clock
):
    window_of(30)

    response = owner_client.post(
        f"/api/v1/assets/{ref(asset)}/photo-preview/",
        data="{}",
        content_type="application/json",
        headers={"X-CSRFToken": TOKEN},
    )

    assert response.status_code == 429


def test_preview_an_unreadable_body_wins_over_the_field_errors(
    owner_client, asset, storage_root
):
    response = owner_client.post(
        f"/api/v1/assets/{ref(asset)}/photo-preview/",
        data="{}",
        content_type="application/json",
        headers={"X-CSRFToken": TOKEN},
    )

    assert_error(response, 400, {"code": "invalid_request"})


def test_preview_an_unknown_field_wins_over_a_format_without_preview(
    owner_client, post_preview, asset, storage_root
):
    png = encode(quadrants((800, 600)), "PNG")

    response = post_preview(
        owner_client, ref(asset), {"owner": "1", "file": upload_file(png)}
    )

    assert_error(response, 400, fields_error("non_field", "field_unknown"))


def test_preview_a_file_too_large_wins_over_its_format(
    owner_client, post_preview, asset, storage_root
):
    response = post_preview(
        owner_client, ref(asset), {"file": upload_file(bytes(15_728_641))}
    )

    assert_error(response, 400, fields_error("file", "file_too_large"))


def test_preview_a_file_that_is_not_an_image_is_a_format_error_and_not_a_preview_one(
    owner_client, post_preview, asset, storage_root
):
    response = post_preview(
        owner_client, ref(asset), {"file": upload_file(b"not an image")}
    )

    assert_error(response, 400, fields_error("file", "file_format_unsupported"))


# El formato manda sobre las dimensiones declaradas (spec, orden de las comprobaciones)

FORMAT_BEFORE_DIMENSIONS = {
    "a png of 12000 x 9000": (png_declaring(12_000, 9_000), UNSUPPORTED),
    "a png of 20000 x 20000": (png_declaring(20_000, 20_000), UNSUPPORTED),
    "a png with a side of 10001": (png_declaring(10_001, 100), UNSUPPORTED),
    "a bmp of 12000 x 9000": (bmp_declaring(12_000, 9_000), TOO_LARGE),
    "a bmp of 20000 x 20000": (bmp_declaring(20_000, 20_000), TOO_LARGE),
    "a bmp with a side of 10001": (bmp_declaring(10_001, 100), TOO_LARGE),
}


@IGNORE_BOMB_WARNING
@pytest.mark.parametrize("case", FORMAT_BEFORE_DIMENSIONS)
def test_preview_the_format_wins_over_the_declared_size(
    owner_client, post_preview, asset, storage_root, watch, case
):
    data, expected = FORMAT_BEFORE_DIMENSIONS[case]
    renders = watch("apps.photos.services.render_preview")

    response = post_preview(owner_client, ref(asset), {"file": upload_file(data)})

    assert_error(response, 400, expected)
    assert renders == []


@IGNORE_BOMB_WARNING
@pytest.mark.parametrize("case", ["a bmp of 12000 x 9000", "a bmp of 20000 x 20000"])
def test_preview_the_declared_size_wins_over_the_size_asked(
    owner_client, post_preview, asset, storage_root, case
):
    data, _ = FORMAT_BEFORE_DIMENSIONS[case]

    response = post_preview(
        owner_client, ref(asset), {"file": upload_file(data)}, size=1536
    )

    assert_error(response, 400, TOO_LARGE)


def test_preview_a_format_without_preview_wins_over_the_size_asked(
    owner_client, post_preview, asset, storage_root
):
    png = encode(quadrants((800, 600)), "PNG")

    response = post_preview(
        owner_client, ref(asset), {"file": upload_file(png)}, size=1536
    )

    assert_error(response, 400, UNSUPPORTED)


def test_preview_the_size_asked_wins_over_a_busy_service(
    owner_client, post_preview, asset, storage_root, decode_slots
):
    slots = decode_slots(2)

    with hold(slots):
        response = post_preview(owner_client, ref(asset), size=1536)

    assert_error(response, 400, INVALID_SIZE)


def test_preview_a_busy_service_wins_over_a_file_that_would_not_decode(
    owner_client, post_preview, asset, storage_root, decode_slots, bmp
):
    slots = decode_slots(2)
    truncated = bmp[: len(bmp) // 2]

    with hold(slots):
        response = post_preview(
            owner_client, ref(asset), {"file": upload_file(truncated)}
        )

    assert_error(response, 503, {"code": "service_busy"})


# La subida no cambia


@IGNORE_BOMB_WARNING
def test_the_upload_of_a_png_of_20000_x_20000_is_still_too_large(
    owner_client, post_photo, asset, storage_root
):
    response = post_photo(
        owner_client, ref(asset), {"file": upload_file(png_declaring(20_000, 20_000))}
    )

    assert_error(response, 400, TOO_LARGE)


def test_preview_nothing_is_stored_by_any_of_these_rejections(
    owner_client, post_preview, asset, storage_root, stored_names
):
    png = encode(quadrants((800, 600)), "PNG")

    unsupported = post_preview(owner_client, ref(asset), {"file": upload_file(png)})
    invalid_size = post_preview(owner_client, ref(asset), size=1536)
    missing = post_preview(owner_client, str(uuid.uuid4()))

    assert (unsupported.status_code, invalid_size.status_code, missing.status_code) == (
        400,
        400,
        404,
    )
    assert stored_names() == []


# El borrado (T8b): tope del cuerpo, CSRF, autenticación, identificador del bien,
# identificador de la foto, permiso sobre el bien y, por último, la foto.


def delete_url(asset_ref, photo_ref):
    return f"/api/v1/assets/{asset_ref}/photos/{photo_ref}/"


def test_delete_the_body_cap_wins_over_csrf(owner_client, asset, storage_root):
    response = owner_client.generic(
        "DELETE",
        delete_url(ref(asset), str(uuid.uuid4())),
        data=bytes(15_745_025),
        content_type="multipart/form-data; boundary=x",
    )

    assert_error(response, 413, {"code": "payload_too_large"})


def test_delete_csrf_wins_over_authentication(
    client_of, delete_photo, asset, storage_root
):
    response = delete_photo(client_of(), ref(asset), str(uuid.uuid4()), token=None)

    assert_error(response, 403, {"code": "csrf_failed"})


def test_delete_authentication_wins_over_malformed_ids(
    client_of, delete_photo, storage_root
):
    response = delete_photo(client_of(), "not-an-id", "also-not-an-id")

    assert_error(response, 401, {"code": "not_authenticated"})


def test_delete_a_malformed_asset_id_wins_over_a_malformed_photo_id(
    owner_client, delete_photo, storage_root
):
    response = delete_photo(owner_client, "not-an-id", "also-not-an-id")

    assert_error(response, 400, fields_error("asset", "asset_id_invalid"))


def test_delete_a_malformed_asset_id_wins_over_the_permission_check(
    stranger_client, delete_photo, active_asset, storage_root
):
    response = delete_photo(
        stranger_client, ref(active_asset).upper(), str(uuid.uuid4())
    )

    assert_error(response, 400, fields_error("asset", "asset_id_invalid"))


def test_delete_a_malformed_photo_id_wins_over_the_permission_check(
    stranger_client, delete_photo, active_asset, storage_root
):
    response = delete_photo(stranger_client, ref(active_asset), "not-an-id")

    assert_error(response, 400, fields_error("photo", "photo_id_invalid"))


def test_delete_a_malformed_photo_id_wins_over_an_asset_that_is_not_visible(
    stranger_client, delete_photo, asset, storage_root
):
    response = delete_photo(stranger_client, ref(asset), "not-an-id")

    assert_error(response, 400, fields_error("photo", "photo_id_invalid"))


def test_delete_the_permission_check_wins_over_a_photo_that_does_not_exist(
    stranger_client, delete_photo, active_asset, storage_root
):
    response = delete_photo(stranger_client, ref(active_asset), str(uuid.uuid4()))

    assert_error(response, 403, {"code": "forbidden"})


def test_delete_nothing_is_deleted_or_counted_by_any_of_these_rejections(
    owner_client,
    stranger_client,
    delete_photo,
    active_asset,
    make_stored_photo,
    stored_names,
):
    photo = make_stored_photo()
    kept = stored_names()

    statuses = [
        delete_photo(owner_client, "not-an-id", "also-not-an-id").status_code,
        delete_photo(owner_client, ref(active_asset), "not-an-id").status_code,
        delete_photo(
            stranger_client, ref(active_asset), str(photo.public_id)
        ).status_code,
    ]

    assert statuses == [400, 400, 403]
    assert Photo.objects.filter(pk=photo.pk).exists()
    assert stored_names() == kept
    assert PhotoUploadWindow.objects.count() == 0
