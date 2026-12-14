from channels.db import database_sync_to_async
from channels.routing import ProtocolTypeRouter, URLRouter
from django.conf import settings
from django.urls import path

from apps.messaging.realtime.consumer import NoticeConsumer
from apps.messaging.realtime.origin import OriginGuard
from apps.messaging.realtime.registry import ConnectionRegistry
from apps.messaging.realtime.session import session_user_id

NOT_FOUND_BODY = b"Not found"


async def not_found(scope, receive, send):
    # Este proceso solo sirve el canal: la API no se carga aquí
    await send(
        {
            "type": "http.response.start",
            "status": 404,
            "headers": [
                (b"content-type", b"text/plain; charset=utf-8"),
                (b"content-length", str(len(NOT_FOUND_BODY)).encode()),
                (b"cache-control", b"no-store"),
            ],
        }
    )
    await send({"type": "http.response.body", "body": NOT_FOUND_BODY})


def build_application():
    consumer = NoticeConsumer.as_asgi(
        resolve_session=database_sync_to_async(session_user_id),
        # El registro vive en la memoria de este proceso
        registry=ConnectionRegistry(),
    )
    websocket = OriginGuard(
        URLRouter([path("ws/messaging/", consumer)]),
        settings.REALTIME_ALLOWED_ORIGINS,
    )
    return ProtocolTypeRouter({"http": not_found, "websocket": websocket})
