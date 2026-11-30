import tempfile

import pytest
from django.core.files.uploadhandler import (
    MemoryFileUploadHandler,
    TemporaryFileUploadHandler,
)
from django.http.multipartparser import MultiPartParser

from apps.core.api import ApiError
from apps.photos.errors import PhotoInputError
from apps.photos.upload import SinglePhotoUploadHandler, read_photo_form

BOUNDARY = "testboundary"
CROP_FIELDS = ("crop_left", "crop_top", "crop_width", "crop_height")
MAX_FILE_BYTES = 15_728_640
# Lo que Django da por tamaño de memoria: pasado el cuerpo de esta medida, a disco
DJANGO_MEMORY_LIMIT = 2_621_440
FRAGMENT = b"ORIGINAL-FILE-SENTINEL-0123456789-abcdefghijklmnopqrstuvwxyz-ABCDEFG"[:64]


def original_of(size):
    return (FRAGMENT * (size // len(FRAGMENT) + 1))[:size]


def body_of(parts):
    chunks = []
    for name, filename, payload in parts:
        disposition = f'form-data; name="{name}"'
        if filename is not None:
            disposition += f'; filename="{filename}"'
        chunks.append(
            f"--{BOUNDARY}\r\nContent-Disposition: {disposition}\r\n\r\n".encode()
            + payload
            + b"\r\n"
        )
    return b"".join(chunks) + f"--{BOUNDARY}--\r\n".encode()


def request_of(rf, parts, content_type=f"multipart/form-data; boundary={BOUNDARY}"):
    return rf.generic("POST", "/upload/", body_of(parts), content_type=content_type)


def file_part(size, filename="foto-secreta.jpg", name="file"):
    return (name, filename, original_of(size))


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


def holding_the_original(folder):
    return [path for path in files_in(folder) if FRAGMENT in path.read_bytes()]


def parse_with_django_defaults(request):
    handlers = [MemoryFileUploadHandler(request), TemporaryFileUploadHandler(request)]
    return MultiPartParser(request.META, request, handlers, "utf-8").parse()


# Control: lo que hace Django si no se le cambian los manejadores


def test_the_default_handlers_write_a_large_file_to_disk_with_its_extension(
    rf, scratch
):
    request = request_of(rf, [file_part(3_000_000)])

    _, files = parse_with_django_defaults(request)
    try:
        assert [path.name.endswith(".upload.jpg") for path in files_in(scratch)] == [
            True
        ]
        assert len(holding_the_original(scratch)) == 1
    finally:
        files["file"].close()
    assert files_in(scratch) == []


def test_the_default_handlers_keep_a_small_file_in_memory(rf, scratch):
    request = request_of(rf, [file_part(2_000_000)])

    _, files = parse_with_django_defaults(request)
    try:
        assert files_in(scratch) == []
    finally:
        files["file"].close()


def test_the_default_handlers_decide_by_the_whole_body_and_not_by_the_file(rf, scratch):
    # Un fichero de justo 2,5 MiB más las cabeceras del cuerpo ya pasa del umbral
    request = request_of(rf, [file_part(DJANGO_MEMORY_LIMIT)])

    _, files = parse_with_django_defaults(request)
    try:
        assert len(files_in(scratch)) == 1
    finally:
        files["file"].close()


# La lectura de las fotos


def test_a_large_file_never_touches_the_disk_while_it_is_read(rf, scratch, monkeypatch):
    seen = []
    original = SinglePhotoUploadHandler.receive_data_chunk

    def watching(self, raw_data, start):
        seen.append(files_in(scratch))
        return original(self, raw_data, start)

    monkeypatch.setattr(SinglePhotoUploadHandler, "receive_data_chunk", watching)
    request = request_of(rf, [file_part(3_000_000)])

    read_photo_form(request, field_names=CROP_FIELDS)

    assert seen
    assert all(listing == [] for listing in seen)


def test_a_large_file_leaves_nothing_on_disk_while_the_form_is_alive(rf, scratch):
    request = request_of(rf, [file_part(3_000_000)])

    form = read_photo_form(request, field_names=CROP_FIELDS)

    assert files_in(scratch) == []
    assert form.file.getvalue() == original_of(3_000_000)


def test_a_file_of_exactly_2_5_mib_stays_in_memory(rf, scratch):
    request = request_of(rf, [file_part(DJANGO_MEMORY_LIMIT)])

    form = read_photo_form(request, field_names=CROP_FIELDS)

    assert files_in(scratch) == []
    assert form.size == DJANGO_MEMORY_LIMIT


def test_a_small_file_leaves_nothing_on_disk(rf, scratch):
    request = request_of(rf, [file_part(50_000)])

    form = read_photo_form(request, field_names=CROP_FIELDS)

    assert files_in(scratch) == []
    assert form.size == 50_000


def test_the_file_keeps_its_content_but_not_its_name_in_memory(rf, scratch):
    request = request_of(rf, [file_part(3_000_000)])

    form = read_photo_form(request, field_names=CROP_FIELDS)

    assert not hasattr(form.file, "name")
    assert form.file.getvalue()[:64] == FRAGMENT


# Tampoco queda nada cuando la lectura se rechaza

REJECTED = {
    "two files": lambda: [file_part(3_000_000), file_part(3_000_000)],
    "too large": lambda: [file_part(MAX_FILE_BYTES + 1)],
    "unknown field": lambda: [file_part(3_000_000, name="photo")],
    "repeated field": lambda: [
        ("crop_left", None, b"1"),
        ("crop_left", None, b"1"),
        file_part(3_000_000),
    ],
}


@pytest.mark.parametrize("case", REJECTED)
def test_a_rejected_reading_leaves_nothing_on_disk(rf, scratch, case):
    request = request_of(rf, REJECTED[case]())

    with pytest.raises(PhotoInputError):
        read_photo_form(request, field_names=CROP_FIELDS)

    assert files_in(scratch) == []
    assert holding_the_original(scratch) == []


def test_a_body_that_is_not_multipart_leaves_nothing_on_disk(rf, scratch):
    request = request_of(rf, [file_part(3_000_000)], content_type="application/json")

    with pytest.raises(ApiError):
        read_photo_form(request, field_names=CROP_FIELDS)

    assert files_in(scratch) == []


def test_a_broken_multipart_leaves_nothing_on_disk(rf, scratch):
    request = request_of(rf, [file_part(3_000_000)], content_type="multipart/form-data")

    with pytest.raises(ApiError):
        read_photo_form(request, field_names=CROP_FIELDS)

    assert files_in(scratch) == []


def test_the_reading_does_not_use_the_handlers_of_the_settings(rf, scratch, settings):
    # Aunque la configuración pida los manejadores por defecto, no se usan
    settings.FILE_UPLOAD_HANDLERS = [
        "django.core.files.uploadhandler.MemoryFileUploadHandler",
        "django.core.files.uploadhandler.TemporaryFileUploadHandler",
    ]
    request = request_of(rf, [file_part(3_000_000)])

    read_photo_form(request, field_names=CROP_FIELDS)

    assert files_in(scratch) == []
