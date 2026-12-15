import uuid

from django.conf import settings
from django.db import models
from django.db.models import F, Q
from django.db.models.functions import Length
from django.db.models.lookups import Range

from apps.messaging.text import MESSAGE_MAX_CODE_POINTS


class Conversation(models.Model):
    # Opaco para el público: la clave primaria nunca sale de la API
    public_id = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    # Las tres claves quedan nulas cuando se borra la cuenta de una de las partes:
    # la otra conserva la conversación
    # Por cadena: la app de mensajes no importa el modelo del bien
    asset = models.ForeignKey(
        "assets.Asset", on_delete=models.PROTECT, null=True, related_name="+"
    )
    interested = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, related_name="+"
    )
    # Copia del propietario del bien al abrir; el bien no cambia de dueño
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, related_name="+"
    )
    created_at = models.DateTimeField()
    # Nulo mientras no hay mensajes: así el propietario no la ve
    last_message_at = models.DateTimeField(null=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["asset", "interested"],
                name="messaging_conversation_unique_pair",
            ),
            models.CheckConstraint(
                condition=~Q(interested=F("owner")),
                name="messaging_conversation_not_self",
            ),
        ]
        indexes = [
            models.Index(
                fields=["interested", "-created_at"],
                name="messaging_conv_interested_open",
            ),
            models.Index(
                fields=["owner", "-last_message_at"],
                name="messaging_conv_owner_activity",
            ),
        ]

    def __str__(self):
        return f"Conversation {self.pk}"


class Message(models.Model):
    public_id = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    conversation = models.ForeignKey(
        Conversation, on_delete=models.PROTECT, related_name="+"
    )
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    # Lo genera el cliente por intento de envío: reintentar no duplica
    client_id = models.UUIDField()
    text = models.TextField()
    created_at = models.DateTimeField()
    # Nulo hasta que el destinatario lo lee
    read_at = models.DateTimeField(null=True)

    class Meta:
        constraints = [
            # Nunca global: dos cuentas pueden repetir un identificador
            models.UniqueConstraint(
                fields=["conversation", "sender", "client_id"],
                name="messaging_message_unique_attempt",
            ),
            # En la BD cuenta puntos de código, igual que la regla del texto
            models.CheckConstraint(
                condition=Q(Range(Length("text"), (1, MESSAGE_MAX_CODE_POINTS))),
                name="messaging_message_text_length",
            ),
        ]
        indexes = [
            models.Index(
                fields=["conversation", "id"], name="messaging_msg_conversation_id"
            ),
            models.Index(
                fields=["sender", "-created_at"], name="messaging_msg_sender_recent"
            ),
            models.Index(
                fields=["conversation"],
                condition=Q(read_at__isnull=True),
                name="messaging_msg_unread",
            ),
        ]

    def __str__(self):
        return f"Message {self.pk}"
