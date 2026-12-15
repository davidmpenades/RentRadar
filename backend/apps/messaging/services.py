from datetime import datetime

from django.db import connection, transaction
from django.db.models import Exists, OuterRef, Q, Subquery
from django.views.decorators.debug import sensitive_variables

from apps.assets.selectors import contactable_asset, owned_asset_exists
from apps.messaging.errors import (
    AssetNotOpenable,
    ConversationNotFound,
    LimitReached,
    MessageInputError,
    OwnAsset,
    ReadMarkInvalid,
)
from apps.messaging.models import Conversation, Message
from apps.messaging.notifications import announce_after_commit
from apps.messaging.rules import (
    CONVERSATION_WINDOW,
    CONVERSATIONS_PER_WINDOW,
    MESSAGE_WINDOW,
    MESSAGES_PER_WINDOW,
    limit_wait,
    other_party_gone,
    sender_lock_key,
)
from apps.messaging.selectors import (
    MESSAGE_FIELDS,
    conversation_for_participant,
    conversations_opened_since,
    interested_conversation,
    locked_conversation_for_participant,
    message_by_attempt,
    message_id_in,
    recent_message_count,
    unread_conversation_count,
)
from apps.messaging.text import message_text_error, normalize_message_text
from apps.photos.rules import parse_public_id


def _aware(moment):
    if not isinstance(moment, datetime) or moment.utcoffset() is None:
        raise ValueError("now_not_aware")
    return moment


def lock_account(user_id):
    # Serializa las altas de una cuenta hasta el fin de la transacción
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(%s)", [sender_lock_key(user_id)])


def detach_account(*, user_id):
    # Se llama dentro de la transacción de quien borra la cuenta, sin avisar a nadie
    ids = list(
        Conversation.objects.select_for_update()
        .filter(Q(interested_id=user_id) | Q(owner_id=user_id))
        .order_by("pk")
        .values_list("pk", flat=True)
    )
    Message.objects.filter(sender_id=user_id).delete()
    # Sin ningún mensaje no queda nada que conservar, ni para la otra parte
    Conversation.objects.filter(pk__in=ids).filter(
        ~Exists(Message.objects.filter(conversation_id=OuterRef("pk")))
    ).delete()
    last_message_at = Subquery(
        Message.objects.filter(conversation_id=OuterRef("pk"))
        .order_by("-created_at", "-pk")
        .values("created_at")[:1]
    )
    # La actividad pasa a ser la del último mensaje que queda
    Conversation.objects.filter(pk__in=ids, interested_id=user_id).update(
        interested=None, last_message_at=last_message_at
    )
    # El bien se desliga antes de que se borren los de la cuenta
    Conversation.objects.filter(pk__in=ids, owner_id=user_id).update(
        owner=None, asset=None, last_message_at=last_message_at
    )


def _opening_wait(user_id, now):
    count, oldest = conversations_opened_since(
        interested_id=user_id, since=now - CONVERSATION_WINDOW
    )
    return limit_wait(oldest, count, now, CONVERSATION_WINDOW, CONVERSATIONS_PER_WINDOW)


def open_conversation(*, user_id, asset_public_id, clock):
    failure = None
    with transaction.atomic(durable=True):
        lock_account(user_id)
        existing = interested_conversation(
            asset_public_id=asset_public_id, interested_id=user_id
        )
        if existing is not None:
            return existing, False
        asset = None
        if owned_asset_exists(public_id=asset_public_id, user_id=user_id):
            failure = OwnAsset()
        else:
            asset = contactable_asset(public_id=asset_public_id)
            if asset is None:
                failure = AssetNotOpenable()
        if failure is None:
            # El reloj se lee con la cuenta ya bloqueada: la ventana no se adelanta
            now = _aware(clock())
            wait = _opening_wait(user_id, now)
            if wait is None:
                created = Conversation.objects.create(
                    asset_id=asset["pk"],
                    interested_id=user_id,
                    owner_id=asset["owner_id"],
                    created_at=now,
                )
            else:
                failure = LimitReached(wait)

    # Fuera del bloque y de cualquier except: sin contexto ni valores
    if failure is not None:
        raise failure
    row = conversation_for_participant(public_id=created.public_id, user_id=user_id)
    return row, True


def _sending_wait(user_id, now):
    count, oldest = recent_message_count(sender_id=user_id, since=now - MESSAGE_WINDOW)
    return limit_wait(oldest, count, now, MESSAGE_WINDOW, MESSAGES_PER_WINDOW)


def _other_party_gone(conversation):
    return other_party_gone(
        interested_id=conversation["interested_id"], owner_id=conversation["owner_id"]
    )


def _row_of(message):
    return {field: getattr(message, field) for field in MESSAGE_FIELDS}


# Todas las variables: «existing» guarda el texto de un intento anterior
@sensitive_variables()
def send_message(*, user_id, conversation_public_id, client_id, raw_text, clock):
    conversation = conversation_for_participant(
        public_id=conversation_public_id, user_id=user_id
    )
    # Si la otra parte ya no existe, responde igual que una conversación inexistente
    if conversation is None or _other_party_gone(conversation):
        raise ConversationNotFound
    error = message_text_error(raw_text)
    if error is not None:
        raise MessageInputError("text", error)
    attempt = parse_public_id(client_id) if isinstance(client_id, str) else None
    if attempt is None:
        raise MessageInputError("client_id", "client_id_invalid")
    text = normalize_message_text(raw_text)

    failure = None
    with transaction.atomic(durable=True):
        lock_account(user_id)
        # La lectura de fuera pudo ser anterior a un borrado: la que vale es esta
        current = locked_conversation_for_participant(
            public_id=conversation_public_id, user_id=user_id
        )
        if current is None or _other_party_gone(current):
            failure = ConversationNotFound()
        else:
            existing = message_by_attempt(
                conversation_id=current["pk"], sender_id=user_id, client_id=attempt
            )
            if existing is not None:
                if existing["text"] == text:
                    return existing, False
                failure = MessageInputError("client_id", "client_id_reused")
            else:
                # El reloj se lee con la cuenta ya bloqueada: la ventana no se adelanta
                now = _aware(clock())
                wait = _sending_wait(user_id, now)
                if wait is None:
                    message = Message.objects.create(
                        conversation_id=current["pk"],
                        sender_id=user_id,
                        client_id=attempt,
                        text=text,
                        created_at=now,
                    )
                    Conversation.objects.filter(pk=current["pk"]).update(
                        last_message_at=now
                    )
                    announce_after_commit(
                        user_ids={current["interested_id"], current["owner_id"]},
                        conversation_public_id=current["public_id"],
                    )
                else:
                    failure = LimitReached(wait)

    # Fuera del bloque y de cualquier except: sin contexto ni valores
    if failure is not None:
        raise failure
    return _row_of(message), True


def mark_read(*, user_id, conversation_public_id, up_to_public_id, clock) -> int:
    conversation = conversation_for_participant(
        public_id=conversation_public_id, user_id=user_id
    )
    if conversation is None:
        raise ConversationNotFound
    up_to = message_id_in(conversation_id=conversation["pk"], public_id=up_to_public_id)
    if up_to is None:
        raise ReadMarkInvalid
    # Solo lo recibido y hasta X: lo que llegó después, o lo propio, no cambia
    changed = (
        Message.objects.filter(
            conversation_id=conversation["pk"], id__lte=up_to, read_at__isnull=True
        )
        .exclude(sender_id=user_id)
        .update(read_at=_aware(clock()))
    )
    if changed:
        announce_after_commit(
            user_ids={user_id}, conversation_public_id=conversation["public_id"]
        )
    return unread_conversation_count(user_id=user_id)
