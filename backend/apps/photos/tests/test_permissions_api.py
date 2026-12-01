import uuid

import pytest

from apps.assets.models import Asset, AssetStatus
from apps.photos.models import Photo, PhotoUploadWindow
from apps.photos.storage import file_names
from apps.photos.tests.conftest import TOKEN
from apps.users.models import User

pytestmark = pytest.mark.django_db

STATUSES = [AssetStatus.PAUSED, AssetStatus.ACTIVE]
EACH_STATUS = pytest.mark.parametrize("status", STATUSES, ids=lambda s: s.value)

NOT_FOUND = {"code": "not_found"}
FORBIDDEN = {"code": "forbidden"}
CSRF_FAILED = {"code": "csrf_failed"}
NOT_AUTHENTICATED = {"code": "not_authenticated"}


def ref(asset):
    return str(asset.public_id)


def with_status(asset, status):
    Asset.objects.filter(pk=asset.pk).update(status=status)
    return asset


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


@pytest.fixture
def staff(db):
    return User.objects.create(email="staff@correo.es", is_staff=True)


@pytest.fixture
def superuser(db):
    return User.objects.create(email="root@correo.es", is_staff=True, is_superuser=True)


# CSRF y autenticación


@EACH_STATUS
def test_without_a_csrf_token_a_logged_in_user_gets_csrf_failed(
    owner_client, post_photo, asset, storage_root, status
):
    with_status(asset, status)

    response = post_photo(owner_client, ref(asset), token=None)

    assert_rejected(response, 403, CSRF_FAILED)


@EACH_STATUS
def test_with_a_wrong_csrf_token_a_logged_in_user_gets_csrf_failed(
    owner_client, post_photo, asset, storage_root, status
):
    with_status(asset, status)

    response = post_photo(owner_client, ref(asset), token="z9Y8x7W6" * 4)

    assert_rejected(response, 403, CSRF_FAILED)


@EACH_STATUS
def test_without_a_csrf_token_the_anonymous_gets_csrf_failed_and_not_401(
    client_of, post_photo, asset, storage_root, status
):
    with_status(asset, status)

    response = post_photo(client_of(), ref(asset), token=None)

    assert_rejected(response, 403, CSRF_FAILED)


@EACH_STATUS
def test_the_anonymous_with_a_token_gets_401_and_the_session_scheme(
    client_of, post_photo, asset, storage_root, status
):
    with_status(asset, status)

    response = post_photo(client_of(), ref(asset))

    assert_rejected(response, 401, NOT_AUTHENTICATED)
    assert response["WWW-Authenticate"] == "Session"


def test_a_deactivated_account_gets_401(
    owner, owner_client, post_photo, asset, storage_root
):
    owner.is_active = False
    owner.save()

    response = post_photo(owner_client, ref(asset))

    assert_rejected(response, 401, NOT_AUTHENTICATED)


# Permiso sobre el bien


def test_a_user_who_sees_the_asset_without_owning_it_gets_403(
    stranger_client, post_photo, active_asset, storage_root
):
    response = post_photo(stranger_client, ref(active_asset))

    assert_rejected(response, 403, FORBIDDEN)


def test_a_user_who_cannot_see_a_paused_asset_gets_404(
    stranger_client, post_photo, asset, storage_root
):
    with_status(asset, AssetStatus.PAUSED)

    response = post_photo(stranger_client, ref(asset))

    assert_rejected(response, 404, NOT_FOUND)


def test_a_missing_asset_and_a_paused_foreign_one_are_the_same_404_byte_for_byte(
    stranger_client, post_photo, asset, storage_root
):
    with_status(asset, AssetStatus.PAUSED)

    foreign_paused = post_photo(stranger_client, ref(asset))
    missing = post_photo(stranger_client, str(uuid.uuid4()))

    assert_rejected(foreign_paused, 404, NOT_FOUND)
    assert comparable(foreign_paused) == comparable(missing)


@pytest.mark.parametrize("who", ["staff", "superuser"])
def test_staff_and_superuser_are_treated_like_any_other_user(
    request, client_of, post_photo, asset, storage_root, who
):
    client = client_of(request.getfixturevalue(who))

    paused = post_photo(client, ref(with_status(asset, AssetStatus.PAUSED)))
    active = post_photo(client, ref(with_status(asset, AssetStatus.ACTIVE)))

    assert_rejected(paused, 404, NOT_FOUND)
    assert_rejected(active, 403, FORBIDDEN)


@EACH_STATUS
def test_the_owner_can_upload_with_the_asset_active_or_paused(
    owner_client, post_photo, asset, storage_root, status
):
    with_status(asset, status)

    response = post_photo(owner_client, ref(asset))

    assert response.status_code == 201
    assert Photo.objects.filter(asset_id=asset.pk).count() == 1


def test_the_owner_comes_from_the_session_and_never_from_the_form(
    stranger, stranger_client, post_photo, active_asset, storage_root
):
    response = post_photo(
        stranger_client, ref(active_asset), {"owner": str(active_asset.owner_id)}
    )

    assert_rejected(response, 403, FORBIDDEN)


def test_an_owner_field_in_the_form_is_an_unknown_field(
    owner_client, post_photo, asset, storage_root
):
    response = post_photo(owner_client, ref(asset), {"owner": "1"})

    assert response.status_code == 400
    assert response.json() == {
        "code": "invalid_fields",
        "params": {"non_field": ["field_unknown"]},
    }


# Un rechazo de permisos no lee el formulario, no guarda nada y no cuenta

REJECTIONS = {
    "no token": lambda a: dict(client="owner", token=None, ref=a),
    "anonymous": lambda a: dict(client="anonymous", token=TOKEN, ref=a),
    "stranger sees": lambda a: dict(client="stranger", token=TOKEN, ref=a),
    "missing": lambda a: dict(client="stranger", token=TOKEN, ref=str(uuid.uuid4())),
    "malformed id": lambda a: dict(client="owner", token=TOKEN, ref="not-an-id"),
}


@pytest.mark.parametrize("case", REJECTIONS)
def test_a_rejection_does_not_read_the_form_store_anything_or_count(
    client_of,
    owner,
    stranger,
    post_photo,
    active_asset,
    storage_root,
    stored_names,
    watch,
    case,
):
    reads = watch("apps.photos.views.read_photo_form")
    spec = REJECTIONS[case](ref(active_asset))
    who = {"owner": owner, "stranger": stranger, "anonymous": None}[spec["client"]]

    response = post_photo(client_of(who), spec["ref"], token=spec["token"])

    assert response.status_code in (400, 401, 403, 404)
    assert reads == []
    assert Photo.objects.count() == 0
    assert stored_names() == []
    assert PhotoUploadWindow.objects.count() == 0


def test_the_owner_does_read_the_form(
    owner_client, post_photo, asset, storage_root, watch
):
    reads = watch("apps.photos.views.read_photo_form")

    post_photo(owner_client, ref(asset))

    assert len(reads) == 1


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
def test_a_malformed_asset_id_gives_400_and_never_reaches_the_access_check(
    owner_client, post_photo, asset, storage_root, watch, case
):
    accesses = watch("apps.photos.services.asset_access")
    malformed = MALFORMED_IDS[case](ref(asset))

    response = post_photo(owner_client, malformed)

    assert response.status_code == 400
    assert response.json() == {
        "code": "invalid_fields",
        "params": {"asset": ["asset_id_invalid"]},
    }
    assert accesses == []
    assert PhotoUploadWindow.objects.count() == 0


def test_the_access_check_receives_a_parsed_uuid_and_the_session_user(
    owner, owner_client, post_photo, asset, storage_root, watch
):
    accesses = watch("apps.photos.services.asset_access")

    post_photo(owner_client, ref(asset))

    ((_, kwargs),) = accesses
    assert kwargs == {"public_id": asset.public_id, "user_id": owner.pk}
    assert isinstance(kwargs["public_id"], uuid.UUID)


# Otros métodos


def test_an_unsupported_method_gets_405_after_authentication(
    owner_client, asset, storage_root
):
    response = owner_client.get(f"/api/v1/assets/{ref(asset)}/photos/")

    assert_rejected(response, 405, {"code": "method_not_allowed"})


def test_an_unsupported_method_from_the_anonymous_gets_401_first(
    client_of, asset, storage_root
):
    response = client_of().get(f"/api/v1/assets/{ref(asset)}/photos/")

    assert_rejected(response, 401, NOT_AUTHENTICATED)


@pytest.mark.parametrize("method", ["put", "patch", "delete"])
def test_the_other_unsafe_methods_get_405_for_the_owner(
    owner_client, asset, storage_root, method
):
    response = getattr(owner_client, method)(
        f"/api/v1/assets/{ref(asset)}/photos/", headers={"X-CSRFToken": TOKEN}
    )

    assert_rejected(response, 405, {"code": "method_not_allowed"})


# La vista previa (T8a): los mismos permisos que la subida

PREVIEW_URL = "/api/v1/assets/{}/photo-preview/"


@EACH_STATUS
def test_preview_without_a_csrf_token_a_logged_in_user_gets_csrf_failed(
    owner_client, post_preview, asset, storage_root, status
):
    with_status(asset, status)

    response = post_preview(owner_client, ref(asset), token=None)

    assert_rejected(response, 403, CSRF_FAILED)


@EACH_STATUS
def test_preview_without_a_csrf_token_the_anonymous_gets_csrf_failed_and_not_401(
    client_of, post_preview, asset, storage_root, status
):
    with_status(asset, status)

    response = post_preview(client_of(), ref(asset), token=None)

    assert_rejected(response, 403, CSRF_FAILED)


@EACH_STATUS
def test_preview_the_anonymous_with_a_token_gets_401_and_the_session_scheme(
    client_of, post_preview, asset, storage_root, status
):
    with_status(asset, status)

    response = post_preview(client_of(), ref(asset))

    assert_rejected(response, 401, NOT_AUTHENTICATED)
    assert response["WWW-Authenticate"] == "Session"


def test_preview_a_user_who_sees_the_asset_without_owning_it_gets_403(
    stranger_client, post_preview, active_asset, storage_root
):
    response = post_preview(stranger_client, ref(active_asset))

    assert_rejected(response, 403, FORBIDDEN)


@pytest.mark.parametrize("who", ["staff", "superuser"])
def test_preview_staff_and_superuser_are_treated_like_any_other_user(
    request, client_of, post_preview, asset, storage_root, who
):
    client = client_of(request.getfixturevalue(who))

    paused = post_preview(client, ref(with_status(asset, AssetStatus.PAUSED)))
    active = post_preview(client, ref(with_status(asset, AssetStatus.ACTIVE)))

    assert_rejected(paused, 404, NOT_FOUND)
    assert_rejected(active, 403, FORBIDDEN)


def test_preview_a_missing_asset_and_a_paused_foreign_one_are_the_same_404(
    stranger_client, post_preview, asset, storage_root
):
    with_status(asset, AssetStatus.PAUSED)

    foreign_paused = post_preview(stranger_client, ref(asset))
    missing = post_preview(stranger_client, str(uuid.uuid4()))

    assert_rejected(foreign_paused, 404, NOT_FOUND)
    assert comparable(foreign_paused) == comparable(missing)


@EACH_STATUS
def test_preview_the_owner_gets_the_jpeg_with_the_asset_active_or_paused(
    owner_client, post_preview, asset, storage_root, status
):
    with_status(asset, status)

    response = post_preview(owner_client, ref(asset))

    assert response.status_code == 200
    assert response["Content-Type"] == "image/jpeg"


def test_preview_the_owner_comes_from_the_session_and_never_from_the_form(
    stranger_client, post_preview, active_asset, storage_root
):
    response = post_preview(
        stranger_client, ref(active_asset), {"owner": str(active_asset.owner_id)}
    )

    assert_rejected(response, 403, FORBIDDEN)


PREVIEW_REJECTION_STATUS = {
    "no token": 403,
    "anonymous": 401,
    "stranger sees": 403,
    "missing": 404,
    "malformed id": 400,
}


@pytest.mark.parametrize("case", REJECTIONS)
def test_preview_a_rejection_does_not_read_the_form_store_anything_or_count(
    client_of,
    owner,
    stranger,
    post_preview,
    active_asset,
    storage_root,
    stored_names,
    watch,
    case,
):
    reads = watch("apps.photos.views.read_photo_form")
    spec = REJECTIONS[case](ref(active_asset))
    who = {"owner": owner, "stranger": stranger, "anonymous": None}[spec["client"]]

    response = post_preview(client_of(who), spec["ref"], token=spec["token"])

    assert response.status_code == PREVIEW_REJECTION_STATUS[case]
    assert response["Cache-Control"] == "no-store"
    assert reads == []
    assert stored_names() == []
    assert PhotoUploadWindow.objects.count() == 0


@pytest.mark.parametrize("case", MALFORMED_IDS)
def test_preview_a_malformed_asset_id_gives_400_and_never_reaches_the_access_check(
    owner_client, post_preview, asset, storage_root, watch, case
):
    accesses = watch("apps.photos.services.asset_access")
    malformed = MALFORMED_IDS[case](ref(asset))

    response = post_preview(owner_client, malformed)

    assert response.status_code == 400
    assert response.json() == {
        "code": "invalid_fields",
        "params": {"asset": ["asset_id_invalid"]},
    }
    assert accesses == []
    assert PhotoUploadWindow.objects.count() == 0


def test_preview_the_access_check_receives_a_parsed_uuid_and_the_session_user(
    owner, owner_client, post_preview, asset, storage_root, watch
):
    accesses = watch("apps.photos.services.asset_access")

    post_preview(owner_client, ref(asset))

    ((_, kwargs),) = accesses
    assert kwargs == {"public_id": asset.public_id, "user_id": owner.pk}
    assert isinstance(kwargs["public_id"], uuid.UUID)


def test_preview_an_unsupported_method_gets_405_after_authentication(
    owner_client, asset, storage_root
):
    response = owner_client.get(PREVIEW_URL.format(ref(asset)))

    assert_rejected(response, 405, {"code": "method_not_allowed"})


def test_preview_an_unsupported_method_from_the_anonymous_gets_401_first(
    client_of, asset, storage_root
):
    response = client_of().get(PREVIEW_URL.format(ref(asset)))

    assert_rejected(response, 401, NOT_AUTHENTICATED)


@pytest.mark.parametrize("method", ["put", "patch", "delete"])
def test_preview_the_other_unsafe_methods_get_405_for_the_owner(
    owner_client, asset, storage_root, method
):
    response = getattr(owner_client, method)(
        PREVIEW_URL.format(ref(asset)), headers={"X-CSRFToken": TOKEN}
    )

    assert_rejected(response, 405, {"code": "method_not_allowed"})


# El borrado (T8b): los mismos permisos que la subida, decididos antes de buscar la foto

DELETE_URL = "/api/v1/assets/{}/photos/{}/"


def photo_ref(photo):
    return str(photo.public_id)


def assert_photo_untouched(photo, stored_names):
    assert Photo.objects.filter(pk=photo.pk).exists()
    assert stored_names() == sorted(file_names(photo.storage_key))


@EACH_STATUS
def test_delete_without_a_csrf_token_a_logged_in_user_gets_csrf_failed(
    owner_client, delete_photo, asset, make_stored_photo, stored_names, status
):
    with_status(asset, status)
    photo = make_stored_photo()

    response = delete_photo(owner_client, ref(asset), photo_ref(photo), token=None)

    assert_rejected(response, 403, CSRF_FAILED)
    assert_photo_untouched(photo, stored_names)


@EACH_STATUS
def test_delete_with_a_wrong_csrf_token_a_logged_in_user_gets_csrf_failed(
    owner_client, delete_photo, asset, make_stored_photo, stored_names, status
):
    with_status(asset, status)
    photo = make_stored_photo()

    response = delete_photo(
        owner_client, ref(asset), photo_ref(photo), token="z9Y8x7W6" * 4
    )

    assert_rejected(response, 403, CSRF_FAILED)
    assert_photo_untouched(photo, stored_names)


@EACH_STATUS
def test_delete_without_a_csrf_token_the_anonymous_gets_csrf_failed_and_not_401(
    client_of, delete_photo, asset, make_stored_photo, stored_names, status
):
    with_status(asset, status)
    photo = make_stored_photo()

    response = delete_photo(client_of(), ref(asset), photo_ref(photo), token=None)

    assert_rejected(response, 403, CSRF_FAILED)
    assert_photo_untouched(photo, stored_names)


@EACH_STATUS
def test_delete_the_anonymous_with_a_token_gets_401_and_the_session_scheme(
    client_of, delete_photo, asset, make_stored_photo, stored_names, status
):
    with_status(asset, status)
    photo = make_stored_photo()

    response = delete_photo(client_of(), ref(asset), photo_ref(photo))

    assert_rejected(response, 401, NOT_AUTHENTICATED)
    assert response["WWW-Authenticate"] == "Session"
    assert_photo_untouched(photo, stored_names)


def test_delete_a_deactivated_account_gets_401(
    owner, owner_client, delete_photo, asset, make_stored_photo, stored_names
):
    photo = make_stored_photo()
    owner.is_active = False
    owner.save()

    response = delete_photo(owner_client, ref(asset), photo_ref(photo))

    assert_rejected(response, 401, NOT_AUTHENTICATED)
    assert_photo_untouched(photo, stored_names)


def test_delete_a_user_who_sees_the_asset_without_owning_it_gets_403(
    stranger_client, delete_photo, active_asset, make_stored_photo, stored_names
):
    photo = make_stored_photo()

    response = delete_photo(stranger_client, ref(active_asset), photo_ref(photo))

    assert_rejected(response, 403, FORBIDDEN)
    assert_photo_untouched(photo, stored_names)


def test_delete_a_user_who_sees_the_asset_gets_403_even_if_the_photo_does_not_exist(
    stranger_client, delete_photo, active_asset, storage_root
):
    response = delete_photo(stranger_client, ref(active_asset), str(uuid.uuid4()))

    assert_rejected(response, 403, FORBIDDEN)


def test_delete_a_user_who_cannot_see_a_paused_asset_gets_404_and_deletes_nothing(
    stranger_client, delete_photo, asset, make_stored_photo, stored_names
):
    with_status(asset, AssetStatus.PAUSED)
    photo = make_stored_photo()

    response = delete_photo(stranger_client, ref(asset), photo_ref(photo))

    assert_rejected(response, 404, NOT_FOUND)
    assert_photo_untouched(photo, stored_names)


def test_delete_a_missing_asset_and_a_paused_foreign_one_are_the_same_404(
    stranger_client, delete_photo, asset, make_stored_photo
):
    with_status(asset, AssetStatus.PAUSED)
    photo = make_stored_photo()

    foreign_paused = delete_photo(stranger_client, ref(asset), photo_ref(photo))
    missing = delete_photo(stranger_client, str(uuid.uuid4()), photo_ref(photo))

    assert_rejected(foreign_paused, 404, NOT_FOUND)
    assert comparable(foreign_paused) == comparable(missing)


@pytest.mark.parametrize("who", ["staff", "superuser"])
def test_delete_staff_and_superuser_are_treated_like_any_other_user(
    request, client_of, delete_photo, asset, make_stored_photo, stored_names, who
):
    client = client_of(request.getfixturevalue(who))
    photo = make_stored_photo()
    missing_photo = str(uuid.uuid4())

    paused = delete_photo(
        client, ref(with_status(asset, AssetStatus.PAUSED)), missing_photo
    )
    active = delete_photo(
        client, ref(with_status(asset, AssetStatus.ACTIVE)), missing_photo
    )
    real = delete_photo(client, ref(asset), photo_ref(photo))

    assert_rejected(paused, 404, NOT_FOUND)
    assert_rejected(active, 403, FORBIDDEN)
    assert_rejected(real, 403, FORBIDDEN)
    assert_photo_untouched(photo, stored_names)


@EACH_STATUS
def test_delete_the_owner_can_delete_with_the_asset_active_or_paused(
    owner_client, delete_photo, asset, make_stored_photo, status
):
    with_status(asset, status)
    photo = make_stored_photo()

    response = delete_photo(owner_client, ref(asset), photo_ref(photo))

    assert response.status_code == 204
    assert not Photo.objects.filter(pk=photo.pk).exists()


# Un rechazo de permisos no borra nada, no cuenta y no llega a buscar la foto

DELETE_REJECTIONS = {
    "no token": (
        (403, "csrf_failed"),
        lambda a, p: dict(client="owner", token=None, asset=a, photo=p),
    ),
    "anonymous": (
        (401, "not_authenticated"),
        lambda a, p: dict(client="anonymous", token=TOKEN, asset=a, photo=p),
    ),
    "stranger sees": (
        (403, "forbidden"),
        lambda a, p: dict(client="stranger", token=TOKEN, asset=a, photo=p),
    ),
    "missing asset": (
        (404, "not_found"),
        lambda a, p: dict(
            client="stranger", token=TOKEN, asset=str(uuid.uuid4()), photo=p
        ),
    ),
    "malformed asset id": (
        (400, "invalid_fields"),
        lambda a, p: dict(client="owner", token=TOKEN, asset="not-an-id", photo=p),
    ),
    "malformed photo id": (
        (400, "invalid_fields"),
        lambda a, p: dict(client="owner", token=TOKEN, asset=a, photo="not-an-id"),
    ),
}


@pytest.mark.parametrize("case", DELETE_REJECTIONS)
def test_delete_a_rejection_deletes_nothing_does_not_count_and_skips_the_photo(
    client_of,
    owner,
    stranger,
    delete_photo,
    active_asset,
    make_stored_photo,
    stored_names,
    case,
):
    from django.db import connection
    from django.test.utils import CaptureQueriesContext

    photo = make_stored_photo()
    (expected_status, expected_code), build = DELETE_REJECTIONS[case]
    spec = build(ref(active_asset), photo_ref(photo))
    who = {"owner": owner, "stranger": stranger, "anonymous": None}[spec["client"]]

    with CaptureQueriesContext(connection) as captured:
        response = delete_photo(
            client_of(who), spec["asset"], spec["photo"], token=spec["token"]
        )

    assert response.status_code == expected_status
    assert response.json()["code"] == expected_code
    assert response["Cache-Control"] == "no-store"
    assert_photo_untouched(photo, stored_names)
    assert PhotoUploadWindow.objects.count() == 0
    assert not any(
        '"photos_photo"' in query["sql"] for query in captured.captured_queries
    )


# Identificadores mal formados


@pytest.mark.parametrize("case", MALFORMED_IDS)
def test_delete_a_malformed_asset_id_gives_400_and_never_reaches_the_access_check(
    owner_client, delete_photo, asset, make_stored_photo, stored_names, watch, case
):
    accesses = watch("apps.photos.services.asset_access")
    photo = make_stored_photo()
    malformed = MALFORMED_IDS[case](ref(asset))

    response = delete_photo(owner_client, malformed, photo_ref(photo))

    assert response.status_code == 400
    assert response.json() == {
        "code": "invalid_fields",
        "params": {"asset": ["asset_id_invalid"]},
    }
    assert accesses == []
    assert_photo_untouched(photo, stored_names)


@pytest.mark.parametrize("case", MALFORMED_IDS)
def test_delete_a_malformed_photo_id_gives_400_and_never_reaches_the_access_check(
    owner_client, delete_photo, asset, make_stored_photo, stored_names, watch, case
):
    accesses = watch("apps.photos.services.asset_access")
    photo = make_stored_photo()
    malformed = MALFORMED_IDS[case](photo_ref(photo))

    response = delete_photo(owner_client, ref(asset), malformed)

    assert response.status_code == 400
    assert response.json() == {
        "code": "invalid_fields",
        "params": {"photo": ["photo_id_invalid"]},
    }
    assert accesses == []
    assert_photo_untouched(photo, stored_names)


@pytest.mark.parametrize("visibility", ["paused foreign", "missing", "foreign active"])
def test_delete_a_malformed_photo_id_gives_400_also_for_an_asset_that_is_not_visible(
    stranger_client,
    delete_photo,
    asset,
    make_stored_photo,
    stored_names,
    watch,
    visibility,
):
    accesses = watch("apps.photos.services.asset_access")
    photo = make_stored_photo()
    with_status(
        asset,
        AssetStatus.ACTIVE if visibility == "foreign active" else AssetStatus.PAUSED,
    )
    asset_ref = str(uuid.uuid4()) if visibility == "missing" else ref(asset)

    response = delete_photo(stranger_client, asset_ref, "not-an-id")

    assert response.status_code == 400
    assert response.json() == {
        "code": "invalid_fields",
        "params": {"photo": ["photo_id_invalid"]},
    }
    assert accesses == []
    assert_photo_untouched(photo, stored_names)


def test_delete_with_both_ids_malformed_the_asset_one_is_reported(
    owner_client, delete_photo, storage_root
):
    response = delete_photo(owner_client, "not-an-id", "also-not-an-id")

    assert response.status_code == 400
    assert response.json() == {
        "code": "invalid_fields",
        "params": {"asset": ["asset_id_invalid"]},
    }


def test_delete_the_access_check_receives_a_parsed_uuid_and_the_session_user(
    owner, owner_client, delete_photo, asset, make_stored_photo, watch
):
    accesses = watch("apps.photos.services.asset_access")
    photo = make_stored_photo()

    delete_photo(owner_client, ref(asset), photo_ref(photo))

    ((_, kwargs),) = accesses
    assert kwargs == {"public_id": asset.public_id, "user_id": owner.pk}
    assert isinstance(kwargs["public_id"], uuid.UUID)


# Otros métodos: 405 tras autenticar


@pytest.mark.parametrize("method", ["get", "post", "put", "patch"])
def test_delete_route_the_other_methods_get_405_for_the_owner(
    owner_client, asset, make_stored_photo, method
):
    photo = make_stored_photo()

    response = getattr(owner_client, method)(
        DELETE_URL.format(ref(asset), photo_ref(photo)), headers={"X-CSRFToken": TOKEN}
    )

    assert_rejected(response, 405, {"code": "method_not_allowed"})
    assert Photo.objects.filter(pk=photo.pk).exists()


def test_delete_route_an_unsupported_method_from_the_anonymous_gets_401_first(
    client_of, asset, make_stored_photo
):
    photo = make_stored_photo()

    response = client_of().get(DELETE_URL.format(ref(asset), photo_ref(photo)))

    assert_rejected(response, 401, NOT_AUTHENTICATED)
