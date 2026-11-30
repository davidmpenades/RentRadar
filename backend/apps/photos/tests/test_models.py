import uuid

import pytest
from django.db import IntegrityError, models, transaction
from django.db.models import ProtectedError

from apps.assets.models import Asset
from apps.assets.tests.conftest import NOW
from apps.photos.models import Photo, PhotoUploadWindow
from apps.users.models import User

PHOTO_FIELDS = {
    "id": models.BigAutoField,
    "public_id": models.UUIDField,
    "asset": models.ForeignKey,
    "storage_key": models.TextField,
    "width": models.IntegerField,
    "height": models.IntegerField,
    "created_at": models.DateTimeField,
}
WINDOW_FIELDS = {
    "id": models.BigAutoField,
    "user": models.OneToOneField,
    "window_start": models.DateTimeField,
    "count": models.IntegerField,
}
PHOTO_CHECKS = {
    "photos_photo_storage_key_format",
    "photos_photo_width_range",
    "photos_photo_height_range",
}
WINDOW_CHECKS = {"photos_window_count_non_negative"}
VALID_KEY = "0123456789abcdef0123456789abcdef"
PHOTO_VIOLATIONS = {
    "key_uppercase": ({"storage_key": VALID_KEY.upper()}, "storage_key_format"),
    "key_of_31": ({"storage_key": VALID_KEY[:31]}, "storage_key_format"),
    "key_of_33": ({"storage_key": VALID_KEY + "a"}, "storage_key_format"),
    "key_not_hexadecimal": ({"storage_key": "g" * 32}, "storage_key_format"),
    "key_with_a_trailing_newline": (
        {"storage_key": VALID_KEY + chr(10)},
        "storage_key_format",
    ),
    "key_with_a_leading_space": (
        {"storage_key": " " + VALID_KEY[1:]},
        "storage_key_format",
    ),
    "key_empty": ({"storage_key": ""}, "storage_key_format"),
    "width_399": ({"width": 399}, "width_range"),
    "width_1601": ({"width": 1601}, "width_range"),
    "height_299": ({"height": 299}, "height_range"),
    "height_1201": ({"height": 1201}, "height_range"),
}


def violated_constraint(caught):
    return caught.value.__cause__.diag.constraint_name


def test_photo_has_exactly_these_fields():
    fields = {field.name: type(field) for field in Photo._meta.concrete_fields}

    assert fields == PHOTO_FIELDS


def test_the_window_has_exactly_these_fields():
    fields = {
        field.name: type(field) for field in PhotoUploadWindow._meta.concrete_fields
    }

    assert fields == WINDOW_FIELDS


@pytest.mark.parametrize("model", [Photo, PhotoUploadWindow])
def test_no_field_is_nullable_or_has_a_default(model):
    for field in model._meta.concrete_fields:
        assert field.null is False, field.name
        if field.name == "public_id":
            assert field.default is uuid.uuid4
        elif field.name != "id":
            assert field.has_default() is False, field.name


def test_dates_are_set_by_the_caller_and_not_by_the_model():
    for model, name in ((Photo, "created_at"), (PhotoUploadWindow, "window_start")):
        field = model._meta.get_field(name)
        assert field.auto_now is False
        assert field.auto_now_add is False


def test_the_tables_are_named_after_the_app():
    assert Photo._meta.db_table == "photos_photo"
    assert PhotoUploadWindow._meta.db_table == "photos_photouploadwindow"


def test_the_references_go_by_name_and_have_no_reverse_accessor():
    asset = Photo._meta.get_field("asset")
    user = PhotoUploadWindow._meta.get_field("user")

    assert asset.related_model is Asset
    assert asset.remote_field.on_delete is models.PROTECT
    assert asset.remote_field.related_name == "+"
    assert user.related_model is User
    assert user.remote_field.on_delete is models.CASCADE
    assert user.remote_field.related_name == "+"


def test_the_public_id_is_unique_and_not_editable():
    field = Photo._meta.get_field("public_id")

    assert field.unique is True
    assert field.editable is False


def test_the_storage_key_is_unique():
    assert Photo._meta.get_field("storage_key").unique is True


def test_the_constraints_are_the_named_checks():
    for model, names in ((Photo, PHOTO_CHECKS), (PhotoUploadWindow, WINDOW_CHECKS)):
        constraints = model._meta.constraints
        assert all(isinstance(c, models.CheckConstraint) for c in constraints)
        assert {constraint.name for constraint in constraints} == names
        assert len(constraints) == len(names)


def test_a_photo_with_valid_values_is_stored(make_photo):
    photo = make_photo()

    assert Photo.objects.get(pk=photo.pk).created_at == NOW


@pytest.mark.parametrize(("width", "height"), [(400, 300), (1600, 1200)])
def test_the_ends_of_the_size_ranges_are_accepted(make_photo, width, height):
    photo = make_photo(width=width, height=height)

    assert (photo.width, photo.height) == (width, height)


@pytest.mark.parametrize(
    ("change", "name"), PHOTO_VIOLATIONS.values(), ids=PHOTO_VIOLATIONS
)
def test_each_check_rejects_its_violation(make_photo, change, name):
    with pytest.raises(IntegrityError) as caught, transaction.atomic():
        make_photo(**change)

    assert violated_constraint(caught) == f"photos_photo_{name}"


def test_two_photos_cannot_share_a_storage_key(make_photo):
    make_photo(storage_key=VALID_KEY)

    with pytest.raises(IntegrityError), transaction.atomic():
        make_photo(storage_key=VALID_KEY)


def test_the_public_id_is_generated_and_is_not_the_storage_key(make_photo):
    first, second = make_photo(), make_photo()

    assert isinstance(first.public_id, uuid.UUID)
    assert first.public_id != second.public_id
    assert first.public_id.hex != first.storage_key


def test_an_asset_with_photos_cannot_be_deleted(asset, make_photo):
    make_photo()

    with pytest.raises(ProtectedError):
        asset.delete()


def test_a_negative_count_is_rejected(owner):
    with pytest.raises(IntegrityError) as caught, transaction.atomic():
        PhotoUploadWindow.objects.create(user=owner, window_start=NOW, count=-1)

    assert violated_constraint(caught) == "photos_window_count_non_negative"


def test_a_zero_count_is_accepted(owner):
    window = PhotoUploadWindow.objects.create(user=owner, window_start=NOW, count=0)

    assert window.count == 0


def test_an_account_has_a_single_window(owner):
    PhotoUploadWindow.objects.create(user=owner, window_start=NOW, count=1)

    with pytest.raises(IntegrityError), transaction.atomic():
        PhotoUploadWindow.objects.create(user=owner, window_start=NOW, count=2)


def test_deleting_the_account_does_not_wait_for_its_counter(owner):
    PhotoUploadWindow.objects.create(user=owner, window_start=NOW, count=5)

    owner.delete()

    assert PhotoUploadWindow.objects.count() == 0
