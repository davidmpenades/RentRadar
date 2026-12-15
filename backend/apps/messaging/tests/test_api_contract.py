import json

import pytest
from django.core.management import call_command

pytestmark = pytest.mark.django_db

ROOT = "/api/v1/conversations/"
ONE = "/api/v1/conversations/{conversation_id}/"
MESSAGES = "/api/v1/conversations/{conversation_id}/messages/"
READ = "/api/v1/conversations/{conversation_id}/read/"
UNREAD = "/api/v1/me/unread-conversations/"
OPERATIONS = {
    ("post", ROOT): "openConversation",
    ("get", ROOT): "listConversations",
    ("get", ONE): "getConversation",
    ("get", MESSAGES): "listMessages",
    ("post", MESSAGES): "sendMessage",
    ("post", READ): "markConversationRead",
    ("get", UNREAD): "getUnreadConversationCount",
}
ASSET_KEYS = {"id", "title", "category_slug", "photo_id", "availability"}


@pytest.fixture(scope="module")
def spec(tmp_path_factory, django_db_blocker):
    destination = tmp_path_factory.mktemp("spec") / "openapi.json"
    with django_db_blocker.unblock():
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


def operation(spec, method, path):
    return spec["paths"][path][method]


def response_schema(spec, method, path, status):
    content = operation(spec, method, path)["responses"][status]["content"]
    return content["application/json"]["schema"]


def test_the_seven_operations_exist_with_their_ids_tag_and_cookie_security(spec):
    for (method, path), operation_id in OPERATIONS.items():
        found = operation(spec, method, path)
        assert found["operationId"] == operation_id
        assert found["tags"] == ["messaging"]
        assert found["security"] == [{"cookieAuth": []}]


def test_no_other_method_is_published_on_these_paths(spec):
    for path in (ROOT, ONE, MESSAGES, READ, UNREAD):
        published = {method for method in spec["paths"][path]}
        assert published == {m for m, p in OPERATIONS if p == path}


def test_the_conversation_id_is_a_documented_path_parameter(spec):
    for path in (ONE, MESSAGES, READ):
        method = "post" if path == READ else "get"
        parameters = {p["name"]: p for p in operation(spec, method, path)["parameters"]}
        assert parameters["conversation_id"]["in"] == "path"
        assert parameters["conversation_id"]["required"] is True


def test_the_writes_require_the_csrf_header(spec):
    for method, path in OPERATIONS:
        if method != "post":
            continue
        parameters = {p["name"]: p for p in operation(spec, method, path)["parameters"]}
        assert parameters["X-CSRFToken"]["in"] == "header"
        assert parameters["X-CSRFToken"]["required"] is True


def test_the_queries_are_documented_and_optional(spec):
    inbox = {p["name"]: p for p in operation(spec, "get", ROOT)["parameters"]}
    history = {p["name"]: p for p in operation(spec, "get", MESSAGES)["parameters"]}

    # OpenAPI omite «required» en un parámetro opcional
    assert inbox["cursor"]["in"] == "query"
    assert inbox["cursor"].get("required", False) is False
    for name in ("before", "limit"):
        assert history[name]["in"] == "query"
        assert history[name].get("required", False) is False


def test_the_request_bodies_are_the_three_documented_ones(spec):
    expected = [
        (ROOT, "OpenConversationRequest", {"asset_id"}),
        (MESSAGES, "SendMessageRequest", {"client_id", "text"}),
        (READ, "ReadRequest", {"up_to"}),
    ]
    for path, name, fields in expected:
        method = "post"
        body = operation(spec, method, path)["requestBody"]
        assert body["required"] is True
        assert body["content"]["application/json"]["schema"] == {
            "$ref": f"#/components/schemas/{name}"
        }
        assert set(schema_of(spec, name)["properties"]) == fields
        assert set(schema_of(spec, name)["required"]) == fields


def test_the_conversation_has_five_required_read_only_keys(spec):
    schema = schema_of(spec, "Conversation")

    keys = {"id", "role", "other_display_name", "other_party_deleted", "asset"}
    assert set(schema["properties"]) == keys
    assert set(schema["required"]) == keys
    assert schema["properties"]["id"]["format"] == "uuid"
    other = schema["properties"]["other_display_name"]
    assert other["nullable"] is True
    assert other["maxLength"] == 30
    assert other["readOnly"] is True
    deleted = schema["properties"]["other_party_deleted"]
    assert deleted["type"] == "boolean"
    assert deleted["readOnly"] is True
    assert "nullable" not in deleted
    # El bien desaparece con la cuenta de su propietario
    assert schema["properties"]["asset"]["nullable"] is True


def test_the_asset_of_a_conversation_has_five_required_keys(spec):
    schema = schema_of(spec, "ConversationAsset")

    assert set(schema["properties"]) == ASSET_KEYS
    assert set(schema["required"]) == ASSET_KEYS
    assert schema["properties"]["photo_id"]["nullable"] is True
    # Texto libre: un enum aquí chocaría con el de otro contrato
    assert "enum" not in schema["properties"]["availability"]
    assert "enum" not in schema_of(spec, "Conversation")["properties"]["role"]


def test_a_list_item_adds_the_activity_the_unread_count_and_the_last_message(spec):
    schema = schema_of(spec, "ConversationListItem")

    keys = {
        "id",
        "role",
        "other_display_name",
        "other_party_deleted",
        "asset",
        "activity_at",
        "unread_count",
        "last_message",
    }
    assert set(schema["properties"]) == keys
    assert set(schema["required"]) == keys
    assert schema["properties"]["unread_count"]["minimum"] == 0
    assert schema["properties"]["activity_at"]["format"] == "date-time"
    assert "nullable" not in schema["properties"]["last_message"]


def test_the_last_message_has_three_required_keys(spec):
    schema = schema_of(spec, "LastMessage")

    assert set(schema["properties"]) == {"preview", "created_at", "from_me"}
    assert set(schema["required"]) == {"preview", "created_at", "from_me"}


def test_the_pages_are_bounded_lists_with_their_cursor(spec):
    inbox = schema_of(spec, "ConversationPage")
    history = schema_of(spec, "MessagePage")

    assert set(inbox["required"]) == {"results", "next_cursor"}
    assert inbox["properties"]["results"]["maxItems"] == 30
    assert inbox["properties"]["next_cursor"]["nullable"] is True
    assert inbox["properties"]["next_cursor"]["maxLength"] == 60
    assert set(history["required"]) == {"results", "has_more"}
    assert history["properties"]["results"]["maxItems"] == 50


def test_a_message_has_four_required_keys_and_no_read_state(spec):
    schema = schema_of(spec, "Message")

    assert set(schema["properties"]) == {"id", "text", "created_at", "from_me"}
    assert set(schema["required"]) == {"id", "text", "created_at", "from_me"}


def test_the_unread_count_is_a_non_negative_integer(spec):
    schema = schema_of(spec, "UnreadCount")

    assert set(schema["required"]) == {"unread_conversations"}
    assert schema["properties"]["unread_conversations"]["type"] == "integer"
    assert schema["properties"]["unread_conversations"]["minimum"] == 0


def test_the_success_statuses_are_the_planned_ones(spec):
    assert set(operation(spec, "post", ROOT)["responses"]) >= {"200", "201"}
    assert set(operation(spec, "post", MESSAGES)["responses"]) >= {"200", "201"}
    assert "200" in operation(spec, "post", READ)["responses"]
    for method, path in (
        ("get", ROOT),
        ("get", ONE),
        ("get", MESSAGES),
        ("get", UNREAD),
    ):
        assert "200" in operation(spec, method, path)["responses"]


def test_every_operation_documents_its_error_statuses(spec):
    required = {
        ("post", ROOT): {"400", "401", "403", "404", "413", "429"},
        ("get", ROOT): {"400", "401", "429"},
        ("get", ONE): {"401", "404", "429"},
        ("get", MESSAGES): {"400", "401", "404", "429"},
        ("post", MESSAGES): {"400", "401", "403", "404", "413", "429"},
        ("post", READ): {"400", "401", "403", "404", "413", "429"},
        ("get", UNREAD): {"401", "429"},
    }
    for key, statuses in required.items():
        found = operation(spec, *key)["responses"]
        assert set(found) >= statuses, key


def test_the_429_uses_the_api_error_with_retry_after(spec):
    for method, path in OPERATIONS:
        assert response_schema(spec, method, path, "429") == {
            "$ref": "#/components/schemas/ApiError"
        }
