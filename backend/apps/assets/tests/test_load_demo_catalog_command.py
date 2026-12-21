from io import StringIO
from pathlib import Path

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from PIL import Image

from apps.assets.demo_catalog import DEMO_CATALOG, DEMO_OWNER_EMAIL
from apps.assets.models import Asset
from apps.photos.models import Photo
from apps.photos.tests.images import encode

pytestmark = pytest.mark.django_db

COMMAND = "load_demo_catalog"
PHOTO_NAMES = sorted({name for entry in DEMO_CATALOG for name in entry.photos})
FOLDER_MESSAGE = "La carpeta de fotos no existe."


@pytest.fixture
def storage_root(tmp_path, settings):
    root = tmp_path / "photos"
    root.mkdir()
    settings.PHOTO_STORAGE_ROOT = root
    return root


@pytest.fixture
def folder(tmp_path):
    path = tmp_path / "fotos"
    path.mkdir()
    for name in PHOTO_NAMES:
        (path / name).write_bytes(encode(Image.new("RGB", (800, 600), "red"), "JPEG"))
    return path


def run(*args):
    out = StringIO()
    call_command(COMMAND, *args, stdout=out, stderr=StringIO())
    return out.getvalue()


def stored_files(root):
    return sorted(p.name for p in Path(root).rglob("*") if p.is_file())


def test_it_creates_only_the_demo_account_and_its_thirty_listings(storage_root):
    run()

    users = get_user_model().objects.all()
    assert [u.email for u in users] == [DEMO_OWNER_EMAIL]
    owner = users[0]
    assert owner.is_active and not owner.is_staff and not owner.is_superuser
    assert not owner.has_usable_password()
    assert Asset.objects.count() == 30
    assert set(Asset.objects.values_list("status", flat=True)) == {"active"}
    assert set(Asset.objects.values_list("owner__email", flat=True)) == {
        DEMO_OWNER_EMAIL
    }


def test_it_is_allowed_in_production(settings, storage_root):
    settings.ENVIRONMENT = "production"

    run()

    assert Asset.objects.count() == 30


def test_a_second_run_writes_nothing(storage_root):
    run()
    ids = list(Asset.objects.order_by("pk").values_list("pk", "updated_at"))

    output = run()

    assert "ya existe" in output
    assert list(Asset.objects.order_by("pk").values_list("pk", "updated_at")) == ids
    assert get_user_model().objects.count() == 1


def test_with_a_folder_the_two_listings_get_their_photos(storage_root, folder):
    run("--photos", str(folder))

    pool = Asset.objects.get(title="Piscina con zona de césped")
    barbecue = Asset.objects.get(title="Barbacoa de bola con ruedas")
    assert Photo.objects.filter(asset=pool).count() == 1
    assert Photo.objects.filter(asset=barbecue).count() == 1
    assert Photo.objects.count() == 2
    assert len(stored_files(storage_root)) == 4


def test_the_photos_are_added_once(storage_root, folder):
    run("--photos", str(folder))
    before = stored_files(storage_root)

    run("--photos", str(folder))

    assert stored_files(storage_root) == before
    assert Photo.objects.count() == 2


def test_a_missing_photo_stops_everything_before_writing(storage_root, folder):
    (folder / PHOTO_NAMES[0]).unlink()

    with pytest.raises(CommandError, match=PHOTO_NAMES[0]):
        run("--photos", str(folder))

    assert Asset.objects.count() == 0
    assert get_user_model().objects.count() == 0
    assert stored_files(storage_root) == []


def test_a_broken_photo_stops_everything_before_writing(storage_root, folder):
    (folder / PHOTO_NAMES[-1]).write_bytes(b"no soy una imagen")

    with pytest.raises(CommandError, match=PHOTO_NAMES[-1]):
        run("--photos", str(folder))

    assert Asset.objects.count() == 0
    assert stored_files(storage_root) == []


def test_a_folder_that_does_not_exist_is_refused(storage_root, tmp_path):
    with pytest.raises(CommandError, match=FOLDER_MESSAGE):
        run("--photos", str(tmp_path / "no-existe"))

    assert Asset.objects.count() == 0


def test_without_memory_to_process_a_photo_stops_everything_before_writing(
    storage_root, folder, monkeypatch
):
    def out_of_memory(*args, **kwargs):
        raise MemoryError

    monkeypatch.setattr("apps.photos.services.render_photo", out_of_memory)

    first = next(name for entry in DEMO_CATALOG for name in entry.photos)
    with pytest.raises(CommandError) as raised:
        run("--photos", str(folder))

    assert str(raised.value) == f"Sin memoria para procesar la foto {first}."
    assert Asset.objects.count() == 0
    assert stored_files(storage_root) == []
