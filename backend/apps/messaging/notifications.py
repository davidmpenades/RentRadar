import asyncio
import logging
from functools import partial

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.db import transaction

from apps.messaging.selectors import unread_counts

logger = logging.getLogger(__name__)

PUBLISH_TIMEOUT = 1.0


def user_group(user_id) -> str:
    # ASCII y corto: solo existe dentro de la capa de canales
    return f"u.{user_id}"


async def _send(layer, group, payload, timeout):
    await asyncio.wait_for(layer.group_send(group, payload), timeout)


def publish(group, payload, *, get_layer, timeout) -> None:
    layer = get_layer()
    if layer is None:
        return
    try:
        async_to_sync(_send)(layer, group, payload, timeout)
    except Exception as error:
        # Solo el tipo y el grupo: nada del aviso ni del texto del mensaje
        logger.warning("realtime publish failed: %s %s", type(error).__name__, group)


def _announce(user_ids, conversation_public_id):
    if get_channel_layer() is None:
        return
    counts = unread_counts(user_ids=user_ids)
    for user_id in user_ids:
        # Cada persona recibe su propio contador, sin texto ni datos del bien
        publish(
            user_group(user_id),
            {
                "type": "conversation.changed",
                "conversation_id": str(conversation_public_id),
                "unread_conversations": counts[user_id],
            },
            get_layer=get_channel_layer,
            timeout=PUBLISH_TIMEOUT,
        )


def announce_after_commit(*, user_ids, conversation_public_id) -> None:
    # Con el cambio ya guardado; si el aviso falla, el cambio no se pierde
    transaction.on_commit(
        partial(_announce, tuple(sorted(user_ids)), conversation_public_id),
        robust=True,
    )
