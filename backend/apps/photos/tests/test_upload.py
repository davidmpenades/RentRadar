import io

import pytest

from apps.core.api import ApiError
from apps.photos.errors import PhotoInputError
from apps.photos.upload import read_photo_form

BOUNDARY = "testboundary"
CROP_FIELDS = ("crop_left", "crop_top", "crop_width", "crop_height")
CROP = {"crop_left": "0", "crop_top": "0", "crop_width": "400", "crop_height": "300"}
MAX_FILE_BYTES = 15_728_640
SENTINEL_NAME = "sentinel-name-7f3a.jpg"
PAYLOAD = b"not-an-image-" * 50


def as_bytes(value):
    return value if isinstance(value, bytes) else value.encode()


def text(name, value):
    return (name, None, as_bytes(value))


def crop_fields():
    return [text(name, value) for name, value in CROP.items()]


def upload(payload=PAYLOAD, name="file", filename=SENTINEL_NAME):
    return (name, filename, payload)


def body_of(parts):
    delimiter = b"--" + BOUNDARY.encode()
    chunks = []
    for name, filename, payload in parts:
        disposition = b'form-data; name="' + as_bytes(name) + b'"'
        if filename is not None:
            disposition += b'; filename="' + as_bytes(filename) + b'"'
        chunks.append(
            delimiter
            + b"\r\nContent-Disposition: "
            + disposition
            + b"\r\n\r\n"
            + payload
            + b"\r\n"
        )
    return b"".join(chunks) + delimiter + b"--\r\n"


def request_of(rf, parts, content_type=f"multipart/form-data; boundary={BOUNDARY}"):
    return rf.generic("POST", "/upload/", body_of(parts), content_type=content_type)


def read(rf, parts, field_names=CROP_FIELDS, **request_options):
    request = request_of(rf, parts, **request_options)
    return read_photo_form(request, field_names=field_names)


def input_error_of(rf, parts, field_names=CROP_FIELDS):
    with pytest.raises(PhotoInputError) as caught:
        read(rf, parts, field_names)
    return caught.value.field, caught.value.code


def invalid_request(rf, parts, **request_options):
    with pytest.raises(ApiError) as caught:
        read(rf, parts, **request_options)
    return caught.value.error_code


# Lo que devuelve


def test_a_valid_form_gives_the_file_in_memory_and_the_text_fields(rf):
    form = read(rf, [*crop_fields(), upload()])

    assert isinstance(form.file, io.BytesIO)
    assert form.file.getvalue() == PAYLOAD
    assert form.size == len(PAYLOAD)
    assert form.fields == CROP


def test_the_file_can_come_before_the_text_fields(rf):
    form = read(rf, [upload(), *crop_fields()])

    assert form.file.getvalue() == PAYLOAD
    assert form.fields == CROP


def test_only_the_text_fields_that_were_sent_are_returned(rf):
    form = read(rf, [text("crop_width", "400"), upload()])

    assert form.fields == {"crop_width": "400"}


def test_the_text_values_come_back_raw_and_unvalidated(rf):
    raw = {
        "crop_left": " 12",
        "crop_top": "abc",
        "crop_width": "-1",
        "crop_height": "ñ１２",
    }

    form = read(rf, [*(text(name, value) for name, value in raw.items()), upload()])

    assert form.fields == raw


def test_a_named_empty_file_is_returned_with_size_zero(rf):
    form = read(rf, [*crop_fields(), upload(b"")])

    assert form.file.getvalue() == b""
    assert form.size == 0


def test_without_text_fields_allowed_only_the_file_is_accepted(rf):
    form = read(rf, [upload()], field_names=())

    assert form.fields == {}


def test_a_crop_field_is_unknown_when_the_form_allows_no_text_fields(rf):
    assert input_error_of(rf, [text("crop_left", "0"), upload()], ()) == (
        "non_field",
        "field_unknown",
    )


# Tamaño del fichero


def test_a_file_of_exactly_the_maximum_is_accepted(rf):
    form = read(rf, [*crop_fields(), upload(bytes(MAX_FILE_BYTES))])

    assert form.size == MAX_FILE_BYTES
    assert len(form.file.getvalue()) == MAX_FILE_BYTES


def test_one_byte_over_the_maximum_is_too_large(rf):
    parts = [*crop_fields(), upload(bytes(MAX_FILE_BYTES + 1))]

    assert input_error_of(rf, parts) == ("file", "file_too_large")


# Errores de campo y de fichero, cada uno por separado


@pytest.mark.parametrize("name", CROP_FIELDS)
def test_a_repeated_crop_field_is_rejected_with_its_name(rf, name):
    parts = [text(name, "1"), text(name, "1"), upload()]

    assert input_error_of(rf, parts) == (name, "field_repeated")


@pytest.mark.parametrize("name", ["owner", "user", "asset", "crop", "File"])
def test_a_text_field_outside_the_list_is_unknown_without_naming_it(rf, name):
    parts = [text(name, "1"), upload()]

    assert input_error_of(rf, parts) == ("non_field", "field_unknown")


def test_a_file_in_a_field_that_is_not_file_is_unknown(rf):
    parts = [*crop_fields(), upload(name="photo")]

    assert input_error_of(rf, parts) == ("non_field", "field_unknown")


def test_two_files_are_too_many(rf):
    parts = [*crop_fields(), upload(), upload()]

    assert input_error_of(rf, parts) == ("file", "file_too_many")


def test_three_files_are_too_many(rf):
    parts = [*crop_fields(), upload(), upload(), upload()]

    assert input_error_of(rf, parts) == ("file", "file_too_many")


def test_a_form_without_a_file_requires_one(rf):
    assert input_error_of(rf, crop_fields()) == ("file", "file_required")


def test_a_file_with_an_empty_name_counts_as_no_file(rf):
    parts = [*crop_fields(), upload(filename="")]

    assert input_error_of(rf, parts) == ("file", "file_required")


def test_a_plain_text_field_called_file_counts_as_no_file(rf):
    parts = [*crop_fields(), text("file", "hello")]

    assert input_error_of(rf, parts) == ("file", "file_required")


def test_a_text_field_called_file_repeated_is_still_no_file(rf):
    parts = [*crop_fields(), text("file", "a"), text("file", "b")]

    assert input_error_of(rf, parts) == ("file", "file_required")


# Con varios errores a la vez manda el primero de la lista, esté donde esté el fichero

UNKNOWN = ("non_field", "field_unknown")
REPEATED = ("crop_left", "field_repeated")
TOO_MANY = ("file", "file_too_many")
TOO_LARGE = ("file", "file_too_large")


def too_large_file(**options):
    return upload(bytes(MAX_FILE_BYTES + 1), **options)


def repeated_crop():
    return [text("crop_left", "1"), text("crop_left", "1")]


# Cada caso se fabrica al usarlo: los ficheros grandes no viven en el módulo
ORDER_CASES = {
    "unknown over repeated": (
        lambda: [text("owner", "1"), *repeated_crop(), upload()],
        UNKNOWN,
    ),
    "unknown over too many": (
        lambda: [text("owner", "1"), upload(), upload()],
        UNKNOWN,
    ),
    "unknown over too large": (lambda: [text("owner", "1"), too_large_file()], UNKNOWN),
    "unknown over no file": (lambda: [text("owner", "1"), *crop_fields()], UNKNOWN),
    "repeated over too many": (
        lambda: [*repeated_crop(), upload(), upload()],
        REPEATED,
    ),
    "repeated over too large": (lambda: [*repeated_crop(), too_large_file()], REPEATED),
    "repeated over no file": (lambda: repeated_crop(), REPEATED),
    "too many over too large": (lambda: [too_large_file(), upload()], TOO_MANY),
    "too many with a second file too large": (
        lambda: [upload(), too_large_file()],
        TOO_MANY,
    ),
    "too large over no file": (lambda: [too_large_file()], TOO_LARGE),
    "a file in another field over too many": (
        lambda: [upload(), upload(name="photo")],
        UNKNOWN,
    ),
    "a file in another field after a file too large": (
        lambda: [too_large_file(), upload(name="photo")],
        UNKNOWN,
    ),
    # Los campos que vienen después de un fichero rechazado también se leen
    "unknown after a file too large": (
        lambda: [too_large_file(), text("owner", "1")],
        UNKNOWN,
    ),
    "repeated after a file too large": (
        lambda: [too_large_file(), *repeated_crop()],
        REPEATED,
    ),
    "unknown after a second file": (
        lambda: [upload(), upload(), text("owner", "1")],
        UNKNOWN,
    ),
    "repeated after a second file": (
        lambda: [upload(), upload(), *repeated_crop()],
        REPEATED,
    ),
    "unknown after a file too large and a second file": (
        lambda: [too_large_file(), upload(), text("owner", "1")],
        UNKNOWN,
    ),
    "repeated after a file too large and a second file": (
        lambda: [too_large_file(), upload(), *repeated_crop()],
        REPEATED,
    ),
    "unknown after a second file too large": (
        lambda: [upload(), too_large_file(), text("owner", "1")],
        UNKNOWN,
    ),
}


@pytest.mark.parametrize("case", ORDER_CASES)
def test_with_several_errors_the_first_in_the_list_wins(rf, case):
    parts, expected = ORDER_CASES[case]

    assert input_error_of(rf, parts()) == expected


# Bytes que no son UTF-8


def test_invalid_utf8_in_a_text_field_name_drops_that_part(rf):
    # Django no puede leer la cabecera de esa parte y la ignora
    form = read(rf, [text(b"crop_\xff", "1"), *crop_fields(), upload()])

    assert form.fields == CROP


def test_invalid_utf8_in_the_value_of_a_crop_field_comes_back_replaced(rf):
    form = read(rf, [text("crop_left", b"\xff\xfe"), upload()])

    assert form.fields == {"crop_left": "\ufffd\ufffd"}


def test_invalid_utf8_in_the_file_name_drops_the_file(rf):
    parts = [*crop_fields(), upload(filename=b"a\xff.jpg")]

    assert input_error_of(rf, parts) == ("file", "file_required")


def test_invalid_utf8_in_the_name_of_the_file_field_drops_the_file(rf):
    parts = [*crop_fields(), upload(name=b"fi\xffle")]

    assert input_error_of(rf, parts) == ("file", "file_required")


# Cuerpo que no es un formulario multipart


def test_a_json_body_is_an_invalid_request(rf):
    assert invalid_request(rf, [upload()], content_type="application/json") == (
        "invalid_request"
    )


@pytest.mark.parametrize(
    "content_type",
    [
        "application/x-www-form-urlencoded",
        "multipart/mixed; boundary=testboundary",
        "text/plain",
        "multipart/form-data",
        "multipart/form-data; boundary=",
    ],
)
def test_a_content_type_that_is_not_a_multipart_form_is_invalid(rf, content_type):
    assert invalid_request(rf, [upload()], content_type=content_type) == (
        "invalid_request"
    )


def test_more_than_1000_text_fields_are_an_invalid_request(rf):
    parts = [text(f"field{index}", "v") for index in range(1001)]

    assert invalid_request(rf, parts) == "invalid_request"


def test_more_than_1000_text_fields_after_a_complete_file_are_an_invalid_request(rf):
    parts = [upload(), *(text(f"field{index}", "v") for index in range(1001))]

    assert invalid_request(rf, parts) == "invalid_request"


def test_more_than_2_5_mib_of_text_is_an_invalid_request(rf):
    parts = [text("crop_left", "7" * 2_621_441), upload()]

    assert invalid_request(rf, parts) == "invalid_request"


def test_a_part_header_that_is_too_large_is_an_invalid_request(rf):
    parts = [text("a" * 70_000, "v"), upload()]

    assert invalid_request(rf, parts) == "invalid_request"


def test_a_request_that_cannot_be_read_does_not_report_a_field_error(rf):
    parts = [text("owner", "1"), *(text(f"field{i}", "v") for i in range(1001))]

    assert invalid_request(rf, parts) == "invalid_request"


# El nombre original no se conserva ni sale en un error


def test_the_original_name_is_not_kept_in_the_form(rf):
    form = read(rf, [*crop_fields(), upload()])

    assert SENTINEL_NAME not in repr(form)
    assert SENTINEL_NAME not in repr(vars(form))
    assert getattr(form.file, "name", None) is None


ERROR_CASES = [
    pytest.param([upload(), upload()], id="too-many"),
    pytest.param([upload(bytes(MAX_FILE_BYTES + 1))], id="too-large"),
    pytest.param([upload(name="photo")], id="unknown-file-field"),
    pytest.param([text("owner", "1"), upload()], id="unknown-text-field"),
    pytest.param([text("crop_left", "1"), text("crop_left", "1"), upload()], id="rep"),
]


@pytest.mark.parametrize("parts", ERROR_CASES)
def test_no_error_repeats_the_original_name(rf, parts):
    with pytest.raises(PhotoInputError) as caught:
        read(rf, parts)

    assert caught.value.args == ()
    assert SENTINEL_NAME not in repr(caught.value)
    assert SENTINEL_NAME not in str(caught.value)
    assert SENTINEL_NAME not in repr(vars(caught.value))
