from django.core.cache import caches
from django.utils import timezone
from django.utils.cache import patch_cache_control, patch_vary_headers
from django.views.decorators.debug import sensitive_variables
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.exceptions import NotFound, Throttled
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework.views import APIView

from apps.core.api import ApiError
from apps.core.csrf import CsrfEnforcedMixin, SessionAfterCsrfAuthentication
from apps.core.request_body import read_json_object, read_text_fields
from apps.core.serializers import ApiErrorSerializer
from apps.messaging.errors import (
    AssetNotOpenable,
    ConversationNotFound,
    LimitReached,
    MessageInputError,
    OwnAsset,
    ReadMarkInvalid,
)
from apps.messaging.rules import (
    INBOX_PAGE,
    encode_inbox_cursor,
    parse_inbox_cursor,
    parse_page_limit,
)
from apps.messaging.selectors import (
    conversation_detail,
    conversation_for_participant,
    inbox_cursor_position,
    inbox_page,
    message_id_in,
    messages_page,
    unread_conversation_count,
)
from apps.messaging.serializers import (
    ConversationPageSerializer,
    ConversationSerializer,
    MessagePageSerializer,
    MessageSerializer,
    MessagingErrorSerializer,
    OpenConversationRequestSerializer,
    ReadRequestSerializer,
    SendMessageRequestSerializer,
    UnreadCountSerializer,
    conversation_data,
    conversation_item_data,
    message_data,
)
from apps.messaging.services import mark_read, open_conversation, send_message
from apps.photos.rules import parse_public_id

# Un UUID y una clave: cabe de sobra
OPEN_MAX_BYTES = 1024
# Peor caso: 2000 puntos de código a \uXXXX\uXXXX son 24 000 bytes, más las claves
MESSAGE_MAX_BYTES = 24576
READ_MAX_BYTES = 1024


MESSAGING_READS_CACHE_ALIAS = "messaging_reads"


class ReadAllowance(UserRateThrottle):
    # La tasa va en la clase: THROTTLE_RATES se lee al importar y no se puede cambiar
    rate = "120/min"
    scope = "messaging_reads"

    @property
    def cache(self):
        return caches[MESSAGING_READS_CACHE_ALIAS]


def spend_read_allowance(request, view):
    # Tras la sesión, el participante y la validez de la entrada, y antes de la consulta
    # pesada: un 404 o un 400 no gastan ni dan 429, y un 429 no ha costado la consulta
    throttle = ReadAllowance()
    if not throttle.allow_request(request, view):
        raise Throttled(wait=throttle.wait())


CSRF_HEADER = OpenApiParameter(
    "X-CSRFToken",
    OpenApiTypes.STR,
    OpenApiParameter.HEADER,
    required=True,
    description="Igual al valor de la cookie csrftoken.",
)
CONVERSATION_ID = OpenApiParameter(
    "conversation_id",
    OpenApiTypes.STR,
    OpenApiParameter.PATH,
    description="Identificador de la conversación: UUID en minúsculas con guiones.",
)
CURSOR = OpenApiParameter(
    "cursor",
    OpenApiTypes.STR,
    OpenApiParameter.QUERY,
    required=False,
    description="Cursor opaco de la página anterior; sin él, la primera página.",
)
BEFORE = OpenApiParameter(
    "before",
    OpenApiTypes.STR,
    OpenApiParameter.QUERY,
    required=False,
    description=(
        "Identificador de un mensaje de esta conversación: se piden los anteriores. "
        "Sin él, los últimos."
    ),
)
LIMIT = OpenApiParameter(
    "limit",
    OpenApiTypes.STR,
    OpenApiParameter.QUERY,
    required=False,
    description="Mensajes por página: de 1 a 50 en dígitos ASCII; sin él, 30.",
)
AUTH = [{"cookieAuth": []}]


def api_error_of(error):
    # Inexistente, ajeno, vacío para el propietario y no abrible dan el mismo 404
    if isinstance(error, (ConversationNotFound, AssetNotOpenable)):
        return NotFound()
    if isinstance(error, OwnAsset):
        return ApiError("invalid_fields", {"asset_id": ["asset_is_own"]})
    if isinstance(error, LimitReached):
        return Throttled(wait=error.wait_seconds)
    if isinstance(error, MessageInputError):
        return ApiError("invalid_fields", {error.field: [error.code]})
    return ApiError("invalid_fields", {"up_to": ["message_invalid"]})


DOMAIN_ERRORS = (
    ConversationNotFound,
    AssetNotOpenable,
    OwnAsset,
    LimitReached,
    MessageInputError,
    ReadMarkInvalid,
)


class MessagingView(CsrfEnforcedMixin, APIView):
    # Token antes de autenticar, también en las lecturas: lo pide la guarda del URLconf
    csrf_before_authentication = True
    authentication_classes = [SessionAfterCsrfAuthentication]
    permission_classes = [IsAuthenticated]

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        # También los errores: ningún dato de una conversación se guarda en cachés
        patch_cache_control(response, no_store=True)
        patch_vary_headers(response, ("Cookie",))
        return response


def public_id_or_not_found(raw):
    # Un identificador mal formado recibe el mismo 404 que uno inexistente
    public_id = parse_public_id(raw)
    if public_id is None:
        raise NotFound()
    return public_id


def own_conversation_or_not_found(request, conversation_id):
    # Antes de leer el cuerpo y de cualquier límite: un ajeno recibe 404 sin más
    public_id = public_id_or_not_found(conversation_id)
    row = conversation_for_participant(public_id=public_id, user_id=request.user.pk)
    if row is None:
        raise NotFound()
    return public_id, row


class ConversationListView(MessagingView):
    http_method_names = ["get", "head", "post"]

    @extend_schema(
        operation_id="listConversations",
        tags=["messaging"],
        auth=AUTH,
        parameters=[CURSOR],
        responses={
            200: ConversationPageSerializer,
            400: ApiErrorSerializer,
            401: ApiErrorSerializer,
            405: ApiErrorSerializer,
            429: ApiErrorSerializer,
        },
    )
    def get(self, request):
        after = self._position_after(request)
        spend_read_allowance(request, self)
        rows, has_more = inbox_page(
            user_id=request.user.pk, after=after, limit=INBOX_PAGE
        )
        next_cursor = None
        if has_more:
            next_cursor = encode_inbox_cursor(
                rows[-1]["activity_at"], rows[-1]["public_id"]
            )
        data = {
            "results": [
                conversation_item_data(row, user_id=request.user.pk) for row in rows
            ],
            "next_cursor": next_cursor,
        }
        return Response(ConversationPageSerializer(data).data)

    @staticmethod
    def _position_after(request):
        raw = request.query_params.getlist("cursor")
        if not raw:
            return None
        parsed = parse_inbox_cursor(raw[0]) if len(raw) == 1 else None
        position = None
        if parsed is not None:
            position = inbox_cursor_position(
                user_id=request.user.pk, public_id=parsed[1]
            )
        if position is None:
            raise ApiError("invalid_parameters", {"cursor": "cursor_invalid"})
        return parsed[0], position

    @extend_schema(
        operation_id="openConversation",
        tags=["messaging"],
        auth=AUTH,
        parameters=[CSRF_HEADER],
        request=OpenConversationRequestSerializer,
        responses={
            200: ConversationSerializer,
            201: ConversationSerializer,
            400: MessagingErrorSerializer,
            401: ApiErrorSerializer,
            403: ApiErrorSerializer,
            404: ApiErrorSerializer,
            405: ApiErrorSerializer,
            413: ApiErrorSerializer,
            429: ApiErrorSerializer,
        },
    )
    def post(self, request):
        fields = read_text_fields(
            read_json_object(request._request, max_bytes=OPEN_MAX_BYTES),
            ("asset_id",),
        )
        asset_public_id = None
        if fields["asset_id"] is not None:
            asset_public_id = parse_public_id(fields["asset_id"])
        if asset_public_id is None:
            raise ApiError("invalid_fields", {"asset_id": ["asset_id_invalid"]})

        translated = None
        try:
            row, created = open_conversation(
                user_id=request.user.pk,
                asset_public_id=asset_public_id,
                clock=timezone.now,
            )
        except DOMAIN_ERRORS as error:
            translated = api_error_of(error)
        # Se lanza fuera del except: el error de dominio no queda como contexto
        if translated is not None:
            raise translated

        spend_read_allowance(request, self)
        detail = conversation_detail(
            public_id=row["public_id"], user_id=request.user.pk
        )
        return Response(
            ConversationSerializer(conversation_data(detail)).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class ConversationView(MessagingView):
    http_method_names = ["get", "head"]

    @extend_schema(
        operation_id="getConversation",
        tags=["messaging"],
        auth=AUTH,
        parameters=[CONVERSATION_ID],
        responses={
            200: ConversationSerializer,
            401: ApiErrorSerializer,
            404: ApiErrorSerializer,
            405: ApiErrorSerializer,
            429: ApiErrorSerializer,
        },
    )
    def get(self, request, conversation_id):
        public_id, _ = own_conversation_or_not_found(request, conversation_id)
        spend_read_allowance(request, self)
        row = conversation_detail(public_id=public_id, user_id=request.user.pk)
        return Response(ConversationSerializer(conversation_data(row)).data)


class ConversationMessagesView(MessagingView):
    http_method_names = ["get", "head", "post"]

    @extend_schema(
        operation_id="listMessages",
        tags=["messaging"],
        auth=AUTH,
        parameters=[CONVERSATION_ID, BEFORE, LIMIT],
        responses={
            200: MessagePageSerializer,
            400: ApiErrorSerializer,
            401: ApiErrorSerializer,
            404: ApiErrorSerializer,
            405: ApiErrorSerializer,
            429: ApiErrorSerializer,
        },
    )
    def get(self, request, conversation_id):
        _, conversation = own_conversation_or_not_found(request, conversation_id)
        limit = self._limit(request)
        before_id = self._before_id(request, conversation["pk"])
        spend_read_allowance(request, self)
        rows, has_more = messages_page(
            conversation_id=conversation["pk"], before_id=before_id, limit=limit
        )
        data = {
            "results": [message_data(row, user_id=request.user.pk) for row in rows],
            "has_more": has_more,
        }
        return Response(MessagePageSerializer(data).data)

    @staticmethod
    def _limit(request):
        try:
            return parse_page_limit(request.query_params.getlist("limit"))
        except ValueError:
            raise ApiError("invalid_parameters", {"limit": "limit_invalid"}) from None

    @staticmethod
    def _before_id(request, conversation_pk):
        raw = request.query_params.getlist("before")
        if not raw:
            return None
        before_id = None
        public_id = parse_public_id(raw[0]) if len(raw) == 1 else None
        if public_id is not None:
            before_id = message_id_in(
                conversation_id=conversation_pk, public_id=public_id
            )
        if before_id is None:
            raise ApiError("invalid_parameters", {"before": "cursor_invalid"})
        return before_id

    @extend_schema(
        operation_id="sendMessage",
        tags=["messaging"],
        auth=AUTH,
        parameters=[CONVERSATION_ID, CSRF_HEADER],
        request=SendMessageRequestSerializer,
        responses={
            200: MessageSerializer,
            201: MessageSerializer,
            400: MessagingErrorSerializer,
            401: ApiErrorSerializer,
            403: ApiErrorSerializer,
            404: ApiErrorSerializer,
            405: ApiErrorSerializer,
            413: ApiErrorSerializer,
            429: ApiErrorSerializer,
        },
    )
    @sensitive_variables()
    def post(self, request, conversation_id):
        public_id, _ = own_conversation_or_not_found(request, conversation_id)
        fields = read_text_fields(
            read_json_object(request._request, max_bytes=MESSAGE_MAX_BYTES),
            ("client_id", "text"),
        )
        translated = None
        try:
            row, created = send_message(
                user_id=request.user.pk,
                conversation_public_id=public_id,
                client_id=fields["client_id"],
                # Sin texto es lo mismo que un texto vacío
                raw_text=fields["text"] or "",
                clock=timezone.now,
            )
        except DOMAIN_ERRORS as error:
            translated = api_error_of(error)
        # Se lanza fuera del except: el error de dominio no queda como contexto
        if translated is not None:
            raise translated

        return Response(
            MessageSerializer(message_data(row, user_id=request.user.pk)).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class ConversationReadView(MessagingView):
    http_method_names = ["post"]

    @extend_schema(
        operation_id="markConversationRead",
        tags=["messaging"],
        auth=AUTH,
        parameters=[CONVERSATION_ID, CSRF_HEADER],
        request=ReadRequestSerializer,
        responses={
            200: UnreadCountSerializer,
            400: MessagingErrorSerializer,
            401: ApiErrorSerializer,
            403: ApiErrorSerializer,
            404: ApiErrorSerializer,
            405: ApiErrorSerializer,
            413: ApiErrorSerializer,
            429: ApiErrorSerializer,
        },
    )
    def post(self, request, conversation_id):
        public_id, conversation = own_conversation_or_not_found(
            request, conversation_id
        )
        fields = read_text_fields(
            read_json_object(request._request, max_bytes=READ_MAX_BYTES),
            ("up_to",),
        )
        up_to = None
        if fields["up_to"] is not None:
            up_to = parse_public_id(fields["up_to"])
        if up_to is None or (
            message_id_in(conversation_id=conversation["pk"], public_id=up_to) is None
        ):
            raise ApiError("invalid_fields", {"up_to": ["message_invalid"]})

        spend_read_allowance(request, self)
        translated = None
        try:
            unread = mark_read(
                user_id=request.user.pk,
                conversation_public_id=public_id,
                up_to_public_id=up_to,
                clock=timezone.now,
            )
        except DOMAIN_ERRORS as error:
            translated = api_error_of(error)
        # Se lanza fuera del except: el error de dominio no queda como contexto
        if translated is not None:
            raise translated

        return Response(UnreadCountSerializer({"unread_conversations": unread}).data)


class UnreadCountView(MessagingView):
    http_method_names = ["get", "head"]

    @extend_schema(
        operation_id="getUnreadConversationCount",
        tags=["messaging"],
        auth=AUTH,
        responses={
            200: UnreadCountSerializer,
            401: ApiErrorSerializer,
            405: ApiErrorSerializer,
            429: ApiErrorSerializer,
        },
    )
    def get(self, request):
        spend_read_allowance(request, self)
        count = unread_conversation_count(user_id=request.user.pk)
        return Response(UnreadCountSerializer({"unread_conversations": count}).data)
