from pathlib import Path

import pytest
from PIL import Image

from apps.photos.models import Photo
from apps.photos.tests.conftest import upload_file
from apps.photos.tests.images import COLORS, encode, heic_with_orientation, quadrants

pytestmark = pytest.mark.django_db

FIXTURES = Path(__file__).parent / "fixtures"
WHOLE_IMAGE = {"crop_width": "800", "crop_height": "600"}


def jpeg_truncated():
    data = encode(quadrants((800, 600)), "JPEG")
    return data[: len(data) // 2]


def gif_animated():
    frames = [Image.new("RGB", (800, 600), color) for color in COLORS[:3]]
    return encode(frames[0], "GIF", save_all=True, append_images=frames[1:])


# Lo que hay entre lo que se acepta y lo que Pillow no sabe descodificar
HOSTILE = {
    "heic": lambda: heic_with_orientation(quadrants((800, 600)), 1),
    "avif": lambda: (FIXTURES / "sample.avif").read_bytes(),
    "tiff-lab": lambda: encode(Image.new("LAB", (800, 600)), "TIFF"),
    "tiff-float": lambda: encode(Image.new("F", (800, 600), 0.5), "TIFF"),
    "png-16-bit": lambda: encode(Image.new("I;16", (800, 600), 40000), "PNG"),
    "jpeg-cmyk": lambda: encode(Image.new("CMYK", (800, 600)), "JPEG"),
    "gif-animated": gif_animated,
    "jpeg-truncated": jpeg_truncated,
}
# Cada modo de color se convierte; solo el AVIF y el truncado se rechazan, con su motivo
REJECTED = {"avif": "file_format_unsupported", "jpeg-truncated": "file_corrupt"}
PREVIEWABLE = ("heic", "tiff-lab", "tiff-float")


def ref(asset):
    return str(asset.public_id)


@pytest.mark.parametrize("name", HOSTILE)
def test_a_hostile_file_is_stored_or_rejected_with_a_reason_and_never_a_500(
    owner_client, post_photo, asset, storage_root, stored_names, name
):
    data = HOSTILE[name]()

    response = post_photo(
        owner_client, ref(asset), {**WHOLE_IMAGE, "file": upload_file(data)}
    )

    if name in REJECTED:
        assert response.status_code == 400
        assert response.json() == {
            "code": "invalid_fields",
            "params": {"file": [REJECTED[name]]},
        }
        assert stored_names() == []
        assert Photo.objects.count() == 0
    else:
        assert response.status_code == 201
        assert Photo.objects.count() == 1
        assert len(stored_names()) == 2


@pytest.mark.parametrize("name", PREVIEWABLE)
def test_a_hostile_file_gives_a_preview_in_the_preview(
    owner_client, post_preview, asset, storage_root, name
):
    data = HOSTILE[name]()

    response = post_preview(owner_client, ref(asset), {"file": upload_file(data)})

    assert response.status_code == 200
    assert response["Content-Type"] == "image/jpeg"
