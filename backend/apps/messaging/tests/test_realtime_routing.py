from asgiref.testing import ApplicationCommunicator

from apps.messaging.realtime.routing import build_application
from apps.messaging.tests.communicator import WebsocketCommunicator
from apps.messaging.tests.helpers import scenario

ORIGIN = (b"origin", b"http://testserver")


@scenario
async def test_http_always_gets_the_same_404_without_the_api():
    for path in ("/", "/api/v1/conversations/", "/ws/messaging/", "/admin/"):
        communicator = ApplicationCommunicator(
            build_application(),
            {"type": "http", "method": "GET", "path": path, "headers": []},
        )
        await communicator.send_input({"type": "http.request", "body": b""})

        start = await communicator.receive_output()
        body = await communicator.receive_output()

        assert start["status"] == 404
        assert dict(start["headers"])[b"cache-control"] == b"no-store"
        assert body == {"type": "http.response.body", "body": b"Not found"}


@scenario
async def test_the_websocket_route_checks_the_origin_before_anything_else():
    communicator = WebsocketCommunicator(
        build_application(),
        "/ws/messaging/",
        headers=[(b"origin", b"http://evil.example"), (b"cookie", b"sessionid=x")],
    )

    connected, _ = await communicator.connect()

    assert connected is True
    assert await communicator.receive_output() == {
        "type": "websocket.close",
        "code": 4403,
    }
    await communicator.disconnect()


@scenario
async def test_an_allowed_origin_without_a_session_reaches_the_consumer(layer):
    communicator = WebsocketCommunicator(
        build_application(), "/ws/messaging/", headers=[ORIGIN]
    )

    connected, _ = await communicator.connect()

    assert connected is True
    assert await communicator.receive_output() == {
        "type": "websocket.close",
        "code": 4401,
    }
    await communicator.disconnect()
