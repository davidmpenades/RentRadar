import io

import pytest
from PIL import Image, ImageCms, ImageFile, UnidentifiedImageError

from apps.photos.tests.images import (
    encode,
    gif_with_frame,
    jpeg_markers,
    matrix_profile,
    png_declaring,
    riff_chunks,
)

# La lista real suma HEIF, que da KeyError mientras su abridor no esté registrado
ALLOWED_FORMATS = ["JPEG", "PNG", "WEBP", "GIF", "BMP", "TIFF"]
SENTINEL = b"SENTINEL-CAMERA-MAKE"
EXIF_MAKE = 0x010F
EXIF_ORIENTATION = 0x0112
DISPLAY_P3 = (
    (0.5151, 0.2412, -0.0011),
    (0.2920, 0.6922, 0.0419),
    (0.1571, 0.0666, 0.7841),
)


def open_allowed(data):
    return Image.open(io.BytesIO(data), formats=ALLOWED_FORMATS)


@pytest.mark.parametrize("image_format", ALLOWED_FORMATS)
def test_opening_with_the_whitelist_does_not_decode_pixels(monkeypatch, image_format):
    data = encode(Image.new("RGB", (32, 24)), image_format)
    calls = []
    original = ImageFile.ImageFile.load_prepare

    def spy(self):
        calls.append(image_format)
        original(self)

    monkeypatch.setattr(ImageFile.ImageFile, "load_prepare", spy)

    image = open_allowed(data)

    assert (image.format, image.size) == (image_format, (32, 24))
    assert calls == []
    image.load()
    assert calls


def test_pillow_keeps_its_default_limits():
    assert Image.MAX_IMAGE_PIXELS == 89_478_485
    assert ImageFile.LOAD_TRUNCATED_IMAGES is False


# El tope de 40 millones es de la app; Pillow solo avisa a partir de 89 millones
def test_a_declared_size_below_the_limit_opens_without_warning(recwarn):
    image = open_allowed(png_declaring(9000, 9000))
    assert image.size == (9000, 9000)
    assert len(recwarn) == 0


def test_a_declared_size_up_to_twice_the_limit_only_warns():
    with pytest.warns(Image.DecompressionBombWarning):
        image = open_allowed(png_declaring(10_000, 10_000))
    assert image.size == (10_000, 10_000)


def test_a_declared_size_over_twice_the_limit_fails_on_open():
    with pytest.raises(Image.DecompressionBombError):
        open_allowed(png_declaring(20_000, 20_000))


def test_a_jpeg_with_several_images_opens_through_the_jpeg_entry():
    first = Image.new("RGB", (32, 24), (200, 0, 0))
    second = Image.new("RGB", (32, 24), (0, 200, 0))
    data = encode(first, "MPO", save_all=True, append_images=[second])

    image = Image.open(io.BytesIO(data), formats=["JPEG"])

    # La lista admite el fichero con "JPEG", pero el objeto se llama "MPO"
    assert image.format == "MPO"
    assert image.n_frames == 2
    with pytest.raises(KeyError):
        Image.open(io.BytesIO(data), formats=["MPO"])


def test_avif_opens_by_default_and_only_the_whitelist_excludes_it():
    data = encode(Image.new("RGB", (32, 24)), "AVIF")

    assert data[4:12] == b"ftypavif"
    assert Image.open(io.BytesIO(data)).format == "AVIF"
    with pytest.raises(UnidentifiedImageError):
        open_allowed(data)


@pytest.mark.parametrize(
    ("screen", "frame", "offset", "expected"),
    [
        ((2, 2), (6, 6), (0, 0), (6, 6)),
        ((6, 6), (2, 2), (0, 0), (6, 6)),
        ((2, 2), (6, 6), (3, 3), (9, 9)),
    ],
    ids=["frame-larger", "screen-larger", "frame-offset"],
)
def test_a_gif_declares_the_size_it_decodes(screen, frame, offset, expected):
    image = open_allowed(gif_with_frame(screen, frame, offset))

    declared = image.size
    image.load()

    assert declared == image.size == expected
    assert image.mode == "P"
    assert {image.getpixel((x, y)) for x in range(2) for y in range(2)} == {0}


def photo_with_metadata():
    exif = Image.Exif()
    exif[EXIF_ORIENTATION] = 6
    exif[EXIF_MAKE] = SENTINEL.decode()
    profile = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    data = encode(
        Image.new("RGB", (32, 24), (1, 2, 3)),
        "JPEG",
        exif=exif.tobytes(),
        icc_profile=profile,
    )
    return open_allowed(data), exif.tobytes(), profile


def test_the_source_photo_carries_the_metadata_the_tests_look_for():
    image, _, _ = photo_with_metadata()

    assert SENTINEL in image.info["exif"]
    assert image.info["icc_profile"]


def test_webp_does_not_write_metadata_that_is_not_passed():
    image, exif, profile = photo_with_metadata()

    data = encode(image, "WEBP", quality=80)

    assert riff_chunks(data) == ["VP8 "]
    assert SENTINEL not in data
    explicit = encode(image, "WEBP", quality=80, exif=exif, icc_profile=profile)
    assert {"EXIF", "ICCP"} <= set(riff_chunks(explicit))
    assert SENTINEL in explicit


def test_jpeg_does_not_write_metadata_that_is_not_passed():
    image, exif, profile = photo_with_metadata()
    metadata_markers = {0xE1, 0xE2, 0xFE}

    data = encode(image, "JPEG", quality=85)

    assert not metadata_markers & set(jpeg_markers(data))
    assert SENTINEL not in data
    explicit = encode(image, "JPEG", quality=85, exif=exif, icc_profile=profile)
    assert {0xE1, 0xE2} <= set(jpeg_markers(explicit))


def convert_to_srgb(pixel, profile):
    source = ImageCms.ImageCmsProfile(io.BytesIO(profile))
    target = ImageCms.createProfile("sRGB")
    image = Image.new("RGB", (2, 2), pixel)
    converted = ImageCms.profileToProfile(image, source, target, outputMode="RGB")
    assert converted.mode == "RGB"
    return converted.getpixel((0, 0))


def test_a_wide_gamut_profile_converts_to_a_more_saturated_srgb():
    profile = matrix_profile(*DISPLAY_P3, gamma=2.2)

    red, green, blue = convert_to_srgb((200, 100, 50), profile)

    assert red > 200
    assert green < 100
    assert blue < 50


def test_the_conversion_to_srgb_keeps_black_white_and_grey():
    profile = matrix_profile(*DISPLAY_P3, gamma=2.2)

    assert convert_to_srgb((0, 0, 0), profile) == (0, 0, 0)
    assert convert_to_srgb((255, 255, 255), profile) == (255, 255, 255)
    assert convert_to_srgb((128, 128, 128), profile) == pytest.approx(
        (128, 128, 128), abs=2
    )


@pytest.mark.parametrize("profile", [b"not an icc profile", b""])
def test_an_invalid_profile_fails_with_os_error(profile):
    with pytest.raises(OSError, match="cannot open profile"):
        ImageCms.ImageCmsProfile(io.BytesIO(profile))


def test_a_truncated_profile_fails_with_os_error():
    profile = matrix_profile(*DISPLAY_P3, gamma=2.2)

    with pytest.raises(OSError, match="cannot open profile"):
        ImageCms.ImageCmsProfile(io.BytesIO(profile[:200]))


def test_flattening_over_white_blends_by_alpha_and_gives_rgb():
    image = Image.new("RGBA", (3, 1))
    for x, alpha in enumerate((0, 128, 255)):
        image.putpixel((x, 0), (100, 50, 0, alpha))

    white = Image.new("RGBA", image.size, (255, 255, 255, 255))
    flat = Image.alpha_composite(white, image).convert("RGB")

    assert flat.mode == "RGB"
    assert flat.getpixel((0, 0)) == (255, 255, 255)
    assert flat.getpixel((1, 0)) == pytest.approx((177, 152, 127), abs=1)
    assert flat.getpixel((2, 0)) == (100, 50, 0)
