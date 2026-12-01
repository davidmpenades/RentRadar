from contextlib import contextmanager

import pytest
from PIL import Image

from apps.photos.models import Photo, PhotoUploadWindow
from apps.photos.tests.conftest import upload_file
from apps.photos.tests.images import encode

pytestmark = pytest.mark.django_db

BUSY = {"code": "service_busy"}


def ref(asset):
    return str(asset.public_id)


def slots_of(count):
    from apps.photos.services import DecodeSlots

    return DecodeSlots(count)


@contextmanager
def all_taken(slots, count=2):
    # Deja tomados los huecos que se piden, como dos descodificaciones en curso
    taken = [slots.reserve() for _ in range(count)]
    for reservation in taken:
        reservation.__enter__()
    try:
        yield
    finally:
        for reservation in reversed(taken):
            reservation.__exit__(None, None, None)


# El guardián en sí


def test_two_reservations_are_given_and_the_third_is_busy():
    from apps.photos.errors import ServiceBusy

    slots = slots_of(2)

    with slots.reserve(), slots.reserve(), pytest.raises(ServiceBusy), slots.reserve():
        pass


def test_a_reservation_is_released_when_the_block_ends():
    slots = slots_of(1)
    with slots.reserve():
        pass

    with slots.reserve():
        pass


def test_a_reservation_is_released_when_the_block_fails():
    slots = slots_of(1)

    with pytest.raises(ValueError), slots.reserve():
        raise ValueError

    with slots.reserve():
        pass


def test_a_busy_guard_gives_a_domain_error_without_values():
    from apps.photos.errors import ServiceBusy

    slots = slots_of(1)
    with slots.reserve(), pytest.raises(ServiceBusy) as caught, slots.reserve():
        pass

    assert caught.value.args == ()


# Con el servicio ocupado


def test_with_two_decodings_in_progress_the_third_request_gets_503(
    owner_client, post_photo, asset, storage_root, stored_names, decode_slots, watch
):
    slots = decode_slots(2)
    renders = watch("apps.photos.services.render_photo")

    with all_taken(slots):
        response = post_photo(owner_client, ref(asset))

    assert response.status_code == 503
    assert response.json() == BUSY
    assert response["Cache-Control"] == "no-store"
    assert renders == []
    assert Photo.objects.count() == 0
    assert stored_names() == []


def test_a_busy_request_still_counts_as_an_upload(
    owner, owner_client, post_photo, asset, storage_root, decode_slots
):
    slots = decode_slots(2)

    with all_taken(slots):
        post_photo(owner_client, ref(asset))

    assert PhotoUploadWindow.objects.get(user=owner).count == 1


def test_the_same_request_works_when_the_decodings_have_finished(
    owner_client, post_photo, asset, storage_root, decode_slots
):
    slots = decode_slots(2)
    with all_taken(slots):
        assert post_photo(owner_client, ref(asset)).status_code == 503

    assert post_photo(owner_client, ref(asset)).status_code == 201


def test_one_free_slot_is_enough(
    owner_client, post_photo, asset, storage_root, decode_slots
):
    slots = decode_slots(2)

    with all_taken(slots, 1):
        response = post_photo(owner_client, ref(asset))

    assert response.status_code == 201


# Lo que gana al 503: todo lo que se decide sin descodificar


def test_an_unreadable_file_gets_its_400_and_not_the_503(
    owner_client, post_photo, asset, storage_root, decode_slots
):
    slots = decode_slots(2)

    with all_taken(slots):
        response = post_photo(
            owner_client, ref(asset), {"file": upload_file(b"not an image")}
        )

    assert response.status_code == 400
    assert response.json() == {
        "code": "invalid_fields",
        "params": {"file": ["file_format_unsupported"]},
    }


def test_a_wrong_crop_gets_its_400_and_not_the_503(
    owner_client, post_photo, asset, storage_root, decode_slots
):
    slots = decode_slots(2)

    with all_taken(slots):
        response = post_photo(owner_client, ref(asset), {"crop_left": "500"})

    assert response.status_code == 400
    assert response.json() == {
        "code": "invalid_fields",
        "params": {"crop": ["crop_outside_image"]},
    }


def test_the_503_wins_over_a_file_that_would_fail_to_decode(
    owner_client, post_photo, asset, storage_root, decode_slots, watch
):
    slots = decode_slots(2)
    renders = watch("apps.photos.services.render_photo")
    data = encode(Image.new("RGB", (800, 600), "red"), "JPEG")
    truncated = data[: len(data) // 2]

    with all_taken(slots):
        response = post_photo(
            owner_client, ref(asset), {"file": upload_file(truncated)}
        )

    assert response.status_code == 503
    assert renders == []


def test_with_free_slots_that_same_file_is_corrupt(
    owner_client, post_photo, asset, storage_root, decode_slots
):
    decode_slots(2)
    data = encode(Image.new("RGB", (800, 600), "red"), "JPEG")
    truncated = data[: len(data) // 2]

    response = post_photo(owner_client, ref(asset), {"file": upload_file(truncated)})

    assert response.json() == {
        "code": "invalid_fields",
        "params": {"file": ["file_corrupt"]},
    }


# Solo la descodificación va dentro del hueco


def test_only_render_photo_runs_inside_a_reservation(
    owner_client, post_photo, asset, storage_root, decode_slots, monkeypatch
):
    slots = decode_slots(2)
    held = {"now": 0}
    real_reserve = slots.reserve

    @contextmanager
    def counting():
        with real_reserve():
            held["now"] += 1
            try:
                yield
            finally:
                held["now"] -= 1

    monkeypatch.setattr(slots, "reserve", counting)
    seen = []
    from apps.photos import services

    for name in ("identify", "render_photo"):
        real = getattr(services, name)

        def spy(*args, __real=real, __name=name, **kwargs):
            seen.append((__name, held["now"]))
            return __real(*args, **kwargs)

        monkeypatch.setattr(services, name, spy)

    response = post_photo(owner_client, ref(asset))

    assert response.status_code == 201
    assert seen == [("identify", 0), ("render_photo", 1)]
    assert held["now"] == 0


# El hueco se libera siempre


def test_the_slot_is_released_when_the_decoding_fails_with_a_memory_error(
    owner_client, post_photo, asset, storage_root, decode_slots, monkeypatch
):
    from apps.photos import services

    decode_slots(1)
    real_render = services.render_photo

    def out_of_memory(*args, **kwargs):
        raise MemoryError

    monkeypatch.setattr(services, "render_photo", out_of_memory)
    first = post_photo(owner_client, ref(asset))
    monkeypatch.setattr(services, "render_photo", real_render)

    second = post_photo(owner_client, ref(asset))

    assert first.status_code == 500
    assert first.json() == {"code": "internal_error"}
    assert second.status_code == 201
