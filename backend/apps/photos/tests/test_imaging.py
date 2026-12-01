import io
import struct
from pathlib import Path

import pillow_heif
import pytest
from PIL import Image, ImageCms, ImageFile, TiffImagePlugin

from apps.photos.errors import PhotoInputError
from apps.photos.imaging import identify, render_photo
from apps.photos.rules import CropBox, check_crop, orientation_from_exif
from apps.photos.tests.containers import container_transformations
from apps.photos.tests.images import (
    COLORS,
    EXIF_ORIENTATION,
    UNDO_ORIENTATION,
    bmp_declaring,
    close_to,
    encode,
    heic_with_orientation,
    jpeg_with_orientation,
    p3_profile,
    png_chunk,
    png_declaring,
    quadrant_points,
    quadrants,
    sampled,
    with_exif_orientation,
    with_ispe,
    with_last_brand,
    with_png_chunks_after_the_data,
    with_png_exif_after_the_data,
    without_ispe,
)

FIXTURES = Path(__file__).parent / "fixtures"
HEIF_FORMATS = ["HEIF"]
FORMATS = ["JPEG", "PNG", "WEBP", "GIF", "BMP", "TIFF"]
WHITE = (255, 255, 255)
TOLERANCE = 28


def fixture(name):
    return (FIXTURES / name).read_bytes()


def failure(call, *args):
    with pytest.raises(PhotoInputError) as caught:
        call(*args)
    return caught.value.field, caught.value.code


def process(data, crop):
    identified = identify(data)
    shape = check_crop(crop, identified.oriented_size)
    return render_photo(identified, crop, shape)


def shape_of(size):
    return "horizontal" if size[0] >= size[1] else "vertical"


def webp(data):
    image = Image.open(io.BytesIO(data))
    assert image.format == "WEBP"
    return image


def assert_colors(image, region, expected):
    colors = sampled(image, quadrant_points(*region))
    for color, wanted in zip(colors, expected, strict=True):
        assert close_to(color, wanted, TOLERANCE), (colors, expected)


@pytest.fixture
def decode_calls(monkeypatch):
    calls = []

    def watch(owner, name):
        original = getattr(owner, name)

        def spy(self, *args, **kwargs):
            calls.append(name)
            return original(self, *args, **kwargs)

        monkeypatch.setattr(owner, name, spy)

    watch(ImageFile.ImageFile, "load")
    watch(ImageFile.ImageFile, "load_prepare")
    watch(pillow_heif.HeifImageFile, "load")
    return calls


# --- Formatos admitidos y rechazados


@pytest.mark.parametrize("image_format", FORMATS)
def test_a_file_of_each_format_is_accepted(image_format):
    identified = identify(encode(quadrants((800, 600)), image_format))

    assert identified.format == image_format
    assert identified.size == (800, 600)
    assert identified.orientation == 1
    assert identified.oriented_size == (800, 600)


def test_a_heic_is_accepted():
    identified = identify(fixture("orientation-1.heic"))

    assert identified.format == "HEIF"
    assert identified.size == (64, 48)


@pytest.mark.parametrize("name", ["two-images.heic", "with-thumbnail.heic"])
def test_a_heic_with_several_images_or_a_thumbnail_is_accepted(name):
    assert identify(fixture(name)).format == "HEIF"


def test_a_jpeg_with_several_images_counts_as_a_jpeg():
    first = quadrants((800, 600))
    data = encode(first, "MPO", save_all=True, append_images=[first])

    assert identify(data).format == "JPEG"


def test_the_content_decides_the_format_not_a_name():
    # Un JPEG se acepta se llame como se llame: la función solo recibe los bytes
    assert identify(encode(quadrants((800, 600)), "JPEG")).format == "JPEG"


@pytest.mark.parametrize(
    "data",
    [
        pytest.param(fixture("sample.avif"), id="avif"),
        pytest.param(b'<svg xmlns="http://www.w3.org/2000/svg" width="9"/>', id="svg"),
        pytest.param(b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n%%EOF\n", id="pdf"),
        pytest.param(b"esto es un texto con extension jpg", id="text"),
        pytest.param(b"", id="empty"),
        pytest.param(b"\xff\xd8\xff", id="jpeg-magic-only"),
    ],
)
def test_what_is_not_a_listed_format_is_rejected(data):
    assert failure(identify, data) == ("file", "file_format_unsupported")


def test_a_truncated_jpeg_is_corrupt_when_it_is_decoded():
    whole = encode(quadrants((800, 600)), "JPEG")
    identified = identify(whole[: len(whole) // 2])

    assert failure(render_photo, identified, CropBox(0, 0, 800, 600), "horizontal") == (
        "file",
        "file_corrupt",
    )


def test_a_gif_gives_its_first_frame():
    frames = [Image.new("RGB", (800, 600), color) for color in COLORS[:3]]
    data = encode(frames[0], "GIF", save_all=True, append_images=frames[1:])

    rendered = process(data, CropBox(0, 0, 800, 600))

    assert close_to(webp(rendered.large).getpixel((400, 300)), COLORS[0], TOLERANCE)


def test_a_tiff_gives_its_first_page():
    pages = [Image.new("RGB", (800, 600), color) for color in COLORS[:2]]
    data = encode(pages[0], "TIFF", save_all=True, append_images=pages[1:])

    rendered = process(data, CropBox(0, 0, 800, 600))

    assert close_to(webp(rendered.large).getpixel((400, 300)), COLORS[0], TOLERANCE)


@pytest.mark.parametrize("image_format", FORMATS)
def test_each_format_comes_out_as_two_webp_images(image_format):
    rendered = process(
        encode(quadrants((800, 600)), image_format), CropBox(0, 0, 800, 600)
    )

    for data, size in ((rendered.large, (800, 600)), (rendered.thumbnail, (400, 300))):
        image = webp(data)
        assert (image.mode, image.size) == ("RGB", size)


# --- Límites declarados


def test_the_declared_limits_are_decided_before_decoding(decode_calls):
    identify(png_declaring(8000, 5000))
    identify(png_declaring(10_000, 4000))

    for width, height in ((8001, 5000), (10_001, 100), (20_000, 20_000)):
        assert failure(identify, png_declaring(width, height)) == (
            "file",
            "image_too_large",
        )
    assert decode_calls == []


def test_a_decoded_size_different_from_the_declared_one_is_corrupt(monkeypatch):
    identified = identify(encode(quadrants((800, 600)), "PNG"))
    monkeypatch.setattr(
        identified.image, "load", lambda: setattr(identified.image, "_size", (799, 600))
    )

    assert failure(render_photo, identified, CropBox(0, 0, 800, 600), "horizontal") == (
        "file",
        "file_corrupt",
    )


def test_a_decoded_size_over_the_limits_is_too_large(monkeypatch):
    identified = identify(encode(quadrants((800, 600)), "PNG"))
    monkeypatch.setattr(
        identified.image,
        "load",
        lambda: setattr(identified.image, "_size", (9000, 9000)),
    )

    assert failure(render_photo, identified, CropBox(0, 0, 800, 600), "horizontal") == (
        "file",
        "image_too_large",
    )


@pytest.mark.parametrize(
    "error", [OSError, ValueError, SyntaxError, RuntimeError, ZeroDivisionError]
)
def test_any_decoder_failure_is_a_corrupt_file(monkeypatch, error):
    identified = identify(encode(quadrants((800, 600)), "PNG"))

    def fail():
        raise error("detalle interno")

    monkeypatch.setattr(identified.image, "load", fail)

    code = failure(render_photo, identified, CropBox(0, 0, 800, 600), "horizontal")
    assert code == ("file", "file_corrupt")


def test_running_out_of_memory_is_not_blamed_on_the_file(monkeypatch):
    identified = identify(encode(quadrants((800, 600)), "PNG"))

    def fail():
        raise MemoryError

    monkeypatch.setattr(identified.image, "load", fail)

    with pytest.raises(MemoryError):
        render_photo(identified, CropBox(0, 0, 800, 600), "horizontal")


def test_running_out_of_memory_while_opening_is_not_blamed_on_the_file(monkeypatch):
    data = encode(quadrants((800, 600)), "PNG")

    def fail(*args, **kwargs):
        raise MemoryError

    monkeypatch.setattr(Image, "open", fail)

    with pytest.raises(MemoryError):
        identify(data)


# --- HEIC: el tamaño codificado manda


def test_pillow_reports_the_cropped_size_and_not_the_coded_one():
    data = with_ispe(fixture("orientation-1.heic"), 30_000, 30_000)

    image = Image.open(io.BytesIO(data), formats=HEIF_FORMATS)

    assert image.size == (64, 48)


@pytest.mark.parametrize(
    ("width", "height"), [(8001, 5000), (10_001, 16), (30_000, 30_000)]
)
def test_a_heic_with_a_large_ispe_is_refused_without_decoding(
    decode_calls, width, height
):
    data = with_ispe(fixture("orientation-1.heic"), width, height)

    assert failure(identify, data) == ("file", "image_too_large")
    assert decode_calls == []


def test_a_heic_with_an_ispe_at_the_limit_is_accepted(decode_calls):
    data = with_ispe(fixture("orientation-1.heic"), 8000, 5000)

    assert identify(data).format == "HEIF"
    assert decode_calls == []


def test_the_second_ispe_of_a_heic_counts_too(decode_calls):
    data = upright_heic(1, thumbnails=[64])
    assert identify(data).format == "HEIF"
    data = with_ispe(data, 8001, 5000, index=1)

    assert failure(identify, data) == ("file", "image_too_large")
    assert decode_calls == []


def test_a_heic_without_ispe_is_not_a_known_format(decode_calls):
    data = without_ispe(fixture("orientation-1.heic"))

    assert failure(identify, data) == ("file", "file_format_unsupported")
    assert decode_calls == []


def test_a_heif_that_lists_an_avif_brand_is_not_a_known_format(decode_calls):
    data = with_last_brand(fixture("orientation-1.heic"), b"avif")

    assert failure(identify, data) == ("file", "file_format_unsupported")
    assert decode_calls == []


# --- Orientación


@pytest.mark.parametrize("orientation", range(1, 9))
def test_each_jpeg_orientation_comes_out_upright(orientation):
    data = jpeg_with_orientation(quadrants((800, 600)), orientation)

    identified = identify(data)
    rendered = process(data, CropBox(0, 0, 800, 600))

    assert identified.orientation == orientation
    assert identified.oriented_size == (800, 600)
    assert_colors(webp(rendered.large), (0, 0, 800, 600), COLORS)


@pytest.mark.parametrize("orientation", range(1, 9))
def test_a_corner_of_the_oriented_image_is_cut_whatever_the_orientation(orientation):
    data = jpeg_with_orientation(quadrants((800, 600)), orientation)

    top_left = webp(process(data, CropBox(0, 0, 400, 300)).large)
    bottom_right = webp(process(data, CropBox(400, 300, 400, 300)).large)

    assert top_left.size == bottom_right.size == (400, 300)
    assert_colors(top_left, (0, 0, 400, 300), [COLORS[0]] * 4)
    assert_colors(bottom_right, (0, 0, 400, 300), [COLORS[3]] * 4)


def test_an_invalid_exif_means_the_image_is_not_turned():
    exif = Image.Exif()
    exif[EXIF_ORIENTATION] = 9
    data = encode(quadrants((800, 600)), "JPEG", exif=exif.tobytes(), quality=95)

    identified = identify(data)

    assert identified.orientation == 1
    assert identified.oriented_size == (800, 600)


@pytest.mark.parametrize("orientation", range(1, 9))
def test_pillow_heif_leaves_orientation_one_in_the_exif_it_exposes(orientation):
    image = Image.open(
        io.BytesIO(fixture(f"orientation-{orientation}.heic")), formats=HEIF_FORMATS
    )

    raw = image.info["exif"]

    assert raw.startswith(b"Exif\x00\x00")
    assert orientation_from_exif(raw[6:]) == 1
    assert image.info["original_orientation"] == (
        None if orientation == 1 else orientation
    )


def test_a_heic_with_a_different_exif_still_exposes_orientation_one():
    data = with_exif_orientation(fixture("orientation-6.heic"), 3)

    image = Image.open(io.BytesIO(data), formats=HEIF_FORMATS)

    assert orientation_from_exif(image.info["exif"][6:]) == 1


def stored_for(upright, orientation):
    undo = UNDO_ORIENTATION[orientation]
    return upright if undo is None else upright.transpose(undo)


def exif_bytes(orientation):
    exif = Image.Exif()
    exif[EXIF_ORIENTATION] = orientation
    return exif.tobytes()


def png_chunk_names(data):
    names, position = [], 8
    while position + 8 <= len(data):
        size = struct.unpack(">I", data[position : position + 4])[0]
        names.append(data[position + 4 : position + 8].decode("ascii"))
        position += 12 + size
    return names


def assert_comes_out_upright(data, orientation):
    identified = identify(data)
    rendered = process(data, CropBox(0, 0, 800, 600))

    assert identified.orientation == orientation
    assert identified.oriented_size == (800, 600)
    assert_colors(webp(rendered.large), (0, 0, 800, 600), COLORS)


# Pillow 13 informa el tamaño del TIFF ya orientado al abrir y endereza los
# píxeles al descodificar (TiffImagePlugin, _setup y load_end): para nosotros es 1
TIFF_COMPRESSION_TAG = 259
TIFF_UNCOMPRESSED, TIFF_LZW = 1, 5


@pytest.mark.parametrize(
    ("compression", "tag_value"), [(None, TIFF_UNCOMPRESSED), ("tiff_lzw", TIFF_LZW)]
)
@pytest.mark.parametrize("orientation", [6, 3, 5, 7, 8])
def test_a_tiff_orientation_comes_out_upright(orientation, compression, tag_value):
    tags = TiffImagePlugin.ImageFileDirectory_v2()
    tags[EXIF_ORIENTATION] = orientation
    options = {} if compression is None else {"compression": compression}
    stored = stored_for(quadrants((800, 600)), orientation)
    data = encode(stored, "TIFF", tiffinfo=tags, **options)
    written = Image.open(io.BytesIO(data))
    assert written.tag_v2[EXIF_ORIENTATION] == orientation
    assert written.tag_v2[TIFF_COMPRESSION_TAG] == tag_value

    identified = identify(data)
    assert identified.orientation == 1
    assert identified.size == (800, 600)
    assert identified.oriented_size == (800, 600)

    rendered = process(data, CropBox(0, 0, 800, 600))

    assert_colors(webp(rendered.large), (0, 0, 800, 600), COLORS)


@pytest.mark.parametrize("orientation", [6, 3])
def test_a_webp_orientation_comes_out_upright(orientation):
    stored = stored_for(quadrants((800, 600)), orientation)
    data = encode(stored, "WEBP", exif=exif_bytes(orientation), lossless=True)
    assert Image.open(io.BytesIO(data)).getexif()[EXIF_ORIENTATION] == orientation

    assert_comes_out_upright(data, orientation)


@pytest.mark.parametrize("orientation", [6, 3])
def test_a_png_exif_before_the_data_comes_out_upright(orientation):
    stored = stored_for(quadrants((800, 600)), orientation)
    data = encode(stored, "PNG", exif=exif_bytes(orientation))
    names = png_chunk_names(data)
    assert "eXIf" in names
    assert names.index("eXIf") < names.index("IDAT")

    assert_comes_out_upright(data, orientation)


def png_exif_after_the_data(orientation):
    stored = stored_for(quadrants((800, 600)), orientation)
    data = with_png_exif_after_the_data(encode(stored, "PNG"), exif_bytes(orientation))
    names = png_chunk_names(data)
    assert names.index("eXIf") > names.index("IDAT")
    assert names[-1] == "IEND"
    return data


@pytest.mark.parametrize("orientation", [6, 8])
def test_a_png_exif_after_the_data_gives_its_orientation_without_decoding(
    orientation, decode_calls
):
    identified = identify(png_exif_after_the_data(orientation))

    assert identified.size == (600, 800)
    assert identified.orientation == orientation
    assert identified.oriented_size == (800, 600)
    assert decode_calls == []


@pytest.mark.parametrize("orientation", [6, 8])
def test_the_crop_of_a_png_exif_after_the_data_is_judged_on_the_oriented_image(
    orientation, decode_calls
):
    identified = identify(png_exif_after_the_data(orientation))

    # Cabe en los píxeles guardados (600 × 800) y no en la imagen orientada
    assert failure(check_crop, CropBox(0, 0, 600, 800), identified.oriented_size) == (
        "crop",
        "crop_outside_image",
    )
    assert check_crop(CropBox(0, 0, 800, 600), identified.oriented_size) == "horizontal"
    assert decode_calls == []


@pytest.mark.parametrize("orientation", [6, 8])
def test_a_png_exif_after_the_data_comes_out_upright(orientation):
    data = png_exif_after_the_data(orientation)

    rendered = process(data, CropBox(0, 0, 800, 600))

    assert_colors(webp(rendered.large), (0, 0, 800, 600), COLORS)


@pytest.mark.parametrize("orientation", [6, 8])
def test_a_corner_of_a_png_exif_after_the_data_is_cut_in_the_oriented_image(
    orientation,
):
    data = png_exif_after_the_data(orientation)

    top_left = webp(process(data, CropBox(0, 0, 400, 300)).large)
    bottom_right = webp(process(data, CropBox(400, 300, 400, 300)).large)

    assert top_left.size == bottom_right.size == (400, 300)
    assert_colors(top_left, (0, 0, 400, 300), [COLORS[0]] * 4)
    assert_colors(bottom_right, (0, 0, 400, 300), [COLORS[3]] * 4)


PNG_IEND = png_chunk(b"IEND", b"")
# Un chunk que declara más bytes de los que quedan en el fichero
PNG_TRUNCATED = struct.pack(">I", 0xFFFFFF00) + b"tEXt" + b"abc"


def png_exif_chunk(orientation):
    return png_chunk(b"eXIf", exif_bytes(orientation)[6:])


def stored_png(orientation):
    return encode(stored_for(quadrants((800, 600)), orientation), "PNG")


def test_a_png_exif_before_a_truncated_chunk_is_still_read():
    data = with_png_chunks_after_the_data(
        stored_png(6), png_exif_chunk(6), PNG_TRUNCATED
    )

    identified = identify(data)

    assert identified.orientation == 6
    assert identified.oriented_size == (800, 600)


def test_a_png_truncated_before_its_exif_gives_orientation_one_without_failing():
    data = with_png_chunks_after_the_data(
        stored_png(6), PNG_TRUNCATED, png_exif_chunk(6)
    )

    identified = identify(data)

    assert identified.orientation == 1
    assert identified.oriented_size == identified.size == (600, 800)


@pytest.mark.parametrize(
    "payload",
    [b"", b"not an exif at all", b"II*\x00\x08\x00\x00\x00", exif_bytes(9)[6:]],
    ids=["empty", "not a tiff", "header without entries", "orientation 9"],
)
def test_an_unreadable_exif_after_the_data_gives_orientation_one(payload):
    data = with_png_chunks_after_the_data(
        stored_png(6), png_chunk(b"eXIf", payload), PNG_IEND
    )

    identified = identify(data)

    assert identified.orientation == 1
    assert identified.oriented_size == identified.size == (600, 800)


def png_with_exif_at_chunk(position):
    base = stored_png(6)
    before = len(png_chunk_names(base)) - 1
    fillers = [png_chunk(b"tEXt", b"k\x00v")] * (position - 1 - before)
    data = with_png_chunks_after_the_data(base, *fillers, png_exif_chunk(6), PNG_IEND)
    assert png_chunk_names(data).index("eXIf") + 1 == position
    return data


def test_ten_thousand_png_chunks_are_walked_and_one_more_is_not():
    assert identify(png_with_exif_at_chunk(10_000)).orientation == 6
    assert identify(png_with_exif_at_chunk(10_001)).orientation == 1


def upright_heic(orientation, **options):
    return heic_with_orientation(quadrants((800, 600)), orientation, **options)


@pytest.mark.parametrize("orientation", range(1, 9))
def test_pillow_heif_moves_the_exif_orientation_into_the_container(orientation):
    found = container_transformations(upright_heic(orientation))

    if orientation == 1:
        assert found == {"irot": None, "imir": None}
    else:
        assert found != {"irot": None, "imir": None}


def test_a_heic_comes_out_as_webp():
    rendered = process(upright_heic(1), CropBox(0, 0, 800, 600))

    assert webp(rendered.large).size == (800, 600)
    assert webp(rendered.thumbnail).size == (400, 300)


@pytest.mark.parametrize("orientation", range(1, 9))
def test_the_container_rotation_of_a_heic_is_applied_once(orientation):
    data = upright_heic(orientation)

    identified = identify(data)
    rendered = process(data, CropBox(0, 0, 800, 600))

    assert identified.orientation == 1
    assert identified.oriented_size == (800, 600)
    assert_colors(webp(rendered.large), (0, 0, 800, 600), COLORS)


@pytest.mark.parametrize("orientation", range(1, 9))
def test_a_corner_of_a_rotated_heic_is_cut_whatever_the_rotation(orientation):
    data = upright_heic(orientation)

    top_left = webp(process(data, CropBox(0, 0, 400, 300)).large)
    bottom_right = webp(process(data, CropBox(400, 300, 400, 300)).large)

    assert_colors(top_left, (0, 0, 400, 300), [COLORS[0]] * 4)
    assert_colors(bottom_right, (0, 0, 400, 300), [COLORS[3]] * 4)


def test_the_exif_of_a_heic_does_not_change_what_the_container_says():
    different = with_exif_orientation(upright_heic(6), 3)

    identified = identify(different)
    rendered = process(different, CropBox(0, 0, 800, 600))

    assert identified.orientation == 1
    assert identified.oriented_size == (800, 600)
    assert_colors(webp(rendered.large), (0, 0, 800, 600), COLORS)


@pytest.mark.parametrize("step", ["crop", "transpose", "resize", "save"])
def test_a_failure_after_the_decoding_is_not_a_corrupt_file(monkeypatch, step):
    data = jpeg_with_orientation(quadrants((3200, 2400)), 6)
    identified = identify(data)
    crop = CropBox(0, 0, 3200, 2400)

    def explode(*args, **kwargs):
        raise RuntimeError("fallo propio")

    monkeypatch.setattr(Image.Image, step, explode)

    with pytest.raises(RuntimeError):
        render_photo(identified, crop, "horizontal")


# --- Recorte, relleno y tamaños


def big_png():
    return encode(quadrants((3200, 2400)), "PNG")


def test_a_corner_crop_contains_only_that_zone():
    data = big_png()

    top_left = webp(process(data, CropBox(0, 0, 1600, 1200)).large)
    bottom_right = webp(process(data, CropBox(1600, 1200, 1600, 1200)).large)

    assert top_left.size == bottom_right.size == (1600, 1200)
    assert_colors(top_left, (0, 0, 1600, 1200), [COLORS[0]] * 4)
    assert_colors(bottom_right, (0, 0, 1600, 1200), [COLORS[3]] * 4)


def test_a_vertical_crop_is_centered_on_white_stripes():
    rendered = process(big_png(), CropBox(100, 0, 900, 1200))

    image = webp(rendered.large)
    assert image.size == (1600, 1200)
    for x in (20, 200, 1400, 1580):
        assert close_to(image.getpixel((x, 600)), WHITE, 12)
    for x in (400, 800, 1200):
        assert close_to(image.getpixel((x, 600)), COLORS[0], TOLERANCE)


def test_the_output_is_four_thirds_apart_from_the_rounding():
    rendered = process(big_png(), CropBox(0, 0, 301, 401))

    width, height = webp(rendered.large).size
    assert abs(3 * width - 4 * height) <= 3


@pytest.mark.parametrize(
    ("crop", "large"),
    [
        (CropBox(0, 0, 3200, 2400), (1600, 1200)),
        (CropBox(0, 0, 1601, 1200), (1600, 1200)),
        (CropBox(0, 0, 1600, 1200), (1600, 1200)),
        (CropBox(0, 0, 800, 600), (800, 600)),
        (CropBox(0, 0, 400, 300), (400, 300)),
        (CropBox(0, 0, 300, 400), (533, 400)),
    ],
)
def test_the_two_versions_have_the_expected_sizes_and_are_not_enlarged(crop, large):
    rendered = process(big_png(), crop)

    assert webp(rendered.large).size == large
    assert (rendered.width, rendered.height) == large
    assert webp(rendered.thumbnail).size == (400, 300)


# --- Transparencia, color y modos


def alpha_quadrants():
    image = Image.new("RGBA", (800, 600), (200, 40, 40, 255))
    for left, top, alpha in ((0, 0, 0), (400, 0, 128), (0, 300, 255)):
        image.paste((200, 40, 40, alpha), (left, top, left + 400, top + 300))
    return image


@pytest.mark.parametrize("image_format", ["PNG", "WEBP"])
def test_transparency_is_flattened_on_white(image_format):
    options = {"lossless": True} if image_format == "WEBP" else {}
    rendered = process(
        encode(alpha_quadrants(), image_format, **options), CropBox(0, 0, 800, 600)
    )

    image = webp(rendered.large)
    assert image.mode == "RGB"
    assert close_to(image.getpixel((200, 150)), WHITE, 8)
    assert close_to(image.getpixel((600, 150)), (227, 147, 147), 10)
    assert close_to(image.getpixel((200, 450)), (200, 40, 40), 10)


def test_a_palette_with_a_transparent_index_comes_out_white():
    image = Image.new("P", (800, 600), 0)
    image.putpalette([200, 40, 40, 0, 0, 255])
    data = encode(image, "PNG", transparency=0)

    rendered = process(data, CropBox(0, 0, 800, 600))

    assert close_to(webp(rendered.large).getpixel((400, 300)), WHITE, 8)


def srgb_of_p3(color):
    source = ImageCms.ImageCmsProfile(io.BytesIO(p3_profile()))
    converted = ImageCms.profileToProfile(
        Image.new("RGB", (1, 1), color),
        source,
        ImageCms.createProfile("sRGB"),
        outputMode="RGB",
    )
    return converted.getpixel((0, 0))


def test_a_display_p3_profile_is_converted_to_srgb():
    color = (200, 80, 40)
    expected = srgb_of_p3(color)
    data = encode(
        Image.new("RGB", (800, 600), color),
        "JPEG",
        icc_profile=p3_profile(),
        quality=95,
    )

    pixel = webp(process(data, CropBox(0, 0, 800, 600)).large).getpixel((400, 300))

    assert close_to(pixel, expected, 8)
    assert not close_to(pixel, color, 8)


@pytest.mark.parametrize("profile", [b"esto no es un perfil", p3_profile()[:60]])
def test_an_invalid_profile_is_treated_as_srgb(profile):
    color = (200, 80, 40)
    data = encode(
        Image.new("RGB", (800, 600), color), "JPEG", icc_profile=profile, quality=95
    )

    pixel = webp(process(data, CropBox(0, 0, 800, 600)).large).getpixel((400, 300))

    assert close_to(pixel, color, 8)


@pytest.mark.parametrize(
    ("mode", "image_format"),
    [("1", "PNG"), ("L", "PNG"), ("LA", "PNG"), ("P", "GIF"), ("CMYK", "JPEG")],
)
def test_any_mode_comes_out_as_rgb(mode, image_format):
    data = encode(Image.new(mode, (800, 600)), image_format)

    image = webp(process(data, CropBox(0, 0, 800, 600)).large)

    assert (image.mode, image.size) == ("RGB", (800, 600))


@pytest.mark.parametrize(("value", "expected"), [(0, 0), (32768, 128), (65535, 255)])
def test_a_sixteen_bit_gray_is_scaled_to_eight_bits(value, expected):
    data = encode(Image.new("I;16", (800, 600), value), "PNG")

    pixel = webp(process(data, CropBox(0, 0, 800, 600)).large).getpixel((400, 300))

    assert close_to(pixel, (expected,) * 3, 6)


# --- identify con los formatos que admite la operación (T8a)

PREVIEW_FORMATS = ("HEIF", "BMP", "TIFF")
NOT_PREVIEWABLE = ("file", "file_preview_unsupported")
TOO_LARGE = ("file", "image_too_large")
IGNORE_BOMB_WARNING = pytest.mark.filterwarnings(
    "ignore::PIL.Image.DecompressionBombWarning"
)


def identify_for_preview(data):
    return identify(data, formats=PREVIEW_FORMATS)


@pytest.mark.parametrize("image_format", ["JPEG", "PNG", "WEBP", "GIF"])
def test_a_format_outside_the_ones_of_the_operation_is_not_supported_by_it(
    image_format, decode_calls
):
    data = encode(quadrants((800, 600)), image_format)

    assert failure(identify_for_preview, data) == NOT_PREVIEWABLE
    assert decode_calls == []


@pytest.mark.parametrize("name", ["bmp", "tiff", "heic"])
def test_the_formats_of_the_operation_are_identified(name):
    data = {
        "bmp": lambda: encode(quadrants((800, 600)), "BMP"),
        "tiff": lambda: encode(quadrants((800, 600)), "TIFF"),
        "heic": lambda: fixture("orientation-1.heic"),
    }[name]()

    identified = identify_for_preview(data)

    assert identified.format in PREVIEW_FORMATS


def test_without_formats_the_operation_accepts_all_of_them():
    for image_format in FORMATS:
        data = encode(quadrants((800, 600)), image_format)

        assert identify(data).format == image_format


def test_what_is_not_an_image_is_a_format_error_and_not_a_preview_one():
    assert failure(identify_for_preview, b"not an image") == (
        "file",
        "file_format_unsupported",
    )


def test_an_avif_is_a_format_error_and_not_a_preview_one():
    assert failure(identify_for_preview, fixture("sample.avif")) == (
        "file",
        "file_format_unsupported",
    )


def test_the_format_is_decided_before_the_declared_size(decode_calls):
    assert failure(identify_for_preview, png_declaring(10_001, 100)) == NOT_PREVIEWABLE
    assert failure(identify, png_declaring(10_001, 100)) == TOO_LARGE
    assert failure(identify_for_preview, bmp_declaring(10_001, 100)) == TOO_LARGE
    assert decode_calls == []


@IGNORE_BOMB_WARNING
@pytest.mark.parametrize(
    ("data", "expected"),
    [
        (png_declaring(12_000, 9_000), NOT_PREVIEWABLE),
        (png_declaring(20_000, 20_000), NOT_PREVIEWABLE),
        (bmp_declaring(12_000, 9_000), TOO_LARGE),
        (bmp_declaring(20_000, 20_000), TOO_LARGE),
    ],
    ids=["png 12000x9000", "png 20000x20000", "bmp 12000x9000", "bmp 20000x20000"],
)
def test_the_format_wins_over_the_bomb_check_of_pillow_too(
    data, expected, decode_calls
):
    assert failure(identify_for_preview, data) == expected
    assert decode_calls == []


@IGNORE_BOMB_WARNING
def test_without_formats_a_huge_png_is_still_too_large(decode_calls):
    assert failure(identify, png_declaring(20_000, 20_000)) == TOO_LARGE
    assert failure(identify, png_declaring(12_000, 9_000)) == TOO_LARGE
    assert decode_calls == []


@IGNORE_BOMB_WARNING
def test_a_memory_error_in_the_second_opening_is_not_blamed_on_the_file(monkeypatch):
    real_open = Image.open
    calls = []

    def open_then_fail(fp, mode="r", formats=None):
        calls.append(tuple(formats))
        if len(calls) == 2:
            raise MemoryError
        return real_open(fp, mode, formats)

    monkeypatch.setattr(Image, "open", open_then_fail)

    with pytest.raises(MemoryError):
        identify_for_preview(bmp_declaring(20_000, 20_000))

    assert calls[1] == PREVIEW_FORMATS
