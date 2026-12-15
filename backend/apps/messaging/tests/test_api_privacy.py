import json
import uuid
from types import SimpleNamespace

import pytest
from django.contrib.sessions.models import Session
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext

from apps.messaging.models import Conversation, Message
from apps.messaging.rules import encode_inbox_cursor
from apps.messaging.tests.conftest import NOW
from apps.messaging.tests.helpers import (
    CONVERSATIONS,
    MISSING_ID,
    NOT_AUTHENTICATED,
    NOT_FOUND,
    UNREAD,
    conversation_url,
    logged_in,
    messages_url,
    messaging_queries,
    post_json,
    read_url,
    snapshot,
    use_timer,
)

pytestmark = pytest.mark.django_db

# (nombre, método, constructor de la dirección, cuerpo)
SCOPED = [
    ("detail", "get", conversation_url, None),
    ("history", "get", messages_url, None),
    ("send", "post", messages_url, {"client_id": str(uuid.uuid4()), "text": "hola"}),
    ("read", "post", read_url, {"up_to": MISSING_ID}),
]
SCOPED_IDS = [name for name, *_ in SCOPED]
MALFORMED_IDS = [
    "no-es-un-uuid",
    "0" * 37,
    "1234",
    "A" * 36,
    "00000000-0000-4000-8000-00000000000G",
    "%20",
]


def call(client, method, url, body):
    if method == "get":
        return client.get(url)
    return post_json(client, url, body)


@pytest.fixture
def written(conversation, make_message):
    return make_message(text="secreto")


# Un tercero


@pytest.mark.parametrize(("name", "method", "url", "body"), SCOPED, ids=SCOPED_IDS)
def test_a_third_person_gets_the_same_response_as_for_a_missing_id(
    name, method, url, body, conversation, written, stranger
):
    client = logged_in(stranger)

    foreign = call(client, method, url(conversation.public_id), body)
    missing = call(client, method, url(MISSING_ID), body)

    assert foreign.status_code == 404
    assert foreign.json() == NOT_FOUND
    assert snapshot(foreign) == snapshot(missing)


@pytest.mark.parametrize(("name", "method", "url", "body"), SCOPED, ids=SCOPED_IDS)
@pytest.mark.parametrize("malformed", MALFORMED_IDS)
def test_a_malformed_id_gets_the_same_response_as_a_missing_one(
    name, method, url, body, malformed, conversation, written, stranger
):
    client = logged_in(stranger)

    one = call(client, method, url(malformed), body)
    missing = call(client, method, url(MISSING_ID), body)

    assert one.status_code == 404
    assert snapshot(one) == snapshot(missing)


@pytest.mark.parametrize(("name", "method", "url", "body"), SCOPED, ids=SCOPED_IDS)
def test_the_owner_of_a_conversation_without_messages_gets_the_same_404(
    name, method, url, body, conversation, owner
):
    client = logged_in(owner)

    empty = call(client, method, url(conversation.public_id), body)
    missing = call(client, method, url(MISSING_ID), body)

    assert empty.status_code == 404
    assert snapshot(empty) == snapshot(missing)
    assert not Message.objects.exists()


@pytest.mark.parametrize(("name", "method", "url", "body"), SCOPED, ids=SCOPED_IDS)
def test_the_owner_gets_in_as_soon_as_there_is_a_message(
    name, method, url, body, conversation, owner, written
):
    response = call(logged_in(owner), method, url(conversation.public_id), body)

    assert response.status_code != 404


@pytest.mark.parametrize(("name", "method", "url", "body"), SCOPED, ids=SCOPED_IDS)
def test_a_third_person_changes_nothing(
    name, method, url, body, conversation, written, stranger
):
    before = list(Message.objects.values_list("pk", "text", "read_at"))

    call(logged_in(stranger), method, url(conversation.public_id), body)

    assert list(Message.objects.values_list("pk", "text", "read_at")) == before
    assert Conversation.objects.count() == 1


@pytest.mark.parametrize("name", ["detail", "history"])
def test_the_third_person_never_gets_a_trace_of_the_conversation(
    name, conversation, written, stranger, asset
):
    url = {"detail": conversation_url, "history": messages_url}[name]

    response = logged_in(stranger).get(url(conversation.public_id))

    body = response.content.decode()
    for secret in (
        "secreto",
        str(conversation.public_id),
        str(asset.public_id),
        asset.title,
    ):
        assert secret not in body


def test_a_foreign_body_gets_the_404_before_the_413_and_before_any_400(
    conversation, written, stranger
):
    client = logged_in(stranger)
    missing = post_json(client, messages_url(MISSING_ID), "{}")

    too_big = client.post(
        messages_url(conversation.public_id),
        "{}",
        content_type="application/json",
        CONTENT_LENGTH="999999",
    )
    not_json = post_json(client, messages_url(conversation.public_id), "no es json")
    wrong_type = client.post(
        messages_url(conversation.public_id), "x", content_type="text/plain"
    )

    assert snapshot(too_big) == snapshot(not_json) == snapshot(wrong_type)
    assert too_big.status_code == 404
    assert snapshot(too_big) == snapshot(missing)


def test_a_foreign_read_gets_the_404_before_any_400_of_the_body(
    conversation, written, stranger
):
    response = post_json(logged_in(stranger), read_url(conversation.public_id), "{}")

    assert response.status_code == 404


def test_the_404_is_not_a_429_even_with_the_read_allowance_spent(
    monkeypatch, conversation, written, stranger, interested
):
    use_timer(monkeypatch)
    client = logged_in(stranger)
    for _ in range(121):
        client.get(UNREAD)
    assert client.get(UNREAD).status_code == 429

    for name, method, url, body in SCOPED:
        response = call(client, method, url(conversation.public_id), body)
        assert response.status_code == 404, name


def test_the_404_of_a_foreign_send_is_not_a_429_with_the_message_limit_spent(
    conversation, written, interested, stranger, make_asset, make_conversation
):
    mine = make_conversation(the_asset=make_asset(title="Mío"), the_interested=stranger)
    for _ in range(20):
        assert (
            post_json(
                logged_in(stranger),
                messages_url(mine.public_id),
                {"client_id": str(uuid.uuid4()), "text": "hola"},
            ).status_code
            == 201
        )
    assert (
        post_json(
            logged_in(stranger),
            messages_url(mine.public_id),
            {"client_id": str(uuid.uuid4()), "text": "hola"},
        ).status_code
        == 429
    )

    response = post_json(
        logged_in(stranger),
        messages_url(conversation.public_id),
        {"client_id": str(uuid.uuid4()), "text": "hola"},
    )

    assert response.status_code == 404


def test_a_404_does_not_spend_the_read_allowance(
    monkeypatch, conversation, written, stranger
):
    use_timer(monkeypatch)
    client = logged_in(stranger)
    for _ in range(130):
        assert client.get(conversation_url(conversation.public_id)).status_code == 404

    assert client.get(UNREAD).status_code == 200


# Orden del límite de lecturas: participante, entrada, límite y después la consulta


@pytest.fixture
def own_message(conversation, written):
    return written


@pytest.fixture
def foreign(make_asset, make_conversation, stranger, make_message):
    theirs = make_conversation(
        the_asset=make_asset(title="Ajeno"), the_interested=stranger
    )
    message = make_message(the_conversation=theirs, sender=stranger, text="ajeno")
    return SimpleNamespace(conversation=theirs, message=message)


# (nombre, método, dirección, cuerpo, consulta pesada de la vista); todas con interested
VALID_READS = [
    ("list", "get", lambda ctx: CONVERSATIONS, None, "inbox_page"),
    (
        "detail",
        "get",
        lambda ctx: conversation_url(ctx.conversation.public_id),
        None,
        "conversation_detail",
    ),
    (
        "history",
        "get",
        lambda ctx: messages_url(ctx.conversation.public_id),
        None,
        "messages_page",
    ),
    (
        "read",
        "post",
        lambda ctx: read_url(ctx.conversation.public_id),
        lambda ctx: {"up_to": str(ctx.message.public_id)},
        "mark_read",
    ),
    ("unread", "get", lambda ctx: UNREAD, None, "unread_conversation_count"),
]
VALID_READ_IDS = [name for name, *_ in VALID_READS]
# (nombre, método, dirección, cuerpo, estado esperado)
REFUSED_READS = [
    ("detail-missing", "get", lambda ctx: conversation_url(MISSING_ID), None, 404),
    (
        "detail-foreign",
        "get",
        lambda ctx: conversation_url(ctx.foreign.conversation.public_id),
        None,
        404,
    ),
    ("history-missing", "get", lambda ctx: messages_url(MISSING_ID), None, 404),
    (
        "history-foreign",
        "get",
        lambda ctx: messages_url(ctx.foreign.conversation.public_id),
        None,
        404,
    ),
    (
        "history-limit",
        "get",
        lambda ctx: messages_url(ctx.conversation.public_id) + "?limit=0",
        None,
        400,
    ),
    (
        "history-before-missing",
        "get",
        lambda ctx: messages_url(ctx.conversation.public_id) + f"?before={MISSING_ID}",
        None,
        400,
    ),
    (
        "history-before-foreign",
        "get",
        lambda ctx: (
            messages_url(ctx.conversation.public_id)
            + f"?before={ctx.foreign.message.public_id}"
        ),
        None,
        400,
    ),
    ("list-cursor", "get", lambda ctx: CONVERSATIONS + "?cursor=basura", None, 400),
    (
        "list-cursor-foreign",
        "get",
        lambda ctx: (
            CONVERSATIONS
            + "?cursor="
            + encode_inbox_cursor(NOW, ctx.foreign.conversation.public_id)
        ),
        None,
        400,
    ),
    (
        "read-missing",
        "post",
        lambda ctx: read_url(MISSING_ID),
        {"up_to": MISSING_ID},
        404,
    ),
    (
        "read-foreign",
        "post",
        lambda ctx: read_url(ctx.foreign.conversation.public_id),
        lambda ctx: {"up_to": str(ctx.foreign.message.public_id)},
        404,
    ),
    (
        "read-empty-body",
        "post",
        lambda ctx: read_url(ctx.conversation.public_id),
        {},
        400,
    ),
    (
        "read-up-to-missing",
        "post",
        lambda ctx: read_url(ctx.conversation.public_id),
        {"up_to": MISSING_ID},
        400,
    ),
    (
        "read-up-to-foreign",
        "post",
        lambda ctx: read_url(ctx.conversation.public_id),
        lambda ctx: {"up_to": str(ctx.foreign.message.public_id)},
        400,
    ),
]
REFUSED_READ_IDS = [name for name, *_ in REFUSED_READS]


def resolved(value, ctx):
    return value(ctx) if callable(value) else value


def call_read(client, method, url, body, ctx):
    return call(client, method, resolved(url, ctx), resolved(body, ctx))


@pytest.fixture
def ctx(conversation, own_message, foreign):
    return SimpleNamespace(
        conversation=conversation, message=own_message, foreign=foreign
    )


def spend_the_allowance(client):
    for _ in range(120):
        assert client.get(UNREAD).status_code == 200
    assert client.get(UNREAD).status_code == 429


@pytest.mark.parametrize(
    ("name", "method", "url", "body", "heavy"), VALID_READS, ids=VALID_READ_IDS
)
def test_a_429_does_not_run_the_heavy_query(
    name, method, url, body, heavy, monkeypatch, ctx, interested
):
    use_timer(monkeypatch)
    client = logged_in(interested)
    spend_the_allowance(client)

    def forbidden(*args, **kwargs):
        raise AssertionError(f"{heavy} no debe ejecutarse con el límite agotado")

    monkeypatch.setattr(f"apps.messaging.views.{heavy}", forbidden)

    response = call_read(client, method, url, body, ctx)

    assert response.status_code == 429
    assert response["Retry-After"] == str(response.json()["retry_after"])


@pytest.mark.parametrize(
    ("name", "method", "url", "body", "expected"), REFUSED_READS, ids=REFUSED_READ_IDS
)
def test_a_404_or_a_400_is_never_a_429_with_the_allowance_spent(
    name, method, url, body, expected, monkeypatch, ctx, interested
):
    use_timer(monkeypatch)
    client = logged_in(interested)
    spend_the_allowance(client)

    response = call_read(client, method, url, body, ctx)

    assert response.status_code == expected


@pytest.mark.parametrize(
    ("name", "method", "url", "body", "expected"), REFUSED_READS, ids=REFUSED_READ_IDS
)
def test_hundreds_of_refused_reads_do_not_spend_the_allowance(
    name, method, url, body, expected, monkeypatch, ctx, interested
):
    use_timer(monkeypatch)
    client = logged_in(interested)
    for _ in range(125):
        assert call_read(client, method, url, body, ctx).status_code == expected

    assert client.get(UNREAD).status_code == 200
    assert client.get(conversation_url(ctx.conversation.public_id)).status_code == 200


# Visitante y cuenta desactivada


ALL_OPERATIONS = [
    ("open", "post", lambda _: CONVERSATIONS, {"asset_id": MISSING_ID}),
    ("list", "get", lambda _: CONVERSATIONS, None),
    *SCOPED,
    ("unread", "get", lambda _: UNREAD, None),
]
ALL_IDS = [name for name, *_ in ALL_OPERATIONS]


def assert_rejected_as_anonymous(response):
    assert response.status_code == 401
    assert response.json() == NOT_AUTHENTICATED
    assert response["WWW-Authenticate"] == "Session"
    assert response["Cache-Control"] == "no-store"


@pytest.mark.parametrize(("name", "method", "url", "body"), ALL_OPERATIONS, ids=ALL_IDS)
def test_the_visitor_gets_a_401_without_touching_messaging(
    name, method, url, body, conversation, written
):
    with CaptureQueriesContext(connection) as captured:
        response = call(Client(), method, url(conversation.public_id), body)

    assert_rejected_as_anonymous(response)
    assert not messaging_queries(captured)


@pytest.mark.parametrize(("name", "method", "url", "body"), ALL_OPERATIONS, ids=ALL_IDS)
def test_a_deactivated_account_gets_the_same_401_without_touching_messaging(
    name, method, url, body, conversation, written, interested
):
    client = logged_in(interested)
    visitor = call(Client(), method, url(conversation.public_id), body)
    interested.is_active = False
    interested.save()

    with CaptureQueriesContext(connection) as captured:
        response = call(client, method, url(conversation.public_id), body)

    assert snapshot(response) == snapshot(visitor)
    assert not messaging_queries(captured)
    assert Message.objects.count() == 1


@pytest.mark.parametrize("method", ["put", "patch", "delete"])
def test_the_visitor_gets_a_401_with_any_method_before_a_405(method, conversation):
    response = getattr(Client(), method)(conversation_url(conversation.public_id))

    assert_rejected_as_anonymous(response)


def test_an_anonymous_session_with_data_is_left_untouched(conversation, written):
    client = Client()
    stored = client.session
    stored["note"] = "dato"
    stored.save()
    key = client.cookies["sessionid"].value
    before = Session.objects.get(session_key=key)

    response = client.get(conversation_url(conversation.public_id))

    assert_rejected_as_anonymous(response)
    after = Session.objects.get(session_key=key)
    assert (after.session_data, after.expire_date) == (
        before.session_data,
        before.expire_date,
    )


# CSRF


@pytest.mark.parametrize(
    ("name", "method", "url", "body"),
    [operation for operation in ALL_OPERATIONS if operation[1] == "post"],
    ids=[name for name, method, *_ in ALL_OPERATIONS if method == "post"],
)
def test_a_write_without_the_csrf_token_is_a_403_and_changes_nothing(
    name, method, url, body, conversation, written, interested, csrf_client
):
    csrf_client.force_login(interested)

    response = post_json(csrf_client, url(conversation.public_id), body)

    assert response.status_code == 403
    assert response.json() == {"code": "csrf_failed"}
    assert Message.objects.count() == 1
    assert Message.objects.get().read_at is None


# Cabeceras


def test_every_answer_carries_no_store_and_vary_cookie(
    conversation, written, interested, owner
):
    client = logged_in(owner)
    responses = [
        client.get(CONVERSATIONS),
        client.get(conversation_url(conversation.public_id)),
        client.get(messages_url(conversation.public_id)),
        client.get(UNREAD),
        post_json(
            client, read_url(conversation.public_id), {"up_to": str(written.public_id)}
        ),
        post_json(
            client,
            messages_url(conversation.public_id),
            {"client_id": str(uuid.uuid4()), "text": "respuesta"},
        ),
        post_json(client, CONVERSATIONS, {"asset_id": MISSING_ID}),
        client.get(conversation_url(MISSING_ID)),
        Client().get(UNREAD),
    ]

    for response in responses:
        assert response["Cache-Control"] == "no-store", response.request["PATH_INFO"]
        assert "Cookie" in response["Vary"], response.request["PATH_INFO"]


# Ninguna fuga


def test_no_response_carries_an_email_or_an_internal_id(
    conversation, written, interested, owner, asset
):
    client = logged_in(interested)
    other = logged_in(owner)
    responses = [
        client.get(CONVERSATIONS),
        client.get(conversation_url(conversation.public_id)),
        client.get(messages_url(conversation.public_id)),
        client.get(UNREAD),
        other.get(CONVERSATIONS),
        other.get(messages_url(conversation.public_id)),
        post_json(
            other,
            messages_url(conversation.public_id),
            {"client_id": str(uuid.uuid4()), "text": "respuesta"},
        ),
        post_json(
            client, read_url(conversation.public_id), {"up_to": str(written.public_id)}
        ),
        post_json(client, CONVERSATIONS, {"asset_id": str(asset.public_id)}),
    ]

    for response in responses:
        body = response.content.decode()
        assert "@correo.es" not in body
        for forbidden in (
            "pk",
            "owner_id",
            "interested_id",
            "sender_id",
            "client_id",
            "read_at",
            "email",
            "location",
            "latitude",
        ):
            assert forbidden not in body


def test_the_responses_use_only_the_keys_of_the_whitelist(conversation, written, owner):
    client = logged_in(owner)
    seen = set()

    def keys_of(node):
        if isinstance(node, dict):
            seen.update(node)
            for value in node.values():
                keys_of(value)
        elif isinstance(node, list):
            for value in node:
                keys_of(value)

    for url in (
        CONVERSATIONS,
        conversation_url(conversation.public_id),
        messages_url(conversation.public_id),
        UNREAD,
    ):
        keys_of(json.loads(client.get(url).content))

    assert seen == {
        "results",
        "next_cursor",
        "id",
        "role",
        "other_display_name",
        "other_party_deleted",
        "asset",
        "title",
        "category_slug",
        "photo_id",
        "availability",
        "activity_at",
        "unread_count",
        "last_message",
        "preview",
        "created_at",
        "from_me",
        "has_more",
        "text",
        "unread_conversations",
    }


def test_the_response_to_a_participant_matches_no_foreign_conversation(
    conversation, written, interested, owner, make_asset, make_user, make_conversation
):
    stranger = make_user()
    theirs = make_conversation(
        the_asset=make_asset(owner_user=stranger, title="Ajeno"),
        the_owner=stranger,
    )
    Message.objects.create(
        conversation=theirs,
        sender=interested,
        client_id=uuid.uuid4(),
        text="de otro",
        created_at=NOW,
    )
    Conversation.objects.filter(pk=theirs.pk).update(last_message_at=NOW)
    third = make_user()

    body = logged_in(third).get(CONVERSATIONS).content.decode()

    assert "de otro" not in body
    assert "secreto" not in body
