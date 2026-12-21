import json
import secrets
from datetime import timedelta
from decimal import Decimal

import pytest
from django.contrib.gis.geos import Point
from django.core.management import call_command
from django.test import Client

from apps.assets.models import Asset
from apps.assets.tests.conftest import (
    NOW,
    SENTINEL_LATITUDE,
    SENTINEL_LONGITUDE,
    coordinate_forms,
)
from apps.photos.models import Photo
from apps.photos.rules import MAX_PHOTOS_PER_ASSET
from apps.places.models import Municipality
from apps.users.models import User

pytestmark = pytest.mark.django_db

URL = "/api/v1/me/assets/"
MADRID = (-3.7038, 40.4168)
PHOTO_KEYS = {"public_id", "width", "height"}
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
STORAGE_KEY_LENGTH = 32


@pytest.fixture
def stranger(db):
    return User.objects.create(email="stranger@correo.es")


@pytest.fixture
def save_asset(make_asset):
    def build(**overrides):
        asset = make_asset(**overrides)
        asset.save()
        return asset

    return build


@pytest.fixture
def add_photo():
    def build(asset, **overrides):
        fields = {
            "asset_id": asset.pk,
            "storage_key": secrets.token_hex(STORAGE_KEY_LENGTH // 2),
            "width": 1600,
            "height": 1200,
            "created_at": NOW,
        }
        return Photo.objects.create(**{**fields, **overrides})

    return build


@pytest.fixture
def add_municipality():
    counter = iter(range(1, 100_000))

    def build(longitude, latitude, name="Madrid"):
        return Municipality.objects.create(
            ine_code=f"{next(counter):05d}",
            name=name,
            province="Madrid",
            location=Point(longitude, latitude, srid=4326),
            population=1000,
            area_hectares=Decimal("10"),
            search_text=f"\n{name.lower()}\n",
            name_folded=name.lower(),
        )

    return build


def logged_in(user):
    client = Client()
    client.force_login(user)
    return client


def listed(user):
    return logged_in(user).get(URL).json()["results"]


# Fotos


def test_an_asset_without_photos_has_an_empty_list(owner, save_asset):
    save_asset()

    [item] = listed(owner)

    assert item["photos"] == []
    assert set(item) == ASSET_KEYS


def test_the_photos_come_in_upload_order_with_only_three_keys(
    owner, save_asset, add_photo
):
    asset = save_asset()
    later = add_photo(asset, created_at=NOW + timedelta(seconds=5), width=800)
    first = add_photo(asset, created_at=NOW, width=1600)
    second = add_photo(asset, created_at=NOW, width=1200, height=900)

    [item] = listed(owner)

    assert item["photos"] == [
        {"public_id": str(first.public_id), "width": 1600, "height": 1200},
        {"public_id": str(second.public_id), "width": 1200, "height": 900},
        {"public_id": str(later.public_id), "width": 800, "height": 1200},
    ]
    assert all(set(photo) == PHOTO_KEYS for photo in item["photos"])


def test_no_storage_key_reaches_the_body(owner, save_asset, add_photo):
    asset = save_asset()
    photo = add_photo(asset)

    body = logged_in(owner).get(URL).content.decode()

    assert photo.storage_key not in body
    assert "storage_key" not in body


def test_an_asset_lists_at_most_ten_photos(owner, save_asset, add_photo):
    asset = save_asset()
    for index in range(MAX_PHOTOS_PER_ASSET + 1):
        add_photo(asset, created_at=NOW + timedelta(seconds=index))

    [item] = listed(owner)

    assert len(item["photos"]) == MAX_PHOTOS_PER_ASSET


def test_each_asset_lists_only_its_own_photos_and_never_another_accounts(
    owner, stranger, save_asset, add_photo
):
    mine = save_asset(title="Mio", status="paused")
    other_mine = save_asset(title="Otro mío", status="active")
    theirs = save_asset(owner=stranger, title="Ajeno", status="active")
    own_photo = add_photo(mine)
    other_photo = add_photo(other_mine)
    foreign_photo = add_photo(theirs)

    by_title = {item["title"]: item for item in listed(owner)}

    assert [p["public_id"] for p in by_title["Mio"]["photos"]] == [
        str(own_photo.public_id)
    ]
    assert [p["public_id"] for p in by_title["Otro mío"]["photos"]] == [
        str(other_photo.public_id)
    ]
    assert "Ajeno" not in by_title
    assert str(foreign_photo.public_id) not in json.dumps(listed(owner))
    assert [p["public_id"] for p in listed(stranger)[0]["photos"]] == [
        str(foreign_photo.public_id)
    ]


@pytest.mark.parametrize("count", [5, 50])
def test_the_queries_do_not_grow_with_the_number_of_assets(
    owner, make_asset, add_photo, django_assert_max_num_queries, count
):
    Asset.objects.bulk_create(
        [
            make_asset(title=f"Bien {index}", created_at=NOW + timedelta(minutes=index))
            for index in range(count)
        ]
    )
    for asset in Asset.objects.all():
        add_photo(asset)
        add_photo(asset)
    client = logged_in(owner)

    # La sesión, la cuenta, la lista y las fotos de todos los bienes
    with django_assert_max_num_queries(4):
        response = client.get(URL)

    assert len(response.json()["results"]) == count


# Marca del centro del municipio


def test_a_paused_asset_at_the_center_of_a_municipality_is_marked(
    owner, save_asset, add_municipality
):
    add_municipality(*MADRID)
    save_asset(exact_location=Point(*MADRID, srid=4326), status="paused")

    [item] = listed(owner)

    assert item["location_is_municipality_center"] is True


def test_a_paused_asset_at_another_point_is_not_marked(
    owner, save_asset, add_municipality
):
    add_municipality(*MADRID)
    save_asset(exact_location=Point(MADRID[0] + 0.001, MADRID[1], srid=4326))

    [item] = listed(owner)

    assert item["location_is_municipality_center"] is False


def test_an_active_asset_at_the_center_is_never_marked(
    owner, save_asset, add_municipality
):
    add_municipality(*MADRID)
    save_asset(exact_location=Point(*MADRID, srid=4326), status="active")

    [item] = listed(owner)

    assert item["location_is_municipality_center"] is False


def test_the_tolerance_is_one_millionth_of_a_degree(
    owner, save_asset, add_municipality
):
    add_municipality(*MADRID)
    save_asset(
        title="Cerca", exact_location=Point(MADRID[0] + 5e-7, MADRID[1], srid=4326)
    )
    save_asset(
        title="Lejos", exact_location=Point(MADRID[0] + 5e-6, MADRID[1], srid=4326)
    )

    marks = {
        item["title"]: item["location_is_municipality_center"] for item in listed(owner)
    }

    assert marks == {"Cerca": True, "Lejos": False}


def test_any_municipality_counts_not_just_the_closest_one(
    owner, save_asset, add_municipality
):
    add_municipality(-2.0, 41.0, name="Otro")
    add_municipality(*MADRID)
    add_municipality(-5.0, 38.0, name="Un tercero")
    save_asset(exact_location=Point(*MADRID, srid=4326))

    [item] = listed(owner)

    assert item["location_is_municipality_center"] is True


def test_without_municipalities_nothing_is_marked(owner, save_asset):
    save_asset()

    [item] = listed(owner)

    assert item["location_is_municipality_center"] is False


def test_another_accounts_asset_at_a_center_leaves_no_mark_or_trace(
    owner, stranger, save_asset, add_municipality
):
    add_municipality(*MADRID)
    theirs = save_asset(
        owner=stranger, exact_location=Point(*MADRID, srid=4326), title="Ajeno"
    )

    assert listed(owner) == []
    assert str(theirs.public_id) not in logged_in(owner).get(URL).content.decode()
    assert listed(stranger)[0]["location_is_municipality_center"] is True


def test_the_mark_is_computed_in_the_one_query_of_the_list(
    owner, save_asset, add_municipality, django_assert_max_num_queries
):
    add_municipality(*MADRID)
    for index in range(5):
        save_asset(title=f"Bien {index}", exact_location=Point(*MADRID, srid=4326))
    client = logged_in(owner)

    with django_assert_max_num_queries(4):
        response = client.get(URL)

    assert all(
        item["location_is_municipality_center"] for item in response.json()["results"]
    )


# Fuga


def test_no_form_of_the_coordinates_reaches_the_new_fields(
    owner, save_asset, add_municipality, add_photo
):
    exact = (SENTINEL_LONGITUDE, SENTINEL_LATITUDE)
    add_municipality(*exact)
    asset = save_asset(
        exact_location=Point(*exact, srid=4326),
        public_location=Point(exact[0] + 0.004, exact[1] + 0.003, srid=4326),
    )
    add_photo(asset)

    response = logged_in(owner).get(URL)
    text = response.content.decode() + str(dict(response.headers))

    assert response.json()["results"][0]["location_is_municipality_center"] is True
    for longitude, latitude in (exact, (exact[0] + 0.004, exact[1] + 0.003)):
        for form in coordinate_forms(longitude, latitude):
            assert form not in text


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


def test_the_contract_publishes_the_photos_with_a_maximum_and_the_mark(spec):
    schemas = spec["components"]["schemas"]
    own = schemas["OwnAsset"]

    assert set(own["properties"]) == ASSET_KEYS
    assert set(own["required"]) == ASSET_KEYS
    assert own["properties"]["photos"]["maxItems"] == MAX_PHOTOS_PER_ASSET
    assert own["properties"]["location_is_municipality_center"]["type"] == "boolean"
