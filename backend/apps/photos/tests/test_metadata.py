import io
import struct
from pathlib import Path

import pytest
from PIL import Image, PngImagePlugin, TiffImagePlugin
from PIL.TiffImagePlugin import IFDRational

from apps.photos.imaging import identify, render_photo
from apps.photos.models import Photo
from apps.photos.rules import CropBox, check_crop
from apps.photos.storage import file_names, photo_storage
from apps.photos.tests.conftest import upload_file
from apps.photos.tests.images import (
    COLORS,
    EXIF_ORIENTATION,
    UNDO_ORIENTATION,
    close_to,
    encode,
    heic_with_orientation,
    p3_profile,
    quadrant_points,
    quadrants,
    riff_chunks,
    sampled,
)

FIXTURES = Path(__file__).parent / "fixtures"
GPS_IFD = 0x8825
MAKE, MODEL, DATE_TIME = 0x010F, 0x0110, 0x0132
ALLOWED_CHUNKS = {"VP8 ", "VP8L", "VP8X"}
# ICC, alfa, EXIF y XMP en las banderas de la cabecera VP8X
FORBIDDEN_FLAGS = 0x20 | 0x10 | 0x08 | 0x04
SENTINELS = {
    "make": b"SENTINEL-CAMERA-MAKE",
    "model": b"SENTINEL-CAMERA-MODEL",
    "date": b"2031:07:19 04:05:06",
    "gps_area": b"SENTINEL-GPS-AREA",
    # Numerador impar y denominador sin factor 5 común: Pillow no los simplifica
    "gps_latitude": struct.pack(">II", 46123457, 1000000),
    "comment": b"SENTINEL-COMMENT",
    "xmp": b"SENTINEL-XMP",
    "iptc": b"SENTINEL-IPTC",
    "text": b"SENTINEL-TEXT",
}


def exif_with_privacy_data(orientation=1):
    exif = Image.Exif()
    exif[EXIF_ORIENTATION] = orientation
    exif[MAKE] = SENTINELS["make"].decode()
    exif[MODEL] = SENTINELS["model"].decode()
    exif[DATE_TIME] = SENTINELS["date"].decode()
    gps = exif.get_ifd(GPS_IFD)
    gps[1] = "N"
    gps[2] = (IFDRational(40, 1), IFDRational(26, 1), IFDRational(46123457, 1000000))
    gps[0x1B] = b"ASCII\x00\x00\x00" + SENTINELS["gps_area"]
    return exif.tobytes()


def xmp_packet():
    return b"<x:xmpmeta><rdf>" + SENTINELS["xmp"] + b"</rdf></x:xmpmeta>"


def with_app_segment(jpeg, marker, payload):
    segment = b"\xff" + bytes([marker]) + struct.pack(">H", len(payload) + 2) + payload
    return jpeg[:2] + segment + jpeg[2:]


def jpeg_with_everything():
    data = encode(
        quadrants((800, 600)),
        "JPEG",
        exif=exif_with_privacy_data(),
        icc_profile=p3_profile(),
        comment=SENTINELS["comment"],
        xmp=xmp_packet(),
        quality=90,
    )
    return with_app_segment(data, 0xED, b"Photoshop 3.0\x00" + SENTINELS["iptc"])


def png_with_everything():
    info = PngImagePlugin.PngInfo()
    info.add_text("Comment", SENTINELS["text"].decode())
    info.add_itxt("XML:com.adobe.xmp", xmp_packet().decode())
    return encode(
        quadrants((800, 600)),
        "PNG",
        pnginfo=info,
        exif=exif_with_privacy_data(),
        icc_profile=p3_profile(),
    )


def webp_with_everything():
    return encode(
        quadrants((800, 600)),
        "WEBP",
        exif=exif_with_privacy_data(),
        xmp=xmp_packet(),
        icc_profile=p3_profile(),
    )


def tiff_with_everything():
    tags = TiffImagePlugin.ImageFileDirectory_v2()
    tags[270] = SENTINELS["text"].decode()
    tags[305] = SENTINELS["make"].decode()
    tags[315] = SENTINELS["model"].decode()
    return encode(
        quadrants((800, 600)), "TIFF", tiffinfo=tags, icc_profile=p3_profile()
    )


def gif_with_everything():
    return encode(quadrants((800, 600)), "GIF", comment=SENTINELS["comment"])


INPUTS = {
    "jpeg": jpeg_with_everything,
    "png": png_with_everything,
    "webp": webp_with_everything,
    "tiff": tiff_with_everything,
    "gif": gif_with_everything,
}
PRESENT_IN_THE_INPUT = {
    "jpeg": (
        "make",
        "model",
        "date",
        "gps_area",
        "gps_latitude",
        "comment",
        "xmp",
        "iptc",
    ),
    "png": ("make", "model", "date", "gps_area", "text", "xmp"),
    "webp": ("make", "model", "date", "gps_area", "xmp"),
    "tiff": ("model", "text"),
    "gif": ("comment",),
}


def render(data):
    identified = identify(data)
    crop = CropBox(0, 0, 800, 600)
    return render_photo(identified, crop, check_crop(crop, identified.oriented_size))


def assert_without_metadata(data):
    chunks = riff_chunks(data)
    assert chunks
    assert set(chunks) <= ALLOWED_CHUNKS
    if "VP8X" in chunks:
        assert data[20] & FORBIDDEN_FLAGS == 0
    for name, needle in SENTINELS.items():
        assert needle not in data, name
    for marker in (b"acsp", b"Exif", b"http://ns.adobe.com", b"ICCP", b"EXIF", b"XMP "):
        assert marker not in data, marker
    image = Image.open(io.BytesIO(data))
    assert image.mode == "RGB"
    for key in ("exif", "icc_profile", "xmp", "comment"):
        assert key not in image.info
    assert len(image.getexif()) == 0


@pytest.mark.parametrize("name", INPUTS)
def test_the_inputs_really_carry_what_the_outputs_must_not(name):
    data = INPUTS[name]()

    for sentinel in PRESENT_IN_THE_INPUT[name]:
        assert SENTINELS[sentinel] in data, sentinel


@pytest.mark.parametrize("name", INPUTS)
def test_no_metadata_survives_in_either_version(name):
    rendered = render(INPUTS[name]())

    assert_without_metadata(rendered.large)
    assert_without_metadata(rendered.thumbnail)


def test_an_image_with_transparency_still_comes_out_without_alpha():
    image = Image.new("RGBA", (800, 600), (200, 40, 40, 100))

    rendered = render(encode(image, "PNG"))

    for data in (rendered.large, rendered.thumbnail):
        assert_without_metadata(data)
        assert b"ALPH" not in data


@pytest.mark.parametrize("orientation", [1, 6, 3])
def test_a_heic_comes_out_without_metadata(orientation):
    data = heic_with_orientation(
        quadrants((800, 600)),
        orientation,
        exif=exif_with_privacy_data(orientation),
        thumbnails=[64],
    )
    for sentinel in ("make", "model", "gps_area"):
        assert SENTINELS[sentinel] in data, sentinel

    rendered = render(data)

    assert_without_metadata(rendered.large)
    assert_without_metadata(rendered.thumbnail)


# Por la API: lo que se guarda es lo mismo que sale de render_photo

WHOLE_IMAGE = {"crop_width": "800", "crop_height": "600"}
# El perfil P3 mueve los colores saturados al convertirlos a sRGB
COLOR_TOLERANCE = 45


def stored_versions(public_id):
    photo = Photo.objects.get(public_id=public_id)
    storage = photo_storage()
    return [storage.open(name).read() for name in file_names(photo.storage_key)]


def upload(owner_client, post_photo, asset, data):
    fields = {**WHOLE_IMAGE, "file": upload_file(data)}
    return post_photo(owner_client, str(asset.public_id), fields)


# Sin perfil, los datos del original viajan por la imagen hasta el final
PROFILES = pytest.mark.parametrize(
    "profile", [None, p3_profile()], ids=["no-icc", "p3"]
)


@pytest.mark.django_db
@PROFILES
def test_a_jpeg_with_gps_and_orientation_6_is_stored_upright_and_without_metadata(
    owner_client, post_photo, asset, storage_root, profile
):
    sideways = quadrants((800, 600)).transpose(UNDO_ORIENTATION[6])
    data = encode(
        sideways,
        "JPEG",
        exif=exif_with_privacy_data(6),
        icc_profile=profile,
        xmp=xmp_packet(),
        quality=95,
    )
    assert sideways.size == (600, 800)
    for sentinel in ("gps_area", "gps_latitude", "make", "xmp"):
        assert SENTINELS[sentinel] in data, sentinel

    response = upload(owner_client, post_photo, asset, data)

    assert response.status_code == 201
    assert (response.json()["width"], response.json()["height"]) == (800, 600)
    for stored in stored_versions(response.json()["id"]):
        assert_without_metadata(stored)
        image = Image.open(io.BytesIO(stored))
        points = quadrant_points(0, 0, *image.size)
        for color, expected in zip(sampled(image, points), COLORS, strict=True):
            assert close_to(color, expected, COLOR_TOLERANCE)


@pytest.mark.django_db
@PROFILES
def test_a_webp_input_is_stored_re_encoded_and_without_metadata(
    owner_client, post_photo, asset, storage_root, profile
):
    data = encode(
        quadrants((800, 600)),
        "WEBP",
        exif=exif_with_privacy_data(),
        xmp=xmp_packet(),
        icc_profile=profile,
    )
    for sentinel in PRESENT_IN_THE_INPUT["webp"]:
        assert SENTINELS[sentinel] in data, sentinel

    response = upload(owner_client, post_photo, asset, data)

    assert response.status_code == 201
    large, thumbnail = stored_versions(response.json()["id"])
    assert large != data
    assert_without_metadata(large)
    assert_without_metadata(thumbnail)
