import asyncio

import pytest

from apps.messaging.realtime.consumer import NoticeConsumer
from apps.messaging.realtime.registry import ConnectionRegistry
from apps.messaging.tests.communicator import WebsocketCommunicator
from apps.messaging.tests.helpers import scenario

KEY = "a" * 32
CONVERSATION = "11111111-1111-4111-8111-111111111111"
CLOSE = "websocket.close"
NOTICE_KEYS = {"type", "conversation_id", "unread_conversations"}


class Sessions:
    """Resolutor falso: devuelve cada respuesta en orden y repite la última."""

    def __init__(self, *answers):
        self.answers = list(answers)
        self.calls = []

    async def __call__(self, key):
        self.calls.append(key)
        answer = self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]
        if isinstance(answer, Exception):
            raise answer
        return answer


def connection_to(
    sessions,
    *,
    registry=None,
    cookie=f"sessionid={KEY}",
    address="203.0.113.5",
    revalidate_seconds=30,
    max_lifetime_seconds=3600,
):
    application = NoticeConsumer.as_asgi(
        resolve_session=sessions,
        registry=registry or ConnectionRegistry(),
        revalidate_seconds=revalidate_seconds,
        max_lifetime_seconds=max_lifetime_seconds,
    )
    headers = [(b"cookie", cookie.encode())] if cookie is not None else []
    return WebsocketCommunicator(
        application, "/ws/messaging/", headers=headers, client=(address, 40000)
    )


async def open_connection(sessions=None, **options):
    communicator = connection_to(sessions or Sessions(7), **options)
    connected, _ = await communicator.connect()
    assert connected is True
    return communicator


async def expect_close(communicator, code):
    assert await communicator.receive_output() == {"type": CLOSE, "code": code}
    assert await communicator.receive_nothing() is True


def notice(**extra):
    return {
        "type": "conversation.changed",
        "conversation_id": CONVERSATION,
        "unread_conversations": 3,
        **extra,
    }


# Autenticación: todo rechazo acepta y cierra después, sin enviar nada más


@scenario
async def test_a_live_session_stays_open_and_sends_nothing(layer):
    sessions = Sessions(7)
    communicator = await open_connection(sessions)

    assert await communicator.receive_nothing() is True
    assert sessions.calls == [KEY]
    await communicator.disconnect()


@scenario
async def test_without_the_session_cookie_it_closes_with_4401(layer):
    sessions = Sessions(7)
    communicator = connection_to(sessions, cookie=None)

    connected, _ = await communicator.connect()

    assert connected is True
    await expect_close(communicator, 4401)
    assert sessions.calls == []
    await communicator.disconnect()


@scenario
async def test_another_cookie_alone_closes_with_4401(layer):
    sessions = Sessions(7)
    communicator = connection_to(sessions, cookie="csrftoken=abc")

    await communicator.connect()

    await expect_close(communicator, 4401)
    assert sessions.calls == []
    await communicator.disconnect()


@scenario
async def test_the_session_cookie_is_found_among_others(layer):
    sessions = Sessions(7)
    communicator = await open_connection(
        sessions, cookie=f"csrftoken=abc; sessionid={KEY}; theme=dark"
    )

    assert sessions.calls == [KEY]
    await communicator.disconnect()


@scenario
async def test_a_session_that_does_not_resolve_closes_with_4401(layer):
    communicator = connection_to(Sessions(None))

    connected, _ = await communicator.connect()

    assert connected is True
    await expect_close(communicator, 4401)
    await communicator.disconnect()


@scenario
async def test_a_rejected_connection_never_joins_a_group(layer):
    communicator = connection_to(Sessions(None))
    await communicator.connect()
    await expect_close(communicator, 4401)

    assert layer.groups == {}
    await communicator.disconnect()


# El aviso: lista blanca, nunca el evento reenviado


@scenario
async def test_the_notice_carries_only_the_three_allowed_keys(layer):
    communicator = await open_connection(Sessions(7))

    await layer.group_send("u.7", notice(text="secreto", sender_id=3, extra={"a": 1}))

    delivered = await communicator.receive_json_from()
    assert delivered == {
        "type": "conversation.changed",
        "conversation_id": CONVERSATION,
        "unread_conversations": 3,
    }
    assert set(delivered) == NOTICE_KEYS
    await communicator.disconnect()


@scenario
async def test_a_notice_for_another_account_does_not_arrive(layer):
    communicator = await open_connection(Sessions(7))

    await layer.group_send("u.8", notice())

    assert await communicator.receive_nothing() is True
    await communicator.disconnect()


@scenario
@pytest.mark.parametrize("broken", ["missing", "wrong_id", "wrong_count", "negative"])
async def test_a_malformed_notice_is_dropped(layer, broken):
    communicator = await open_connection(Sessions(7))
    event = notice()
    if broken == "missing":
        del event["unread_conversations"]
    elif broken == "wrong_id":
        event["conversation_id"] = ["not", "text"]
    elif broken == "wrong_count":
        event["unread_conversations"] = "3"
    else:
        event["unread_conversations"] = -1

    await layer.group_send("u.7", event)

    assert await communicator.receive_nothing() is True
    await communicator.disconnect()


# Tramas del cliente


@scenario
@pytest.mark.parametrize("frame", [{"text_data": "{}"}, {"bytes_data": b"\x00"}])
async def test_any_client_frame_closes_with_4400(layer, frame):
    communicator = await open_connection(Sessions(7))

    await communicator.send_to(**frame)

    await expect_close(communicator, 4400)
    await communicator.disconnect()


@scenario
async def test_frames_after_closing_are_ignored(layer):
    communicator = await open_connection(Sessions(7))
    await communicator.send_to(text_data="one")
    await expect_close(communicator, 4400)

    await communicator.send_to(text_data="two")
    await communicator.send_to(bytes_data=b"three")

    assert await communicator.receive_nothing() is True
    await communicator.disconnect()


@scenario
async def test_notices_after_closing_are_ignored(layer):
    communicator = await open_connection(Sessions(7))
    await communicator.send_to(text_data="one")
    await expect_close(communicator, 4400)

    await layer.group_send("u.7", notice())

    assert await communicator.receive_nothing() is True
    await communicator.disconnect()


# Topes


@scenario
async def test_the_sixth_connection_of_an_account_replaces_the_oldest(layer):
    registry = ConnectionRegistry()
    sessions = Sessions(7)
    old = [await open_connection(sessions, registry=registry) for _ in range(5)]

    newest = await open_connection(sessions, registry=registry)

    await expect_close(old[0], 4429)
    for survivor in old[1:]:
        assert await survivor.receive_nothing() is True
    await layer.group_send("u.7", notice())
    assert (await newest.receive_json_from())["type"] == "conversation.changed"
    assert await old[0].receive_nothing() is True
    for communicator in [*old, newest]:
        await communicator.disconnect()


@scenario
async def test_the_connection_21_of_an_address_closes_with_4429(layer):
    registry = ConnectionRegistry()
    kept = [
        await open_connection(Sessions(number), registry=registry)
        for number in range(1, 21)
    ]

    refused = connection_to(Sessions(99), registry=registry)
    connected, _ = await refused.connect()

    assert connected is True
    await expect_close(refused, 4429)
    for communicator in kept:
        assert await communicator.receive_nothing() is True
    for communicator in [*kept, refused]:
        await communicator.disconnect()


@scenario
async def test_a_refused_connection_is_not_subscribed_to_its_group(layer):
    registry = ConnectionRegistry(per_address=1)
    first = await open_connection(Sessions(1), registry=registry)
    refused = connection_to(Sessions(2), registry=registry)
    await refused.connect()
    await expect_close(refused, 4429)

    await layer.group_send("u.2", notice())

    assert await refused.receive_nothing() is True
    await first.disconnect()
    await refused.disconnect()


# Revalidación y vida máxima


@scenario
async def test_the_revalidation_closes_when_the_session_stops_resolving(layer):
    sessions = Sessions(7, None)
    communicator = await open_connection(sessions, revalidate_seconds=0.01)

    assert await communicator.receive_output() == {"type": CLOSE, "code": 4401}
    assert sessions.calls == [KEY, KEY]
    await communicator.disconnect()


@scenario
async def test_the_revalidation_closes_when_the_session_changes_account(layer):
    communicator = await open_connection(Sessions(7, 8), revalidate_seconds=0.01)

    assert await communicator.receive_output() == {"type": CLOSE, "code": 4401}
    await communicator.disconnect()


@scenario
async def test_a_session_that_keeps_resolving_stays_open(layer):
    sessions = Sessions(7)
    communicator = await open_connection(sessions, revalidate_seconds=0.01)

    assert await communicator.receive_nothing(timeout=0.1) is True
    assert len(sessions.calls) > 2
    await communicator.disconnect()


@scenario
async def test_a_failing_revalidation_closes_instead_of_staying_open(layer):
    communicator = await open_connection(
        Sessions(7, RuntimeError("fallo")), revalidate_seconds=0.01
    )

    assert await communicator.receive_output() == {"type": CLOSE, "code": 1011}
    await communicator.disconnect()


@scenario
async def test_the_maximum_lifetime_closes_with_4000(layer):
    communicator = await open_connection(
        Sessions(7), revalidate_seconds=30, max_lifetime_seconds=0.05
    )

    assert await communicator.receive_output() == {"type": CLOSE, "code": 4000}
    await communicator.disconnect()


# Limpieza


def revalidation_tasks():
    return [task for task in asyncio.all_tasks() if task.get_name() == "revalidation"]


@scenario
async def test_disconnecting_cancels_the_revalidation_and_leaves_the_group(layer):
    registry = ConnectionRegistry(per_user=1)
    communicator = await open_connection(Sessions(7), registry=registry)
    assert len(revalidation_tasks()) == 1
    assert layer.groups["u.7"]

    await communicator.disconnect()
    await asyncio.sleep(0)

    assert revalidation_tasks() == []
    assert not layer.groups.get("u.7")
    # Liberó su sitio: la siguiente no expulsa a nadie
    assert registry.admit(7, "203.0.113.5", "next").evict == []


@scenario
async def test_a_connection_without_a_channel_layer_closes_with_1011(
    layer, monkeypatch
):
    monkeypatch.setattr(NoticeConsumer, "channel_layer_alias", "missing")
    communicator = connection_to(Sessions(7))

    connected, _ = await communicator.connect()

    assert connected is True
    await expect_close(communicator, 1011)
    await communicator.disconnect()
