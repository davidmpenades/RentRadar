import json

import pytest
from django.conf import settings
from django.contrib.sessions.models import Session
from django.test import Client

from apps.assets.models import Asset
from apps.assets.rules import MAX_ASSETS_PER_OWNER
from apps.users.models import User

pytestmark = pytest.mark.django_db

URL = "/api/v1/assets/"
JSON = "application/json"
TOKEN = "a1B2c3D4" * 4
CSRF_COOKIE = settings.CSRF_COOKIE_NAME
MADRID = {"south": "40.0", "west": "-4.0", "north": "41.0", "east": "-3.0"}
NOT_AUTHENTICATED = {"code": "not_authenticated"}
LIMIT_BYTES = 32 * 1024


@pytest.fixture
def stranger(db):
    return User.objects.create(email="stranger@correo.es")


def session_client(user=None, *, token=TOKEN):
    client = Client(enforce_csrf_checks=True)
    if user is not None:
        client.force_login(user)
    if token is not None:
        client.cookies[CSRF_COOKIE] = token
    return client


def post(client, payload, *, token=TOKEN, content_type=JSON, **extra):
    data = payload if isinstance(payload, (str, bytes)) else json.dumps(payload)
    headers = {} if token is None else {"X-CSRFToken": token}
    return client.post(URL, data, content_type=content_type, headers=headers, **extra)


def fill_up_to(owner, category, make_asset, count):
    Asset.objects.bulk_create(
        [make_asset(owner=owner, category=category) for _ in range(count)]
    )


def invalid_fields(params):
    return {"code": "invalid_fields", "params": params}


# Alta correcta


def test_a_valid_body_creates_a_paused_asset_of_the_session_account(owner, body):
    response = post(session_client(owner), body)

    assert response.status_code == 201
    stored = Asset.objects.get()
    assert response.json() == {"public_id": str(stored.public_id)}
    assert (stored.owner_id, stored.status) == (owner.pk, "paused")
    assert response["Cache-Control"] == "no-store"


def test_the_answer_carries_nothing_but_the_public_id(owner, body):
    response = post(session_client(owner), body)

    assert list(response.json()) == ["public_id"]
    for name in ("exact_location", "public_location", "latitude", "longitude"):
        assert name not in response.content.decode()


def test_the_new_asset_shows_up_in_the_own_list_and_not_in_the_public_ones(owner, body):
    client = session_client(owner)
    public_id = post(client, body).json()["public_id"]

    own = client.get("/api/v1/me/assets/").json()["results"]
    listed = Client().get("/api/v1/public/assets/", MADRID).json()["results"]
    detail = Client().get(f"/api/v1/public/assets/{public_id}/")

    assert [(item["public_id"], item["status"]) for item in own] == [
        (public_id, "paused")
    ]
    assert listed == []
    assert detail.status_code == 404


def test_sending_the_same_body_twice_creates_two_assets(owner, body):
    client = session_client(owner)

    first = post(client, body)
    second = post(client, body)

    assert (first.status_code, second.status_code) == (201, 201)
    assert first.json() != second.json()
    assert Asset.objects.filter(owner=owner).count() == 2


# Permisos


def test_the_anonymous_without_a_token_gets_403_and_nothing_is_created(body):
    response = post(session_client(token=None), body, token=None)

    assert response.status_code == 403
    assert response.json() == {"code": "csrf_failed"}
    assert Asset.objects.count() == 0


def test_the_anonymous_with_a_token_gets_401_with_the_session_challenge(body):
    response = post(session_client(), body)

    assert response.status_code == 401
    assert response.json() == NOT_AUTHENTICATED
    assert response["WWW-Authenticate"] == "Session"
    assert response["Cache-Control"] == "no-store"
    assert Asset.objects.count() == 0


def test_an_account_without_a_token_gets_403_and_nothing_is_created(owner, body):
    response = post(session_client(owner, token=None), body, token=None)

    assert response.status_code == 403
    assert response.json() == {"code": "csrf_failed"}
    assert Asset.objects.count() == 0


def test_a_wrong_token_gets_403(owner, body):
    response = post(session_client(owner), body, token="x" * 32)

    assert response.status_code == 403
    assert Asset.objects.count() == 0


def test_a_deactivated_account_with_an_open_session_gets_401(owner, body):
    client = session_client(owner)
    owner.is_active = False
    owner.save()

    response = post(client, body)

    assert response.status_code == 401
    assert response.json() == NOT_AUTHENTICATED
    assert Asset.objects.count() == 0
    assert Session.objects.exists()


@pytest.mark.parametrize(
    "flags",
    [{"is_staff": True}, {"is_staff": True, "is_superuser": True}],
    ids=["staff", "superuser"],
)
def test_the_staff_and_the_superuser_create_an_asset_of_their_own(body, flags):
    account = User.objects.create(email="staff@correo.es", **flags)

    response = post(session_client(account), body)

    assert response.status_code == 201
    assert Asset.objects.get().owner_id == account.pk


@pytest.mark.parametrize("method", ["get", "put", "patch", "delete"])
def test_other_methods_get_405_after_authenticating(owner, method):
    response = getattr(session_client(owner), method)(URL)

    assert response.status_code == 405
    assert response.json() == {"code": "method_not_allowed"}


@pytest.mark.parametrize("method", ["get", "put", "patch", "delete"])
def test_other_methods_get_401_for_the_anonymous(method):
    response = getattr(session_client(), method)(URL)

    assert response.status_code == 401
    assert response.json() == NOT_AUTHENTICATED


def test_an_account_that_vanishes_before_the_lock_gets_401_and_not_500(
    owner, body, monkeypatch
):
    monkeypatch.setattr("apps.assets.services.lock_owner_row", lambda **_: False)

    response = post(session_client(owner), body)

    assert response.status_code == 401
    assert response.json() == NOT_AUTHENTICATED
    assert Asset.objects.count() == 0


# El propietario y el estado nunca vienen del cuerpo


@pytest.mark.parametrize(
    "extra",
    [
        {"owner": "STRANGER"},
        {"owner_id": "STRANGER"},
        {"status": "active"},
        {"currency": "USD"},
        {"public_location": {"latitude": 40.0, "longitude": -3.0}},
        {"exact_location": "POINT(-3.7 40.4)"},
        {"id": 1},
        {"created_at": "2026-10-27T12:00:00Z"},
        {"public_id": "00000000-0000-4000-8000-000000000001"},
    ],
    ids=lambda extra: next(iter(extra)),
)
def test_a_key_outside_the_whitelist_is_a_400_and_creates_nothing(
    owner, stranger, body, extra
):
    extra = {
        key: stranger.pk if value == "STRANGER" else value
        for key, value in extra.items()
    }

    response = post(session_client(owner), {**body, **extra})

    assert response.status_code == 400
    assert response.json() == invalid_fields({"non_field": ["field_unknown"]})
    assert Asset.objects.count() == 0


def test_the_name_of_an_unknown_key_is_never_reflected(owner, body):
    response = post(session_client(owner), {**body, "Kqzv_clave": 1})

    assert response.status_code == 400
    assert "Kqzv" not in response.content.decode()


def test_an_owner_in_the_body_does_not_move_the_asset_to_another_account(
    owner, stranger, body
):
    post(session_client(owner), {**body, "owner": stranger.pk})

    assert Asset.objects.filter(owner=stranger).count() == 0


def test_the_cap_of_one_account_does_not_depend_on_the_assets_of_another(
    owner, stranger, category, make_asset, body
):
    fill_up_to(stranger, category, make_asset, MAX_ASSETS_PER_OWNER)

    response = post(session_client(owner), body)

    assert response.status_code == 201


# Tope


def test_the_asset_number_fifty_is_created(owner, category, make_asset, body):
    fill_up_to(owner, category, make_asset, MAX_ASSETS_PER_OWNER - 1)

    response = post(session_client(owner), body)

    assert response.status_code == 201
    assert Asset.objects.filter(owner=owner).count() == MAX_ASSETS_PER_OWNER


def test_the_asset_number_fifty_one_gets_409_and_creates_nothing(
    owner, category, make_asset, body
):
    fill_up_to(owner, category, make_asset, MAX_ASSETS_PER_OWNER)

    response = post(session_client(owner), body)

    assert response.status_code == 409
    assert response.json() == {"code": "asset_limit_reached"}
    assert response["Cache-Control"] == "no-store"
    assert Asset.objects.filter(owner=owner).count() == MAX_ASSETS_PER_OWNER


def test_the_cap_applies_to_the_staff_too(category, make_asset, body):
    account = User.objects.create(
        email="root@correo.es", is_staff=True, is_superuser=True
    )
    fill_up_to(account, category, make_asset, MAX_ASSETS_PER_OWNER)

    assert post(session_client(account), body).status_code == 409


# Errores de campo


FIELD_ERRORS = {
    "category_missing": ({"category": None}, {"category": ["category_required"]}),
    "category_malformed": ({"category": "Pool"}, {"category": ["category_invalid"]}),
    "category_unknown": ({"category": "nada"}, {"category": ["category_not_found"]}),
    "title_short": ({"title": "ab"}, {"title": ["title_too_short"]}),
    "title_long": ({"title": "a" * 101}, {"title": ["title_too_long"]}),
    "title_type": ({"title": 5}, {"title": ["title_invalid"]}),
    "description_short": (
        {"description": "corta"},
        {"description": ["description_too_short"]},
    ),
    "description_long": (
        {"description": "a" * 2001},
        {"description": ["description_too_long"]},
    ),
    "price_zero": ({"price": "0"}, {"price": ["price_out_of_range"]}),
    "price_precise": ({"price": "1.234"}, {"price": ["price_too_precise"]}),
    "price_text": ({"price": "doce"}, {"price": ["price_invalid"]}),
    "price_float": ({"price": 12.5}, {"price": ["price_invalid"]}),
    "price_int": ({"price": 12}, {"price": ["price_invalid"]}),
    "price_bool": ({"price": True}, {"price": ["price_invalid"]}),
    "unit_unknown": ({"price_unit": "year"}, {"price_unit": ["price_unit_invalid"]}),
    "unit_missing": ({"price_unit": None}, {"price_unit": ["price_unit_required"]}),
    "radius_unknown": (
        {"privacy_radius": 700},
        {"privacy_radius": ["privacy_radius_invalid"]},
    ),
    "radius_text": (
        {"privacy_radius": "1000"},
        {"privacy_radius": ["privacy_radius_invalid"]},
    ),
    "radius_bool": (
        {"privacy_radius": True},
        {"privacy_radius": ["privacy_radius_invalid"]},
    ),
    "radius_float": (
        {"privacy_radius": 1000.0},
        {"privacy_radius": ["privacy_radius_invalid"]},
    ),
    "latitude_missing": ({"latitude": None}, {"location": ["location_required"]}),
    "latitude_bool": ({"latitude": True}, {"location": ["location_invalid"]}),
    "latitude_text": ({"latitude": "40.4"}, {"location": ["location_invalid"]}),
    "latitude_range": ({"latitude": 91.0}, {"location": ["location_out_of_range"]}),
    "longitude_bool": ({"longitude": False}, {"location": ["location_invalid"]}),
    "outside_bounds": ({"latitude": 10.0}, {"location": ["location_outside_bounds"]}),
}


@pytest.mark.parametrize(("changes", "params"), FIELD_ERRORS.values(), ids=FIELD_ERRORS)
def test_each_invalid_field_gets_its_code_and_nothing_is_created(
    owner, body, changes, params
):
    response = post(session_client(owner), {**body, **changes})

    assert response.status_code == 400
    assert response.json() == invalid_fields(params)
    assert Asset.objects.count() == 0


@pytest.mark.parametrize(
    "name", ["category", "title", "description", "price", "price_unit"]
)
def test_a_missing_key_is_a_required_field_error(owner, body, name):
    del body[name]

    response = post(session_client(owner), body)

    assert response.status_code == 400
    assert response.json() == invalid_fields({name: [f"{name}_required"]})


def test_the_errors_of_every_field_arrive_together(owner, body):
    body.update(
        category="nada",
        title="a",
        description="corta",
        price="0",
        price_unit="year",
        privacy_radius=700,
        latitude=10.0,
    )

    response = post(session_client(owner), body)

    assert response.status_code == 400
    assert response.json() == invalid_fields(
        {
            "category": ["category_not_found"],
            "title": ["title_too_short"],
            "description": ["description_too_short"],
            "price": ["price_out_of_range"],
            "price_unit": ["price_unit_invalid"],
            "privacy_radius": ["privacy_radius_invalid"],
            "location": ["location_outside_bounds"],
        }
    )


def test_a_rejected_value_never_comes_back_in_the_answer(owner, body):
    response = post(
        session_client(owner), {**body, "title": "ab", "price": "Kqzv-precio"}
    )

    assert response.status_code == 400
    assert "Kqzv" not in response.content.decode()
    assert "ab" not in json.dumps(response.json()["params"]["title"])


# Forma de la petición


def test_a_body_over_32_kib_gets_413_and_creates_nothing(owner, body):
    body["description"] = "a" * LIMIT_BYTES

    response = post(session_client(owner), body)

    assert response.status_code == 413
    assert response.json() == {"code": "payload_too_large"}
    assert Asset.objects.count() == 0


def test_a_body_of_exactly_32_kib_is_still_read(owner, body):
    padding = LIMIT_BYTES - len(json.dumps({**body, "description": ""}))
    body["description"] = "a" * padding

    response = post(session_client(owner), body)

    assert len(json.dumps(body)) == LIMIT_BYTES
    assert response.status_code == 400
    assert response.json() == invalid_fields({"description": ["description_too_long"]})


def test_an_empty_object_fails_every_required_field_at_once(owner):
    response = post(session_client(owner), {})

    assert response.status_code == 400
    assert response.json() == invalid_fields(
        {
            "category": ["category_required"],
            "title": ["title_required"],
            "description": ["description_required"],
            "price": ["price_required"],
            "price_unit": ["price_unit_required"],
            "location": ["location_required"],
        }
    )
    assert Asset.objects.count() == 0


@pytest.mark.parametrize(
    ("payload", "content_type"),
    [
        ("no es json", JSON),
        ('{"title": ', JSON),
        ("[]", JSON),
        ("[1, 2]", JSON),
        ('"texto"', JSON),
        ("5", JSON),
        ("null", JSON),
        ('{"price": NaN}', JSON),
        ('{"latitude": Infinity}', JSON),
        ('{"latitude": -Infinity}', JSON),
        ("title=Taladro", "application/x-www-form-urlencoded"),
        ('{"title": "Taladro"}', "text/plain"),
        ('{"title": "Taladro"}', "multipart/form-data; boundary=x"),
    ],
    ids=[
        "text",
        "truncated",
        "array",
        "numbers",
        "string",
        "number",
        "null",
        "nan",
        "infinity",
        "minus_infinity",
        "form",
        "plain",
        "multipart",
    ],
)
def test_a_body_that_is_not_a_json_object_is_an_invalid_request(
    owner, payload, content_type
):
    response = post(session_client(owner), payload, content_type=content_type)

    assert response.status_code == 400
    assert response.json() == {"code": "invalid_request"}
    assert Asset.objects.count() == 0
