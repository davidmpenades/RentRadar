import pytest

from apps.messaging.realtime.origin import OriginGuard, origin_allowed
from apps.messaging.tests.communicator import WebsocketCommunicator
from apps.messaging.tests.helpers import scenario

ALLOWED = ("http://testserver",)


@pytest.mark.parametrize(
    "headers, expected",
    [
        ([(b"origin", b"http://testserver")], True),
        ([(b"Origin", b"http://testserver")], True),
        ([], False),
        ([(b"origin", b"null")], False),
        ([(b"origin", b"")], False),
        ([(b"origin", b"http://evil.example")], False),
        ([(b"origin", b"http://testserver:1")], False),
        ([(b"origin", b"https://testserver")], False),
        ([(b"origin", b"http://sub.testserver")], False),
        ([(b"origin", b"http://testserver/")], False),
        ([(b"origin", b"http://testserver.evil.example")], False),
        ([(b"origin", b"http://testserver\xff")], False),
        # Dos cabeceras Origin: ni una ni otra se elige
        ([(b"origin", b"http://testserver"), (b"origin", b"http://testserver")], False),
        (
            [(b"origin", b"http://evil.example"), (b"origin", b"http://testserver")],
            False,
        ),
    ],
)
def test_only_the_exact_allowed_origin_passes(headers, expected):
    assert origin_allowed(headers, ALLOWED) is expected


def test_without_allowed_origins_nothing_passes():
    assert origin_allowed([(b"origin", b"http://testserver")], ()) is False


class Inner:
    def __init__(self):
        self.calls = 0

    async def __call__(self, scope, receive, send):
        self.calls += 1
        await receive()
        await send({"type": "websocket.accept"})


def guarded(headers):
    inner = Inner()
    communicator = WebsocketCommunicator(
        OriginGuard(inner, ALLOWED), "/ws/messaging/", headers=headers
    )
    return inner, communicator


@scenario
async def test_a_missing_null_or_foreign_origin_closes_with_4403():
    cases = [
        [],
        [(b"origin", b"null")],
        [(b"origin", b"http://evil.example")],
        [(b"origin", b"http://testserver:1")],
        [(b"origin", b"https://testserver")],
        [(b"origin", b"http://sub.testserver")],
    ]
    for headers in cases:
        inner, communicator = guarded(headers)

        connected, _ = await communicator.connect()
        closing = await communicator.receive_output()

        assert connected is True
        assert closing == {"type": "websocket.close", "code": 4403}
        assert await communicator.receive_nothing() is True
        assert inner.calls == 0
        await communicator.disconnect()


@scenario
async def test_the_allowed_origin_reaches_the_inner_application():
    inner, communicator = guarded([(b"origin", b"http://testserver")])

    connected, _ = await communicator.connect()

    assert connected is True
    assert inner.calls == 1
    await communicator.disconnect()
