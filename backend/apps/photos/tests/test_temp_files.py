import tempfile
import types
import uuid

import pytest
from django.core.files.uploadhandler import (
    MemoryFileUploadHandler,
    TemporaryFileUploadHandler,
)
from django.http import HttpRequest
from django.http.multipartparser import MultiPartParser
from PIL import Image

from apps.core.api import ApiError
from apps.photos.errors import PhotoInputError
from apps.photos.tests.conftest import TOKEN, upload_file
from apps.photos.tests.images import encode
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


# La subida por la API, con ficheros de más de 2,5 MiB (T7b)

API_FILE_BYTES = 3_000_000


def large_png(size=API_FILE_BYTES):
    # Un PNG válido cuyo relleno final repite el fragmento centinela
    data = encode(Image.new("RGB", (800, 600), (30, 30, 200)), "PNG")
    return data + (FRAGMENT * (size // len(FRAGMENT) + 1))[: size - len(data)]


def ref(asset):
    return str(asset.public_id)


def nothing_of_the_original(storage_root):
    stored = [path for path in storage_root.rglob("*") if path.is_file()]
    return all(FRAGMENT not in path.read_bytes() for path in stored)


@pytest.fixture
def no_body_parsing(monkeypatch):
    # Django analiza el cuerpo con los manejadores por defecto al leer POST o FILES
    def forbidden(self):
        raise AssertionError(
            "la petición se ha analizado con los manejadores por defecto"
        )

    monkeypatch.setattr(HttpRequest, "_load_post_and_files", forbidden)


@pytest.fixture
def listing_while_rendering(monkeypatch, scratch):
    listings = []
    from apps.photos import services

    real = services.render_photo

    def render(*args, **kwargs):
        listings.append(files_in(scratch))
        return real(*args, **kwargs)

    monkeypatch.setattr(services, "render_photo", render)
    return listings


@pytest.mark.django_db
def test_a_correct_upload_of_a_large_file_writes_nothing_in_the_temp_dir(
    owner_client,
    post_photo,
    asset,
    storage_root,
    stored_names,
    scratch,
    listing_while_rendering,
    no_body_parsing,
):
    response = post_photo(owner_client, ref(asset), {"file": upload_file(large_png())})

    assert response.status_code == 201
    assert listing_while_rendering == [[]]
    assert files_in(scratch) == []
    assert len(stored_names()) == 2
    assert nothing_of_the_original(storage_root)


@pytest.mark.django_db
def test_a_file_rejected_by_its_format_leaves_nothing_anywhere(
    owner_client,
    post_photo,
    asset,
    storage_root,
    stored_names,
    scratch,
    no_body_parsing,
):
    fields = {"file": upload_file(original_of(API_FILE_BYTES))}

    response = post_photo(owner_client, ref(asset), fields)

    assert response.status_code == 400
    assert files_in(scratch) == []
    assert stored_names() == []


@pytest.mark.django_db
def test_a_file_rejected_by_its_crop_leaves_nothing_anywhere(
    owner_client,
    post_photo,
    asset,
    storage_root,
    stored_names,
    scratch,
    listing_while_rendering,
    no_body_parsing,
):
    fields = {"file": upload_file(large_png()), "crop_left": "500"}

    response = post_photo(owner_client, ref(asset), fields)

    assert response.status_code == 400
    assert listing_while_rendering == []
    assert files_in(scratch) == []
    assert stored_names() == []


@pytest.mark.django_db
def test_a_forced_failure_leaves_nothing_anywhere(
    owner_client,
    post_photo,
    asset,
    storage_root,
    stored_names,
    scratch,
    failing_storage,
    no_body_parsing,
):
    failing_storage()

    response = post_photo(owner_client, ref(asset), {"file": upload_file(large_png())})

    assert response.status_code == 500
    assert files_in(scratch) == []
    assert stored_names() == []


# Los rechazos anteriores a la lectura no tocan el cuerpo ni el disco

REJECTED_BEFORE_READING = {
    "no csrf token": (lambda env: dict(client=env.owner_client, token=None), 403),
    "a wrong csrf token": (
        lambda env: dict(client=env.owner_client, token="z9Y8x7W6" * 4),
        403,
    ),
    "the anonymous": (lambda env: dict(client=env.client_of()), 401),
    "a stranger who sees the asset": (
        lambda env: dict(client=env.stranger_client, active=True),
        403,
    ),
    "a stranger and a paused asset": (
        lambda env: dict(client=env.stranger_client),
        404,
    ),
    "a missing asset": (
        lambda env: dict(client=env.owner_client, ref=str(uuid.uuid4())),
        404,
    ),
    "a malformed id": (lambda env: dict(client=env.owner_client, ref="not-an-id"), 400),
    "ten photos already": (lambda env: dict(client=env.owner_client, photos=10), 409),
    "the hourly window used up": (
        lambda env: dict(client=env.owner_client, window=30),
        429,
    ),
}


@pytest.mark.django_db
@pytest.mark.parametrize("case", REJECTED_BEFORE_READING)
def test_a_rejection_before_reading_writes_nothing_and_never_parses_the_body(
    owner_client,
    stranger_client,
    client_of,
    post_photo,
    asset,
    storage_root,
    stored_names,
    scratch,
    no_body_parsing,
    make_photo,
    window_of,
    clock,
    case,
):
    build, expected = REJECTED_BEFORE_READING[case]
    spec = build(
        types.SimpleNamespace(
            owner_client=owner_client,
            stranger_client=stranger_client,
            client_of=client_of,
        )
    )
    if spec.get("active"):
        from apps.assets.models import Asset, AssetStatus

        Asset.objects.filter(pk=asset.pk).update(status=AssetStatus.ACTIVE)
    for _ in range(spec.get("photos", 0)):
        make_photo()
    if "window" in spec:
        window_of(spec["window"])

    response = post_photo(
        spec["client"],
        spec.get("ref", ref(asset)),
        {"file": upload_file(large_png())},
        token=spec.get("token", TOKEN),
    )

    assert response.status_code == expected
    assert files_in(scratch) == []
    assert holding_the_original(scratch) == []
    assert stored_names() == []
