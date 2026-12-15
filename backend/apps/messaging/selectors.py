from django.db.models import (
    Case,
    CharField,
    Count,
    Exists,
    F,
    Min,
    OuterRef,
    Q,
    Subquery,
    Value,
    When,
)
from django.db.models.functions import Coalesce, NullIf, Substr

from apps.messaging.models import Conversation, Message
from apps.photos.selectors import first_photo_public_id

CONVERSATION_FIELDS = ("pk", "public_id", "interested_id", "owner_id")
MESSAGE_FIELDS = ("pk", "public_id", "text", "created_at", "sender_id")
ASSET_FIELDS = (
    "asset_public_id",
    "asset_title",
    "asset_category_slug",
    "asset_status",
    "asset_owner_active",
    "photo_id",
)
INBOX_FIELDS = (
    "public_id",
    "role",
    # Una clave nula es la cuenta de la otra parte que ya no existe
    "interested_id",
    "owner_id",
    "other_display_name",
    *ASSET_FIELDS,
    "activity_at",
    "unread_count",
    "last_preview",
    "last_created_at",
    "last_sender_id",
)
PREVIEW_CODE_POINTS = 120


def participant_condition(user_id) -> Q:
    # El único predicado de participante: el propietario no ve una conversación
    # hasta que tiene su primer mensaje
    return Q(interested_id=user_id) | Q(owner_id=user_id, last_message_at__isnull=False)


def inbox_condition(user_id) -> Q:
    # Una conversación sin mensajes solo se abre por su identificador, nunca se lista
    return participant_condition(user_id) & Q(last_message_at__isnull=False)


def _with_role(user_id):
    role = Case(
        When(interested_id=user_id, then=Value("interested")),
        default=Value("owner"),
    )
    return Conversation.objects.annotate(role=role)


def _with_other_display_name(queryset, user_id):
    # El alias de la otra parte sale solo si ya ha escrito en esta conversación;
    # sin alias y oculto dan lo mismo: None, nunca una cadena vacía
    other_wrote = Exists(
        Message.objects.filter(
            conversation_id=OuterRef("pk"), sender_id=OuterRef("other_party_id")
        )
    )
    other_alias = Case(
        When(interested_id=user_id, then=F("owner__display_name")),
        default=F("interested__display_name"),
    )
    return queryset.annotate(
        other_party_id=Case(
            When(interested_id=user_id, then=F("owner_id")),
            default=F("interested_id"),
        ),
        other_display_name=Case(
            When(other_wrote, then=NullIf(other_alias, Value(""))),
            default=Value(None),
            output_field=CharField(),
        ),
    )


def _conversation_rows(user_id):
    return _with_role(user_id).values(*CONVERSATION_FIELDS, "role")


def _with_asset(queryset):
    # Lo que pinta el contrato del bien, en la misma consulta y sin una por conversación
    return queryset.annotate(
        asset_public_id=F("asset__public_id"),
        asset_title=F("asset__title"),
        asset_category_slug=F("asset__category__slug"),
        asset_status=F("asset__status"),
        asset_owner_active=F("asset__owner__is_active"),
        # Ya filtra por bien visible: pausado o de propietario inactivo da nulo
        photo_id=first_photo_public_id("asset_id"),
    )


def conversation_for_participant(*, public_id, user_id) -> dict | None:
    # Una ajena, una inexistente y una vacía vista por el propietario son lo mismo: None
    return (
        _conversation_rows(user_id)
        .filter(participant_condition(user_id), public_id=public_id)
        .first()
    )


def locked_conversation_for_participant(*, public_id, user_id) -> dict | None:
    # La misma lectura, con la fila bloqueada: dentro de una transacción
    return (
        _conversation_rows(user_id)
        .select_for_update()
        .filter(participant_condition(user_id), public_id=public_id)
        .first()
    )


def conversation_detail(*, public_id, user_id) -> dict | None:
    # Con el mismo predicado de participante que el resto de lecturas
    return (
        _with_other_display_name(_with_asset(_with_role(user_id)), user_id)
        .filter(participant_condition(user_id), public_id=public_id)
        .values(
            "public_id",
            "role",
            "interested_id",
            "owner_id",
            "other_display_name",
            *ASSET_FIELDS,
        )
        .first()
    )


def inbox_cursor_position(*, user_id, public_id) -> int | None:
    # El cursor solo vale si la conversación está en la bandeja de quien pide la página
    return (
        Conversation.objects.filter(inbox_condition(user_id), public_id=public_id)
        .values_list("pk", flat=True)
        .first()
    )


def _last_message_column(expression):
    # El último mensaje por el identificador interno, sin una consulta por conversación
    return Subquery(
        Message.objects.filter(conversation_id=OuterRef("pk"))
        .order_by("-pk")
        .values_list(expression)[:1]
    )


def _unread_count_column(user_id):
    unread = (
        Message.objects.filter(conversation_id=OuterRef("pk"), read_at__isnull=True)
        .exclude(sender_id=user_id)
        .order_by()
        .values("conversation_id")
        .annotate(total=Count("pk"))
        .values("total")
    )
    return Coalesce(Subquery(unread), 0)


def inbox_page(*, user_id, after, limit) -> tuple[list[dict], bool]:
    # «after» es (actividad, id interno) de la última fila de la página anterior
    queryset = _with_other_display_name(
        _with_asset(_with_role(user_id)), user_id
    ).annotate(
        activity_at=F("last_message_at"),
        unread_count=_unread_count_column(user_id),
        last_preview=_last_message_column(Substr("text", 1, PREVIEW_CODE_POINTS)),
        last_created_at=_last_message_column(F("created_at")),
        last_sender_id=_last_message_column(F("sender_id")),
    )
    queryset = queryset.filter(inbox_condition(user_id))
    if after is not None:
        activity, position = after
        queryset = queryset.filter(
            Q(activity_at__lt=activity) | Q(activity_at=activity, pk__lt=position)
        )
    rows = list(
        queryset.order_by("-activity_at", "-pk").values(*INBOX_FIELDS)[: limit + 1]
    )
    # Una fila de más indica que quedan conversaciones sin devolver, sin contar
    return rows[:limit], len(rows) > limit


def messages_page(*, conversation_id, before_id, limit) -> tuple[list[dict], bool]:
    queryset = Message.objects.filter(conversation_id=conversation_id)
    if before_id is not None:
        queryset = queryset.filter(pk__lt=before_id)
    rows = list(queryset.order_by("-pk").values(*MESSAGE_FIELDS)[: limit + 1])
    # Se piden hacia atrás y se devuelven en orden ascendente
    return rows[:limit][::-1], len(rows) > limit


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


def unread_counts(*, user_ids) -> dict[int, int]:
    # Lo mismo que unread_conversation_count para varias cuentas, en una consulta
    ids = set(user_ids)

    def unread_for(user_id):
        return Exists(
            Message.objects.filter(
                conversation_id=OuterRef("pk"), read_at__isnull=True
            ).exclude(sender_id=user_id)
        )

    totals = Conversation.objects.filter(
        Q(interested_id__in=ids) | Q(owner_id__in=ids)
    ).aggregate(
        **{
            f"user_{user_id}": Count(
                "pk", filter=participant_condition(user_id) & unread_for(user_id)
            )
            for user_id in ids
        }
    )
    return {user_id: totals[f"user_{user_id}"] for user_id in ids}


def account_messaging_totals(*, user_id) -> tuple[int, int, int]:
    # Mensajes de la cuenta, y conversaciones que se borrarán y que se conservarán
    written = Message.objects.filter(sender_id=user_id).count()
    others_wrote = Exists(
        Message.objects.filter(conversation_id=OuterRef("pk")).exclude(
            sender_id=user_id
        )
    )
    # Las dos claves a secas: una conversación abierta sin escribir también se borra
    totals = Conversation.objects.filter(
        Q(interested_id=user_id) | Q(owner_id=user_id)
    ).aggregate(total=Count("pk"), kept=Count("pk", filter=others_wrote))
    return written, totals["total"] - totals["kept"], totals["kept"]
