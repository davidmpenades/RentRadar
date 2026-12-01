import uuid

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.assets.tests.conftest import NOW
from apps.photos.models import Photo, PhotoUploadWindow
from apps.photos.tests.conftest import TOKEN, upload_file

pytestmark = pytest.mark.django_db


def ref(asset):
    return str(asset.public_id)


def throttled(response, wait):
    assert response.status_code == 429
    assert response.json() == {"code": "throttled", "retry_after": wait}
    assert response["Retry-After"] == str(wait)
    assert response["Cache-Control"] == "no-store"


def corrupt_file():
    return {"file": upload_file(b"not an image")}


# La ventana de una hora


def test_the_thirtieth_upload_is_accepted_and_the_31st_gets_429_with_the_wait(
    owner, owner_client, post_photo, asset, storage_root, clock, window_of
):
    window_of(29)

    first = post_photo(owner_client, ref(asset))
    second = post_photo(owner_client, ref(asset))

    assert first.status_code == 201
    throttled(second, 3600)
    assert PhotoUploadWindow.objects.get(user=owner).count == 30


def test_the_wait_shrinks_as_the_window_runs_out(
    owner_client, post_photo, asset, storage_root, clock, window_of
):
    window_of(30)
    clock.advance(3000)

    response = post_photo(owner_client, ref(asset))

    throttled(response, 600)


def test_at_3599_seconds_it_is_still_rejected_with_one_second_to_wait(
    owner_client, post_photo, asset, storage_root, clock, window_of
):
    window_of(30)
    clock.advance(3599)

    throttled(post_photo(owner_client, ref(asset)), 1)


def test_at_3600_seconds_a_new_window_opens_and_the_upload_is_accepted(
    owner, owner_client, post_photo, asset, storage_root, clock, window_of
):
    window_of(30)
    clock.advance(3600)

    response = post_photo(owner_client, ref(asset))

    assert response.status_code == 201
    window = PhotoUploadWindow.objects.get(user=owner)
    assert (window.window_start, window.count) == (clock.now, 1)


def test_another_account_is_not_affected_by_the_limit_of_the_first(
    stranger,
    client_of,
    post_photo,
    stranger_asset,
    storage_root,
    clock,
    window_of,
    owner,
):
    window_of(30)

    response = post_photo(client_of(stranger), ref(stranger_asset))

    assert response.status_code == 201
    assert PhotoUploadWindow.objects.get(user=owner).count == 30


def test_the_rejection_does_not_read_the_form_or_store_anything(
    owner_client, post_photo, asset, storage_root, stored_names, clock, window_of, watch
):
    window_of(30)
    reads = watch("apps.photos.views.read_photo_form")

    response = post_photo(owner_client, ref(asset))

    assert response.status_code == 429
    assert reads == []
    assert stored_names() == []


def test_a_corrupt_file_still_counts_as_an_upload(
    owner, owner_client, post_photo, asset, storage_root, clock
):
    response = post_photo(owner_client, ref(asset), corrupt_file())

    assert response.status_code == 400
    assert PhotoUploadWindow.objects.get(user=owner).count == 1


# Lo que no cuenta

NOT_COUNTED = {
    "no csrf token": lambda asset: dict(ref=ref(asset), token=None, status=403),
    "a wrong csrf token": lambda asset: dict(
        ref=ref(asset), token="z9Y8x7W6" * 4, status=403
    ),
    "a malformed id": lambda asset: dict(ref="not-an-id", token=TOKEN, status=400),
    "a missing asset": lambda asset: dict(
        ref=str(uuid.uuid4()), token=TOKEN, status=404
    ),
}


@pytest.mark.parametrize("case", NOT_COUNTED)
def test_a_request_rejected_before_the_limit_does_not_count(
    owner, owner_client, post_photo, asset, storage_root, clock, window_of, case
):
    window_of(29)
    spec = NOT_COUNTED[case](asset)

    response = post_photo(owner_client, spec["ref"], token=spec["token"])

    assert response.status_code == spec["status"]
    assert response["Cache-Control"] == "no-store"
    assert PhotoUploadWindow.objects.get(user=owner).count == 29


def test_a_visible_foreign_asset_does_not_count_for_the_stranger(
    stranger, stranger_client, post_photo, active_asset, storage_root, clock
):
    response = post_photo(stranger_client, ref(active_asset))

    assert response.status_code == 403
    assert not PhotoUploadWindow.objects.filter(user=stranger).exists()


def test_the_anonymous_does_not_create_any_window(
    client_of, post_photo, asset, storage_root, clock
):
    response = post_photo(client_of(), ref(asset))

    assert response.status_code == 401
    assert PhotoUploadWindow.objects.count() == 0


# Orden del SQL


def test_the_counter_row_is_locked_before_it_is_updated(
    owner_client, post_photo, asset, storage_root, clock, window_of
):
    window_of(3)

    with CaptureQueriesContext(connection) as captured:
        post_photo(owner_client, ref(asset))

    statements = [query["sql"].strip() for query in captured.captured_queries]
    window_statements = [
        (index, sql)
        for index, sql in enumerate(statements)
        if "photos_photouploadwindow" in sql
    ]
    lock = next(i for i, sql in window_statements if sql.endswith("FOR UPDATE"))
    update = next(i for i, sql in window_statements if sql.startswith("UPDATE"))
    assert lock < update


# El contador y la transacción


def test_the_service_cannot_run_inside_another_transaction(owner, asset, storage_root):
    from django.db import transaction

    from apps.photos.services import DecodeSlots, upload_photo
    from apps.photos.storage import photo_storage

    def never_read():
        raise AssertionError("el formulario no se lee antes de contar")

    with transaction.atomic(), pytest.raises(RuntimeError):
        upload_photo(
            user_id=owner.pk,
            asset_ref=ref(asset),
            read_form=never_read,
            now=NOW,
            storage=photo_storage(),
            decode_slots=DecodeSlots(2),
        )


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_the_counter_is_committed_when_the_upload_fails_on_a_corrupt_file(
    owner, owner_client, post_photo, asset, storage_root, clock
):
    response = post_photo(owner_client, ref(asset), corrupt_file())

    assert response.status_code == 400
    assert Photo.objects.count() == 0
    assert PhotoUploadWindow.objects.get(user=owner).count == 1


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_the_counter_is_committed_when_the_storage_fails(
    owner, owner_client, post_photo, asset, storage_root, clock, failing_storage
):
    failing_storage()

    response = post_photo(owner_client, ref(asset))

    assert response.status_code == 500
    assert Photo.objects.count() == 0
    assert PhotoUploadWindow.objects.get(user=owner).count == 1
