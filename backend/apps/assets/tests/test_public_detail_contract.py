import json

import pytest
from django.core.management import call_command

from apps.photos.rules import MAX_PHOTOS_PER_ASSET

PATH = "/api/v1/public/assets/{asset_id}/"
DETAIL_KEYS = {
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


@pytest.fixture(scope="module")
def spec(tmp_path_factory):
    destination = tmp_path_factory.mktemp("spec") / "openapi.json"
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


def schema_of(spec, name):
    return spec["components"]["schemas"][name]


def test_the_path_has_only_a_get(spec):
    assert set(spec["paths"][PATH]) == {"get"}


def test_the_operation_id_the_tag_and_the_empty_security(spec):
    operation = spec["paths"][PATH]["get"]

    assert operation["operationId"] == "getPublicAssetDetail"
    assert operation["tags"] == ["public"]
    assert operation["security"] == [{}]


def test_the_asset_id_is_a_path_parameter(spec):
    parameters = spec["paths"][PATH]["get"]["parameters"]

    assert [(p["name"], p["in"], p["required"]) for p in parameters] == [
        ("asset_id", "path", True)
    ]


def test_the_200_is_the_detail_with_nine_required_keys(spec):
    ref = spec["paths"][PATH]["get"]["responses"]["200"]["content"]["application/json"][
        "schema"
    ]["$ref"]
    schema = schema_of(spec, ref.rsplit("/", 1)[1])

    assert set(schema["properties"]) == DETAIL_KEYS
    assert set(schema["required"]) == DETAIL_KEYS


def test_the_photo_has_three_required_keys_and_the_list_has_a_maximum(spec):
    detail = schema_of(spec, "PublicAssetDetail")
    photos = detail["properties"]["photos"]
    photo = schema_of(spec, "PublicAssetPhoto")

    assert photos["maxItems"] == MAX_PHOTOS_PER_ASSET
    assert set(photo["properties"]) == {"public_id", "width", "height"}
    assert set(photo["required"]) == {"public_id", "width", "height"}


def test_every_error_status_is_documented_with_a_code(spec):
    responses = spec["paths"][PATH]["get"]["responses"]

    assert set(responses) == {"200", "400", "404", "405", "429"}
    for status in ("400", "404", "405", "429"):
        ref = responses[status]["content"]["application/json"]["schema"]["$ref"]
        assert ref == "#/components/schemas/ApiError"
