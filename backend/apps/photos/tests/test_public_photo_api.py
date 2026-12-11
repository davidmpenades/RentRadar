import uuid

import pytest
from django.contrib.sessions.models import Session
from django.core.files.storage import FileSystemStorage
from django.test import Client
from PIL import Image

from apps.core.tests.helpers import EACH_MALFORMED_SESSION_VALUE, raw_cookie_header
from apps.photos.models import Photo
from apps.photos.storage import file_names
from apps.photos.tests.images import encode
from apps.photos.views import PublicAssetPhotoView, PublicPhotoThrottle
from apps.users.models import User

pytestmark = pytest.mark.django_db

URL = "/api/v1/public/assets/{}/photos/{}/{}/"
KEY = "ab" * 16
CLOCK_START = 1_000_000.0


class FakeClock:
    def __init__(self):
        self.now = CLOCK_START

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds


@pytest.fixture
def clock(monkeypatch):
    fake = FakeClock()
    monkeypatch.setattr(PublicPhotoThrottle, "timer", staticmethod(fake))
    return fake


@pytest.fixture
def member(db):
    return User.objects.create(email="member@correo.es")


@pytest.fixture
def stored(active_asset, make_photo, storage_root):
    # Una foto con sus dos ficheros reales en el almacén de prueba
    large = encode(Image.new("RGB", (1600, 1200), (200, 30, 30)), "WEBP")
    thumb = encode(Image.new("RGB", (400, 300), (30, 30, 200)), "WEBP")
    photo = make_photo(storage_key=KEY)
    large_name, thumb_name = file_names(KEY)
    (storage_root / large_name).write_bytes(large)
    (storage_root / thumb_name).write_bytes(thumb)
    return {"photo": photo, "large": large, "thumb": thumb}


def fetch(client, asset, photo, size="large", **extra):
    return client.get(URL.format(asset, photo, size), **extra)


def directives(response):
    return {
        part.strip() for part in response.headers.get("Cache-Control", "").split(",")
    }


def logged_in(user):
    client = Client()
    client.force_login(user)
    return client


# --- Lo que se devuelve ------------------------------------------------------------


@pytest.mark.parametrize("size", ["large", "thumb"])
def test_each_size_returns_the_stored_bytes_as_webp(client, active_asset, stored, size):
    response = fetch(client, active_asset.public_id, stored["photo"].public_id, size)

    assert response.status_code == 200
    assert response.content == stored[size]
    assert response["Content-Type"] == "image/webp"
    assert response["Content-Length"] == str(len(stored[size]))


def test_the_photo_is_public_for_300_seconds_and_not_immutable(
    client, active_asset, stored
):
    response = fetch(client, active_asset.public_id, stored["photo"].public_id)

    assert directives(response) == {"public", "max-age=300"}
    assert "immutable" not in response["Cache-Control"]


def test_no_header_carries_the_storage_key_a_filename_or_a_cookie(
    client, active_asset, stored
):
    response = fetch(client, active_asset.public_id, stored["photo"].public_id)

    assert KEY not in str(dict(response.headers))
    assert "Content-Disposition" not in response.headers
    assert "Set-Cookie" not in response.headers
    assert response["X-Content-Type-Options"] == "nosniff"
    assert not response.cookies


def test_head_has_the_same_headers_and_no_body(client, active_asset, stored):
    get = fetch(client, active_asset.public_id, stored["photo"].public_id)

    head = client.head(
        URL.format(active_asset.public_id, stored["photo"].public_id, "large")
    )

    assert head.status_code == 200
    assert head.content == b""
    assert head["Cache-Control"] == get["Cache-Control"]


@pytest.mark.parametrize("who", ["anonymous", "member", "owner"])
def test_every_kind_of_visitor_receives_the_same_bytes_and_headers(
    client, active_asset, stored, owner, member, who
):
    baseline = fetch(client, active_asset.public_id, stored["photo"].public_id)
    visitor = {
        "anonymous": client,
        "member": logged_in(member),
        "owner": logged_in(owner),
    }[who]

    response = fetch(visitor, active_asset.public_id, stored["photo"].public_id)

    assert response.content == baseline.content
    assert dict(response.headers) == dict(baseline.headers)


def test_the_session_is_never_read(
    client, active_asset, stored, member, django_assert_max_num_queries
):
    visitor = logged_in(member)
    Session.objects.all().delete()

    with django_assert_max_num_queries(1):
        response = fetch(visitor, active_asset.public_id, stored["photo"].public_id)

    assert response.status_code == 200
    assert "Set-Cookie" not in response.headers


@EACH_MALFORMED_SESSION_VALUE
def test_a_malformed_session_cookie_changes_nothing_and_sets_no_cookie(
    client, active_asset, stored, value
):
    baseline = fetch(client, active_asset.public_id, stored["photo"].public_id)

    response = fetch(
        Client(),
        active_asset.public_id,
        stored["photo"].public_id,
        HTTP_COOKIE=raw_cookie_header(sessionid=value),
    )

    assert response.content == baseline.content
    assert dict(response.headers) == dict(baseline.headers)
    assert "Set-Cookie" not in response.headers


# --- Lo que no se ve: el mismo 404 --------------------------------------------------


@pytest.fixture
def cases(active_asset, stored, make_asset, make_photo, storage_root):
    from apps.assets.models import Asset, AssetStatus

    # Un bien pausado con una foto con sus ficheros, para que solo falte la visibilidad
    paused = make_asset(title="Pausado")
    paused_photo = make_photo(asset_id=paused.pk, storage_key="cd" * 16)
    for name in file_names("cd" * 16):
        (storage_root / name).write_bytes(stored["large"])
    # Un bien activo con otra foto: sirve para pedir la foto de uno con el id de otro
    other = make_asset(title="Otro")
    Asset.objects.filter(pk=other.pk).update(status=AssetStatus.ACTIVE)
    other.refresh_from_db()
    return {
        "paused": (paused.public_id, paused_photo.public_id),
        "unknown-photo": (active_asset.public_id, uuid.uuid4()),
        "unknown-asset": (uuid.uuid4(), stored["photo"].public_id),
        "another-assets-photo": (other.public_id, stored["photo"].public_id),
    }


@pytest.mark.parametrize("who", ["anonymous", "member", "owner"])
@pytest.mark.parametrize(
    "case", ["paused", "unknown-photo", "unknown-asset", "another-assets-photo"]
)
def test_a_photo_that_cannot_be_seen_is_the_same_404_for_everyone_the_owner_too(
    client, owner, member, cases, who, case
):
    visitor = {
        "anonymous": client,
        "member": logged_in(member),
        "owner": logged_in(owner),
    }[who]
    baseline = fetch(client, uuid.uuid4(), uuid.uuid4())

    response = fetch(visitor, *cases[case])

    assert response.status_code == 404
    assert response.json() == {"code": "not_found"}
    assert response.content == baseline.content
    assert dict(response.headers) == dict(baseline.headers)
    assert "no-store" in directives(response)


def test_a_photo_of_an_inactive_owner_is_404(client, owner, active_asset, stored):
    User.objects.filter(pk=owner.pk).update(is_active=False)

    response = fetch(client, active_asset.public_id, stored["photo"].public_id)

    assert response.status_code == 404


def test_a_missing_file_is_a_404_and_the_log_has_no_path(
    client, active_asset, stored, storage_root, caplog
):
    for name in file_names(KEY):
        (storage_root / name).unlink()

    with caplog.at_level("INFO", logger="apps.photos"):
        response = fetch(client, active_asset.public_id, stored["photo"].public_id)

    assert response.status_code == 404
    assert response.json() == {"code": "not_found"}
    assert str(storage_root) not in caplog.text
    assert KEY not in caplog.text


@pytest.mark.parametrize("error", [PermissionError, IsADirectoryError, OSError])
def test_an_unreadable_file_is_a_503_without_cookies_and_the_log_has_only_the_class(
    client, active_asset, stored, storage_root, caplog, monkeypatch, error
):
    def broken_open(self, name, mode="rb"):
        # Sin errno: con uno, OSError se convertiría solo en PermissionError
        raise error(f"denied {storage_root / name}")

    monkeypatch.setattr(FileSystemStorage, "open", broken_open)

    with caplog.at_level("INFO", logger="apps.photos"):
        response = fetch(client, active_asset.public_id, stored["photo"].public_id)

    assert response.status_code == 503
    assert response.json() == {"code": "service_busy"}
    assert "no-store" in directives(response)
    assert "Set-Cookie" not in response.headers
    assert not response.cookies
    assert error.__name__ in caplog.text
    assert str(storage_root) not in caplog.text
    assert KEY not in caplog.text


def test_the_photo_row_exists_only_for_its_own_asset(active_asset, stored):
    assert Photo.objects.filter(public_id=stored["photo"].public_id).count() == 1


# --- Entrada ---


@pytest.mark.parametrize(
    ("asset_ref", "photo_ref", "size", "field"),
    [
        ("mine", "{photo}", "large", "asset_id"),
        ("{asset}", "A" * 36, "large", "photo_id"),
        ("{asset}", "{photo}", "LARGE", "size"),
        ("{asset}", "{photo}", "medium", "size"),
        ("{asset}", "{photo}", "large.webp", "size"),
        ("{asset}", "{photo}", "original", "size"),
    ],
)
def test_a_malformed_identifier_or_size_is_a_400_without_queries(
    client,
    active_asset,
    stored,
    django_assert_num_queries,
    asset_ref,
    photo_ref,
    size,
    field,
):
    asset_ref = asset_ref.format(asset=active_asset.public_id)
    photo_ref = photo_ref.format(photo=stored["photo"].public_id)

    with django_assert_num_queries(0):
        response = fetch(client, asset_ref, photo_ref, size)

    assert response.status_code == 400
    assert response.json() == {
        "code": "invalid_parameters",
        "params": {field: f"{field}_invalid"},
    }
    assert "no-store" in directives(response)


@pytest.mark.parametrize("method", ["post", "put", "patch", "delete", "options"])
def test_every_other_method_is_405(client, active_asset, stored, method):
    response = getattr(client, method)(
        URL.format(active_asset.public_id, stored["photo"].public_id, "large")
    )

    assert response.status_code == 405
    assert response.json() == {"code": "method_not_allowed"}
    assert response["Allow"] == "GET, HEAD"


# --- Límite ---


def test_the_view_declares_its_own_authentication_methods_and_body_limit():
    assert PublicAssetPhotoView.authentication_classes == []
    assert PublicAssetPhotoView.throttle_classes == [PublicPhotoThrottle]
    assert PublicAssetPhotoView.http_method_names == ["get", "head"]
    assert PublicAssetPhotoView.limits_request_body is True


def test_the_photo_limit_is_greater_than_the_detail_limit():
    from apps.assets.views import PublicAssetDetailThrottle

    def per_minute(throttle):
        number, period = throttle.rate.split("/")
        assert period == "min"
        return int(number)

    assert per_minute(PublicPhotoThrottle) > per_minute(PublicAssetDetailThrottle)
    assert per_minute(PublicPhotoThrottle) == 600


def test_the_601st_photo_request_is_throttled_without_querying(
    client, clock, django_assert_num_queries
):
    nobody = (uuid.uuid4(), uuid.uuid4())
    for _ in range(600):
        assert fetch(client, *nobody).status_code == 404

    with django_assert_num_queries(0):
        response = fetch(client, *nobody)

    assert response.status_code == 429
    body = response.json()
    assert body["code"] == "throttled"
    assert response["Retry-After"] == str(body["retry_after"])
    assert "no-store" in directives(response)


def test_exhausting_the_detail_limit_does_not_affect_the_photos(
    client, clock, active_asset, stored
):
    for _ in range(61):
        client.get(f"/api/v1/public/assets/{active_asset.public_id}/")

    response = fetch(client, active_asset.public_id, stored["photo"].public_id)

    assert response.status_code == 200
