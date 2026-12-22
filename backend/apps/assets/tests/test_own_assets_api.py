import json
from datetime import timedelta
from decimal import Decimal

import pytest
from django.conf import settings
from django.contrib.gis.geos import Point
from django.contrib.sessions.models import Session
from django.core.management import call_command
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext
from rest_framework.throttling import UserRateThrottle

from apps.assets.models import Asset
from apps.assets.tests.conftest import (
    NOW,
    SENTINEL_LATITUDE,
    SENTINEL_LONGITUDE,
    coordinate_forms,
)
from apps.assets.views import OWN_LIST_LIMIT, PUBLIC_LIST_LIMIT, OwnAssetListThrottle
from apps.users.models import User

pytestmark = pytest.mark.django_db

URL = "/api/v1/me/assets/"
NOT_AUTHENTICATED = {"code": "not_authenticated"}
ASSET_KEYS = {
    "public_id",
    "title",
    "category_slug",
    "category_name",
    "price",
    "currency",
    "price_unit",
    "status",
    "photos",
    "location_is_municipality_center",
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
    monkeypatch.setattr(OwnAssetListThrottle, "timer", staticmethod(fake))
    return fake


@pytest.fixture
def stranger(db):
    return User.objects.create(email="stranger@correo.es")


@pytest.fixture
def staff(db):
    return User.objects.create(email="staff@correo.es", is_staff=True)


@pytest.fixture
def superuser(db):
    return User.objects.create(email="root@correo.es", is_staff=True, is_superuser=True)


@pytest.fixture
def save_asset(make_asset):
    def build(**overrides):
        asset = make_asset(**overrides)
        asset.save()
        return asset

    return build


def logged_in(user):
    client = Client()
    client.force_login(user)
    return client


def session_key(client):
    return client.cookies[settings.SESSION_COOKIE_NAME].value


def assert_rejected_as_anonymous(response):
    assert response.status_code == 401
    assert response.json() == NOT_AUTHENTICATED
    assert response["WWW-Authenticate"] == "Session"
    assert response["Cache-Control"] == "no-store"
    assert not response.cookies


# Permisos


def test_the_anonymous_gets_401_without_data_cookies_or_asset_queries(
    owner, save_asset
):
    save_asset(status="active")

    with CaptureQueriesContext(connection) as captured:
        response = Client().get(URL)

    assert_rejected_as_anonymous(response)
    assert not [query for query in captured if "assets_asset" in query["sql"]]


@pytest.mark.parametrize("method", ["post", "put", "patch", "delete"])
def test_the_anonymous_gets_401_with_any_method_before_a_405(method):
    response = getattr(Client(), method)(URL)

    assert_rejected_as_anonymous(response)


def test_an_anonymous_session_with_data_is_left_untouched(owner, save_asset):
    save_asset(status="active")
    client = Client()
    stored = client.session
    stored["note"] = "dato"
    stored.save()
    key = client.cookies[settings.SESSION_COOKIE_NAME].value
    before = Session.objects.get(session_key=key)

    response = client.get(URL)

    assert_rejected_as_anonymous(response)
    after = Session.objects.get(session_key=key)
    assert (after.session_data, after.expire_date) == (
        before.session_data,
        before.expire_date,
    )


def test_a_deactivated_account_with_an_open_session_is_rejected_like_the_anonymous(
    owner, save_asset
):
    save_asset(status="active")
    client = logged_in(owner)
    key = session_key(client)
    anonymous = Client().get(URL)
    owner.is_active = False
    owner.save()

    response = client.get(URL)

    assert_rejected_as_anonymous(response)
    assert (response.status_code, response.content) == (
        anonymous.status_code,
        anonymous.content,
    )
    assert Session.objects.filter(session_key=key).exists()


def test_another_accounts_active_and_paused_assets_never_appear(
    owner, stranger, save_asset
):
    mine_active = save_asset(title="Mi taladro", status="active")
    mine_paused = save_asset(title="Mi sierra", status="paused")
    theirs_active = save_asset(owner=stranger, title="Ajeno activo", status="active")
    theirs_paused = save_asset(owner=stranger, title="Ajeno pausado", status="paused")

    mine = logged_in(owner).get(URL).json()
    theirs = logged_in(stranger).get(URL).json()

    assert {item["public_id"] for item in mine["results"]} == {
        str(mine_active.public_id),
        str(mine_paused.public_id),
    }
    assert {item["public_id"] for item in theirs["results"]} == {
        str(theirs_active.public_id),
        str(theirs_paused.public_id),
    }


def test_a_foreign_owner_in_the_query_changes_nothing(owner, stranger, save_asset):
    mine = save_asset(title="Mi taladro", status="active")
    save_asset(owner=stranger, title="Ajeno", status="active")

    response = logged_in(owner).get(
        URL, {"owner": stranger.pk, "user": stranger.pk, "owner_id": stranger.pk}
    )

    assert response.status_code == 200
    assert [item["public_id"] for item in response.json()["results"]] == [
        str(mine.public_id)
    ]


@pytest.mark.parametrize("role", ["staff", "superuser"])
def test_staff_and_superusers_see_only_their_own_assets(
    role, owner, staff, superuser, save_asset
):
    save_asset(owner=owner, title="De la cuenta de siempre", status="active")
    member = {"staff": staff, "superuser": superuser}[role]
    own = save_asset(owner=member, title="Propio", status="paused")

    response = logged_in(member).get(URL)

    assert [item["public_id"] for item in response.json()["results"]] == [
        str(own.public_id)
    ]


# Contenido


def test_the_list_gives_each_asset_with_exactly_the_planned_keys(
    owner, category, save_asset
):
    asset = save_asset(
        title="Taladro", price=Decimal("12.3"), price_unit="week", status="active"
    )

    response = logged_in(owner).get(URL)

    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"results", "incomplete"}
    assert body["incomplete"] is False
    assert body["results"] == [
        {
            "public_id": str(asset.public_id),
            "title": "Taladro",
            "category_slug": category.slug,
            "category_name": category.name,
            "price": "12.30",
            "currency": "EUR",
            "price_unit": "week",
            "status": "active",
            "photos": [],
            "location_is_municipality_center": False,
        }
    ]
    assert set(body["results"][0]) == ASSET_KEYS


def test_an_account_without_assets_gets_an_empty_complete_list(stranger, save_asset):
    save_asset(status="active")

    response = logged_in(stranger).get(URL)

    assert response.status_code == 200
    assert response.json() == {"results": [], "incomplete": False}


def test_no_form_of_the_coordinates_reaches_the_body(owner, save_asset):
    exact = (SENTINEL_LONGITUDE, SENTINEL_LATITUDE)
    public = (SENTINEL_LONGITUDE + 0.004, SENTINEL_LATITUDE + 0.003)
    save_asset(
        exact_location=Point(*exact, srid=4326),
        public_location=Point(*public, srid=4326),
        status="active",
    )

    body = logged_in(owner).get(URL).content.decode()

    for longitude, latitude in (exact, public):
        for form in coordinate_forms(longitude, latitude):
            assert form not in body


def test_the_newest_asset_comes_first(owner, save_asset):
    older = save_asset(title="Antiguo", created_at=NOW)
    newer = save_asset(title="Reciente", created_at=NOW + timedelta(days=1))

    results = logged_in(owner).get(URL).json()["results"]

    assert [item["public_id"] for item in results] == [
        str(newer.public_id),
        str(older.public_id),
    ]


def test_the_list_costs_no_more_than_four_queries(
    owner, category, ski_category, save_asset, django_assert_max_num_queries
):
    for index in range(5):
        save_asset(title=f"Bien {index}", category=(category, ski_category)[index % 2])
    client = logged_in(owner)

    # La sesión, la cuenta, la lista y las fotos: sin consultas por cada bien
    with django_assert_max_num_queries(4):
        assert client.get(URL).status_code == 200


# Tope


def test_the_limit_is_the_one_of_the_public_list():
    assert OWN_LIST_LIMIT == PUBLIC_LIST_LIMIT == 200


def test_201_assets_give_200_and_incomplete(owner, make_asset):
    Asset.objects.bulk_create(
        [
            make_asset(title=f"Bien {index}", created_at=NOW + timedelta(minutes=index))
            for index in range(OWN_LIST_LIMIT + 1)
        ]
    )

    body = logged_in(owner).get(URL).json()

    assert len(body["results"]) == OWN_LIST_LIMIT
    assert body["incomplete"] is True
    assert body["results"][0]["title"] == f"Bien {OWN_LIST_LIMIT}"
    assert "Bien 0" not in {item["title"] for item in body["results"]}


def test_exactly_200_assets_are_a_complete_list(owner, make_asset):
    Asset.objects.bulk_create(
        [
            make_asset(title=f"Bien {index}", created_at=NOW + timedelta(minutes=index))
            for index in range(OWN_LIST_LIMIT)
        ]
    )

    body = logged_in(owner).get(URL).json()

    assert len(body["results"]) == OWN_LIST_LIMIT
    assert body["incomplete"] is False


# Cabeceras y métodos


def test_the_list_is_never_stored_and_varies_by_cookie(owner, save_asset):
    save_asset(status="active")

    response = logged_in(owner).get(URL)

    assert response["Cache-Control"] == "no-store"
    assert "Cookie" in [part.strip() for part in response["Vary"].split(",")]
    assert not response.cookies


def test_head_has_the_headers_of_get_and_no_body(owner, save_asset):
    save_asset(status="active")
    client = logged_in(owner)

    get = client.get(URL)
    head = client.head(URL)

    assert head.status_code == 200
    assert head.content == b""
    assert head["Cache-Control"] == get["Cache-Control"]
    assert head["Vary"] == get["Vary"]


@pytest.mark.parametrize("method", ["post", "put", "patch", "delete"])
def test_a_method_that_writes_is_405_for_an_account_with_session(owner, method):
    response = getattr(logged_in(owner), method)(URL)

    assert response.status_code == 405
    assert response.json() == {"code": "method_not_allowed"}
    assert response["Cache-Control"] == "no-store"
    assert response["Allow"] == "GET, HEAD"


# Límite de peticiones


def test_the_throttle_is_a_user_rate_throttle_with_its_own_scope_and_rate():
    assert issubclass(OwnAssetListThrottle, UserRateThrottle)
    assert OwnAssetListThrottle.rate == "60/min"
    assert OwnAssetListThrottle.scope == "own_assets"


def test_the_61st_request_in_a_minute_is_429(owner, clock):
    client = logged_in(owner)
    for _ in range(60):
        assert client.get(URL).status_code == 200

    response = client.get(URL)

    assert response.status_code == 429
    body = response.json()
    assert body["code"] == "throttled"
    assert body["retry_after"] >= 1
    assert response["Retry-After"] == str(body["retry_after"])
    assert response["Cache-Control"] == "no-store"
    clock.advance(61)
    assert client.get(URL).status_code == 200


def test_each_account_has_its_own_counter(owner, stranger, clock):
    client = logged_in(owner)
    for _ in range(61):
        client.get(URL)

    assert logged_in(stranger).get(URL).status_code == 200


def test_the_rejections_of_the_anonymous_do_not_count(owner, clock):
    for _ in range(61):
        assert Client().get(URL).status_code == 401

    assert logged_in(owner).get(URL).status_code == 200


# Contrato


@pytest.fixture
def spec(tmp_path):
    destination = tmp_path / "openapi.json"
    call_command(
        "spectacular",
        "--validate",
        "--fail-on-warn",
        "--format",
        "openapi-json",
        "--lang",
        "en",
        "--file",
        str(destination),
    )
    return json.loads(destination.read_text())


def test_the_contract_publishes_the_route_and_the_ten_required_fields(spec):
    operation = spec["paths"][URL]["get"]
    schemas = spec["components"]["schemas"]

    assert operation["operationId"] == "listOwnAssets"
    assert operation["security"] == [{"cookieAuth": []}]
    assert set(operation["responses"]) == {"200", "401", "405", "429"}
    assert set(spec["paths"][URL]) == {"get"}
    assert set(schemas["OwnAsset"]["properties"]) == ASSET_KEYS
    assert set(schemas["OwnAsset"]["required"]) == ASSET_KEYS
    assert set(schemas["OwnAssetList"]["properties"]) == {"results", "incomplete"}


def test_the_status_is_published_as_text_without_an_enum(spec):
    status = spec["components"]["schemas"]["OwnAsset"]["properties"]["status"]

    assert status["type"] == "string"
    assert "enum" not in status and "$ref" not in status
