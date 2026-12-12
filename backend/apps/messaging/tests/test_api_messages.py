import uuid
from datetime import timedelta

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.assets.models import Asset
from apps.messaging.models import Conversation, Message
from apps.messaging.rules import MESSAGES_PER_WINDOW
from apps.messaging.tests.conftest import NOW
from apps.messaging.tests.helpers import (
    logged_in,
    messages_url,
    post_json,
    use_timer,
)

pytestmark = pytest.mark.django_db

MESSAGE_KEYS = {"id", "text", "created_at", "from_me"}


@pytest.fixture
def history(conversation, make_message):
    # Mensajes con el texto «m0», «m1»… en orden de creación
    def build(count, **fields):
        return [
            make_message(
                text=f"m{number}",
                created_at=NOW + timedelta(seconds=number),
                **fields,
            )
            for number in range(count)
        ]

    return build


def listing(user, conversation, **query):
    return logged_in(user).get(messages_url(conversation.public_id), query)


def texts(response):
    return [item["text"] for item in response.json()["results"]]


def send(user, conversation, text="hola", client_id=None, **extra):
    body = {"client_id": client_id or str(uuid.uuid4()), "text": text}
    return post_json(
        logged_in(user), messages_url(conversation.public_id), body, **extra
    )


# Historial


def test_the_history_is_empty_without_messages(conversation, interested):
    response = listing(interested, conversation)

    assert response.status_code == 200
    assert response.json() == {"results": [], "has_more": False}


def test_a_message_has_exactly_the_planned_keys(
    history, conversation, interested, owner
):
    history(1)

    response = listing(owner, conversation)

    message = response.json()["results"][0]
    assert set(response.json()) == {"results", "has_more"}
    assert set(message) == MESSAGE_KEYS
    assert uuid.UUID(message["id"]).version == 4
    assert message["text"] == "m0"
    assert message["created_at"] == "2026-12-11T12:00:00Z"
    assert message["from_me"] is False


def test_from_me_depends_on_who_asks(history, conversation, interested, owner):
    history(1)

    assert listing(interested, conversation).json()["results"][0]["from_me"] is True
    assert listing(owner, conversation).json()["results"][0]["from_me"] is False


def test_the_default_page_is_the_last_thirty_in_ascending_order(
    history, conversation, interested
):
    history(35)

    response = listing(interested, conversation)

    assert texts(response) == [f"m{number}" for number in range(5, 35)]
    assert response.json()["has_more"] is True


def test_the_limit_can_go_up_to_fifty(history, conversation, interested):
    history(55)

    response = listing(interested, conversation, limit=50)

    assert len(response.json()["results"]) == 50
    assert response.json()["has_more"] is True


def test_a_small_limit_gives_that_many(history, conversation, interested):
    history(5)

    response = listing(interested, conversation, limit=2)

    assert texts(response) == ["m3", "m4"]


@pytest.mark.parametrize("limit", ["0", "51", "1x", "", "-1", "abc", "١"])
def test_a_limit_out_of_range_or_not_ascii_digits_is_a_400(
    history, conversation, interested, limit
):
    response = listing(interested, conversation, limit=limit)

    assert response.status_code == 400
    assert response.json() == {
        "code": "invalid_parameters",
        "params": {"limit": "limit_invalid"},
    }


def test_a_repeated_limit_is_a_400(conversation, interested):
    response = logged_in(interested).get(
        messages_url(conversation.public_id) + "?limit=1&limit=2"
    )

    assert response.status_code == 400
    assert response.json()["params"] == {"limit": "limit_invalid"}


def test_before_gives_the_messages_older_than_that_one(
    history, conversation, interested
):
    made = history(6)

    response = listing(interested, conversation, before=made[4].public_id, limit=2)

    assert texts(response) == ["m2", "m3"]
    assert response.json()["has_more"] is True


def test_the_pages_do_not_overlap_or_leave_gaps_when_messages_arrive_between(
    history, conversation, interested, make_message
):
    made = history(70)
    first = listing(interested, conversation, limit=50)
    make_message(text="llega entre páginas")
    second = listing(
        interested,
        conversation,
        before=first.json()["results"][0]["id"],
        limit=50,
    )

    assert texts(first) == [f"m{number}" for number in range(20, 70)]
    assert texts(second) == [f"m{number}" for number in range(20)]
    assert second.json()["has_more"] is False
    assert len(made) == 70


@pytest.mark.parametrize(
    "before",
    ["no-es-un-uuid", "", str(uuid.uuid4()), str(uuid.uuid4()) + "0", "x" * 37],
)
def test_a_before_that_is_malformed_or_unknown_is_a_400(
    history, conversation, interested, before
):
    history(2)

    response = listing(interested, conversation, before=before)

    assert response.status_code == 400
    assert response.json() == {
        "code": "invalid_parameters",
        "params": {"before": "cursor_invalid"},
    }


def test_a_before_of_another_conversation_is_a_400(
    history, conversation, interested, make_conversation, make_asset, make_message
):
    history(2)
    other = make_conversation(the_asset=make_asset(title="Otro"))
    foreign = make_message(the_conversation=other)

    response = listing(interested, conversation, before=foreign.public_id)

    assert response.status_code == 400
    assert response.json()["params"] == {"before": "cursor_invalid"}


def test_an_uppercase_before_is_not_canonical(history, conversation, interested):
    made = history(2)

    response = listing(interested, conversation, before=str(made[1].public_id).upper())

    assert response.status_code == 400


def test_the_history_makes_the_same_queries_with_two_and_with_forty_messages(
    history, conversation, interested
):
    client = logged_in(interested)

    def queries():
        with CaptureQueriesContext(connection) as captured:
            assert client.get(messages_url(conversation.public_id)).status_code == 200
        return len(captured.captured_queries)

    history(2)
    few = queries()
    history(38)

    assert queries() == few


def test_the_conversation_goes_on_with_the_asset_paused_or_the_owner_inactive(
    history, conversation, interested, owner, asset
):
    history(2)
    Asset.objects.filter(pk=asset.pk).update(status="paused")
    owner.is_active = False
    owner.save()

    assert listing(interested, conversation).status_code == 200
    assert send(interested, conversation).status_code == 201


# Envío


def test_sending_stores_the_message_and_answers_201_with_its_shape(
    conversation, interested
):
    client_id = str(uuid.uuid4())

    response = send(interested, conversation, text="  hola  ", client_id=client_id)

    assert response.status_code == 201
    stored = Message.objects.get()
    assert response.json() == {
        "id": str(stored.public_id),
        "text": "hola",
        "created_at": response.json()["created_at"],
        "from_me": True,
    }
    assert str(stored.client_id) == client_id
    assert Conversation.objects.get().last_message_at == stored.created_at


def test_the_owner_can_answer_once_the_interested_has_written(
    conversation, interested, owner
):
    assert send(interested, conversation).status_code == 201

    response = send(owner, conversation, text="respuesta")

    assert response.status_code == 201
    assert response.json()["from_me"] is True
    assert Message.objects.count() == 2


def test_the_owner_cannot_write_in_a_conversation_without_messages(conversation, owner):
    response = send(owner, conversation)

    assert response.status_code == 404
    assert not Message.objects.exists()


def test_retrying_with_the_same_client_id_answers_200_with_the_same_message(
    conversation, interested
):
    client_id = str(uuid.uuid4())

    first = send(interested, conversation, client_id=client_id)
    second = send(interested, conversation, client_id=client_id)

    assert (first.status_code, second.status_code) == (201, 200)
    assert second.json() == first.json()
    assert Message.objects.count() == 1


def test_the_same_client_id_with_another_text_is_a_400(conversation, interested):
    client_id = str(uuid.uuid4())
    send(interested, conversation, text="uno", client_id=client_id)

    response = send(interested, conversation, text="otro", client_id=client_id)

    assert response.status_code == 400
    assert response.json() == {
        "code": "invalid_fields",
        "params": {"client_id": ["client_id_reused"]},
    }
    assert Message.objects.count() == 1


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        ("", "text_empty"),
        ("   \n  ", "text_empty"),
        (None, "text_empty"),
        ("​​", "text_invisible"),
        ("ㅤ", "text_invisible"),
        ("⠀", "text_invisible"),
        ("a" * 2001, "text_too_long"),
        ("‮ hola", "text_forbidden_character"),
        ("a\tb", "text_forbidden_character"),
        ("a\x00b", "text_forbidden_character"),
        ("a\x85b", "text_forbidden_character"),
    ],
)
def test_a_text_that_is_not_valid_is_a_400_with_its_reason_and_stores_nothing(
    conversation, interested, text, reason
):
    body = {"client_id": str(uuid.uuid4())}
    if text is not None:
        body["text"] = text

    response = post_json(
        logged_in(interested), messages_url(conversation.public_id), body
    )

    assert response.status_code == 400
    assert response.json() == {
        "code": "invalid_fields",
        "params": {"text": [reason]},
    }
    assert not Message.objects.exists()


def test_a_lone_surrogate_arriving_in_json_is_a_forbidden_character(
    conversation, interested
):
    body = f'{{"client_id": "{uuid.uuid4()}", "text": "a\\ud800b"}}'

    response = post_json(
        logged_in(interested), messages_url(conversation.public_id), body
    )

    assert response.status_code == 400
    assert response.json()["params"] == {"text": ["text_forbidden_character"]}
    assert not Message.objects.exists()


def test_two_thousand_code_points_pass_and_html_is_stored_as_it_came(
    conversation, interested
):
    assert send(interested, conversation, text="\U0001f600" * 2000).status_code == 201

    response = send(interested, conversation, text="<b>x</b>")

    assert response.status_code == 201
    assert response.json()["text"] == "<b>x</b>"


def test_the_line_endings_are_unified_in_the_stored_text(conversation, interested):
    response = send(interested, conversation, text="uno\r\ndos\rtres")

    assert response.json()["text"] == "uno\ndos\ntres"


@pytest.mark.parametrize(
    "client_id", [None, "", "no-es-un-uuid", "A" * 36, str(uuid.uuid4()).upper()]
)
def test_a_client_id_that_is_not_canonical_is_a_400(
    conversation, interested, client_id
):
    body = {"text": "hola"}
    if client_id is not None:
        body["client_id"] = client_id

    response = post_json(
        logged_in(interested), messages_url(conversation.public_id), body
    )

    assert response.status_code == 400
    assert response.json() == {
        "code": "invalid_fields",
        "params": {"client_id": ["client_id_invalid"]},
    }
    assert not Message.objects.exists()


def test_a_client_id_of_the_wrong_type_is_an_invalid_request(conversation, interested):
    response = post_json(
        logged_in(interested),
        messages_url(conversation.public_id),
        {"client_id": 5, "text": "hola"},
    )

    assert response.json() == {"code": "invalid_request"}


def test_a_text_of_the_wrong_type_is_an_invalid_request(conversation, interested):
    response = post_json(
        logged_in(interested),
        messages_url(conversation.public_id),
        {"client_id": str(uuid.uuid4()), "text": ["a"]},
    )

    assert response.status_code == 400
    assert response.json() == {"code": "invalid_request"}


def test_a_body_over_the_limit_is_a_413_without_being_read(conversation, interested):
    response = logged_in(interested).post(
        messages_url(conversation.public_id),
        "{}",
        content_type="application/json",
        CONTENT_LENGTH="24577",
    )

    assert response.status_code == 413
    assert response.json() == {"code": "payload_too_large"}


def test_a_body_of_exactly_the_limit_is_read(conversation, interested):
    head = f'{{"client_id": "{uuid.uuid4()}", "text": "hola"'
    body = head + " " * (24576 - len(head) - 1) + "}"
    assert len(body.encode()) == 24576

    response = post_json(
        logged_in(interested), messages_url(conversation.public_id), body
    )

    assert response.status_code == 201


def test_a_body_that_is_not_json_is_an_invalid_request(conversation, interested):
    response = logged_in(interested).post(
        messages_url(conversation.public_id), "text=hola", content_type="text/plain"
    )

    assert response.status_code == 400
    assert response.json() == {"code": "invalid_request"}


def test_the_twenty_first_message_in_a_minute_is_a_429_and_saves_nothing(
    conversation, interested, monkeypatch
):
    for _ in range(MESSAGES_PER_WINDOW):
        assert send(interested, conversation).status_code == 201

    response = send(interested, conversation)

    assert response.status_code == 429
    body = response.json()
    assert body["code"] == "throttled"
    assert 1 <= body["retry_after"] <= 60
    assert response["Retry-After"] == str(body["retry_after"])
    assert Message.objects.count() == MESSAGES_PER_WINDOW


def test_an_invalid_text_does_not_spend_the_message_limit(conversation, interested):
    for _ in range(25):
        assert send(interested, conversation, text="").status_code == 400

    assert send(interested, conversation).status_code == 201


def test_sending_does_not_spend_the_read_allowance(
    monkeypatch, conversation, interested
):
    use_timer(monkeypatch)
    for _ in range(MESSAGES_PER_WINDOW):
        send(interested, conversation)

    for _ in range(120):
        assert listing(interested, conversation).status_code == 200


def test_the_reads_allowance_covers_the_history(
    monkeypatch, history, conversation, interested
):
    use_timer(monkeypatch)
    client = logged_in(interested)
    for _ in range(120):
        assert client.get(messages_url(conversation.public_id)).status_code == 200

    response = client.get(messages_url(conversation.public_id))

    assert response.status_code == 429
    assert response["Retry-After"] == str(response.json()["retry_after"])


def test_a_400_in_the_history_does_not_spend_the_read_allowance(
    monkeypatch, conversation, interested
):
    use_timer(monkeypatch)
    client = logged_in(interested)
    for _ in range(130):
        assert (
            client.get(messages_url(conversation.public_id), {"limit": "0"}).status_code
            == 400
        )

    assert client.get(messages_url(conversation.public_id)).status_code == 200
