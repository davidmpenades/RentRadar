from django.db.models import Case, Count, Exists, Min, OuterRef, Q, Value, When

from apps.messaging.models import Conversation, Message

CONVERSATION_FIELDS = ("pk", "public_id", "interested_id", "owner_id")
MESSAGE_FIELDS = ("pk", "public_id", "text", "created_at", "sender_id")


def participant_condition(user_id) -> Q:
    # El único predicado de participante: el propietario no ve una conversación
    # hasta que tiene su primer mensaje
    return Q(interested_id=user_id) | Q(owner_id=user_id, last_message_at__isnull=False)


def _conversation_rows(user_id):
    role = Case(
        When(interested_id=user_id, then=Value("interested")),
        default=Value("owner"),
    )
    return Conversation.objects.annotate(role=role).values(*CONVERSATION_FIELDS, "role")


def conversation_for_participant(*, public_id, user_id) -> dict | None:
    # Una ajena, una inexistente y una vacía vista por el propietario son lo mismo: None
    return (
        _conversation_rows(user_id)
        .filter(participant_condition(user_id), public_id=public_id)
        .first()
    )


def interested_conversation(*, asset_public_id, interested_id) -> dict | None:
    return (
        _conversation_rows(interested_id)
        .filter(asset__public_id=asset_public_id, interested_id=interested_id)
        .first()
    )


def message_by_attempt(*, conversation_id, sender_id, client_id) -> dict | None:
    return (
        Message.objects.filter(
            conversation_id=conversation_id, sender_id=sender_id, client_id=client_id
        )
        .values(*MESSAGE_FIELDS)
        .first()
    )


def message_id_in(*, conversation_id, public_id) -> int | None:
    # Un mensaje de otra conversación no se resuelve con este identificador
    return (
        Message.objects.filter(conversation_id=conversation_id, public_id=public_id)
        .values_list("pk", flat=True)
        .first()
    )


def recent_message_count(*, sender_id, since):
    # Recuento y más antiguo de la ventana: lo que cae justo en su inicio queda fuera
    totals = Message.objects.filter(
        sender_id=sender_id, created_at__gt=since
    ).aggregate(count=Count("pk"), oldest=Min("created_at"))
    return totals["count"], totals["oldest"]


def conversations_opened_since(*, interested_id, since):
    totals = Conversation.objects.filter(
        interested_id=interested_id, created_at__gt=since
    ).aggregate(count=Count("pk"), oldest=Min("created_at"))
    return totals["count"], totals["oldest"]


def unread_conversation_count(*, user_id) -> int:
    # Cuenta conversaciones, no mensajes; los propios nunca cuentan
    unread = Message.objects.filter(
        conversation_id=OuterRef("pk"), read_at__isnull=True
    ).exclude(sender_id=user_id)
    return (
        Conversation.objects.filter(participant_condition(user_id))
        .filter(Exists(unread))
        .count()
    )
