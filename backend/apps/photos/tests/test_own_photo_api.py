import uuid

import pytest
from django.contrib.gis.geos import Point
from django.core.files.storage import FileSystemStorage
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext
from PIL import Image
from rest_framework.test import APIRequestFactory, force_authenticate
from rest_framework.throttling import UserRateThrottle

from apps.assets.models import Asset, AssetStatus
from apps.assets.tests.conftest import (
    SENTINEL_LATITUDE,
    SENTINEL_LONGITUDE,
    coordinate_forms,
)
from apps.core.csrf import CsrfEnforcedMixin, SessionAfterCsrfAuthentication
from apps.photos.storage import file_names
from apps.photos.tests.conftest import TOKEN
from apps.photos.tests.images import encode
from apps.photos.views import OwnAssetPhotoView, OwnPhotoThrottle
from apps.users.models import User

pytestmark = pytest.mark.django_db

URL = "/api/v1/me/assets/{}/photos/{}/{}/"
KEY = "ab" * 16
CLOCK_START = 1_000_000.0
NOT_FOUND = {"code": "not_found"}
FORBIDDEN = {"code": "forbidden"}
NOT_AUTHENTICATED = {"code": "not_authenticated"}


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
    monkeypatch.setattr(OwnPhotoThrottle, "timer", staticmethod(fake))
    return fake


@pytest.fixture
def stored(asset, make_photo, storage_root):
    # Una foto de un bien en pausa con sus dos ficheros reales en el almacén de prueba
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


def comparable(response):
    return (
        response.status_code,
        response.content,
        dict(response.headers),
        response.cookies.output(),
    )


def activate(asset):
    Asset.objects.filter(pk=asset.pk).update(status=AssetStatus.ACTIVE)


def assert_rejected(response, status_code, body):
    assert response.status_code == status_code
    assert response.json() == body
    assert "no-store" in directives(response)


# Lo que se devuelve


@pytest.mark.parametrize("size", ["large", "thumb"])
@pytest.mark.parametrize("status", [AssetStatus.PAUSED, AssetStatus.ACTIVE])
def test_the_owner_gets_the_stored_bytes_as_webp_of_a_paused_or_active_asset(
    owner_client, asset, stored, status, size
):
    Asset.objects.filter(pk=asset.pk).update(status=status)

    response = fetch(owner_client, asset.public_id, stored["photo"].public_id, size)

    assert response.status_code == 200
    assert response.content == stored[size]
    assert response["Content-Type"] == "image/webp"
    assert response["Content-Length"] == str(len(stored[size]))


def test_the_photo_is_never_stored_and_varies_by_cookie(owner_client, asset, stored):
    response = fetch(owner_client, asset.public_id, stored["photo"].public_id)

    assert response["Cache-Control"] == "no-store"
    assert "Cookie" in [part.strip() for part in response["Vary"].split(",")]
    assert not response.cookies


def test_the_view_itself_declares_vary_cookie_without_the_session_middleware(
    owner, asset, stored
):
    # El middleware de sesión añadiría la cabecera al leer la sesión: aquí no actúa
    request = APIRequestFactory().get(
        URL.format(asset.public_id, stored["photo"].public_id, "large")
    )
    force_authenticate(request, user=owner)

    response = OwnAssetPhotoView.as_view()(
        request,
        asset_id=str(asset.public_id),
        photo_id=str(stored["photo"].public_id),
        size="large",
    )

    assert response.status_code == 200
    assert "Cookie" in [part.strip() for part in response["Vary"].split(",")]


def test_no_header_carries_the_storage_key_or_a_filename(owner_client, asset, stored):
    response = fetch(owner_client, asset.public_id, stored["photo"].public_id)

    assert KEY not in str(dict(response.headers))
    assert "Content-Disposition" not in response.headers
    assert response["X-Content-Type-Options"] == "nosniff"


def test_head_has_the_headers_of_get_and_no_body(owner_client, asset, stored):
    url = URL.format(asset.public_id, stored["photo"].public_id, "large")
    get = owner_client.get(url)

    head = owner_client.head(url)

    assert head.status_code == 200
    assert head.content == b""
    assert head["Cache-Control"] == get["Cache-Control"]
    assert head["Vary"] == get["Vary"]
    assert head["Content-Type"] == "image/webp"


# Quién no puede leerla


def test_the_anonymous_gets_401_with_or_without_a_csrf_token_and_without_queries(
    asset, stored, django_assert_num_queries
):
    with_token = Client(enforce_csrf_checks=True)
    with_token.cookies["csrftoken"] = TOKEN

    for client in (Client(enforce_csrf_checks=True), with_token):
        with django_assert_num_queries(0):
            response = fetch(client, asset.public_id, stored["photo"].public_id)

        assert_rejected(response, 401, NOT_AUTHENTICATED)
        assert response["WWW-Authenticate"] == "Session"
        assert not response.cookies


def test_a_deactivated_account_with_an_open_session_is_rejected_like_the_anonymous(
    owner, owner_client, asset, stored
):
    anonymous = fetch(Client(), asset.public_id, stored["photo"].public_id)
    User.objects.filter(pk=owner.pk).update(is_active=False)

    response = fetch(owner_client, asset.public_id, stored["photo"].public_id)

    assert_rejected(response, 401, NOT_AUTHENTICATED)
    assert response.content == anonymous.content
    assert response["WWW-Authenticate"] == "Session"


@pytest.mark.parametrize("size", ["large", "thumb"])
def test_another_accounts_visible_asset_is_403(
    stranger_client, asset, stored, active_asset, size
):
    response = fetch(stranger_client, asset.public_id, stored["photo"].public_id, size)

    assert_rejected(response, 403, FORBIDDEN)
    assert not response.content.startswith(b"RIFF")


def test_another_accounts_paused_asset_is_the_same_404_as_an_unknown_one_byte_by_byte(
    stranger_client, asset, stored
):
    assert asset.status == AssetStatus.PAUSED
    baseline = fetch(stranger_client, uuid.uuid4(), uuid.uuid4())

    response = fetch(stranger_client, asset.public_id, stored["photo"].public_id)

    assert_rejected(response, 404, NOT_FOUND)
    assert comparable(response) == comparable(baseline)


def test_another_accounts_photo_of_a_visible_asset_never_reaches_the_bytes(
    stranger_client, asset, stored, active_asset
):
    response = fetch(stranger_client, asset.public_id, stored["photo"].public_id)

    assert response.status_code == 403
    assert response.content != stored["large"]


def test_a_stranger_with_an_asset_of_their_own_cannot_read_the_owners_photo(
    stranger, stranger_client, stranger_asset, asset, stored
):
    response = fetch(
        stranger_client, stranger_asset.public_id, stored["photo"].public_id
    )

    assert_rejected(response, 404, NOT_FOUND)


# Lo que no existe


def test_an_unknown_photo_and_an_unknown_asset_are_the_same_404(
    owner_client, asset, stored
):
    baseline = fetch(owner_client, uuid.uuid4(), uuid.uuid4())

    unknown_photo = fetch(owner_client, asset.public_id, uuid.uuid4())
    unknown_asset = fetch(owner_client, uuid.uuid4(), stored["photo"].public_id)

    assert_rejected(unknown_photo, 404, NOT_FOUND)
    assert comparable(unknown_photo) == comparable(baseline)
    assert comparable(unknown_asset) == comparable(baseline)


def test_a_photo_of_another_asset_of_the_same_owner_is_404(
    owner_client, asset, stored, make_asset, make_photo, storage_root
):
    other = make_asset(title="Martillo")
    elsewhere = make_photo(asset_id=other.pk, storage_key="ef" * 16)
    # Con sus ficheros: si el filtro por bien faltase, la respuesta sería un 200
    for name in file_names("ef" * 16):
        (storage_root / name).write_bytes(stored["large"])
    baseline = fetch(owner_client, uuid.uuid4(), uuid.uuid4())

    response = fetch(owner_client, asset.public_id, elsewhere.public_id)

    assert_rejected(response, 404, NOT_FOUND)
    assert comparable(response) == comparable(baseline)


def test_a_missing_file_is_a_404_and_the_log_has_no_path(
    owner_client, asset, stored, storage_root, caplog
):
    for name in file_names(KEY):
        (storage_root / name).unlink()

    with caplog.at_level("INFO", logger="apps.photos"):
        response = fetch(owner_client, asset.public_id, stored["photo"].public_id)

    assert_rejected(response, 404, NOT_FOUND)
    assert str(storage_root) not in caplog.text
    assert KEY not in caplog.text


@pytest.mark.parametrize("error", [PermissionError, IsADirectoryError, OSError])
def test_an_unreadable_file_is_a_503_and_the_log_has_only_the_class(
    owner_client, asset, stored, storage_root, caplog, monkeypatch, error
):
    def broken_open(self, name, mode="rb"):
        # Sin errno: con uno, OSError se convertiría solo en PermissionError
        raise error(f"denied {storage_root / name}")

    monkeypatch.setattr(FileSystemStorage, "open", broken_open)

    with caplog.at_level("INFO", logger="apps.photos"):
        response = fetch(owner_client, asset.public_id, stored["photo"].public_id)

    assert_rejected(response, 503, {"code": "service_busy"})
    assert not response.cookies
    assert str(storage_root) not in caplog.text
    assert KEY not in caplog.text


# Entrada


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
def test_a_malformed_identifier_or_size_is_a_400_before_any_access_query(
    owner_client, asset, stored, asset_ref, photo_ref, size, field
):
    asset_ref = asset_ref.format(asset=asset.public_id)
    photo_ref = photo_ref.format(photo=stored["photo"].public_id)

    with CaptureQueriesContext(connection) as captured:
        response = fetch(owner_client, asset_ref, photo_ref, size)

    assert_rejected(
        response,
        400,
        {"code": "invalid_parameters", "params": {field: f"{field}_invalid"}},
    )
    touched = [
        query["sql"]
        for query in captured
        if "assets_asset" in query["sql"] or "photos_photo" in query["sql"]
    ]
    assert touched == []


def test_a_malformed_request_of_the_anonymous_is_401_and_not_400(asset, stored):
    response = fetch(Client(), "mine", stored["photo"].public_id, "huge")

    assert_rejected(response, 401, NOT_AUTHENTICATED)


# Métodos


@pytest.mark.parametrize("method", ["post", "put", "patch", "delete", "options"])
def test_every_other_method_is_405_after_authenticating(
    owner_client, asset, stored, method
):
    response = getattr(owner_client, method)(
        URL.format(asset.public_id, stored["photo"].public_id, "large")
    )

    assert_rejected(response, 405, {"code": "method_not_allowed"})
    assert response["Allow"] == "GET, HEAD"


@pytest.mark.parametrize("method", ["post", "put", "patch", "delete"])
def test_the_anonymous_gets_401_with_any_other_method_before_a_405(
    asset, stored, method
):
    response = getattr(Client(), method)(
        URL.format(asset.public_id, stored["photo"].public_id, "large")
    )

    assert_rejected(response, 401, NOT_AUTHENTICATED)


# Límite de peticiones


def test_the_view_declares_its_own_throttle_authentication_and_methods():
    assert OwnAssetPhotoView.throttle_classes == [OwnPhotoThrottle]
    assert issubclass(OwnPhotoThrottle, UserRateThrottle)
    assert OwnPhotoThrottle.rate == "300/min"
    assert OwnPhotoThrottle.scope == "own_photos"
    assert OwnAssetPhotoView.http_method_names == ["get", "head"]
    assert OwnAssetPhotoView.limits_request_body is True
    assert issubclass(OwnAssetPhotoView, CsrfEnforcedMixin)
    assert OwnAssetPhotoView.csrf_before_authentication is True
    assert OwnAssetPhotoView.authentication_classes == [SessionAfterCsrfAuthentication]


def test_the_301st_request_in_a_minute_is_429_and_each_account_counts_apart(
    owner_client, stranger_client, clock
):
    nobody = (uuid.uuid4(), uuid.uuid4())
    for _ in range(300):
        assert fetch(owner_client, *nobody).status_code == 404

    response = fetch(owner_client, *nobody)

    assert response.status_code == 429
    body = response.json()
    assert body["code"] == "throttled"
    assert response["Retry-After"] == str(body["retry_after"])
    assert "no-store" in directives(response)
    assert fetch(stranger_client, *nobody).status_code == 404
    clock.advance(61)
    assert fetch(owner_client, *nobody).status_code == 404


def test_the_rejections_of_the_anonymous_do_not_count(owner_client, clock):
    nobody = (uuid.uuid4(), uuid.uuid4())
    for _ in range(301):
        assert fetch(Client(), *nobody).status_code == 401

    assert fetch(owner_client, *nobody).status_code == 404


def test_the_limit_of_the_public_photos_is_not_shared(owner_client, clock):
    nobody = (uuid.uuid4(), uuid.uuid4())
    for _ in range(301):
        fetch(owner_client, *nobody)

    response = Client().get(
        f"/api/v1/public/assets/{nobody[0]}/photos/{nobody[1]}/large/"
    )

    assert response.status_code == 404


# Fuga


def test_no_form_of_the_coordinates_reaches_any_answer_of_the_view(
    owner_client, stranger_client, asset, stored, active_asset
):
    exact = (SENTINEL_LONGITUDE, SENTINEL_LATITUDE)
    Asset.objects.filter(pk=asset.pk).update(
        exact_location=Point(*exact, srid=4326),
        public_location=Point(exact[0] + 0.004, exact[1] + 0.003, srid=4326),
    )
    answers = [
        fetch(stranger_client, asset.public_id, stored["photo"].public_id),
        fetch(Client(), asset.public_id, stored["photo"].public_id),
        fetch(owner_client, asset.public_id, uuid.uuid4()),
        fetch(owner_client, "mine", uuid.uuid4()),
        fetch(owner_client, asset.public_id, stored["photo"].public_id),
    ]

    for response in answers:
        text = response.content.decode("latin-1") + str(dict(response.headers))
        for form in coordinate_forms(*exact):
            assert form not in text
