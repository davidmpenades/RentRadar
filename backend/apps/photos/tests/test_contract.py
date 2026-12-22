import json
import uuid

import pytest
from django.core.management import call_command
from django.urls import URLResolver, get_resolver

from apps.photos.tests.conftest import TOKEN

PATH = "/api/v1/assets/{asset_id}/photos/"
PREVIEW_PATH = "/api/v1/assets/{asset_id}/photo-preview/"
FORM_FIELDS = {"file", "crop_left", "crop_top", "crop_width", "crop_height"}
ERROR_STATUSES = {"400", "401", "403", "404", "409", "413", "429", "500", "503"}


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


def resolve(spec, node):
    while "$ref" in node:
        target = spec
        for part in node["$ref"].removeprefix("#/").split("/"):
            target = target[part]
        node = target
    return node


def callbacks(patterns):
    for pattern in patterns:
        if isinstance(pattern, URLResolver):
            yield from callbacks(pattern.url_patterns)
        else:
            yield pattern.callback


def photo_views():
    classes = {
        getattr(callback, "view_class", None)
        for callback in callbacks(get_resolver("config.urls").url_patterns)
    }
    return [cls for cls in classes if cls and cls.__module__ == "apps.photos.views"]


# La operación


def test_the_upload_path_has_only_a_post(spec):
    assert set(spec["paths"][PATH]) == {"post"}


def test_the_operation_id_and_the_tag(spec):
    operation = spec["paths"][PATH]["post"]

    assert operation["operationId"] == "uploadAssetPhoto"
    assert operation["tags"] == ["photos"]


def test_the_asset_id_and_the_csrf_header_are_required_parameters(spec):
    parameters = {p["name"]: p for p in spec["paths"][PATH]["post"]["parameters"]}

    assert parameters["asset_id"]["in"] == "path"
    assert parameters["asset_id"]["required"] is True
    assert parameters["X-CSRFToken"]["in"] == "header"
    assert parameters["X-CSRFToken"]["required"] is True


def test_the_request_body_is_a_multipart_form_with_the_five_fields(spec):
    body = spec["paths"][PATH]["post"]["requestBody"]

    assert body["required"] is True
    assert set(body["content"]) == {"multipart/form-data"}
    schema = resolve(spec, body["content"]["multipart/form-data"]["schema"])
    assert set(schema["properties"]) == FORM_FIELDS
    assert set(schema["required"]) == FORM_FIELDS
    assert schema["properties"]["file"]["format"] == "binary"


def test_the_multipart_schema_is_called_photo_upload_request(spec):
    body = spec["paths"][PATH]["post"]["requestBody"]

    assert body["content"]["multipart/form-data"]["schema"] == {
        "$ref": "#/components/schemas/PhotoUploadRequest"
    }
    stray = [
        name
        for name in spec["components"]["schemas"]
        if name.startswith("PhotoUpload") and name != "PhotoUploadRequest"
    ]
    assert stray == []


def test_the_429_uses_the_api_error_that_already_has_retry_after(spec):
    response = spec["paths"][PATH]["post"]["responses"]["429"]

    assert response["content"]["application/json"]["schema"] == {
        "$ref": "#/components/schemas/ApiError"
    }
    assert "retry_after" in spec["components"]["schemas"]["ApiError"]["properties"]


def test_the_201_is_a_photo_with_three_required_keys(spec):
    response = spec["paths"][PATH]["post"]["responses"]["201"]

    schema = resolve(spec, response["content"]["application/json"]["schema"])
    assert set(schema["properties"]) == {"id", "width", "height"}
    assert set(schema["required"]) == {"id", "width", "height"}
    assert schema["properties"]["id"]["format"] == "uuid"
    assert schema["properties"]["width"]["type"] == "integer"
    assert schema["properties"]["height"]["type"] == "integer"
    assert spec["paths"][PATH]["post"]["responses"]["201"]["content"][
        "application/json"
    ]["schema"] == {"$ref": "#/components/schemas/Photo"}


def test_every_error_status_is_documented_with_a_code(spec):
    responses = spec["paths"][PATH]["post"]["responses"]

    assert set(responses) >= ERROR_STATUSES
    for status in ERROR_STATUSES:
        schema = resolve(
            spec, responses[status]["content"]["application/json"]["schema"]
        )
        assert "code" in schema["properties"]


def test_the_cookie_session_security_is_declared(spec):
    assert "cookieAuth" in str(spec["paths"][PATH]["post"]["security"])


# Lo que no debe existir


def test_no_media_route_is_mounted():
    routes = [
        str(getattr(pattern, "pattern", ""))
        for pattern in get_resolver("config.urls").url_patterns
    ]

    assert not any("media" in route for route in routes)


# El tope del cuerpo en cada vista de fotos


def test_the_walk_finds_the_photo_views():
    assert sorted(cls.__name__ for cls in photo_views()) == [
        "AssetPhotoListView",
        "AssetPhotoPreviewView",
        "AssetPhotoView",
        "OwnAssetPhotoView",
        "PublicAssetPhotoView",
    ]


def test_every_photo_view_limits_the_request_body():
    assert photo_views()
    assert all(cls.limits_request_body is True for cls in photo_views())


def test_the_upload_view_answers_413_to_a_body_over_the_cap(
    owner_client, asset, storage_root
):
    response = owner_client.generic(
        "POST",
        f"/api/v1/assets/{asset.public_id}/photos/",
        data=bytes(15_745_025),
        content_type="multipart/form-data; boundary=x",
        headers={"X-CSRFToken": TOKEN},
    )

    assert response.status_code == 413
    assert response.json() == {"code": "payload_too_large"}


# La vista previa

PREVIEW_ERROR_STATUSES = {"400", "401", "403", "404", "413", "429", "500", "503"}


def test_the_preview_path_has_only_a_post(spec):
    assert set(spec["paths"][PREVIEW_PATH]) == {"post"}


def test_the_preview_operation_id_and_the_tag(spec):
    operation = spec["paths"][PREVIEW_PATH]["post"]

    assert operation["operationId"] == "previewAssetPhoto"
    assert operation["tags"] == ["photos"]


def test_the_preview_parameters_are_the_asset_the_csrf_header_and_the_size(spec):
    parameters = {
        p["name"]: p for p in spec["paths"][PREVIEW_PATH]["post"]["parameters"]
    }

    assert set(parameters) == {"asset_id", "X-CSRFToken", "size"}
    assert parameters["asset_id"]["in"] == "path"
    assert parameters["asset_id"]["required"] is True
    assert parameters["X-CSRFToken"]["in"] == "header"
    assert parameters["X-CSRFToken"]["required"] is True
    assert parameters["size"]["in"] == "query"
    assert parameters["size"].get("required", False) is False
    assert parameters["size"]["schema"]["type"] == "integer"
    assert parameters["size"]["schema"]["enum"] == [1024, 2048]


def test_the_preview_body_is_a_multipart_form_with_only_the_file(spec):
    body = spec["paths"][PREVIEW_PATH]["post"]["requestBody"]

    assert body["required"] is True
    assert set(body["content"]) == {"multipart/form-data"}
    schema = resolve(spec, body["content"]["multipart/form-data"]["schema"])
    assert set(schema["properties"]) == {"file"}
    assert schema["required"] == ["file"]
    assert schema["properties"]["file"]["format"] == "binary"


def test_the_preview_200_is_a_binary_jpeg_and_nothing_else(spec):
    response = spec["paths"][PREVIEW_PATH]["post"]["responses"]["200"]

    assert set(response["content"]) == {"image/jpeg"}
    schema = response["content"]["image/jpeg"]["schema"]
    assert schema == {"type": "string", "format": "binary"}


def test_every_preview_error_status_is_documented_with_a_code(spec):
    responses = spec["paths"][PREVIEW_PATH]["post"]["responses"]

    assert set(responses) == PREVIEW_ERROR_STATUSES | {"200"}
    assert "409" not in responses
    for status in PREVIEW_ERROR_STATUSES:
        schema = resolve(
            spec, responses[status]["content"]["application/json"]["schema"]
        )
        assert "code" in schema["properties"]


def test_the_preview_cookie_session_security_is_declared(spec):
    assert spec["paths"][PREVIEW_PATH]["post"]["security"] == [{"cookieAuth": []}]


def test_the_preview_view_answers_413_to_a_body_over_the_cap(
    owner_client, asset, storage_root
):
    response = owner_client.generic(
        "POST",
        f"/api/v1/assets/{asset.public_id}/photo-preview/",
        data=bytes(15_745_025),
        content_type="multipart/form-data; boundary=x",
        headers={"X-CSRFToken": TOKEN},
    )

    assert response.status_code == 413
    assert response.json() == {"code": "payload_too_large"}


# El borrado

DELETE_PATH = "/api/v1/assets/{asset_id}/photos/{photo_id}/"
DELETE_ERROR_STATUSES = {"400", "401", "403", "404", "413", "500"}


def test_the_delete_path_has_only_a_delete(spec):
    assert set(spec["paths"][DELETE_PATH]) == {"delete"}


def test_the_delete_operation_id_and_the_tag(spec):
    operation = spec["paths"][DELETE_PATH]["delete"]

    assert operation["operationId"] == "deleteAssetPhoto"
    assert operation["tags"] == ["photos"]


def test_the_delete_parameters_are_the_two_ids_and_the_csrf_header(spec):
    parameters = {
        p["name"]: p for p in spec["paths"][DELETE_PATH]["delete"]["parameters"]
    }

    assert set(parameters) == {"asset_id", "photo_id", "X-CSRFToken"}
    assert parameters["asset_id"]["in"] == "path"
    assert parameters["asset_id"]["required"] is True
    assert parameters["photo_id"]["in"] == "path"
    assert parameters["photo_id"]["required"] is True
    assert parameters["X-CSRFToken"]["in"] == "header"
    assert parameters["X-CSRFToken"]["required"] is True


def test_the_delete_has_no_request_body(spec):
    assert "requestBody" not in spec["paths"][DELETE_PATH]["delete"]


def test_the_delete_204_has_no_content(spec):
    response = spec["paths"][DELETE_PATH]["delete"]["responses"]["204"]

    assert "content" not in response


def test_every_delete_error_status_is_documented_with_a_code(spec):
    responses = spec["paths"][DELETE_PATH]["delete"]["responses"]

    assert set(responses) == DELETE_ERROR_STATUSES | {"204"}
    for status in ("409", "429", "503"):
        assert status not in responses
    for status in DELETE_ERROR_STATUSES:
        schema = resolve(
            spec, responses[status]["content"]["application/json"]["schema"]
        )
        assert "code" in schema["properties"]


def test_the_delete_400_names_the_field_in_params(spec):
    schema = resolve(
        spec,
        spec["paths"][DELETE_PATH]["delete"]["responses"]["400"]["content"][
            "application/json"
        ]["schema"],
    )

    assert "params" in schema["properties"]


def test_the_delete_cookie_session_security_is_declared(spec):
    assert spec["paths"][DELETE_PATH]["delete"]["security"] == [{"cookieAuth": []}]


def test_the_delete_view_limits_the_request_body():
    from apps.photos.views import AssetPhotoView

    assert AssetPhotoView.limits_request_body is True


def test_the_delete_view_answers_413_to_a_body_over_the_cap(
    owner_client, asset, storage_root
):
    response = owner_client.generic(
        "DELETE",
        f"/api/v1/assets/{asset.public_id}/photos/{uuid.uuid4()}/",
        data=bytes(15_745_025),
        content_type="multipart/form-data; boundary=x",
        headers={"X-CSRFToken": TOKEN},
    )

    assert response.status_code == 413
    assert response.json() == {"code": "payload_too_large"}


# La ruta pública de una foto

PUBLIC_PHOTO_PATH = "/api/v1/public/assets/{asset_id}/photos/{photo_id}/{size}/"


def test_the_public_photo_path_has_only_a_get(spec):
    assert set(spec["paths"][PUBLIC_PHOTO_PATH]) == {"get"}


def test_the_public_photo_operation_id_the_tag_and_the_empty_security(spec):
    operation = spec["paths"][PUBLIC_PHOTO_PATH]["get"]

    assert operation["operationId"] == "getPublicAssetPhoto"
    assert operation["tags"] == ["public"]
    assert operation["security"] == [{}]


def test_the_public_photo_size_is_a_path_parameter_with_two_values(spec):
    parameters = spec["paths"][PUBLIC_PHOTO_PATH]["get"]["parameters"]
    by_name = {parameter["name"]: parameter for parameter in parameters}

    assert set(by_name) == {"asset_id", "photo_id", "size"}
    assert all(parameter["in"] == "path" for parameter in parameters)
    assert by_name["size"]["schema"]["enum"] == ["large", "thumb"]


def test_the_public_photo_200_is_a_binary_webp_and_nothing_else(spec):
    response = spec["paths"][PUBLIC_PHOTO_PATH]["get"]["responses"]["200"]

    assert set(response["content"]) == {"image/webp"}
    assert response["content"]["image/webp"]["schema"] == {
        "type": "string",
        "format": "binary",
    }


def test_every_public_photo_error_status_is_documented_with_a_code(spec):
    responses = spec["paths"][PUBLIC_PHOTO_PATH]["get"]["responses"]

    assert set(responses) == {"200", "400", "404", "405", "429", "503"}
    for status in ("400", "404", "405", "429", "503"):
        schema = responses[status]["content"]["application/json"]["schema"]
        assert schema == {"$ref": "#/components/schemas/ApiError"}


# La ruta privada de una foto

OWN_PHOTO_PATH = "/api/v1/me/assets/{asset_id}/photos/{photo_id}/{size}/"


def test_the_own_photo_path_has_only_a_get(spec):
    assert set(spec["paths"][OWN_PHOTO_PATH]) == {"get"}


def test_the_own_photo_operation_id_the_tag_and_the_cookie_security(spec):
    operation = spec["paths"][OWN_PHOTO_PATH]["get"]

    assert operation["operationId"] == "getOwnAssetPhoto"
    assert operation["tags"] == ["photos"]
    assert operation["security"] == [{"cookieAuth": []}]


def test_the_own_photo_size_is_a_path_parameter_with_two_values(spec):
    parameters = spec["paths"][OWN_PHOTO_PATH]["get"]["parameters"]
    by_name = {parameter["name"]: parameter for parameter in parameters}

    assert set(by_name) == {"asset_id", "photo_id", "size"}
    assert all(parameter["in"] == "path" for parameter in parameters)
    assert by_name["size"]["schema"]["enum"] == ["large", "thumb"]


def test_the_own_photo_200_is_a_binary_webp_and_nothing_else(spec):
    response = spec["paths"][OWN_PHOTO_PATH]["get"]["responses"]["200"]

    assert set(response["content"]) == {"image/webp"}
    assert response["content"]["image/webp"]["schema"] == {
        "type": "string",
        "format": "binary",
    }


def test_every_own_photo_error_status_is_documented_with_a_code(spec):
    responses = spec["paths"][OWN_PHOTO_PATH]["get"]["responses"]

    assert set(responses) == {"200", "400", "401", "403", "404", "405", "429", "503"}
    for status in ("400", "401", "403", "404", "405", "429", "503"):
        schema = responses[status]["content"]["application/json"]["schema"]
        assert schema == {"$ref": "#/components/schemas/ApiError"}
