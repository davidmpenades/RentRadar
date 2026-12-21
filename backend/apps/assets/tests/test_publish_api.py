import uuid

import pytest
from django.conf import settings
from django.contrib.sessions.models import Session
from django.test import Client

from apps.assets.models import Asset
from apps.assets.selectors import AccessLevel, AssetAccess
from apps.assets.tests.conftest import NOW
from apps.assets.views import AssetPublishView
from apps.core.errors import DomainValidationError
from apps.photos.models import Photo
from apps.users.models import User

pytestmark = pytest.mark.django_db

JSON = "application/json"
TOKEN = "a1B2c3D4" * 4
CSRF_COOKIE = settings.CSRF_COOKIE_NAME
MADRID = {"south": "40.0", "west": "-4.0", "north": "41.0", "east": "-3.0"}
NOT_AUTHENTICATED = {"code": "not_authenticated"}
NOT_FOUND = {"code": "not_found"}
FORBIDDEN = {"code": "forbidden"}
CSRF_FAILED = {"code": "csrf_failed"}
OVER_THE_CAP = 15_745_025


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


def url_of(asset_ref):
    return f"/api/v1/assets/{asset_ref}/publish/"


def publish(client, asset_ref, *, token=TOKEN, **extra):
    headers = {} if token is None else {"X-CSRFToken": token}
    return client.post(url_of(asset_ref), headers=headers, **extra)


def ref(asset):
    return str(asset.public_id)


def add_photo(asset, key="a" * 32):
    return Photo.objects.create(
        asset_id=asset.pk, storage_key=key, width=1600, height=1200, created_at=NOW
    )


def with_status(asset, status):
    Asset.objects.filter(pk=asset.pk).update(status=status)
    return asset


def stored(asset):
    return Asset.objects.get(pk=asset.pk)


def comparable(response):
    return (
        response.status_code,
        response.content,
        dict(response.headers),
        response.cookies.output(),
    )


def assert_rejected(response, status_code, body):
    assert response.status_code == status_code
    assert response.json() == body
    assert response["Cache-Control"] == "no-store"


# Publicar


def test_the_owner_publishes_a_paused_asset_with_a_photo(owner, stored_asset):
    add_photo(stored_asset)

    response = publish(session_client(owner), ref(stored_asset))

    assert response.status_code == 204
    assert response.content == b""
    assert response["Cache-Control"] == "no-store"
    assert stored(stored_asset).status == "active"


def test_the_published_asset_shows_up_in_the_public_list_and_detail(
    owner, stored_asset
):
    add_photo(stored_asset)
    publish(session_client(owner), ref(stored_asset))

    listed = Client().get("/api/v1/public/assets/", MADRID).json()["results"]
    detail = Client().get(f"/api/v1/public/assets/{ref(stored_asset)}/")

    assert [item["public_id"] for item in listed] == [ref(stored_asset)]
    assert detail.status_code == 200


def test_an_asset_without_photos_gets_409_and_stays_paused(owner, stored_asset):
    response = publish(session_client(owner), ref(stored_asset))

    assert_rejected(response, 409, {"code": "photos_required"})
    assert stored(stored_asset).status == "paused"
    assert Client().get("/api/v1/public/assets/", MADRID).json()["results"] == []


def test_the_photos_of_another_asset_do_not_count(owner, stored_asset, ski_asset):
    add_photo(ski_asset)

    response = publish(session_client(owner), ref(stored_asset))

    assert_rejected(response, 409, {"code": "photos_required"})


def test_an_active_asset_answers_204_and_is_not_written(owner, stored_asset):
    add_photo(stored_asset)
    client = session_client(owner)
    publish(client, ref(stored_asset))
    before = stored(stored_asset).updated_at

    response = publish(client, ref(stored_asset))

    assert response.status_code == 204
    assert stored(stored_asset).updated_at == before


def test_an_active_asset_without_photos_still_answers_204(owner, stored_asset):
    with_status(stored_asset, "active")

    response = publish(session_client(owner), ref(stored_asset))

    assert response.status_code == 204


def test_publishing_changes_neither_the_location_nor_the_radius(owner, stored_asset):
    add_photo(stored_asset)
    fields = ("exact_location", "public_location", "privacy_radius")
    before = Asset.objects.values(*fields).get(pk=stored_asset.pk)

    publish(session_client(owner), ref(stored_asset))

    assert Asset.objects.values(*fields).get(pk=stored_asset.pk) == before


# El cuerpo nunca se lee


@pytest.mark.parametrize(
    "body",
    [
        '{"status": "paused"}',
        '{"status": "active", "owner": 1, "price": "0.01"}',
        "no es json",
        "[]",
    ],
)
def test_a_body_is_ignored_and_a_paused_asset_is_published(owner, stored_asset, body):
    add_photo(stored_asset)

    response = publish(
        session_client(owner), ref(stored_asset), data=body, content_type=JSON
    )

    assert response.status_code == 204
    assert stored(stored_asset).status == "active"


def test_a_body_that_asks_for_a_pause_does_not_pause_an_active_asset(
    owner, stored_asset
):
    with_status(stored_asset, "active")

    response = publish(
        session_client(owner),
        ref(stored_asset),
        data='{"status": "paused"}',
        content_type=JSON,
    )

    assert response.status_code == 204
    assert stored(stored_asset).status == "active"


def test_a_body_other_than_the_status_changes_nothing(owner, stored_asset):
    add_photo(stored_asset)

    publish(
        session_client(owner),
        ref(stored_asset),
        data='{"title": "Otro titulo", "privacy_radius": 2000}',
        content_type=JSON,
    )

    after = stored(stored_asset)
    assert (after.title, after.privacy_radius) == ("Taladro", 1000)


def test_the_view_limits_the_request_body():
    assert AssetPublishView.limits_request_body is True


def test_a_body_over_the_cap_gets_413_and_publishes_nothing(owner, stored_asset):
    add_photo(stored_asset)

    response = publish(
        session_client(owner),
        ref(stored_asset),
        data=bytes(OVER_THE_CAP),
        content_type=JSON,
    )

    assert response.status_code == 413
    assert response.json() == {"code": "payload_too_large"}
    assert stored(stored_asset).status == "paused"


# CSRF y autenticación


def test_the_anonymous_without_a_token_gets_403(stored_asset):
    add_photo(stored_asset)

    response = publish(session_client(token=None), ref(stored_asset), token=None)

    assert_rejected(response, 403, CSRF_FAILED)


def test_an_account_without_a_token_gets_403_and_nothing_is_published(
    owner, stored_asset
):
    add_photo(stored_asset)

    response = publish(session_client(owner, token=None), ref(stored_asset), token=None)

    assert_rejected(response, 403, CSRF_FAILED)
    assert stored(stored_asset).status == "paused"


def test_a_wrong_token_gets_403(owner, stored_asset):
    add_photo(stored_asset)

    response = publish(session_client(owner), ref(stored_asset), token="z9Y8x7W6" * 4)

    assert_rejected(response, 403, CSRF_FAILED)
    assert stored(stored_asset).status == "paused"


def test_the_anonymous_with_a_token_gets_401_with_the_session_challenge(stored_asset):
    add_photo(stored_asset)

    response = publish(session_client(), ref(stored_asset))

    assert_rejected(response, 401, NOT_AUTHENTICATED)
    assert response["WWW-Authenticate"] == "Session"
    assert stored(stored_asset).status == "paused"


def test_a_deactivated_account_with_an_open_session_gets_401(owner, stored_asset):
    add_photo(stored_asset)
    client = session_client(owner)
    owner.is_active = False
    owner.save()

    response = publish(client, ref(stored_asset))

    assert_rejected(response, 401, NOT_AUTHENTICATED)
    assert stored(stored_asset).status == "paused"
    assert Session.objects.exists()


# Permiso sobre el bien


def test_a_user_who_sees_the_asset_without_owning_it_gets_403(stranger, stored_asset):
    add_photo(stored_asset)
    with_status(stored_asset, "active")
    before = stored(stored_asset).updated_at

    response = publish(session_client(stranger), ref(stored_asset))

    assert_rejected(response, 403, FORBIDDEN)
    assert stored(stored_asset).updated_at == before


def test_a_user_who_cannot_see_a_paused_asset_gets_404_and_it_stays_paused(
    stranger, stored_asset
):
    add_photo(stored_asset)

    response = publish(session_client(stranger), ref(stored_asset))

    assert_rejected(response, 404, NOT_FOUND)
    assert stored(stored_asset).status == "paused"


def test_a_missing_asset_and_a_paused_foreign_one_are_the_same_404_byte_for_byte(
    stranger, stored_asset
):
    add_photo(stored_asset)
    client = session_client(stranger)

    foreign_paused = publish(client, ref(stored_asset))
    missing = publish(client, str(uuid.uuid4()))

    assert_rejected(foreign_paused, 404, NOT_FOUND)
    assert comparable(foreign_paused) == comparable(missing)


@pytest.mark.parametrize(
    "flags",
    [{"is_staff": True}, {"is_staff": True, "is_superuser": True}],
    ids=["staff", "superuser"],
)
def test_the_staff_and_the_superuser_are_treated_like_any_other_user(
    stored_asset, flags
):
    account = User.objects.create(email="staff@correo.es", **flags)
    add_photo(stored_asset)
    client = session_client(account)

    paused = publish(client, ref(stored_asset))
    with_status(stored_asset, "active")
    active = publish(client, ref(stored_asset))

    assert_rejected(paused, 404, NOT_FOUND)
    assert_rejected(active, 403, FORBIDDEN)


@pytest.mark.parametrize(
    "flags",
    [{"is_staff": True}, {"is_staff": True, "is_superuser": True}],
    ids=["staff", "superuser"],
)
def test_the_staff_and_the_superuser_publish_their_own_asset(
    category, make_asset, flags
):
    account = User.objects.create(email="staff@correo.es", **flags)
    asset = make_asset(owner=account, category=category)
    asset.save()
    add_photo(asset)

    response = publish(session_client(account), ref(asset))

    assert response.status_code == 204
    assert stored(asset).status == "active"


def test_the_owner_comes_from_the_session_and_never_from_the_body(
    stranger, stored_asset
):
    add_photo(stored_asset)

    response = publish(
        session_client(stranger),
        ref(stored_asset),
        data=f'{{"owner": {stored_asset.owner_id}}}',
        content_type=JSON,
    )

    assert_rejected(response, 404, NOT_FOUND)
    assert stored(stored_asset).status == "paused"


# Identificadores mal formados

MALFORMED_IDS = {
    "uppercase": lambda uid: uid.upper(),
    "without hyphens": lambda uid: uid.replace("-", ""),
    "with braces": lambda uid: "{" + uid + "}",
    "urn prefix": lambda uid: "urn:uuid:" + uid,
    "with a trailing space": lambda uid: uid + "%20",
    "not an id": lambda uid: "not-an-id",
    "one character short": lambda uid: uid[:-1],
}


@pytest.mark.parametrize("case", MALFORMED_IDS)
def test_a_malformed_id_gets_400_and_never_reaches_the_access_check(
    owner, stored_asset, monkeypatch, case
):
    add_photo(stored_asset)
    accesses = []
    monkeypatch.setattr(
        "apps.assets.views.asset_access", lambda **kwargs: accesses.append(kwargs)
    )

    response = publish(session_client(owner), MALFORMED_IDS[case](ref(stored_asset)))

    assert_rejected(
        response,
        400,
        {"code": "invalid_fields", "params": {"asset": ["asset_id_invalid"]}},
    )
    assert accesses == []
    assert stored(stored_asset).status == "paused"


def test_the_access_check_receives_a_parsed_uuid_and_the_session_user(
    owner, stored_asset, monkeypatch
):
    from apps.assets import views

    calls = []
    real = views.asset_access

    def spy(**kwargs):
        calls.append(kwargs)
        return real(**kwargs)

    monkeypatch.setattr(views, "asset_access", spy)
    add_photo(stored_asset)

    publish(session_client(owner), ref(stored_asset))

    assert calls == [{"public_id": stored_asset.public_id, "user_id": owner.pk}]
    assert isinstance(calls[0]["public_id"], uuid.UUID)


# Otros métodos


@pytest.mark.parametrize("method", ["get", "put", "patch", "delete"])
def test_other_methods_get_405_after_authenticating(owner, stored_asset, method):
    response = getattr(session_client(owner), method)(
        url_of(ref(stored_asset)), headers={"X-CSRFToken": TOKEN}
    )

    assert_rejected(response, 405, {"code": "method_not_allowed"})


@pytest.mark.parametrize("method", ["get", "put", "patch", "delete"])
def test_other_methods_get_401_for_the_anonymous(stored_asset, method):
    response = getattr(session_client(), method)(url_of(ref(stored_asset)))

    assert_rejected(response, 401, NOT_AUTHENTICATED)


# Carreras y fallos del servicio


def test_an_asset_that_vanishes_after_the_access_check_gets_404(
    owner, stored_asset, monkeypatch
):
    monkeypatch.setattr(
        "apps.assets.views.asset_access",
        lambda **_: AssetAccess(AccessLevel.OWNER, 999_999),
    )

    response = publish(session_client(owner), ref(stored_asset))

    assert_rejected(response, 404, NOT_FOUND)


def test_an_unexpected_domain_error_is_a_400_without_the_value(
    owner, stored_asset, monkeypatch
):
    def fail(**_):
        raise DomainValidationError({"__all__": ["constraint_violated"]})

    monkeypatch.setattr("apps.assets.views.publish_asset", fail)

    response = publish(session_client(owner), ref(stored_asset))

    assert_rejected(
        response,
        400,
        {"code": "invalid_fields", "params": {"non_field": ["constraint_violated"]}},
    )
