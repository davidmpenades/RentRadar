from drf_spectacular.utils import extend_schema_serializer
from rest_framework import serializers

from apps.messaging.rules import (
    INBOX_PAGE,
    PAGE_MAX,
    availability_for,
    other_party_gone,
)


# Listas blancas explícitas: un campo nuevo del modelo no llega a la API por accidente
class ConversationAssetSerializer(serializers.Serializer):
    id = serializers.UUIDField(read_only=True)
    title = serializers.CharField(read_only=True)
    category_slug = serializers.CharField(read_only=True)
    photo_id = serializers.UUIDField(read_only=True, allow_null=True)
    # Texto y no opciones, como role: «available» o «unavailable» para el interesado
    availability = serializers.CharField(read_only=True)


class ConversationSerializer(serializers.Serializer):
    id = serializers.UUIDField(read_only=True)
    # Texto y no opciones: un enum aquí chocaría con el de otro contrato
    role = serializers.CharField(read_only=True)
    # Nulo hasta que la otra parte escribe, y también si no tiene alias
    other_display_name = serializers.CharField(
        read_only=True, allow_null=True, max_length=30
    )
    # Verdadero cuando la cuenta de la otra parte ya no existe
    other_party_deleted = serializers.BooleanField(read_only=True)
    # Nulo cuando el bien desapareció con la cuenta de su propietario
    asset = ConversationAssetSerializer(read_only=True, allow_null=True)


class LastMessageSerializer(serializers.Serializer):
    preview = serializers.CharField(read_only=True)
    created_at = serializers.DateTimeField(read_only=True)
    from_me = serializers.BooleanField(read_only=True)


class ConversationListItemSerializer(ConversationSerializer):
    activity_at = serializers.DateTimeField(read_only=True)
    unread_count = serializers.IntegerField(min_value=0, read_only=True)
    last_message = LastMessageSerializer(read_only=True)


# ListField y no many=True: solo así su validador de longitud llega como maxItems
class ConversationPageSerializer(serializers.Serializer):
    results = serializers.ListField(
        child=ConversationListItemSerializer(),
        read_only=True,
        max_length=INBOX_PAGE,
    )
    next_cursor = serializers.CharField(read_only=True, allow_null=True, max_length=60)


class MessageSerializer(serializers.Serializer):
    id = serializers.UUIDField(read_only=True)
    text = serializers.CharField(read_only=True)
    created_at = serializers.DateTimeField(read_only=True)
    from_me = serializers.BooleanField(read_only=True)


class MessagePageSerializer(serializers.Serializer):
    results = serializers.ListField(
        child=MessageSerializer(), read_only=True, max_length=PAGE_MAX
    )
    has_more = serializers.BooleanField(read_only=True)


class UnreadCountSerializer(serializers.Serializer):
    unread_conversations = serializers.IntegerField(min_value=0, read_only=True)


class MessagingErrorSerializer(serializers.Serializer):
    code = serializers.CharField(read_only=True)
    # Sin read_only: drf-spectacular publica como obligatorio todo campo de solo lectura
    params = serializers.DictField(
        child=serializers.ListField(child=serializers.CharField()), required=False
    )


# Solo describen la petición; spectacular añade «Request» al nombre del componente
@extend_schema_serializer(component_name="OpenConversation")
class OpenConversationRequestSerializer(serializers.Serializer):
    asset_id = serializers.CharField()


@extend_schema_serializer(component_name="SendMessage")
class SendMessageRequestSerializer(serializers.Serializer):
    client_id = serializers.CharField()
    text = serializers.CharField()


@extend_schema_serializer(component_name="Read")
class ReadRequestSerializer(serializers.Serializer):
    up_to = serializers.CharField()


# De la fila de un selector al dato que cuenta el contrato
def conversation_data(row: dict) -> dict:
    gone = other_party_gone(
        interested_id=row["interested_id"], owner_id=row["owner_id"]
    )
    asset = None
    if row["asset_public_id"] is not None:
        asset = {
            "id": row["asset_public_id"],
            "title": row["asset_title"],
            "category_slug": row["asset_category_slug"],
            "photo_id": row["photo_id"],
            "availability": availability_for(
                row["role"],
                status=row["asset_status"],
                owner_active=row["asset_owner_active"],
            ),
        }
    return {
        "id": row["public_id"],
        "role": row["role"],
        # Con la otra parte eliminada el alias no sale, aunque la fila lo trajera
        "other_display_name": None if gone else row["other_display_name"],
        "other_party_deleted": gone,
        "asset": asset,
    }


def conversation_item_data(row: dict, *, user_id) -> dict:
    return {
        **conversation_data(row),
        "activity_at": row["activity_at"],
        "unread_count": row["unread_count"],
        "last_message": {
            "preview": row["last_preview"],
            "created_at": row["last_created_at"],
            "from_me": row["last_sender_id"] == user_id,
        },
    }


def message_data(row: dict, *, user_id) -> dict:
    return {
        "id": row["public_id"],
        "text": row["text"],
        "created_at": row["created_at"],
        "from_me": row["sender_id"] == user_id,
    }
