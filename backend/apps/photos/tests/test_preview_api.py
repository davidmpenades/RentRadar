import io
import logging
import tempfile
from contextlib import contextmanager
from pathlib import Path

import pytest
from django.http import HttpRequest
from PIL import Image, ImageCms, TiffImagePlugin

from apps.assets.tests.conftest import NOW
from apps.photos.models import Photo, PhotoUploadWindow
from apps.photos.tests.conftest import SENTINEL_NAME, upload_file
from apps.photos.tests.images import (
    COLORS,
    EXIF_ORIENTATION,
    UNDO_ORIENTATION,
    close_to,
    encode,
    heic_with_orientation,
    jpeg_markers,
    p3_profile,
    quadrant_points,
    quadrants,
    sampled,
)

pytestmark = pytest.mark.django_db

FIXTURES = Path(__file__).parent / "fixtures"
SENTINEL_TEXT = "gps-sentinel-48.8583N-2.2945E"
TOLERANCE = 28
MAKE, IMAGE_DESCRIPTION, ARTIST = 0x010F, 270, 315
INVALID_SIZE = {"code": "invalid_fields", "params": {"size": ["size_invalid"]}}
UNSUPPORTED = {
    "code": "invalid_fields",
    "params": {"file": ["file_preview_unsupported"]},
}


def ref(asset):
    return str(asset.public_id)


def stored_for(upright, orientation):
    undo = UNDO_ORIENTATION[orientation]
    return upright if undo is None else upright.transpose(undo)


def heic_file(size=(1200, 900), orientation=6):
    tags = Image.Exif()
    tags[EXIF_ORIENTATION] = orientation
    tags[MAKE] = SENTINEL_TEXT
    return heic_with_orientation(quadrants(size), orientation, exif=tags.tobytes())


def tiff_file(size=(1200, 900), orientation=6):
    tags = TiffImagePlugin.ImageFileDirectory_v2()
    tags[EXIF_ORIENTATION] = orientation
    tags[IMAGE_DESCRIPTION] = SENTINEL_TEXT
    tags[ARTIST] = SENTINEL_TEXT
    return encode(
        stored_for(quadrants(size), orientation),
        "TIFF",
        tiffinfo=tags,
        compression="tiff_lzw",
        icc_profile=p3_profile(),
    )


def bmp_file(size=(1200, 900)):
    return encode(quadrants(size), "BMP")


def jpeg_of(response):
    assert response.status_code == 200
    return Image.open(io.BytesIO(response.content))


def assert_upright(image, expected=COLORS):
    points = quadrant_points(0, 0, *image.size)
    for got, want in zip(sampled(image, points), expected, strict=True):
        assert close_to(got, want, TOLERANCE)


def p3_to_srgb(colors):
    # Conversión explícita: el test vigila que se convierta, no cómo lo hace LittleCMS
    strip = Image.new("RGB", (len(colors), 1))
    for index, color in enumerate(colors):
        strip.putpixel((index, 0), color)
    converted = ImageCms.profileToProfile(
        strip,
        ImageCms.ImageCmsProfile(io.BytesIO(p3_profile())),
        ImageCms.createProfile("sRGB"),
        outputMode="RGB",
    )
    return [converted.getpixel((index, 0)) for index in range(len(colors))]


@pytest.fixture
def scratch(tmp_path, monkeypatch, settings):
    # Python y Django tienen cada uno su ajuste del directorio temporal
    folder = tmp_path / "scratch"
    folder.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(folder))
    settings.FILE_UPLOAD_TEMP_DIR = str(folder)
    return folder


def files_in(folder):
    return sorted(path for path in folder.rglob("*") if path.is_file())


@contextmanager
def all_taken(slots, count=2):
    # Deja tomados los huecos que se piden, como dos descodificaciones en curso
    taken = [slots.reserve() for _ in range(count)]
    for reservation in taken:
        reservation.__enter__()
    try:
        yield
    finally:
        for reservation in reversed(taken):
            reservation.__exit__(None, None, None)


# Lo que devuelve


def test_the_owner_gets_a_jpeg_with_a_long_side_of_1024_by_default(
    owner_client, post_preview, asset, storage_root
):
    response = post_preview(owner_client, ref(asset))

    image = jpeg_of(response)
    assert response["Content-Type"] == "image/jpeg"
    assert response["Cache-Control"] == "no-store"
    assert response["X-Content-Type-Options"] == "nosniff"
    assert image.format == "JPEG"
    assert image.size == (1024, 768)


def test_a_preview_works_with_the_asset_at_ten_photos(
    owner_client, post_preview, asset, storage_root, make_photo
):
    for _ in range(10):
        make_photo()

    response = post_preview(
        owner_client, ref(asset), {"file": upload_file(tiff_file())}
    )

    assert response.status_code == 200
    assert jpeg_of(response).format == "JPEG"
    assert Photo.objects.filter(asset_id=asset.pk).count() == 10


def test_with_2048_the_long_side_is_2048(
    owner_client, post_preview, asset, storage_root
):
    data = tiff_file((2400, 1800))

    response = post_preview(
        owner_client, ref(asset), {"file": upload_file(data)}, size=2048
    )

    assert jpeg_of(response).size == (2048, 1536)


def test_an_image_smaller_than_the_size_asked_is_not_enlarged(
    owner_client, post_preview, asset, storage_root
):
    response = post_preview(owner_client, ref(asset), size=2048)

    assert jpeg_of(response).size == (1200, 900)


def test_a_vertical_image_gets_the_long_side_on_its_height(
    owner_client, post_preview, asset, storage_root
):
    data = tiff_file((900, 1200), orientation=1)

    response = post_preview(owner_client, ref(asset), {"file": upload_file(data)})

    assert jpeg_of(response).size == (768, 1024)


FORMATS = {"HEIC": heic_file, "BMP": bmp_file, "TIFF": tiff_file}


@pytest.mark.parametrize("name", FORMATS)
def test_the_jpeg_comes_out_upright_and_without_metadata(
    owner_client, post_preview, asset, storage_root, name
):
    data = FORMATS[name]()
    if name != "BMP":
        assert SENTINEL_TEXT.encode() in data

    response = post_preview(owner_client, ref(asset), {"file": upload_file(data)})

    image = jpeg_of(response)
    assert image.size == (1024, 768)
    # Solo el TIFF lleva perfil de color: sus colores salen convertidos a sRGB
    assert_upright(image, p3_to_srgb(COLORS) if name == "TIFF" else COLORS)
    assert not {0xE1, 0xE2, 0xFE} & set(jpeg_markers(response.content))
    assert SENTINEL_TEXT.encode() not in response.content
    assert "exif" not in image.info
    assert "icc_profile" not in image.info


# Los ocho ficheros guardan los mismos cuadrantes (rojo, verde, azul y amarillo,
# arriba a la izquierda, arriba a la derecha, abajo a la izquierda y abajo a la
# derecha) y cambian solo la orientación del contenedor. Aquí, qué cuadrante de
# COLORS queda en cada esquina tras aplicarla, escrito a mano según la tabla de EXIF
# y no sacado de Pillow.
DISPLAYED_CORNERS = {
    1: (0, 1, 2, 3),
    2: (1, 0, 3, 2),
    3: (3, 2, 1, 0),
    4: (2, 3, 0, 1),
    5: (0, 2, 1, 3),
    6: (2, 0, 3, 1),
    7: (3, 1, 2, 0),
    8: (1, 3, 0, 2),
}


@pytest.mark.parametrize("orientation", range(1, 9))
def test_a_heic_with_a_container_orientation_comes_out_oriented_once(
    owner_client, post_preview, asset, storage_root, orientation
):
    data = (FIXTURES / f"orientation-{orientation}.heic").read_bytes()

    response = post_preview(owner_client, ref(asset), {"file": upload_file(data)})

    image = jpeg_of(response)
    assert image.size == ((64, 48) if orientation <= 4 else (48, 64))
    points = quadrant_points(0, 0, *image.size)
    expected = [COLORS[index] for index in DISPLAYED_CORNERS[orientation]]
    for got, want in zip(sampled(image, points), expected, strict=True):
        assert close_to(got, want, TOLERANCE)


# Tamaño pedido

INVALID_SIZES = {
    "1536": "1536",
    "zero": "0",
    "negative": "-1024",
    "text": "big",
    "empty": "",
    "trailing space": "1024 ",
    "repeated, same value": ["1024", "1024"],
    "repeated, other value": ["1024", "2048"],
}


@pytest.mark.parametrize("case", INVALID_SIZES)
def test_a_size_that_is_not_1024_or_2048_is_rejected_without_decoding(
    owner_client, post_preview, asset, storage_root, watch, case
):
    renders = watch("apps.photos.services.render_preview")

    response = post_preview(owner_client, ref(asset), size=INVALID_SIZES[case])

    assert response.status_code == 400
    assert response.json() == INVALID_SIZE
    assert response["Cache-Control"] == "no-store"
    assert renders == []


# Formatos

OTHER_FORMATS = ["JPEG", "PNG", "WEBP", "GIF"]


@pytest.mark.parametrize("image_format", OTHER_FORMATS)
def test_a_format_that_the_browser_shows_has_no_preview(
    owner_client,
    post_preview,
    asset,
    storage_root,
    stored_names,
    watch,
    image_format,
):
    renders = watch("apps.photos.services.render_preview")
    data = encode(quadrants((800, 600)), image_format)

    response = post_preview(owner_client, ref(asset), {"file": upload_file(data)})

    assert response.status_code == 400
    assert response.json() == UNSUPPORTED
    assert renders == []
    assert stored_names() == []


def test_a_text_field_in_the_form_is_an_unknown_field(
    owner_client, post_preview, asset, storage_root
):
    response = post_preview(owner_client, ref(asset), {"crop_left": "0"})

    assert response.status_code == 400
    assert response.json() == {
        "code": "invalid_fields",
        "params": {"non_field": ["field_unknown"]},
    }


# No guarda nada ni deja nada en el temporal


@pytest.fixture
def no_body_parsing(monkeypatch):
    # Django analiza el cuerpo con los manejadores por defecto al leer POST o FILES
    def forbidden(self):
        raise AssertionError(
            "la petición se ha analizado con los manejadores por defecto"
        )

    monkeypatch.setattr(HttpRequest, "_load_post_and_files", forbidden)


def test_a_preview_stores_nothing_and_leaves_nothing_in_the_temp_dir(
    owner_client,
    post_preview,
    asset,
    storage_root,
    stored_names,
    scratch,
    no_body_parsing,
    monkeypatch,
):
    from apps.photos import services

    listings = []
    real = services.render_preview

    def render(*args, **kwargs):
        listings.append(files_in(scratch))
        return real(*args, **kwargs)

    monkeypatch.setattr(services, "render_preview", render)

    response = post_preview(owner_client, ref(asset))

    assert response.status_code == 200
    assert listings == [[]]
    assert files_in(scratch) == []
    assert stored_names() == []
    assert Photo.objects.count() == 0


def test_a_rejected_preview_leaves_nothing_anywhere(
    owner_client,
    post_preview,
    asset,
    storage_root,
    stored_names,
    scratch,
    padded_png,
):
    data = padded_png(3_000_000)

    response = post_preview(owner_client, ref(asset), {"file": upload_file(data)})

    assert response.status_code == 400
    assert files_in(scratch) == []
    assert stored_names() == []


# Cuenta para el límite horario


def test_a_preview_counts_as_an_upload(
    owner, owner_client, post_preview, asset, storage_root
):
    post_preview(owner_client, ref(asset))
    post_preview(owner_client, ref(asset))

    assert PhotoUploadWindow.objects.get(user=owner).count == 2


def test_a_rejected_preview_still_counts_as_an_upload(
    owner, owner_client, post_preview, asset, storage_root, padded_png
):
    response = post_preview(
        owner_client, ref(asset), {"file": upload_file(padded_png(2_000_000))}
    )

    assert response.status_code == 400
    assert PhotoUploadWindow.objects.get(user=owner).count == 1


def test_the_31st_request_of_the_hour_gets_429_before_reading_the_form(
    owner_client, post_preview, asset, storage_root, window_of, clock, watch
):
    window_of(30)
    reads = watch("apps.photos.views.read_photo_form")

    response = post_preview(owner_client, ref(asset))

    assert response.status_code == 429
    assert response.json() == {"code": "throttled", "retry_after": 3600}
    assert response["Retry-After"] == "3600"
    assert reads == []


def test_the_service_cannot_run_inside_another_transaction(owner, asset, storage_root):
    from django.db import transaction

    from apps.photos.services import DecodeSlots, preview_photo

    def never_read():
        raise AssertionError("el formulario no se lee antes de contar")

    with transaction.atomic(), pytest.raises(RuntimeError):
        preview_photo(
            user_id=owner.pk,
            asset_ref=ref(asset),
            size_values=[],
            read_form=never_read,
            now=NOW,
            decode_slots=DecodeSlots(2),
        )


# Servicio ocupado


def test_with_two_decodings_in_progress_the_third_request_gets_503(
    owner,
    owner_client,
    post_preview,
    asset,
    storage_root,
    stored_names,
    decode_slots,
    watch,
):
    slots = decode_slots(2)
    renders = watch("apps.photos.services.render_preview")

    with all_taken(slots):
        response = post_preview(owner_client, ref(asset))

    assert response.status_code == 503
    assert response.json() == {"code": "service_busy"}
    assert response["Cache-Control"] == "no-store"
    assert renders == []
    assert stored_names() == []
    assert PhotoUploadWindow.objects.get(user=owner).count == 1


def test_the_same_request_works_when_the_decodings_have_finished(
    owner_client, post_preview, asset, storage_root, decode_slots
):
    slots = decode_slots(2)
    with all_taken(slots):
        post_preview(owner_client, ref(asset))

    response = post_preview(owner_client, ref(asset))

    assert response.status_code == 200


def test_only_render_preview_runs_inside_a_reservation(
    owner_client, post_preview, asset, storage_root, decode_slots, monkeypatch
):
    slots = decode_slots(2)
    held = {"now": 0}
    real_reserve = slots.reserve

    @contextmanager
    def counting():
        with real_reserve():
            held["now"] += 1
            try:
                yield
            finally:
                held["now"] -= 1

    monkeypatch.setattr(slots, "reserve", counting)
    seen = []
    from apps.photos import services

    for name in ("identify", "render_preview"):
        real = getattr(services, name)

        def spy(*args, __real=real, __name=name, **kwargs):
            seen.append((__name, held["now"]))
            return __real(*args, **kwargs)

        monkeypatch.setattr(services, name, spy)

    response = post_preview(owner_client, ref(asset))

    assert response.status_code == 200
    assert seen == [("identify", 0), ("render_preview", 1)]


# Nada de lo que se recibe sale en los registros


def test_the_original_name_is_nowhere_in_the_response_or_the_logs(
    owner_client, post_preview, asset, storage_root, caplog
):
    caplog.set_level(logging.DEBUG)

    response = post_preview(owner_client, ref(asset))

    assert response.status_code == 200
    assert SENTINEL_NAME not in caplog.text
    assert SENTINEL_NAME.encode() not in response.content
