import ast
from io import StringIO
from pathlib import Path

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from PIL import Image

from apps.assets.demo import DEMO_ASSETS, DEMO_EMAIL, DEMO_PHOTOS
from apps.assets.models import Asset
from apps.assets.selectors import asset_ids_by_title
from apps.assets.tests.test_demo_command import REFUSED_ENVIRONMENTS, set_environment
from apps.photos import services
from apps.photos.imaging import RenderedPhoto
from apps.photos.management.commands import add_demo_photos as command_module
from apps.photos.models import Photo, PhotoUploadWindow
from apps.photos.selectors import photos_of_visible_asset
from apps.photos.storage import file_names, photo_storage
from apps.photos.tests.images import encode
from apps.photos.upload import MAX_FILE_BYTES

pytestmark = pytest.mark.django_db

COMMAND = "add_demo_photos"
POOL, BARBECUE = (title for title, _ in DEMO_PHOTOS)
ENVIRONMENT_MESSAGE = (
    "El comando de fotos de demostración solo se ejecuta en development o test."
)
FOLDER_MESSAGE = "La carpeta de fotos no existe."
ASSETS_MESSAGE = (
    "No existen los bienes de demostración; ejecuta antes create_demo_assets."
)
COLORS = {
    "piscina-1.jpg": (230, 30, 30),
    "piscina-2.jpg": (30, 200, 30),
    "piscina-3.jpg": (30, 30, 230),
    "piscina-4.jpg": (240, 220, 30),
    "barbacoa-2.jpg": (120, 30, 200),
    "barbacoa-3.jpg": (30, 200, 200),
}
VERTICAL = "piscina-3.jpg"


def make_folder(root, *, skip=(), broken=()):
    folder = root / "fotos"
    folder.mkdir()
    for name, color in COLORS.items():
        if name in skip:
            continue
        if name in broken:
            (folder / name).write_bytes(b"no soy una imagen")
            continue
        size = (600, 800) if name == VERTICAL else (800, 600)
        (folder / name).write_bytes(encode(Image.new("RGB", size, color), "JPEG"))
    return folder


@pytest.fixture
def folder(tmp_path):
    return make_folder(tmp_path)


@pytest.fixture
def demo_assets(storage_root):
    call_command("create_demo_assets", stdout=StringIO())


@pytest.fixture
def run(settings, storage_root):
    settings.ENVIRONMENT = "test"

    def execute(path):
        out = StringIO()
        call_command(COMMAND, str(path), stdout=out, stderr=StringIO())
        return out.getvalue()

    return execute


def asset_id(title):
    return asset_ids_by_title(owner_email=DEMO_EMAIL, titles=[title])[title]


def stored_files(storage_root):
    return sorted(path.name for path in Path(storage_root).rglob("*") if path.is_file())


def center_color(storage_root, photo_public_id, size="thumb"):
    key = Photo.objects.get(public_id=photo_public_id).storage_key
    name = file_names(key)[0 if size == "large" else 1]
    with Image.open(Path(storage_root) / name) as image:
        rgb = image.convert("RGB")
        return rgb.getpixel((rgb.width // 2, rgb.height // 2)), rgb


def near(first, second, tolerance=14):
    return all(abs(a - b) <= tolerance for a, b in zip(first, second, strict=True))


# --- Entorno ---


@pytest.mark.parametrize("environment", REFUSED_ENVIRONMENTS)
def test_the_command_refuses_other_environments_with_no_query_and_no_file(
    settings,
    storage_root,
    demo_assets,
    folder,
    django_assert_num_queries,
    environment,
):
    set_environment(settings, environment)
    out = StringIO()

    with django_assert_num_queries(0), pytest.raises(CommandError) as raised:
        call_command(COMMAND, str(folder), stdout=out, stderr=StringIO())

    assert str(raised.value) == ENVIRONMENT_MESSAGE
    assert out.getvalue() == ""
    assert stored_files(storage_root) == []
    assert not Photo.objects.exists()


@pytest.mark.parametrize("environment", ["development", "test"])
def test_the_command_runs_in_development_and_in_test(
    settings, storage_root, demo_assets, folder, environment
):
    settings.ENVIRONMENT = environment

    call_command(COMMAND, str(folder), stdout=StringIO())

    assert Photo.objects.count() == 6


# --- Entradas que no valen: nada se escribe ---


def assert_nothing_written(storage_root):
    assert not Photo.objects.exists()
    assert stored_files(storage_root) == []


def test_a_missing_folder_is_refused(run, storage_root, demo_assets, tmp_path):
    with pytest.raises(CommandError) as raised:
        run(tmp_path / "no-existe")

    assert str(raised.value) == FOLDER_MESSAGE
    assert_nothing_written(storage_root)


def test_a_folder_that_is_a_file_is_refused(run, storage_root, demo_assets, tmp_path):
    path = tmp_path / "fichero"
    path.write_bytes(b"x")

    with pytest.raises(CommandError) as raised:
        run(path)

    assert str(raised.value) == FOLDER_MESSAGE
    assert_nothing_written(storage_root)


@pytest.mark.parametrize("name", list(COLORS))
def test_a_missing_file_is_named_from_the_list_and_nothing_is_written(
    run, storage_root, demo_assets, tmp_path, name
):
    path = make_folder(tmp_path, skip=(name,))

    with pytest.raises(CommandError) as raised:
        run(path)

    assert str(raised.value) == f"Falta la foto {name}."
    assert_nothing_written(storage_root)


def test_a_directory_in_place_of_a_file_counts_as_missing(
    run, storage_root, demo_assets, tmp_path
):
    path = make_folder(tmp_path, skip=("barbacoa-3.jpg",))
    (path / "barbacoa-3.jpg").mkdir()

    with pytest.raises(CommandError) as raised:
        run(path)

    assert str(raised.value) == "Falta la foto barbacoa-3.jpg."
    assert_nothing_written(storage_root)


@pytest.mark.parametrize("name", ["piscina-1.jpg", "barbacoa-3.jpg"])
def test_a_file_that_is_not_an_image_is_refused_before_anything_is_written(
    run, storage_root, demo_assets, tmp_path, name
):
    path = make_folder(tmp_path, broken=(name,))

    with pytest.raises(CommandError) as raised:
        run(path)

    assert str(raised.value) == f"La foto {name} no es válida."
    assert_nothing_written(storage_root)


def test_without_memory_to_process_a_photo_nothing_is_written(
    run, storage_root, demo_assets, folder, monkeypatch
):
    def out_of_memory(*args, **kwargs):
        raise MemoryError

    monkeypatch.setattr("apps.photos.services.render_photo", out_of_memory)

    with pytest.raises(CommandError) as raised:
        run(folder)

    assert str(raised.value) == "Sin memoria para procesar la foto piscina-1.jpg."
    assert_nothing_written(storage_root)


def test_a_file_over_15_mib_is_refused(run, storage_root, demo_assets, tmp_path):
    path = make_folder(tmp_path)
    big = path / "piscina-2.jpg"
    with big.open("r+b") as handle:
        handle.truncate(MAX_FILE_BYTES + 1)

    with pytest.raises(CommandError) as raised:
        run(path)

    assert str(raised.value) == "La foto piscina-2.jpg no es válida."
    assert_nothing_written(storage_root)


def test_a_file_of_exactly_15_mib_is_not_refused_for_its_size(
    run, storage_root, demo_assets, tmp_path
):
    path = make_folder(tmp_path)
    jpeg = (path / "piscina-2.jpg").read_bytes()
    (path / "piscina-2.jpg").write_bytes(jpeg + bytes(MAX_FILE_BYTES - len(jpeg)))

    run(path)

    assert Photo.objects.count() == 6


def test_a_database_without_the_demo_assets_is_refused_and_writes_no_file(
    run, storage_root, folder
):
    with pytest.raises(CommandError) as raised:
        run(folder)

    assert str(raised.value) == ASSETS_MESSAGE
    assert_nothing_written(storage_root)


def test_only_one_demo_asset_missing_is_refused_too(
    run, storage_root, demo_assets, folder
):
    Asset.objects.filter(title=BARBECUE).delete()

    with pytest.raises(CommandError) as raised:
        run(folder)

    assert str(raised.value) == ASSETS_MESSAGE
    assert_nothing_written(storage_root)


# --- Éxito ---


def test_the_first_run_gives_four_photos_to_the_pool_and_two_to_the_barbecue(
    run, storage_root, demo_assets, folder
):
    output = run(folder)

    assert output == (
        f"{POOL}: tenía 0 fotos; se han añadido 4.\n"
        f"{BARBECUE}: tenía 0 fotos; se han añadido 2.\n"
    )
    assert Photo.objects.filter(asset_id=asset_id(POOL)).count() == 4
    assert Photo.objects.filter(asset_id=asset_id(BARBECUE)).count() == 2
    assert Photo.objects.count() == 6
    assert len(stored_files(storage_root)) == 12


def test_the_photos_follow_the_order_of_the_file_names(
    run, storage_root, demo_assets, folder
):
    run(folder)

    for title, names in DEMO_PHOTOS:
        public_id = Asset.objects.get(pk=asset_id(title)).public_id
        photos = list(photos_of_visible_asset(asset_public_id=public_id))
        assert len(photos) == len(names)
        for photo, name in zip(photos, names, strict=True):
            color, _ = center_color(storage_root, photo["public_id"])
            assert near(color, COLORS[name]), name


def test_no_other_asset_receives_photos(run, storage_root, demo_assets, folder):
    run(folder)

    others = Photo.objects.exclude(asset_id__in=[asset_id(POOL), asset_id(BARBECUE)])
    assert others.count() == 0
    assert len(DEMO_ASSETS) > 2


def test_the_vertical_photo_is_centred_on_a_four_by_three_canvas_with_white_bars(
    run, storage_root, demo_assets, folder
):
    run(folder)

    third = Photo.objects.filter(asset_id=asset_id(POOL)).order_by("created_at")[2]
    color, image = center_color(storage_root, third.public_id)
    assert near(color, COLORS[VERTICAL])
    assert (third.width, third.height) == (1067, 800)
    assert near(image.getpixel((3, image.height // 2)), (255, 255, 255))
    assert near(image.getpixel((image.width - 4, image.height // 2)), (255, 255, 255))


def test_the_stored_files_are_webp_without_metadata_and_inside_the_limits(
    run, storage_root, demo_assets, folder
):
    run(folder)

    assert all(name.endswith(".webp") for name in stored_files(storage_root))
    for path in Path(storage_root).rglob("*.webp"):
        with Image.open(path) as image:
            assert image.format == "WEBP"
            assert not image.info.get("exif")
            assert not image.info.get("icc_profile")
            assert max(image.size) <= 1600
    for photo in Photo.objects.all():
        assert photo.width <= 1600 and photo.height <= 1200


def test_a_second_run_changes_nothing_and_says_how_many_each_had(
    run, storage_root, demo_assets, folder
):
    run(folder)
    before = (
        set(Photo.objects.values_list("pk", flat=True)),
        stored_files(storage_root),
    )

    output = run(folder)

    assert output == (
        f"{POOL}: tenía 4 fotos; no se ha tocado.\n"
        f"{BARBECUE}: tenía 2 fotos; no se ha tocado.\n"
    )
    assert (
        set(Photo.objects.values_list("pk", flat=True)),
        stored_files(storage_root),
    ) == before


def test_an_asset_with_photos_is_left_alone_and_the_other_one_gets_its_own(
    run, storage_root, demo_assets, folder
):
    Photo.objects.create(
        asset_id=asset_id(BARBECUE),
        storage_key="f" * 32,
        width=1600,
        height=1200,
        created_at=Asset.objects.get(pk=asset_id(BARBECUE)).created_at,
    )

    output = run(folder)

    assert output == (
        f"{POOL}: tenía 0 fotos; se han añadido 4.\n"
        f"{BARBECUE}: tenía 1 foto; no se ha tocado.\n"
    )
    assert Photo.objects.filter(asset_id=asset_id(BARBECUE)).count() == 1
    assert len(stored_files(storage_root)) == 8


def test_the_demo_owner_upload_window_is_untouched(
    run, storage_root, demo_assets, folder
):
    assert not PhotoUploadWindow.objects.exists()

    run(folder)

    assert not PhotoUploadWindow.objects.exists()


def test_the_time_comes_from_a_method_and_orders_the_photos(
    run, storage_root, demo_assets, folder, monkeypatch
):
    from datetime import UTC, datetime

    moment = datetime(2026, 5, 1, 10, 0, tzinfo=UTC)
    monkeypatch.setattr(command_module.Command, "current_time", lambda self: moment)

    run(folder)

    stamps = list(
        Photo.objects.filter(asset_id=asset_id(POOL))
        .order_by("created_at")
        .values_list("created_at", flat=True)
    )
    assert [stamp.microsecond for stamp in stamps] == [0, 1, 2, 3]
    assert {stamp.replace(microsecond=0) for stamp in stamps} == {moment}


# --- Los datos y las reglas ---


def test_the_list_of_demo_photos_is_sorted_and_points_at_active_demo_assets():
    titles = {demo.title: demo for demo in DEMO_ASSETS}
    for title, names in DEMO_PHOTOS:
        assert names == tuple(sorted(names))
        assert titles[title].active
    assert [title for title, _ in DEMO_PHOTOS] == [
        "Piscina con zona de césped",
        "Barbacoa de obra con mesa",
    ]
    assert sum(len(names) for _, names in DEMO_PHOTOS) == 6


def test_the_asset_lookup_returns_only_the_titles_of_that_owner(demo_assets):
    found = asset_ids_by_title(owner_email=DEMO_EMAIL, titles=[POOL, "No existe"])
    assert set(found) == {POOL}
    assert asset_ids_by_title(owner_email="otro@example.com", titles=[POOL]) == {}


# --- El servicio ---


def rendered(color=(10, 20, 30)):
    large = encode(Image.new("RGB", (1600, 1200), color), "WEBP")
    thumb = encode(Image.new("RGB", (400, 300), color), "WEBP")
    return RenderedPhoto(large=large, thumbnail=thumb, width=1600, height=1200)


def test_the_service_discards_its_files_when_the_asset_already_has_photos(
    storage_root, demo_assets
):
    from datetime import UTC, datetime

    target = asset_id(POOL)
    Photo.objects.create(
        asset_id=target,
        storage_key="e" * 32,
        width=1600,
        height=1200,
        created_at=datetime(2026, 1, 1, tzinfo=UTC),
    )

    added = services.add_photos_if_none(
        asset_id=target,
        rendered=[rendered(), rendered()],
        now=datetime(2026, 5, 1, tzinfo=UTC),
        storage=photo_storage(),
    )

    assert added is False
    assert stored_files(storage_root) == []
    assert Photo.objects.filter(asset_id=target).count() == 1


def test_the_service_keeps_no_file_when_the_insert_fails(storage_root, demo_assets):
    with pytest.raises(TypeError):
        services.add_photos_if_none(
            asset_id=asset_id(POOL),
            rendered=[rendered()],
            now="no es una fecha",
            storage=photo_storage(),
        )

    assert stored_files(storage_root) == []
    assert not Photo.objects.exists()


def test_the_command_reads_its_environment_before_anything_else():
    source = Path(command_module.__file__).read_text()
    handle = next(
        node
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.FunctionDef) and node.name == "handle"
    )
    first = handle.body[0]
    assert "ENVIRONMENT" in ast.unparse(first)
