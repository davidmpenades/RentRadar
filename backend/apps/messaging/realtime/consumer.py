import asyncio
import json
import logging

from channels.generic.websocket import AsyncWebsocketConsumer

from apps.core.ip import ip_bucket
from apps.messaging.notifications import user_group
from apps.messaging.realtime.session import session_key_from_headers
from apps.photos.rules import parse_public_id

logger = logging.getLogger(__name__)

REVALIDATE_SECONDS = 30
MAX_LIFETIME_SECONDS = 3600

BAD_FRAME = 4400
NO_SESSION = 4401
TOO_MANY = 4429
MAX_LIFETIME = 4000
SERVER_ERROR = 1011


def notice_from(event) -> dict | None:
    # Lista blanca: solo estas tres claves salen, traiga lo que traiga el evento
    conversation_id = event.get("conversation_id")
    unread = event.get("unread_conversations")
    if not isinstance(conversation_id, str) or parse_public_id(conversation_id) is None:
        return None
    if type(unread) is not int or unread < 0:
        return None
    return {
        "type": "conversation.changed",
        "conversation_id": conversation_id,
        "unread_conversations": unread,
    }


class NoticeConsumer(AsyncWebsocketConsumer):
    """Canal de solo avisos: del servidor al cliente, nunca al revés."""

    def __init__(
        self,
        *,
        resolve_session,
        registry,
        revalidate_seconds=REVALIDATE_SECONDS,
        max_lifetime_seconds=MAX_LIFETIME_SECONDS,
    ):
        super().__init__()
        self.resolve_session = resolve_session
        self.registry = registry
        self.revalidate_seconds = revalidate_seconds
        self.max_lifetime_seconds = max_lifetime_seconds
        self.closed = False
        self.registered = False
        self.group = None
        self.watcher = None

    async def __call__(self, scope, receive, send):
        try:
            await super().__call__(scope, receive, send)
        finally:
            # También si el servidor cancela la aplicación sin avisar de la desconexión
            if self.watcher is not None:
                self.watcher.cancel()
            if self.registered:
                self.registry.release(self.channel_name)

    async def connect(self):
        if self.channel_layer is None:
            await self.reject(SERVER_ERROR)
            return
        key = session_key_from_headers(self.scope["headers"])
        if key is None:
            await self.reject(NO_SESSION)
            return
        user_id = await self.resolve_session(key)
        if user_id is None:
            await self.reject(NO_SESSION)
            return
        client = self.scope.get("client")
        address = ip_bucket(client[0] if client else None)
        admission = self.registry.admit(user_id, address, self.channel_name)
        if not admission.accepted:
            await self.reject(TOO_MANY)
            return
        self.registered = True
        for channel in admission.evict:
            await self.channel_layer.send(channel, {"type": "connection.replaced"})
        self.group = user_group(user_id)
        await self.channel_layer.group_add(self.group, self.channel_name)
        await self.accept()
        self.watcher = asyncio.create_task(
            self.watch(key, user_id), name="revalidation"
        )

    async def disconnect(self, code):
        if self.group is not None:
            await self.channel_layer.group_discard(self.group, self.channel_name)

    async def receive(self, text_data=None, bytes_data=None):
        # El cliente no habla: ninguna trama se lee
        await self.shut(BAD_FRAME)

    async def conversation_changed(self, event):
        notice = notice_from(event)
        if notice is not None and not self.closed:
            await self.send(text_data=json.dumps(notice, separators=(",", ":")))

    async def connection_replaced(self, event):
        await self.shut(TOO_MANY)

    async def reject(self, code):
        # Cerrar antes de aceptar se vería en el navegador como un 1006 sin código
        await self.accept()
        await self.shut(code)

    async def shut(self, code):
        if not self.closed:
            self.closed = True
            await self.close(code)

    async def watch(self, key, user_id):
        loop = asyncio.get_running_loop()
        deadline = loop.time() + self.max_lifetime_seconds
        try:
            while (remaining := deadline - loop.time()) > 0:
                await asyncio.sleep(min(self.revalidate_seconds, remaining))
                if loop.time() >= deadline:
                    break
                if await self.resolve_session(key) != user_id:
                    await self.shut(NO_SESSION)
                    return
            await self.shut(MAX_LIFETIME)
        except Exception as error:
            # Sin poder comprobar la sesión no se deja abierta; el cliente reconecta
            logger.warning("realtime revalidation failed: %s", type(error).__name__)
            await self.shut(SERVER_ERROR)
