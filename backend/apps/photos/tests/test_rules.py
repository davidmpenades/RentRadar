import ast
import dataclasses
import struct
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from PIL import Image, ImageOps

from apps.photos import errors, rules
from apps.photos.errors import PhotoInputError
from apps.photos.rules import (
    DEFAULT_PREVIEW_SIZE,
    LARGE_MAX_SIZE,
    MAX_HEIF_BOXES,
    MAX_LONG_SIDE,
    MAX_PIXELS,
    MIN_HORIZONTAL_CROP,
    PREVIEW_SIZES,
    THUMB_SIZE,
    UPLOAD_WINDOW,
    UPLOADS_PER_WINDOW,
    CropBox,
    HeifLayout,
    WindowDecision,
    canvas_size,
    check_crop,
    check_declared_size,
    check_heif_container,
    large_size,
    orientation_from_exif,
    oriented_size,
    parse_crop_fields,
    parse_preview_size,
    parse_public_id,
    read_heif_layout,
    source_box,
    transpose_name,
    window_decision,
)
from apps.photos.tests.images import (
    LOCATIONS,
    derived_item_file,
    derived_items_file,
    ftyp,
    grid_file,
    heif_file,
    ispe,
)
from apps.photos.tests.images import (
    box as iso_box,
)

START = datetime(2026, 11, 28, 10, 0, tzinfo=UTC)


def at(seconds=0, microseconds=0):
    return START + timedelta(seconds=seconds, microseconds=microseconds)


def test_the_values_are_the_ones_of_the_spec():
    assert UPLOADS_PER_WINDOW == 30
    assert UPLOAD_WINDOW.total_seconds() == 3600


@pytest.mark.parametrize("count", [0, 1, 28, 29])
def test_an_upload_inside_the_quota_is_counted(count):
    decision = window_decision(START, count, at(10))

    assert decision == WindowDecision(START, count + 1, None)


def test_the_upload_that_reaches_the_quota_is_accepted():
    assert window_decision(START, 29, at(10)).count == UPLOADS_PER_WINDOW


def test_the_next_one_is_refused_and_nothing_changes():
    decision = window_decision(START, 30, at(10))

    assert decision.window_start == START
    assert decision.count == 30
    assert decision.wait_seconds == 3590


@pytest.mark.parametrize("seconds", [3599, 3600, 3601])
def test_the_window_ends_exactly_one_hour_after_it_started(seconds):
    decision = window_decision(START, 30, at(seconds))

    if seconds < 3600:
        assert decision == WindowDecision(START, 30, 3600 - seconds)
    else:
        assert decision == WindowDecision(at(seconds), 1, None)


def test_an_expired_window_restarts_whatever_its_count():
    assert window_decision(START, 5, at(4000)) == WindowDecision(at(4000), 1, None)
    assert window_decision(START, 0, at(3600)) == WindowDecision(at(3600), 1, None)


def test_a_window_that_is_still_open_keeps_its_start():
    assert window_decision(START, 3, at(3599)).window_start == START


@pytest.mark.parametrize(
    ("elapsed", "expected"),
    [
        ((0, 0), 3600),
        ((10, 0), 3590),
        ((10, 200_000), 3590),
        ((3598, 0), 2),
        ((3598, 1), 2),
        ((3598, 999_999), 2),
        ((3599, 500_000), 1),
        ((3599, 999_999), 1),
    ],
)
def test_the_wait_is_rounded_up_to_whole_seconds(elapsed, expected):
    decision = window_decision(START, 30, at(*elapsed))

    assert decision.wait_seconds == expected


def test_the_wait_is_never_less_than_one_second():
    for microseconds in (1, 500_000, 999_999):
        decision = window_decision(START, 30, at(3599, microseconds))

        assert decision.wait_seconds >= 1


def test_the_decision_is_an_immutable_value():
    decision = window_decision(START, 0, at(1))

    assert dataclasses.is_dataclass(decision)
    with pytest.raises(dataclasses.FrozenInstanceError):
        decision.count = 99


def imported_modules(module_file):
    tree = ast.parse(Path(module_file).read_text())
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            imported.add(node.module or "")
    return imported


def test_the_rules_import_neither_django_nor_the_database():
    assert imported_modules(rules.__file__) <= {
        "collections.abc",
        "dataclasses",
        "datetime",
        "math",
        "re",
        "typing",
        "uuid",
        "apps.photos.errors",
    }


def test_the_domain_errors_import_nothing():
    assert imported_modules(errors.__file__) == set()


def test_the_domain_error_carries_only_the_field_and_the_code():
    error = PhotoInputError("crop", "crop_too_small")

    assert (error.field, error.code) == ("crop", "crop_too_small")
    assert error.args == ()
    assert str(error) == ""


# --- Identificadores

PUBLIC_ID = "123e4567-e89b-42d3-a456-426614174000"


def test_a_canonical_lowercase_identifier_is_parsed():
    assert parse_public_id(PUBLIC_ID) == uuid.UUID(PUBLIC_ID)


def test_only_the_format_is_checked_not_the_version():
    nil = "00000000-0000-0000-0000-000000000000"

    assert parse_public_id(nil) == uuid.UUID(int=0)


@pytest.mark.parametrize(
    "value",
    [
        PUBLIC_ID.upper(),
        PUBLIC_ID[:-1] + "A",
        PUBLIC_ID.replace("-", ""),
        "{" + PUBLIC_ID + "}",
        "urn:uuid:" + PUBLIC_ID,
        PUBLIC_ID + "\n",
        " " + PUBLIC_ID,
        PUBLIC_ID + " ",
        PUBLIC_ID + "0",
        PUBLIC_ID[:-1],
        "123e4567e-89b-42d3-a456-426614174000",
        PUBLIC_ID.replace("e", "g", 1),
        PUBLIC_ID.replace("1", chr(0x0661), 1),
        PUBLIC_ID.replace("1", chr(0xFF11), 1),
        "",
        "not-a-uuid",
        "0",
    ],
)
def test_a_malformed_identifier_gives_none(value):
    assert parse_public_id(value) is None


# --- Rectángulo: lectura de los campos

RAW_CROP = {
    "crop_left": "10",
    "crop_top": "20",
    "crop_width": "400",
    "crop_height": "300",
}
CROP_FIELDS = tuple(RAW_CROP)


def raw_crop(**changes):
    raw = dict(RAW_CROP)
    raw.update(changes)
    return raw


def failure(call, *args):
    with pytest.raises(PhotoInputError) as caught:
        call(*args)
    return caught.value.field, caught.value.code


def test_the_crop_fields_are_read_as_integers():
    assert parse_crop_fields(RAW_CROP) == CropBox(10, 20, 400, 300)


def test_decimal_integers_with_leading_zeros_or_minus_zero_are_still_integers():
    raw = raw_crop(crop_left="007", crop_top="-0", crop_width="999999")

    assert parse_crop_fields(raw) == CropBox(7, 0, 999999, 300)


@pytest.mark.parametrize("field", CROP_FIELDS)
def test_an_absent_field_is_required(field):
    raw = dict(RAW_CROP)
    del raw[field]

    assert failure(parse_crop_fields, raw) == (field, "crop_required")


@pytest.mark.parametrize("field", CROP_FIELDS)
def test_a_field_that_is_none_is_required(field):
    assert failure(parse_crop_fields, raw_crop(**{field: None})) == (
        field,
        "crop_required",
    )


@pytest.mark.parametrize(
    "value",
    [
        "",
        " 1",
        "1 ",
        "1\n",
        "1.5",
        "1e3",
        "+1",
        "0x10",
        "1_000",
        "1234567",
        "-1234567",
        "-",
        "--1",
        "abc",
        chr(0x0661),
        chr(0xFF11),
    ],
)
@pytest.mark.parametrize("field", CROP_FIELDS)
def test_a_value_that_is_not_an_ascii_integer_is_rejected(field, value):
    assert failure(parse_crop_fields, raw_crop(**{field: value})) == (
        field,
        "crop_not_integer",
    )


@pytest.mark.parametrize("field", CROP_FIELDS)
def test_a_negative_value_is_rejected(field):
    assert failure(parse_crop_fields, raw_crop(**{field: "-1"})) == (
        field,
        "crop_negative",
    )


def test_the_first_field_with_a_problem_decides_the_error():
    raw = raw_crop(crop_top="-1", crop_width="x")
    del raw["crop_left"]

    assert failure(parse_crop_fields, raw) == ("crop_left", "crop_required")
    assert failure(parse_crop_fields, raw_crop(crop_top="-1", crop_width="x")) == (
        "crop_top",
        "crop_negative",
    )


# --- Rectángulo: geometría


def box(left, top, width, height):
    return CropBox(left, top, width, height)


def test_the_minimum_horizontal_crop_is_the_one_of_the_spec():
    assert MIN_HORIZONTAL_CROP == (400, 300)


@pytest.mark.parametrize(
    ("crop", "image", "shape"),
    [
        (box(0, 0, 400, 300), (4000, 3000), "horizontal"),
        (box(0, 0, 300, 400), (3000, 4000), "vertical"),
        (box(0, 0, 3200, 2400), (3200, 2400), "horizontal"),
        (box(0, 0, 400, 300), (400, 300), "horizontal"),
        (box(2800, 2100, 400, 300), (3200, 2400), "horizontal"),
        (box(0, 0, 1601, 1200), (3200, 2400), "horizontal"),
        (box(0, 0, 1599, 1200), (3200, 2400), "horizontal"),
        (box(0, 0, 1200, 1601), (2400, 3200), "vertical"),
        (box(0, 0, 1200, 1599), (2400, 3200), "vertical"),
        (box(5, 7, 900, 1200), (2400, 3200), "vertical"),
    ],
)
def test_a_valid_crop_gives_its_shape(crop, image, shape):
    assert check_crop(crop, image) == shape


@pytest.mark.parametrize(
    ("crop", "image", "code"),
    [
        (box(1, 0, 3200, 2400), (3200, 2400), "crop_outside_image"),
        (box(0, 1, 3200, 2400), (3200, 2400), "crop_outside_image"),
        (box(0, 0, 3201, 2400), (3200, 2400), "crop_outside_image"),
        (box(0, 0, 400, 300), (399, 300), "crop_outside_image"),
        (box(0, 0, 400, 300), (400, 299), "crop_outside_image"),
        (box(-1, 0, 400, 300), (3200, 2400), "crop_outside_image"),
        (box(0, -1, 400, 300), (3200, 2400), "crop_outside_image"),
        (box(0, 0, 1602, 1200), (3200, 2400), "crop_aspect_invalid"),
        (box(0, 0, 1198, 1200), (3200, 2400), "crop_aspect_invalid"),
        (box(0, 0, 1200, 1602), (2400, 3200), "crop_aspect_invalid"),
        (box(0, 0, 0, 300), (3200, 2400), "crop_aspect_invalid"),
        (box(0, 0, 400, 400), (3200, 2400), "crop_aspect_invalid"),
        (box(0, 0, 399, 299), (3200, 2400), "crop_too_small"),
        (box(0, 0, 299, 399), (3200, 2400), "crop_too_small"),
        (box(0, 0, 0, 0), (3200, 2400), "crop_too_small"),
        (box(0, 0, 399, 299), (399, 299), "crop_too_small"),
    ],
)
def test_an_invalid_crop_names_the_crop_and_the_reason(crop, image, code):
    assert failure(check_crop, crop, image) == ("crop", code)


def test_the_outside_check_comes_before_the_aspect_check():
    assert failure(check_crop, box(0, 0, 5000, 300), (3200, 2400)) == (
        "crop",
        "crop_outside_image",
    )


def test_the_aspect_check_comes_before_the_size_check():
    assert failure(check_crop, box(0, 0, 100, 100), (3200, 2400)) == (
        "crop",
        "crop_aspect_invalid",
    )


def test_a_vertical_crop_has_its_own_minimum():
    # 350 x 450 es vertical y mayor que 300 x 400; 350 x 262 es horizontal y menor
    assert check_crop(box(0, 0, 300, 400), (3000, 4000)) == "vertical"
    assert failure(check_crop, box(0, 0, 350, 262), (3200, 2400)) == (
        "crop",
        "crop_too_small",
    )


# --- Tamaños de salida


def test_the_output_sizes_are_the_ones_of_the_spec():
    assert LARGE_MAX_SIZE == (1600, 1200)
    assert THUMB_SIZE == (400, 300)


@pytest.mark.parametrize(
    ("crop", "shape", "canvas"),
    [
        (box(0, 0, 1600, 1200), "horizontal", (1600, 1200)),
        (box(0, 0, 1601, 1200), "horizontal", (1601, 1200)),
        (box(0, 0, 400, 300), "horizontal", (400, 300)),
        (box(0, 0, 900, 1200), "vertical", (1600, 1200)),
        (box(0, 0, 300, 400), "vertical", (533, 400)),
        (box(0, 0, 301, 401), "vertical", (535, 401)),
        (box(0, 0, 302, 402), "vertical", (536, 402)),
        (box(0, 0, 3750, 5000), "vertical", (6667, 5000)),
    ],
)
def test_the_canvas_of_a_vertical_crop_is_four_thirds_of_its_height(
    crop, shape, canvas
):
    assert canvas_size(crop, shape) == canvas


@pytest.mark.parametrize(
    ("canvas", "large"),
    [
        ((3200, 2400), (1600, 1200)),
        ((6667, 5000), (1600, 1200)),
        ((1602, 1201), (1600, 1200)),
        ((1601, 1200), (1600, 1200)),
        ((1600, 1200), (1600, 1200)),
        ((1599, 1199), (1599, 1199)),
        ((800, 600), (800, 600)),
        ((533, 400), (533, 400)),
        ((400, 300), (400, 300)),
    ],
)
def test_the_large_version_is_never_enlarged(canvas, large):
    assert large_size(canvas) == large


def valid_crop_sizes():
    for height in range(300, 10_001):
        for width in range((4 * height) // 3 - 2, (4 * height) // 3 + 3):
            if 400 <= width <= 10_000 and abs(3 * width - 4 * height) <= 3:
                yield width, height, "horizontal"
    for width in range(300, 10_001):
        for height in range((4 * width) // 3 - 2, (4 * width) // 3 + 3):
            if 400 <= height <= 10_000 and abs(3 * height - 4 * width) <= 3:
                yield width, height, "vertical"


def test_every_valid_crop_stays_inside_the_ranges_the_photo_table_checks():
    # Los CHECK de Photo admiten de 400 a 1600 de ancho y de 300 a 1200 de alto
    count = 0
    for width, height, shape in valid_crop_sizes():
        crop = box(0, 0, width, height)
        assert check_crop(crop, (10_000, 10_000)) == shape
        large = large_size(canvas_size(crop, shape))
        assert 400 <= large[0] <= 1600
        assert 300 <= large[1] <= 1200
        assert large[0] >= THUMB_SIZE[0]
        assert large[1] >= THUMB_SIZE[1]
        count += 1
    assert count > 30_000


# --- Orientación EXIF

ORIENTATION_TAG = 0x0112
SHORT, BYTE, ASCII, LONG = 3, 1, 2, 4


def entry(byteorder, tag, kind, count, value):
    return struct.pack(byteorder + "HHI", tag, kind, count) + value


def orientation_entry(byteorder, number, kind=SHORT, count=1):
    value = struct.pack(byteorder + "H", number) + b"\x00\x00"
    return entry(byteorder, ORIENTATION_TAG, kind, count, value)


def later_entry(byteorder):
    return entry(byteorder, 0x0131, ASCII, 4, b"abc\x00")


def exif_with(byteorder, *entries, gap=0):
    head = b"II*\x00" if byteorder == "<" else b"MM\x00*"
    offset = struct.pack(byteorder + "I", 8 + gap)
    count = struct.pack(byteorder + "H", len(entries))
    following = struct.pack(byteorder + "I", 0)
    return head + offset + b"\x00" * gap + count + b"".join(entries) + following


BYTE_ORDERS = pytest.mark.parametrize("byteorder", ["<", ">"])


@BYTE_ORDERS
@pytest.mark.parametrize("number", range(1, 9))
def test_each_orientation_is_read_in_both_byte_orders(byteorder, number):
    raw = exif_with(byteorder, orientation_entry(byteorder, number))

    assert orientation_from_exif(raw) == number


@BYTE_ORDERS
def test_the_tag_is_found_among_other_tags(byteorder):
    other = entry(byteorder, 0x010F, ASCII, 4, b"abc\x00")
    raw = exif_with(
        byteorder, other, orientation_entry(byteorder, 6), later_entry(byteorder)
    )

    assert orientation_from_exif(raw) == 6


@BYTE_ORDERS
def test_the_directory_can_start_after_a_gap(byteorder):
    raw = exif_with(byteorder, orientation_entry(byteorder, 8), gap=4)

    assert orientation_from_exif(raw) == 8


@pytest.mark.parametrize("number", range(1, 9))
def test_the_bytes_written_by_pillow_are_read_the_same(number):
    exif = Image.Exif()
    exif[ORIENTATION_TAG] = number
    data = exif.tobytes()
    assert data.startswith(b"Exif\x00\x00")

    assert orientation_from_exif(data[6:]) == number


@BYTE_ORDERS
@pytest.mark.parametrize("number", [0, 9, 255, 65535])
def test_a_value_outside_one_to_eight_means_no_orientation(byteorder, number):
    raw = exif_with(byteorder, orientation_entry(byteorder, number))

    assert orientation_from_exif(raw) == 1


@BYTE_ORDERS
@pytest.mark.parametrize("second", [6, 3])
def test_a_repeated_tag_means_no_orientation(byteorder, second):
    raw = exif_with(
        byteorder,
        orientation_entry(byteorder, 6),
        orientation_entry(byteorder, second),
    )

    assert orientation_from_exif(raw) == 1


@BYTE_ORDERS
def test_without_the_tag_there_is_no_orientation(byteorder):
    assert orientation_from_exif(exif_with(byteorder, later_entry(byteorder))) == 1
    assert orientation_from_exif(exif_with(byteorder)) == 1


@BYTE_ORDERS
@pytest.mark.parametrize(("kind", "count"), [(BYTE, 1), (LONG, 1), (SHORT, 2)])
def test_the_tag_must_be_one_short(byteorder, kind, count):
    raw = exif_with(byteorder, orientation_entry(byteorder, 6, kind, count))

    assert orientation_from_exif(raw) == 1


@BYTE_ORDERS
def test_a_truncated_entry_table_means_no_orientation(byteorder):
    raw = exif_with(byteorder, orientation_entry(byteorder, 6), later_entry(byteorder))
    table_end = 8 + 2 + 2 * 12

    assert orientation_from_exif(raw) == 6
    for cut in range(table_end):
        assert orientation_from_exif(raw[:cut]) == 1


@BYTE_ORDERS
def test_the_pointer_to_the_next_directory_is_not_needed(byteorder):
    raw = exif_with(byteorder, orientation_entry(byteorder, 6))

    assert orientation_from_exif(raw[:-4]) == 6


@BYTE_ORDERS
def test_a_huge_entry_count_over_short_data_means_no_orientation(byteorder):
    head = b"II*\x00" if byteorder == "<" else b"MM\x00*"
    raw = (
        head
        + struct.pack(byteorder + "I", 8)
        + struct.pack(byteorder + "H", 65535)
        + orientation_entry(byteorder, 6)
    )

    assert orientation_from_exif(raw) == 1


@pytest.mark.parametrize("offset", [0, 7, 0xFFFFFFFF, 1000])
def test_a_directory_offset_outside_the_data_means_no_orientation(offset):
    raw = bytearray(exif_with("<", orientation_entry("<", 6)))
    raw[4:8] = struct.pack("<I", offset)

    assert orientation_from_exif(bytes(raw)) == 1


@pytest.mark.parametrize(
    "raw",
    [
        b"",
        b"II",
        b"II*\x00",
        b"XX*\x00\x08\x00\x00\x00\x00\x00",
        b"II\x2b\x00\x08\x00\x00\x00\x00\x00",
        b"MM*\x00\x00\x00\x00\x08\x00\x00",
        b"\xff\xd8\xff\xe0JFIF",
    ],
)
def test_a_wrong_header_means_no_orientation(raw):
    assert orientation_from_exif(raw) == 1


def test_the_exif_prefix_is_not_part_of_the_input():
    raw = b"Exif\x00\x00" + exif_with("<", orientation_entry("<", 6))

    assert orientation_from_exif(raw) == 1


# --- Orientación sobre las coordenadas

SOURCE_SIZES = [(6, 4), (3, 5)]


def source_image(size):
    image = Image.new("RGB", size)
    for x in range(size[0]):
        for y in range(size[1]):
            image.putpixel((x, y), (x * 20 + 1, y * 30 + 2, x + y))
    return image


def upright_by_pillow(size, orientation):
    image = source_image(size)
    image.getexif()[ORIENTATION_TAG] = orientation
    return ImageOps.exif_transpose(image)


@pytest.mark.parametrize("size", SOURCE_SIZES)
@pytest.mark.parametrize("orientation", range(1, 9))
def test_the_oriented_size_is_the_one_pillow_gives(size, orientation):
    expected = upright_by_pillow(size, orientation).size

    assert oriented_size(size, orientation) == expected


@pytest.mark.parametrize("orientation", [0, 9, -1])
def test_an_orientation_outside_one_to_eight_is_a_programming_error(orientation):
    with pytest.raises(ValueError):
        oriented_size((6, 4), orientation)
    with pytest.raises(ValueError):
        transpose_name(orientation)
    with pytest.raises(ValueError):
        source_box(box(0, 0, 1, 1), orientation, (6, 4))


def test_the_names_are_the_transpositions_of_pillow():
    assert transpose_name(1) is None
    assert {n: transpose_name(n) for n in range(2, 9)} == {
        2: "FLIP_LEFT_RIGHT",
        3: "ROTATE_180",
        4: "FLIP_TOP_BOTTOM",
        5: "TRANSPOSE",
        6: "ROTATE_270",
        7: "TRANSVERSE",
        8: "ROTATE_90",
    }


def transposed(image, orientation):
    name = transpose_name(orientation)
    if name is None:
        return image.copy()
    return image.transpose(Image.Transpose[name])


@pytest.mark.parametrize("size", SOURCE_SIZES)
@pytest.mark.parametrize("orientation", range(1, 9))
def test_the_transposition_gives_the_image_pillow_uprights(size, orientation):
    expected = upright_by_pillow(size, orientation)

    assert transposed(source_image(size), orientation).tobytes() == expected.tobytes()


@pytest.mark.parametrize("size", SOURCE_SIZES)
@pytest.mark.parametrize("orientation", range(1, 9))
def test_every_box_of_the_oriented_image_maps_to_the_same_pixels(size, orientation):
    source = source_image(size)
    upright = upright_by_pillow(size, orientation)
    width, height = upright.size

    for left in range(width):
        for top in range(height):
            for box_width in range(1, width - left + 1):
                for box_height in range(1, height - top + 1):
                    oriented_box = box(left, top, box_width, box_height)
                    original = source_box(oriented_box, orientation, size)
                    cut = source.crop(
                        (
                            original.left,
                            original.top,
                            original.left + original.width,
                            original.top + original.height,
                        )
                    )
                    expected = upright.crop(
                        (left, top, left + box_width, top + box_height)
                    )

                    assert transposed(cut, orientation).tobytes() == expected.tobytes()


def test_an_upright_orientation_leaves_the_box_as_it_is():
    assert source_box(box(1, 2, 3, 4), 1, (6, 6)) == box(1, 2, 3, 4)


@pytest.mark.parametrize(
    ("orientation", "expected"),
    [
        (2, box(6, 1, 3, 2)),
        (3, box(6, 6, 3, 2)),
        (4, box(1, 6, 3, 2)),
        (5, box(1, 1, 2, 3)),
        (6, box(1, 6, 2, 3)),
        (7, box(6, 6, 2, 3)),
        (8, box(6, 1, 2, 3)),
    ],
)
def test_the_corner_of_the_oriented_image_maps_to_a_known_box(orientation, expected):
    # Imagen orientada de 10 x 9 y un recorte de 3 x 2 en (1, 1)
    size = (10, 9) if orientation < 5 else (9, 10)
    assert source_box(box(1, 1, 3, 2), orientation, size) == expected


# --- Parámetro de tamaño de la vista previa


def test_the_preview_values_are_the_ones_of_the_spec():
    assert PREVIEW_SIZES == (1024, 2048)
    assert DEFAULT_PREVIEW_SIZE == 1024


@pytest.mark.parametrize("values", [[], ()])
def test_without_the_parameter_the_preview_is_1024(values):
    assert parse_preview_size(values) == 1024


@pytest.mark.parametrize(("value", "size"), [("1024", 1024), ("2048", 2048)])
def test_the_two_allowed_values_are_read(value, size):
    assert parse_preview_size([value]) == size


@pytest.mark.parametrize(
    "value",
    [
        "1536",
        "0",
        "-1024",
        "4096",
        "1024.0",
        "01024",
        "+1024",
        " 1024",
        "1024 ",
        "1024\n",
        "abc",
        "",
        chr(0xFF11) + "024",
    ],
)
def test_any_other_value_is_rejected(value):
    assert failure(parse_preview_size, [value]) == ("size", "size_invalid")


@pytest.mark.parametrize(
    "values", [["1024", "1024"], ["1024", "2048"], ["2048", "abc"], ["", ""]]
)
def test_a_repeated_parameter_is_rejected(values):
    assert failure(parse_preview_size, values) == ("size", "size_invalid")


# --- Tamaño declarado


def test_the_input_limits_are_the_ones_of_the_spec():
    assert MAX_PIXELS == 40_000_000
    assert MAX_LONG_SIDE == 10_000


@pytest.mark.parametrize(
    "size", [(8000, 5000), (10_000, 4000), (10_000, 1), (1, 10_000), (1, 1)]
)
def test_a_declared_size_inside_the_limits_passes(size):
    assert check_declared_size(size) is None


@pytest.mark.parametrize(
    "size",
    [
        (8001, 5000),
        (10_000, 4001),
        (5000, 8001),
        (10_001, 1),
        (1, 10_001),
        (40_000_001, 1),
        (20_000, 20_000),
    ],
)
def test_a_declared_size_over_a_limit_is_too_large(size):
    assert failure(check_declared_size, size) == ("file", "image_too_large")


# --- Lector de cajas de HEIF

FIXED_BOXES = 7


def test_the_brands_and_every_ispe_are_read():
    data = heif_file((4000, 3000), (160, 120), compatible=(b"mif1", b"heic"))

    layout = read_heif_layout(data)

    assert layout == HeifLayout(
        brands=("heic", "mif1", "heic"), extents=((4000, 3000), (160, 120))
    )


def test_a_grid_gives_the_canvas_and_the_tiles():
    layout = read_heif_layout(grid_file((6000, 4000), (1500, 1000), tiles=4))

    assert layout.extents[0] == (6000, 4000)
    assert set(layout.extents[1:]) == {(1500, 1000)}


def test_a_box_with_a_64_bit_size_is_read():
    meta = iso_box(
        b"meta",
        b"\0\0\0\0" + iso_box(b"iprp", iso_box(b"ipco", ispe(800, 600), large=True)),
    )
    data = ftyp() + meta

    assert read_heif_layout(data).extents == ((800, 600),)


def test_a_box_of_size_zero_reaches_the_end_and_is_valid():
    data = heif_file((800, 600)) + iso_box(b"mdat", b"\x01" * 40, to_end=True)

    assert read_heif_layout(data).extents == ((800, 600),)


def test_a_last_box_of_size_zero_closes_the_container_that_holds_it():
    ipco = iso_box(b"ipco", ispe(800, 600) + iso_box(b"free", b"\0" * 5, to_end=True))
    meta = iso_box(b"meta", b"\0\0\0\0" + iso_box(b"iprp", ipco))

    assert read_heif_layout(ftyp() + meta).extents == ((800, 600),)


@pytest.mark.parametrize(
    "data",
    [
        b"",
        b"\0\0\0",
        ftyp()[:-1],
        iso_box(b"ftyp", b"heic\0\0\0"),
        iso_box(b"free") + heif_file((800, 600)),
        ftyp() + b"\0\0\0\x09mdat",
        ftyp() + b"\0\0\0\x04meta",
        ftyp() + iso_box(b"meta", b"\0\0\0\0" + b"\0\0\x10\0iprp"),
    ],
)
def test_an_unreadable_structure_is_not_a_known_format(data):
    assert failure(read_heif_layout, data) == ("file", "file_format_unsupported")


def test_a_box_that_goes_past_the_bytes_is_unreadable():
    data = heif_file((800, 600))
    inside = data.replace(iso_box(b"ispe", b"\0" * 12)[:4], b"\0\0\x02\0", 1)

    assert failure(read_heif_layout, inside) == ("file", "file_format_unsupported")


def test_an_ispe_with_less_than_twelve_bytes_is_unreadable():
    for body_length in (0, 8, 11):
        short = iso_box(b"ispe", b"\0" * body_length)
        data = heif_file((800, 600), properties=[short])

        assert failure(read_heif_layout, data) == ("file", "file_format_unsupported")


def test_an_ispe_with_exactly_twelve_bytes_is_read():
    data = heif_file((800, 600), properties=[iso_box(b"ispe", b"\0" * 12)])

    assert read_heif_layout(data).extents == ((800, 600), (0, 0))


def test_a_file_without_ispe_is_not_a_known_format():
    data = heif_file(properties=[iso_box(b"pixi", b"\0" * 4)])

    assert failure(read_heif_layout, data) == ("file", "file_format_unsupported")


def test_only_meta_iprp_and_ipco_are_read():
    hidden = iso_box(b"free", ispe(30_000, 30_000))
    ipco = iso_box(b"ipco", ispe(800, 600))
    meta = iso_box(
        b"meta",
        b"\0\0\0\0"
        + iso_box(b"iprp", ipco)
        + hidden
        + iso_box(b"iprp", iso_box(b"free", hidden)),
    )
    stray = ispe(30_000, 30_000)
    data = ftyp() + meta + stray + iso_box(b"mdat", ispe(30_000, 30_000))

    assert read_heif_layout(data).extents == ((800, 600),)


def filler_file(boxes):
    return heif_file(
        (800, 600),
        properties=[iso_box(b"pixi", b"\0\0\0\0")] * (boxes - FIXED_BOXES),
    )


def test_ten_thousand_boxes_are_read_and_one_more_is_not():
    assert read_heif_layout(filler_file(MAX_HEIF_BOXES)).extents == ((800, 600),)
    assert failure(read_heif_layout, filler_file(MAX_HEIF_BOXES + 1)) == (
        "file",
        "file_format_unsupported",
    )


def test_the_box_limit_is_ten_thousand():
    assert MAX_HEIF_BOXES == 10_000


def test_a_clean_container_passes_the_check():
    assert check_heif_container(heif_file((4032, 3024), (320, 240))) is None


@pytest.mark.parametrize("brand", [b"avif", b"avis"])
def test_an_avif_brand_is_not_a_known_format(brand):
    as_major = heif_file((800, 600), major=brand)
    as_compatible = heif_file((800, 600), compatible=(b"mif1", brand))

    for data in (as_major, as_compatible):
        assert failure(check_heif_container, data) == (
            "file",
            "file_format_unsupported",
        )


def test_the_brand_is_judged_before_the_sizes():
    data = heif_file((30_000, 30_000), major=b"avif")

    assert failure(check_heif_container, data) == ("file", "file_format_unsupported")


@pytest.mark.parametrize(
    "extents",
    [
        [(8001, 5000)],
        [(800, 600), (8001, 5000)],
        [(20_000, 1)],
        [(800, 600), (1, 10_001)],
    ],
)
def test_every_ispe_goes_through_the_declared_size_limits(extents):
    assert failure(check_heif_container, heif_file(*extents)) == (
        "file",
        "image_too_large",
    )


def test_a_grid_with_a_huge_canvas_or_a_huge_tile_is_too_large():
    for data in (
        grid_file((9000, 9000), (1000, 1000)),
        grid_file((4000, 3000), (30_000, 30_000)),
    ):
        assert failure(check_heif_container, data) == ("file", "image_too_large")


def test_a_grid_inside_the_limits_passes():
    assert check_heif_container(grid_file((8000, 5000), (2000, 2500))) is None


# El lienzo de un ítem grid o iovl va en su carga útil, no en su ispe

DERIVED_KINDS = [b"grid", b"iovl"]
TOO_LARGE = ("file", "image_too_large")
UNSUPPORTED = ("file", "file_format_unsupported")
SMALL_CANVAS, HUGE_CANVAS = (4000, 3000), (9000, 9000)


@pytest.mark.parametrize("where", LOCATIONS)
@pytest.mark.parametrize("wide", [False, True])
@pytest.mark.parametrize("kind", DERIVED_KINDS)
def test_the_derived_item_of_the_builder_is_read_like_any_other_container(
    kind, wide, where
):
    data = derived_item_file(kind, SMALL_CANVAS, wide=wide, where=where)

    layout = read_heif_layout(data)

    assert layout.extents == ((64, 48),)
    assert layout.brands == ("heic", "mif1", "heic")


@pytest.mark.parametrize("where", LOCATIONS)
def test_the_layout_lists_the_canvas_of_every_derived_item_in_order(where):
    items = [(b"hvc1", None), (b"grid", SMALL_CANVAS), (b"iovl", (800, 600))]

    layout = read_heif_layout(derived_items_file(items, where=where, wide=True))

    assert layout.canvases == (SMALL_CANVAS, (800, 600))


@pytest.mark.parametrize("where", LOCATIONS)
@pytest.mark.parametrize("wide", [False, True])
@pytest.mark.parametrize("kind", DERIVED_KINDS)
@pytest.mark.parametrize(
    "canvas", [(8001, 5000), (10_001, 100), (100, 10_001), (30_000, 30_000)]
)
def test_a_derived_item_with_a_huge_canvas_and_a_small_ispe_is_too_large(
    kind, canvas, wide, where
):
    data = derived_item_file(kind, canvas, wide=wide, where=where)

    assert read_heif_layout(data).extents == ((64, 48),)
    assert failure(check_heif_container, data) == TOO_LARGE


@pytest.mark.parametrize("where", LOCATIONS)
@pytest.mark.parametrize("kind", DERIVED_KINDS)
def test_a_canvas_only_a_wide_field_can_hold_is_too_large(kind, where):
    data = derived_item_file(kind, (70_000, 70_000), wide=True, where=where)

    assert failure(check_heif_container, data) == TOO_LARGE


@pytest.mark.parametrize("where", LOCATIONS)
@pytest.mark.parametrize("wide", [False, True])
@pytest.mark.parametrize("kind", DERIVED_KINDS)
@pytest.mark.parametrize("canvas", [(4000, 3000), (8000, 5000), (10_000, 4000)])
def test_a_derived_item_with_a_canvas_inside_the_limits_passes(
    kind, canvas, wide, where
):
    data = derived_item_file(kind, canvas, wide=wide, where=where)

    assert check_heif_container(data) is None


# Se miran todos los ítems grid e iovl, no solo el principal

ITEM_ORDERS = {
    "the huge one last": [(b"grid", SMALL_CANVAS), (b"iovl", HUGE_CANVAS)],
    "the huge one first": [(b"iovl", HUGE_CANVAS), (b"grid", SMALL_CANVAS)],
    "two grids": [(b"grid", SMALL_CANVAS), (b"grid", HUGE_CANVAS)],
    "coded items in between": [
        (b"hvc1", None),
        (b"grid", SMALL_CANVAS),
        (b"hvc1", None),
        (b"iovl", HUGE_CANVAS),
    ],
}


@pytest.mark.parametrize("where", LOCATIONS)
@pytest.mark.parametrize("case", ITEM_ORDERS)
def test_every_derived_item_is_judged_and_not_only_the_first(case, where):
    data = derived_items_file(ITEM_ORDERS[case], where=where)

    assert failure(check_heif_container, data) == TOO_LARGE


@pytest.mark.parametrize("where", LOCATIONS)
def test_derived_items_inside_the_limits_pass_whatever_their_number(where):
    items = [
        (b"hvc1", None),
        (b"grid", SMALL_CANVAS),
        (b"iovl", (8000, 5000)),
        (b"grid", (10_000, 4000)),
    ]

    assert check_heif_container(derived_items_file(items, where=where)) is None


# Un grid o un iovl que no se puede leer se rechaza como formato no admitido


@pytest.mark.parametrize("where", LOCATIONS)
@pytest.mark.parametrize(
    ("kind", "keep"),
    [
        (b"grid", 0),
        (b"grid", 3),
        (b"grid", 7),
        (b"iovl", 0),
        (b"iovl", 3),
        (b"iovl", 13),
    ],
)
def test_a_truncated_derived_payload_is_unreadable(kind, keep, where):
    data = derived_item_file(kind, SMALL_CANVAS, keep=keep, where=where)

    assert failure(check_heif_container, data) == UNSUPPORTED


@pytest.mark.parametrize("kind", DERIVED_KINDS)
@pytest.mark.parametrize(
    ("where", "method"),
    [("mdat_v1", 1), ("mdat_v1", 2), ("idat", 2), ("idat", 3), ("idat", 15)],
)
def test_an_unknown_construction_method_is_unreadable(kind, where, method):
    data = derived_item_file(kind, SMALL_CANVAS, where=where, method=method)

    assert failure(check_heif_container, data) == UNSUPPORTED


@pytest.mark.parametrize("where", LOCATIONS)
@pytest.mark.parametrize("kind", DERIVED_KINDS)
@pytest.mark.parametrize(
    "damage",
    [
        {"reach": 1000},
        {"shift": 100_000},
        {"located": False},
        {"payload_version": 1},
    ],
    ids=["length past the end", "offset past the end", "no iloc entry", "payload v1"],
)
def test_a_payload_that_is_not_there_or_not_known_is_unreadable(kind, where, damage):
    data = derived_item_file(kind, SMALL_CANVAS, where=where, **damage)

    assert failure(check_heif_container, data) == UNSUPPORTED


# El tamaño de una foto pública


@pytest.mark.parametrize("size", ["large", "thumb"])
def test_a_known_public_photo_size_is_accepted(size):
    assert rules.parse_photo_size(size) == size


@pytest.mark.parametrize(
    "size", ["", "LARGE", "Thumb", "medium", "large.webp", "original", " large", "1600"]
)
def test_any_other_public_photo_size_is_rejected(size):
    assert rules.parse_photo_size(size) is None


def test_the_public_photo_sizes_are_the_two_stored_versions():
    assert rules.PHOTO_SIZES == ("large", "thumb")


# El recorte centrado de una foto entera


@pytest.mark.parametrize(
    ("size", "expected"),
    [
        ((800, 600), CropBox(0, 0, 800, 600)),
        ((2000, 1000), CropBox(333, 0, 1333, 1000)),
        ((1000, 2000), CropBox(0, 333, 1000, 1333)),
        ((600, 800), CropBox(0, 0, 600, 800)),
        ((2000, 3000), CropBox(0, 167, 2000, 2666)),
        ((1000, 1000), CropBox(0, 125, 1000, 750)),
    ],
)
def test_the_whole_image_crop_is_the_largest_centred_four_by_three_or_three_by_four(
    size, expected
):
    crop = rules.whole_image_crop(size)

    assert crop == expected
    assert crop.left + crop.width <= size[0]
    assert crop.top + crop.height <= size[1]


@pytest.mark.parametrize(
    "size",
    [(800, 600), (801, 600), (4000, 1000), (1000, 4000), (2000, 3000), (999, 1000)]
    + [(width, 300 + width % 7) for width in range(400, 460, 11)],
)
def test_the_whole_image_crop_always_passes_the_crop_check(size):
    if min(size) < 300 or max(size) < 400:
        pytest.skip("más pequeña que el recorte mínimo")

    crop = rules.whole_image_crop(size)

    assert check_crop(crop, size) in ("horizontal", "vertical")
