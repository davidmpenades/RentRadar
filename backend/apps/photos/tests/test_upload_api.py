import io
import logging
import re
import uuid

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.test.utils import CaptureQueriesContext
from PIL import Image

from apps.photos.models import Photo
from apps.photos.tests.conftest import SENTINEL_NAME, TOKEN, upload_file
from apps.photos.tests.images import encode, png_declaring

pytestmark = pytest.mark.django_db

FULL_JPEG = encode(Image.new("RGB", (800, 600), "red"), "JPEG")
TRUNCATED_JPEG = FULL_JPEG[: len(FULL_JPEG) // 2]


def stored_image(storage_root, name):
    image = Image.open(storage_root / name)
    image.load()
    return image


def ref(asset):
    return str(asset.public_id)


# La subida correcta


def test_a_valid_jpeg_to_an_own_asset_gives_201_with_only_id_width_and_height(
    owner_client, post_photo, asset, storage_root
):
    response = post_photo(owner_client, ref(asset))

    assert response.status_code == 201
    assert set(response.json()) == {"id", "width", "height"}
    assert response["Content-Type"] == "application/json"
    assert response["Cache-Control"] == "no-store"


@pytest.mark.parametrize(
    ("content", "name", "declared_type"),
    [
        ("jpeg", "photo.png", "image/png"),
        ("png", "photo.jpg", "image/jpeg"),
    ],
)
def test_the_content_decides_the_format_and_not_the_name_or_the_declared_type(
    owner_client,
    post_photo,
    asset,
    storage_root,
    stored_names,
    jpeg,
    content,
    name,
    declared_type,
):
    if content == "jpeg":
        data = jpeg
    else:
        data = encode(Image.open(io.BytesIO(jpeg)).convert("RGB"), "PNG")
    assert Image.open(io.BytesIO(data)).format == content.upper()
    sent = SimpleUploadedFile(name, data, declared_type)

    response = post_photo(owner_client, ref(asset), {"file": sent})

    assert response.status_code == 201
    assert response.json()["width"] == 400
    assert response.json()["height"] == 300
    assert Photo.objects.count() == 1
    assert len(stored_names()) == 2


def test_the_response_carries_the_public_id_and_the_size_of_the_large_version(
    owner_client, post_photo, asset, storage_root
):
    body = post_photo(owner_client, ref(asset)).json()

    photo = Photo.objects.get()
    assert body == {"id": str(photo.public_id), "width": 400, "height": 300}
    assert body["id"] == str(uuid.UUID(body["id"]))
    assert (photo.width, photo.height) == (400, 300)


def test_the_asset_ends_up_with_one_photo_of_its_own(
    owner_client, post_photo, asset, storage_root
):
    post_photo(owner_client, ref(asset))

    photo = Photo.objects.get()
    assert photo.asset_id == asset.pk
    assert re.fullmatch(r"[0-9a-f]{32}", photo.storage_key)


def test_both_versions_can_be_read_from_the_storage_right_after_the_response(
    owner_client, post_photo, asset, storage_root, stored_names
):
    post_photo(owner_client, ref(asset))

    key = Photo.objects.get().storage_key
    assert stored_names() == [f"{key}-large.webp", f"{key}-thumb.webp"]
    large = stored_image(storage_root, f"{key}-large.webp")
    thumbnail = stored_image(storage_root, f"{key}-thumb.webp")
    assert (large.format, large.size) == ("WEBP", (400, 300))
    assert (thumbnail.format, thumbnail.size) == ("WEBP", (400, 300))


def test_the_stored_size_follows_the_crop_and_never_grows(
    owner_client, post_photo, asset, storage_root
):
    fields = {"crop_width": "800", "crop_height": "600"}

    body = post_photo(owner_client, ref(asset), fields).json()

    key = Photo.objects.get().storage_key
    assert (body["width"], body["height"]) == (800, 600)
    assert stored_image(storage_root, f"{key}-large.webp").size == (800, 600)
    assert stored_image(storage_root, f"{key}-thumb.webp").size == (400, 300)


def test_a_vertical_crop_is_centered_on_a_white_canvas(
    owner_client, post_photo, asset, storage_root
):
    red = encode(Image.new("RGB", (600, 800), (200, 30, 30)), "JPEG")
    fields = {
        "file": upload_file(red),
        "crop_width": "300",
        "crop_height": "400",
    }

    body = post_photo(owner_client, ref(asset), fields).json()

    key = Photo.objects.get().storage_key
    large = stored_image(storage_root, f"{key}-large.webp").convert("RGB")
    assert (body["width"], body["height"]) == (533, 400)
    assert large.size == (533, 400)
    assert all(channel >= 240 for channel in large.getpixel((8, 200)))
    assert large.getpixel((266, 200))[0] > 150
    assert large.getpixel((266, 200))[1] < 90


def test_the_original_name_does_not_name_anything_that_is_stored(
    owner_client, post_photo, asset, storage_root, stored_names
):
    response = post_photo(owner_client, ref(asset))

    assert response.status_code == 201
    assert len(stored_names()) == 2
    assert all(SENTINEL_NAME not in name for name in stored_names())
    assert not any(SENTINEL_NAME in str(path) for path in storage_root.rglob("*"))


# Los códigos de campo, tal como salen por la API

# Cada caso se fabrica al usarlo: un fichero subido se consume al leerlo
INVALID_FIELDS = {
    "crop left missing": (lambda: {"crop_left": None}, ("crop_left", "crop_required")),
    "crop top with a decimal": (
        lambda: {"crop_top": "1.5"},
        ("crop_top", "crop_not_integer"),
    ),
    "crop width negative": (
        lambda: {"crop_width": "-1"},
        ("crop_width", "crop_negative"),
    ),
    "crop outside the image": (
        lambda: {"crop_left": "500"},
        ("crop", "crop_outside_image"),
    ),
    "crop with a wrong aspect": (
        lambda: {"crop_height": "400"},
        ("crop", "crop_aspect_invalid"),
    ),
    "crop too small": (
        lambda: {"crop_width": "399", "crop_height": "299"},
        ("crop", "crop_too_small"),
    ),
    "no file": (lambda: {"file": None}, ("file", "file_required")),
    "not an image": (
        lambda: {"file": upload_file(b"plain text, not an image")},
        ("file", "file_format_unsupported"),
    ),
    "a truncated jpeg": (
        lambda: {"file": upload_file(TRUNCATED_JPEG)},
        ("file", "file_corrupt"),
    ),
    "declared size too large": (
        lambda: {"file": upload_file(png_declaring(20_000, 20_000))},
        ("file", "image_too_large"),
    ),
    "unknown field": (lambda: {"owner": "1"}, ("non_field", "field_unknown")),
    "repeated field": (
        lambda: {"crop_left": ["0", "0"]},
        ("crop_left", "field_repeated"),
    ),
}


@pytest.mark.parametrize("case", INVALID_FIELDS)
def test_an_invalid_form_gives_400_with_one_field_and_one_code(
    owner_client, post_photo, asset, storage_root, case
):
    fields, (field, code) = INVALID_FIELDS[case]

    response = post_photo(owner_client, ref(asset), fields())

    assert response.status_code == 400
    assert response.json() == {"code": "invalid_fields", "params": {field: [code]}}
    assert response["Cache-Control"] == "no-store"


@pytest.mark.parametrize("case", INVALID_FIELDS)
def test_an_invalid_form_stores_nothing(
    owner_client, post_photo, asset, storage_root, stored_names, case
):
    fields, _ = INVALID_FIELDS[case]

    response = post_photo(owner_client, ref(asset), fields())

    assert response.status_code == 400
    assert Photo.objects.count() == 0
    assert stored_names() == []


def test_a_body_that_is_not_a_form_is_an_invalid_request(
    owner_client, asset, storage_root
):
    response = owner_client.post(
        f"/api/v1/assets/{ref(asset)}/photos/",
        data="{}",
        content_type="application/json",
        headers={"X-CSRFToken": TOKEN},
    )

    assert response.status_code == 400
    assert response.json() == {"code": "invalid_request"}


# Lo que no debe salir de la subida


def test_the_original_name_is_nowhere_in_the_response_the_logs_or_the_database(
    owner_client, post_photo, asset, storage_root, caplog
):
    caplog.set_level(logging.DEBUG)
    connection.force_debug_cursor = True
    try:
        with CaptureQueriesContext(connection) as captured:
            response = post_photo(owner_client, ref(asset))
    finally:
        connection.force_debug_cursor = False

    assert SENTINEL_NAME not in response.content.decode()
    assert SENTINEL_NAME not in "".join(
        f"{k}: {v}" for k, v in response.headers.items()
    )
    assert SENTINEL_NAME not in caplog.text
    assert all(SENTINEL_NAME not in query["sql"] for query in captured.captured_queries)
    stored = Photo.objects.values().get()
    assert all(SENTINEL_NAME not in str(value) for value in stored.values())


@pytest.mark.parametrize("case", ["not an image", "a truncated jpeg", "unknown field"])
def test_a_rejected_upload_does_not_repeat_the_original_name_either(
    owner_client, post_photo, asset, storage_root, caplog, case
):
    caplog.set_level(logging.DEBUG)
    fields, _ = INVALID_FIELDS[case]

    response = post_photo(owner_client, ref(asset), fields())

    assert response.status_code == 400
    assert SENTINEL_NAME not in response.content.decode()
    assert SENTINEL_NAME not in caplog.text
