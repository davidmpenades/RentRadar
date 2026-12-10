import uuid
from datetime import timedelta
from decimal import Decimal

import pytest
from django.contrib.gis.geos import Point
from django.test import Client

from apps.assets.tests.conftest import NOW, coordinate_forms
from apps.assets.views import PublicAssetDetailThrottle, PublicAssetDetailView
from apps.photos.models import Photo
from apps.users.models import User

pytestmark = pytest.mark.django_db

URL = "/api/v1/public/assets/{}/"
EXACT = (40.4168456, -3.7038123)
PUBLIC = (40.4157, -3.7052)
ROOT_KEYS = {
    "title",
    "category_slug",
    "category_name",
    "description",
    "price",
    "currency",
    "price_unit",
    "privacy_radius",
    "photos",
}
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
    # staticmethod: una función normal recibiría la instancia como primer argumento
    monkeypatch.setattr(PublicAssetDetailThrottle, "timer", staticmethod(fake))
    return fake


@pytest.fixture
def member(db):
    return User.objects.create(email="member@correo.es")


@pytest.fixture
def listed(make_asset):
    asset = make_asset(
        status="active",
        title="Piscina con césped",
        description="Piscina de 8 por 4\ncon zona de césped",
        price=Decimal("25.5"),
        price_unit="hour",
        privacy_radius=2000,
        exact_location=Point(EXACT[1], EXACT[0], srid=4326),
        public_location=Point(PUBLIC[1], PUBLIC[0], srid=4326),
    )
    asset.save()
    return asset


def add_photos(asset, count):
    return [
        Photo.objects.create(
            asset=asset,
            storage_key=uuid.uuid4().hex,
            width=1600,
            height=1200,
            created_at=NOW + timedelta(seconds=index),
        )
        for index in range(count)
    ]


def fetch(client, asset_ref, **extra):
    return client.get(URL.format(asset_ref), **extra)


def directives(response):
    return {
        part.strip() for part in response.headers.get("Cache-Control", "").split(",")
    }


# --- Contenido ------------------------------------------------------------------


def test_an_active_asset_returns_exactly_the_planned_keys_with_its_values(
    client, listed, category
):
    response = fetch(client, listed.public_id)

    assert response.status_code == 200
    body = response.json()
    assert set(body) == ROOT_KEYS
    assert body == {
        "title": "Piscina con césped",
        "category_slug": category.slug,
        "category_name": category.name,
        "description": "Piscina de 8 por 4\ncon zona de césped",
        "price": "25.50",
        "currency": "EUR",
        "price_unit": "hour",
        "privacy_radius": 2000,
        "photos": [],
    }


def test_the_photos_come_in_upload_order_with_three_keys_each(client, listed):
    photos = add_photos(listed, 3)

    body = fetch(client, listed.public_id).json()

    assert [photo["public_id"] for photo in body["photos"]] == [
        str(photo.public_id) for photo in photos
    ]
    assert all(
        set(photo) == {"public_id", "width", "height"} for photo in body["photos"]
    )
    assert body["photos"][0] == {
        "public_id": str(photos[0].public_id),
        "width": 1600,
        "height": 1200,
    }


def test_the_body_never_carries_a_location_the_owner_or_an_internal_id(
    client, listed, owner
):
    add_photos(listed, 2)

    text = fetch(client, listed.public_id).content.decode()

    for form in coordinate_forms(EXACT[1], EXACT[0]) + coordinate_forms(
        PUBLIC[1], PUBLIC[0]
    ):
        assert form not in text
    assert owner.email not in text
    assert str(listed.public_id) not in text
    assert "paused" not in text and '"active"' not in text


def test_the_detail_costs_two_queries_with_ten_photos(
    client, listed, django_assert_max_num_queries
):
    add_photos(listed, 10)

    with django_assert_max_num_queries(2):
        response = fetch(client, listed.public_id)

    assert len(response.json()["photos"]) == 10


# --- Quién ve qué ----------------------------------------------------------------


def logged_in(user):
    client = Client()
    client.force_login(user)
    return client


@pytest.mark.parametrize("who", ["anonymous", "member", "owner"])
def test_every_kind_of_visitor_receives_the_same_answer(
    client, listed, owner, member, who
):
    add_photos(listed, 2)
    baseline = fetch(client, listed.public_id)
    visitor = {
        "anonymous": client,
        "member": logged_in(member),
        "owner": logged_in(owner),
    }[who]

    response = fetch(visitor, listed.public_id)

    assert response.status_code == 200
    assert response.content == baseline.content
    assert dict(response.headers) == dict(baseline.headers)


@pytest.fixture
def not_visible(make_asset, owner):
    paused = make_asset(status="paused", title="Pausado")
    paused.save()
    deactivated_owner = User.objects.create(email="gone@correo.es", is_active=False)
    orphan = make_asset(
        status="active", title="Sin propietario", owner=deactivated_owner
    )
    orphan.save()
    return {
        "paused": paused.public_id,
        "inactive-owner": orphan.public_id,
        "unknown": uuid.uuid4(),
    }


@pytest.mark.parametrize("who", ["anonymous", "member", "owner"])
@pytest.mark.parametrize("case", ["paused", "inactive-owner", "unknown"])
def test_a_not_visible_asset_is_the_same_404_for_everyone_the_owner_included(
    client, owner, member, not_visible, who, case
):
    visitor = {
        "anonymous": client,
        "member": logged_in(member),
        "owner": logged_in(owner),
    }[who]
    baseline = fetch(client, not_visible["unknown"])

    response = fetch(visitor, not_visible[case])

    assert response.status_code == 404
    assert response.json() == {"code": "not_found"}
    assert response.content == baseline.content
    assert dict(response.headers) == dict(baseline.headers)
    assert "no-store" in directives(response)


# --- Entrada ---------------------------------------------------------------------


@pytest.mark.parametrize(
    "ref",
    [
        "MINE",
        "mine",
        "{"
        + "a" * 8
        + "-"
        + "a" * 4
        + "-"
        + "a" * 4
        + "-"
        + "a" * 4
        + "-"
        + "a" * 12
        + "}",
        "a" * 32,
        "A" * 8 + "-" + "A" * 4 + "-" + "A" * 4 + "-" + "A" * 4 + "-" + "A" * 12,
        "a" * 37,
        "1" * 36,
    ],
)
def test_a_malformed_identifier_is_a_400_without_queries(
    client, ref, django_assert_num_queries
):
    with django_assert_num_queries(0):
        response = fetch(client, ref)

    assert response.status_code == 400
    assert response.json() == {
        "code": "invalid_parameters",
        "params": {"asset_id": "asset_id_invalid"},
    }
    assert "no-store" in directives(response)


@pytest.mark.parametrize("method", ["post", "put", "patch", "delete", "options"])
def test_every_other_method_is_405(client, listed, method):
    response = getattr(client, method)(URL.format(listed.public_id))

    assert response.status_code == 405
    assert response.json() == {"code": "method_not_allowed"}
    assert response["Allow"] == "GET, HEAD"
    assert "no-store" in directives(response)


def test_query_parameters_are_ignored(client, listed):
    plain = fetch(client, listed.public_id)

    with_query = client.get(URL.format(listed.public_id), {"owner": "1", "x": "y"})

    assert with_query.content == plain.content


def test_head_has_the_same_headers_as_get_and_no_body(client, listed):
    get = fetch(client, listed.public_id)

    head = client.head(URL.format(listed.public_id))

    assert head.status_code == 200
    assert head.content == b""
    assert head["Cache-Control"] == get["Cache-Control"]


# --- Caché y cookies -------------------------------------------------------------


def test_the_success_response_is_public_for_60_seconds_and_has_no_cookies(
    client, listed
):
    response = fetch(client, listed.public_id)

    assert directives(response) == {"public", "max-age=60"}
    assert response["Vary"] == "Accept-Encoding"
    assert "Set-Cookie" not in response.headers
    assert not response.cookies


# --- Límite ----------------------------------------------------------------------


def test_the_view_declares_its_own_authentication_permissions_and_methods():
    assert PublicAssetDetailView.authentication_classes == []
    assert PublicAssetDetailView.throttle_classes == [PublicAssetDetailThrottle]
    assert PublicAssetDetailView.http_method_names == ["get", "head"]


def test_the_61st_request_in_a_minute_is_throttled_without_querying(
    client, listed, clock, django_assert_num_queries
):
    for _ in range(60):
        assert fetch(client, listed.public_id).status_code == 200

    with django_assert_num_queries(0):
        response = fetch(client, listed.public_id)

    assert response.status_code == 429
    body = response.json()
    assert body["code"] == "throttled"
    assert response["Retry-After"] == str(body["retry_after"])
    assert "no-store" in directives(response)


def test_malformed_requests_count_for_the_limit(client, clock):
    for _ in range(60):
        assert fetch(client, "mine").status_code == 400

    assert fetch(client, "mine").status_code == 429


def test_the_limit_is_released_after_the_window(client, listed, clock):
    for _ in range(61):
        fetch(client, listed.public_id)
    clock.advance(61)

    assert fetch(client, listed.public_id).status_code == 200


def test_another_address_has_its_own_counter(client, listed, clock):
    for _ in range(61):
        fetch(client, listed.public_id)

    other = fetch(client, listed.public_id, REMOTE_ADDR="10.9.9.9")

    assert other.status_code == 200


def test_the_detail_limit_is_60_a_minute():
    assert PublicAssetDetailThrottle.rate == "60/min"
