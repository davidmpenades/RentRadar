import importlib
import secrets
from datetime import timedelta
from urllib.parse import urlencode

import pytest
from django.core.files.base import ContentFile
from django.core.files.storage import FileSystemStorage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from django.utils import timezone
from PIL import Image

from apps.assets.models import Asset, AssetStatus
from apps.assets.services import create_asset
from apps.assets.tests.conftest import NOW
from apps.categories.models import Category
from apps.photos.models import Photo, PhotoUploadWindow
from apps.photos.storage import file_names, photo_storage
from apps.photos.tests.images import encode, quadrants
from apps.users.models import User


@pytest.fixture
def owner(db):
    return User.objects.create(email="owner@correo.es")


@pytest.fixture
def stranger(db):
    return User.objects.create(email="stranger@correo.es")


@pytest.fixture
def make_asset(owner):
    # Un bien creado por el servicio de alta, para colgarle fotos
    def build(title="Taladro"):
        return create_asset(
            now=NOW,
            owner_id=owner.pk,
            category_id=Category.objects.get(slug="pool").pk,
            title=title,
            description="Taladro de percusion en buen estado",
            price="12.34",
            price_unit="day",
            latitude=40.4168,
            longitude=-3.7038,
        )

    return build


@pytest.fixture
def asset(make_asset):
    return make_asset()


@pytest.fixture
def make_photo(asset):
    def build(**overrides):
        fields = {
            "asset_id": asset.pk,
            "storage_key": secrets.token_hex(16),
            "width": 1600,
            "height": 1200,
            "created_at": NOW,
        }
        return Photo.objects.create(**{**fields, **overrides})

    return build


# Fixtures de la subida por la API (T7b)

TOKEN = "a1B2c3D4" * 4
SENTINEL_NAME = "sentinel-name-7f3a.jpg"
CROP = {"crop_left": "0", "crop_top": "0", "crop_width": "400", "crop_height": "300"}


@pytest.fixture
def storage_root(tmp_path, settings):
    # Las fotos de cada test van a su propia carpeta, nunca al volumen real
    root = tmp_path / "photos"
    root.mkdir()
    settings.PHOTO_STORAGE_ROOT = root
    return root


@pytest.fixture
def stored_names(storage_root):
    return lambda: sorted(
        path.name for path in storage_root.rglob("*") if path.is_file()
    )


@pytest.fixture
def client_of():
    # Cliente que exige CSRF, con la cookie ya puesta y, si se pide, con sesión
    def build(user=None):
        client = Client(enforce_csrf_checks=True)
        if user is not None:
            client.force_login(user)
        client.cookies["csrftoken"] = TOKEN
        return client

    return build


@pytest.fixture
def owner_client(owner, client_of):
    return client_of(owner)


@pytest.fixture
def stranger_client(stranger, client_of):
    return client_of(stranger)


@pytest.fixture
def active_asset(asset):
    Asset.objects.filter(pk=asset.pk).update(status=AssetStatus.ACTIVE)
    asset.refresh_from_db()
    return asset


@pytest.fixture
def jpeg():
    return encode(Image.new("RGB", (800, 600), (200, 30, 30)), "JPEG")


@pytest.fixture
def padded_png():
    # Un PNG válido con bytes de relleno tras su final: Pillow los ignora
    def build(total_bytes):
        data = encode(Image.new("RGB", (800, 600), (30, 30, 200)), "PNG")
        assert len(data) <= total_bytes
        return data + bytes(total_bytes - len(data))

    return build


@pytest.fixture
def post_photo(jpeg):
    # fields: lo que se cambia del formulario; None quita el campo
    def post(client, asset_ref, fields=None, *, token=TOKEN, **extra):
        data = {**CROP, "file": SimpleUploadedFile(SENTINEL_NAME, jpeg, "image/jpeg")}
        for name, value in (fields or {}).items():
            if value is None:
                data.pop(name, None)
            else:
                data[name] = value
        headers = {} if token is None else {"X-CSRFToken": token}
        return client.post(
            f"/api/v1/assets/{asset_ref}/photos/", data=data, headers=headers, **extra
        )

    return post


def upload_file(content, name=SENTINEL_NAME):
    return SimpleUploadedFile(name, content, "application/octet-stream")


@pytest.fixture
def watch(monkeypatch):
    # Sustituye un nombre por un envoltorio que apunta las llamadas y llama al original
    def install(path):
        module_path, name = path.rsplit(".", 1)
        module = importlib.import_module(module_path)
        original = getattr(module, name)
        calls = []

        def wrapper(*args, **kwargs):
            calls.append((args, kwargs))
            return original(*args, **kwargs)

        monkeypatch.setattr(module, name, wrapper)
        return calls

    return install


class Clock:
    def __init__(self):
        self.now = NOW

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += timedelta(seconds=seconds)


@pytest.fixture
def clock(monkeypatch):
    clock = Clock()
    monkeypatch.setattr(timezone, "now", clock)
    return clock


@pytest.fixture
def decode_slots(monkeypatch):
    # El guardián del módulo de la vista, cambiado por uno que se puede llenar a mano
    def install(slots=2):
        from apps.photos.services import DecodeSlots

        instance = DecodeSlots(slots)
        monkeypatch.setattr("apps.photos.views.DECODE_SLOTS", instance)
        return instance

    return install


@pytest.fixture
def stranger_asset(stranger):
    # Un bien de otra cuenta, para comprobar que sus límites no se mezclan
    return create_asset(
        now=NOW,
        owner_id=stranger.pk,
        category_id=Category.objects.get(slug="pool").pk,
        title="Martillo",
        description="Martillo de carpintero en buen estado",
        price="5.00",
        price_unit="day",
        latitude=40.4168,
        longitude=-3.7038,
    )


class FailingStorage(FileSystemStorage):
    # Falla con un mensaje que lleva la ruta y el nombre: no deben salir de la API
    def __init__(self, *args, fail_on, **kwargs):
        super().__init__(*args, **kwargs)
        self.fail_on = fail_on

    def save(self, name, content, max_length=None):
        if self.fail_on(name):
            raise OSError(f"disk failure at {self.location}/{name} for {SENTINEL_NAME}")
        return super().save(name, content, max_length)


@pytest.fixture
def failing_storage(monkeypatch, storage_root):
    # state["fail"] se puede apagar para comprobar que el reintento funciona
    def install(fail_on=lambda name: True):
        state = {"fail": True}
        storage = FailingStorage(
            location=storage_root,
            fail_on=lambda name: state["fail"] and fail_on(name),
        )
        monkeypatch.setattr("apps.photos.views.photo_storage", lambda: storage)
        return state

    return install


@pytest.fixture
def window_of(owner):
    # Deja la ventana horaria de una cuenta en un estado conocido
    def set_up(count, *, start=NOW, user=None):
        return PhotoUploadWindow.objects.update_or_create(
            user=user or owner, defaults={"window_start": start, "count": count}
        )[0]

    return set_up


# Fixtures de la vista previa (T8a)


@pytest.fixture
def bmp():
    # Más de 2,5 MiB y con el lado largo por encima de 1024 px
    return encode(quadrants((1200, 900)), "BMP")


@pytest.fixture
def post_preview(bmp):
    # size: None sin parámetro, un valor o una lista (parámetro repetido)
    def post(client, asset_ref, fields=None, *, size=None, token=TOKEN, **extra):
        data = {"file": SimpleUploadedFile(SENTINEL_NAME, bmp, "image/bmp")}
        for name, value in (fields or {}).items():
            if value is None:
                data.pop(name, None)
            else:
                data[name] = value
        query = "" if size is None else "?" + urlencode({"size": size}, doseq=True)
        headers = {} if token is None else {"X-CSRFToken": token}
        return client.post(
            f"/api/v1/assets/{asset_ref}/photo-preview/{query}",
            data=data,
            headers=headers,
            **extra,
        )

    return post


# Fixtures del borrado (T8b)


@pytest.fixture
def make_stored_photo(make_photo, storage_root):
    # Una foto con sus dos ficheros en el almacenamiento de prueba
    def build(**overrides):
        photo = make_photo(**overrides)
        storage = photo_storage()
        for name in file_names(photo.storage_key):
            storage.save(name, ContentFile(b"stored " + name.encode()))
        return photo

    return build


@pytest.fixture
def delete_photo():
    def delete(client, asset_ref, photo_ref, *, token=TOKEN, **extra):
        headers = {} if token is None else {"X-CSRFToken": token}
        return client.delete(
            f"/api/v1/assets/{asset_ref}/photos/{photo_ref}/",
            headers=headers,
            **extra,
        )

    return delete


class FailingDeleteStorage(FileSystemStorage):
    # Falla al borrar con un mensaje que lleva la ruta y el nombre: no deben salir
    def __init__(self, *args, fail_on, **kwargs):
        super().__init__(*args, **kwargs)
        self.fail_on = fail_on

    def delete(self, name):
        if self.fail_on(name):
            raise OSError(f"disk failure at {self.location}/{name} for {SENTINEL_NAME}")
        super().delete(name)


@pytest.fixture
def failing_delete_storage(monkeypatch, storage_root):
    def install(fail_on=lambda name: True):
        storage = FailingDeleteStorage(location=storage_root, fail_on=fail_on)
        monkeypatch.setattr("apps.photos.views.photo_storage", lambda: storage)

    return install
