import json

import pytest
from django.core.management import call_command
from rest_framework import serializers

from apps.users.serializers import (
    LoginErrorSerializer,
    LoginRequestSerializer,
    LoginResultSerializer,
    RegistrationErrorSerializer,
    RegistrationRequestSerializer,
    SessionSerializer,
    SessionUserSerializer,
)

REGISTER_PATH = "/api/v1/auth/register/"
SESSION_PATH = "/api/v1/auth/session/"
LOGOUT_PATH = "/api/v1/auth/logout/"
LOGIN_PATH = "/api/v1/auth/login/"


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


def json_schema(content):
    return content["content"]["application/json"]["schema"]


def component_name(node):
    return node["$ref"].rsplit("/", 1)[-1]


def test_the_registration_is_a_post_with_its_operation_and_tag(spec):
    path = spec["paths"][REGISTER_PATH]

    assert set(path) == {"post"}
    assert path["post"]["operationId"] == "registerAccount"
    assert path["post"]["tags"] == ["auth"]


def test_the_registration_requires_the_csrf_header_and_nothing_else(spec):
    parameters = spec["paths"][REGISTER_PATH]["post"]["parameters"]

    assert parameters == [
        {
            "in": "header",
            "name": "X-CSRFToken",
            "schema": {"type": "string"},
            "required": True,
            "description": parameters[0]["description"],
        }
    ]


def test_the_registration_body_has_only_email_and_password(spec):
    operation = spec["paths"][REGISTER_PATH]["post"]
    body = json_schema(operation["requestBody"])

    assert component_name(body) == "RegistrationRequest"
    schema = resolve(spec, body)
    assert set(schema["properties"]) == {"email", "password"}
    assert set(schema["required"]) == {"email", "password"}


def test_the_registration_documents_each_answer_and_its_component(spec):
    responses = spec["paths"][REGISTER_PATH]["post"]["responses"]

    assert set(responses) == {"201", "400", "403", "405", "413", "429"}
    assert component_name(json_schema(responses["201"])) == "RegistrationPending"
    assert component_name(json_schema(responses["400"])) == "RegistrationError"
    for status in ("403", "405", "413", "429"):
        assert component_name(json_schema(responses[status])) == "ApiError"


def test_the_registration_documents_no_cookie_in_any_answer(spec):
    responses = spec["paths"][REGISTER_PATH]["post"]["responses"]

    for status in responses:
        assert "headers" not in responses[status]


def test_the_pending_component_has_only_a_status_with_one_value(spec):
    pending = spec["components"]["schemas"]["RegistrationPending"]

    assert set(pending["properties"]) == {"status"}
    assert pending["required"] == ["status"]
    (status_ref,) = pending["properties"]["status"]["allOf"]
    assert resolve(spec, status_ref)["enum"] == ["pending_approval"]


def test_the_session_component_has_a_nullable_user_with_only_the_email(spec):
    schemas = spec["components"]["schemas"]

    session = schemas["Session"]
    assert set(session["properties"]) == {"user"}
    assert session["required"] == ["user"]
    user = session["properties"]["user"]
    assert user["nullable"] is True
    assert [component_name(ref) for ref in user["allOf"]] == ["SessionUser"]
    assert set(schemas["SessionUser"]["properties"]) == {"email"}
    assert schemas["SessionUser"]["required"] == ["email"]


def test_the_registration_error_has_optional_params_of_code_lists(spec):
    error = spec["components"]["schemas"]["RegistrationError"]

    assert set(error["properties"]) == {"code", "params"}
    assert error["required"] == ["code"]
    params = error["properties"]["params"]
    assert params["type"] == "object"
    assert params["additionalProperties"] == {
        "type": "array",
        "items": {"type": "string"},
    }


def test_the_session_is_a_get_with_its_operation_and_tag(spec):
    path = spec["paths"][SESSION_PATH]

    assert set(path) == {"get"}
    assert path["get"]["operationId"] == "getCurrentSession"
    assert path["get"]["tags"] == ["auth"]


def test_the_session_reads_the_session_cookie_and_takes_no_input(spec):
    operation = spec["paths"][SESSION_PATH]["get"]

    assert {"cookieAuth": []} in operation["security"]
    assert "parameters" not in operation
    assert "requestBody" not in operation
    assert spec["components"]["securitySchemes"]["cookieAuth"] == {
        "type": "apiKey",
        "in": "cookie",
        "name": "sessionid",
    }


def test_the_session_documents_each_answer_and_the_cookies_it_sets(spec):
    responses = spec["paths"][SESSION_PATH]["get"]["responses"]

    assert set(responses) == {"200", "405"}
    assert component_name(json_schema(responses["200"])) == "Session"
    assert component_name(json_schema(responses["405"])) == "ApiError"
    assert set(responses["200"]["headers"]) == {"Set-Cookie"}
    assert "headers" not in responses["405"]


def test_the_logout_is_a_post_with_its_operation_and_tag(spec):
    path = spec["paths"][LOGOUT_PATH]

    assert set(path) == {"post"}
    assert path["post"]["operationId"] == "logout"
    assert path["post"]["tags"] == ["auth"]


def test_the_logout_requires_the_csrf_header_and_has_no_body(spec):
    operation = spec["paths"][LOGOUT_PATH]["post"]
    parameters = operation["parameters"]

    assert parameters == [
        {
            "in": "header",
            "name": "X-CSRFToken",
            "schema": {"type": "string"},
            "required": True,
            "description": parameters[0]["description"],
        }
    ]
    assert "requestBody" not in operation


def test_the_logout_answers_204_without_a_body_and_documents_its_cookie(spec):
    responses = spec["paths"][LOGOUT_PATH]["post"]["responses"]

    assert set(responses) == {"204", "403", "405"}
    assert "content" not in responses["204"]
    assert set(responses["204"]["headers"]) == {"Set-Cookie"}
    for status in ("403", "405"):
        assert component_name(json_schema(responses[status])) == "ApiError"
        assert "headers" not in responses[status]


def test_the_login_is_a_post_with_its_operation_and_tag(spec):
    path = spec["paths"][LOGIN_PATH]

    assert set(path) == {"post"}
    assert path["post"]["operationId"] == "login"
    assert path["post"]["tags"] == ["auth"]


def test_the_login_requires_the_csrf_header_and_nothing_else(spec):
    parameters = spec["paths"][LOGIN_PATH]["post"]["parameters"]

    assert parameters == [
        {
            "in": "header",
            "name": "X-CSRFToken",
            "schema": {"type": "string"},
            "required": True,
            "description": parameters[0]["description"],
        }
    ]


def test_the_login_body_has_only_email_and_password_both_required_and_nullable(spec):
    operation = spec["paths"][LOGIN_PATH]["post"]
    body = json_schema(operation["requestBody"])

    assert component_name(body) == "LoginRequest"
    schema = resolve(spec, body)
    assert set(schema["properties"]) == {"email", "password"}
    assert set(schema["required"]) == {"email", "password"}
    for field in ("email", "password"):
        assert schema["properties"][field]["type"] == "string"
        assert schema["properties"][field]["nullable"] is True


def test_the_login_documents_each_answer_and_its_component(spec):
    responses = spec["paths"][LOGIN_PATH]["post"]["responses"]

    assert set(responses) == {"200", "400", "403", "405", "413", "429"}
    assert component_name(json_schema(responses["200"])) == "LoginResult"
    assert component_name(json_schema(responses["400"])) == "LoginError"
    for status in ("403", "405", "413", "429"):
        assert component_name(json_schema(responses[status])) == "ApiError"


def test_the_login_success_documents_the_cookies_it_sets(spec):
    responses = spec["paths"][LOGIN_PATH]["post"]["responses"]

    assert set(responses["200"]["headers"]) == {"Set-Cookie"}
    for status in ("400", "403", "405", "413", "429"):
        assert "headers" not in responses[status]


def test_the_login_error_has_optional_params_of_code_lists(spec):
    error = spec["components"]["schemas"]["LoginError"]

    assert set(error["properties"]) == {"code", "params"}
    assert error["required"] == ["code"]
    params = error["properties"]["params"]
    assert params["type"] == "object"
    assert params["additionalProperties"] == {
        "type": "array",
        "items": {"type": "string"},
    }


def test_only_the_session_declares_the_cookie_authentication(spec):
    declaring = [
        path
        for path in (REGISTER_PATH, SESSION_PATH, LOGOUT_PATH, LOGIN_PATH)
        for operation in spec["paths"][path].values()
        if {"cookieAuth": []} in operation.get("security", [])
    ]

    assert declaring == [SESSION_PATH]


@pytest.mark.parametrize(
    ("serializer", "fields"),
    [
        (SessionUserSerializer, {"email"}),
        (SessionSerializer, {"user"}),
        (LoginResultSerializer, {"user", "propose_display_name"}),
        (RegistrationRequestSerializer, {"email", "password"}),
        (RegistrationErrorSerializer, {"code", "params"}),
        (LoginRequestSerializer, {"email", "password"}),
        (LoginErrorSerializer, {"code", "params"}),
    ],
)
def test_serializers_are_explicit_white_lists(serializer, fields):
    assert not issubclass(serializer, serializers.ModelSerializer)
    assert set(serializer().fields) == fields
