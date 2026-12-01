import io
import tempfile
import warnings
from pathlib import Path

import pillow_heif
import pytest
from django.apps import apps
from PIL import Image, ImageChops, ImageOps, UnidentifiedImageError

from apps.photos.tests.containers import brands, container_transformations

FIXTURES = Path(__file__).parent / "fixtures"
REAL_WHITELIST = ["JPEG", "PNG", "WEBP", "GIF", "BMP", "TIFF", "HEIF"]
ORIENTATIONS = range(1, 9)
EXIF_ORIENTATION = 0x0112
STORED_SIZE = (64, 48)
# Rotación (cuartos de vuelta) y espejo que escribe el codificador para cada orientación
CONTAINER_TRANSFORMATIONS = {
    1: {"irot": None, "imir": None},
    2: {"irot": None, "imir": 1},
    3: {"irot": 2, "imir": None},
    4: {"irot": None, "imir": 0},
    5: {"irot": 3, "imir": 1},
    6: {"irot": 3, "imir": None},
    7: {"irot": 3, "imir": 0},
    8: {"irot": 1, "imir": None},
}


def fixture_bytes(name):
    return (FIXTURES / name).read_bytes()


def open_heic(name):
    return Image.open(io.BytesIO(fixture_bytes(name)), formats=REAL_WHITELIST)


def displayed_size(orientation):
    return STORED_SIZE[::-1] if orientation >= 5 else STORED_SIZE


def test_every_fixture_weighs_a_few_kib():
    sizes = {path.name: path.stat().st_size for path in FIXTURES.glob("*.*")}
    sizes.pop("make_fixtures.py", None)

    assert len(sizes) == 11
    assert max(sizes.values()) < 4096
    assert sum(sizes.values()) < 16384


@pytest.mark.parametrize("orientation", ORIENTATIONS)
def test_the_fixtures_carry_the_rotation_and_mirror_in_the_container(orientation):
    data = fixture_bytes(f"orientation-{orientation}.heic")

    assert brands(data)[0] == "heic"
    assert container_transformations(data) == CONTAINER_TRANSFORMATIONS[orientation]


@pytest.mark.parametrize("orientation", ORIENTATIONS)
def test_pillow_heif_applies_the_container_rotation_and_mirror(orientation):
    base = open_heic("orientation-1.heic")
    base.load()
    tagged = base.copy()
    exif = tagged.getexif()
    exif[EXIF_ORIENTATION] = orientation
    expected = ImageOps.exif_transpose(tagged)

    decoded = open_heic(f"orientation-{orientation}.heic").convert("RGB")

    assert decoded.size == displayed_size(orientation)
    assert ImageChops.difference(decoded, expected.convert("RGB")).getbbox() is None


@pytest.mark.parametrize("orientation", ORIENTATIONS)
def test_the_exif_orientation_is_left_at_one(orientation):
    image = open_heic(f"orientation-{orientation}.heic")

    assert image.getexif().get(EXIF_ORIENTATION, 1) == 1
    assert image.info["original_orientation"] == (
        None if orientation == 1 else orientation
    )


@pytest.mark.parametrize("orientation", ORIENTATIONS)
def test_the_size_pillow_reports_is_already_oriented(orientation):
    image = open_heic(f"orientation-{orientation}.heic")

    declared = image.size
    image.load()

    assert declared == image.size == displayed_size(orientation)


def test_it_opens_the_primary_image_of_a_file_with_two():
    image = open_heic("two-images.heic")

    assert image.n_frames == 2
    assert image.tell() == 1
    assert image.info["primary"] is True
    assert image.size == (48, 36)


def test_the_embedded_thumbnail_is_not_exposed(monkeypatch):
    assert open_heic("with-thumbnail.heic").info["thumbnails"] == []
    monkeypatch.setattr(pillow_heif.options, "THUMBNAILS", True)
    assert open_heic("with-thumbnail.heic").info["thumbnails"] == [24]


def test_the_opener_is_registered_with_the_options_the_app_sets():
    assert pillow_heif.options.THUMBNAILS is False
    assert pillow_heif.options.DEPTH_IMAGES is False
    assert pillow_heif.options.AUX_IMAGES is False
    assert pillow_heif.options.DECODE_THREADS == 2


def test_ready_registers_the_opener_without_unknown_option_warnings():
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        apps.get_app_config("photos").ready()

    assert pillow_heif.options.DECODE_THREADS == 2


def test_pillow_heif_registers_heif_and_leaves_avif_to_pillow():
    # Pillow carga sus plugins al primer uso: sin esto no están todos en OPEN
    Image.init()
    assert Image.OPEN["HEIF"][0].__module__.startswith("pillow_heif")
    assert Image.OPEN["AVIF"][0].__module__ == "PIL.AvifImagePlugin"


def test_an_avif_is_told_apart_from_a_heic_by_the_ftyp_brand():
    heic = brands(fixture_bytes("orientation-1.heic"))
    avif = brands(fixture_bytes("sample.avif"))

    assert heic[0] == "heic"
    assert avif[0] == "avif"
    assert "avif" not in heic[1]


def test_the_avif_fixture_is_a_real_avif_that_pillow_opens():
    image = Image.open(io.BytesIO(fixture_bytes("sample.avif")))

    assert image.format == "AVIF"
    assert image.size == STORED_SIZE
    image.load()


def test_the_real_whitelist_rejects_unknown_content_without_key_error():
    with pytest.raises(UnidentifiedImageError):
        Image.open(io.BytesIO(b"not an image at all"), formats=REAL_WHITELIST)


# pillow-heif rechaza la marca avif y la lista no incluye el plugin AVIF de Pillow
def test_the_real_whitelist_with_the_real_avif():
    with pytest.raises(UnidentifiedImageError):
        Image.open(io.BytesIO(fixture_bytes("sample.avif")), formats=REAL_WHITELIST)


def test_opening_and_decoding_a_heic_writes_no_temporary_files(monkeypatch, tmp_path):
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    monkeypatch.setenv("TMPDIR", str(tmp_path))

    image = open_heic("orientation-6.heic")
    image.load()
    image.convert("RGB")

    assert list(tmp_path.iterdir()) == []
