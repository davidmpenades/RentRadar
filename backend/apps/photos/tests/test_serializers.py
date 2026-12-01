import pytest
from rest_framework import serializers

pytestmark = pytest.mark.django_db


def test_the_photo_serializer_has_exactly_id_width_and_height():
    from apps.photos.serializers import PhotoSerializer

    assert list(PhotoSerializer().fields) == ["id", "width", "height"]


def test_the_photo_serializer_is_not_a_model_serializer():
    from apps.photos.serializers import PhotoSerializer

    assert not issubclass(PhotoSerializer, serializers.ModelSerializer)


def test_a_photo_renders_its_public_id_and_the_size_of_the_large_version(make_photo):
    from apps.photos.serializers import PhotoSerializer

    photo = make_photo(width=533, height=400)

    assert PhotoSerializer(photo).data == {
        "id": str(photo.public_id),
        "width": 533,
        "height": 400,
    }


def test_nothing_internal_of_the_photo_reaches_the_response(make_photo):
    from apps.photos.serializers import PhotoSerializer

    photo = make_photo()

    rendered = str(PhotoSerializer(photo).data)

    assert photo.storage_key not in rendered
    assert str(photo.pk) not in PhotoSerializer(photo).data.values()
    assert "asset" not in rendered


def test_the_error_serializer_describes_code_params_and_retry_after():
    from apps.photos.serializers import PhotoErrorSerializer

    assert set(PhotoErrorSerializer().fields) == {"code", "params", "retry_after"}


def test_the_upload_serializer_lists_the_five_form_fields():
    from apps.photos.serializers import PhotoUploadSerializer

    assert set(PhotoUploadSerializer().fields) == {
        "file",
        "crop_left",
        "crop_top",
        "crop_width",
        "crop_height",
    }
