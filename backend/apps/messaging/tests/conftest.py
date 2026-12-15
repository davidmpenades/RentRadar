import uuid
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from channels.layers import channel_layers, get_channel_layer

from apps.assets.services import create_asset, update_asset
from apps.categories.models import Category
from apps.messaging.models import Conversation, Message
from apps.users.models import User

NOW = datetime(2026, 12, 11, 12, 0, tzinfo=UTC)
# Con la forma de un objeto con identificador público que no existe
MISSING = SimpleNamespace(public_id=uuid.UUID(int=1))


class FakeClock:
    def __init__(self, now=NOW):
        self.now = now

    def __call__(self):
        return self.now

    def advance(self, **delta):
        self.now += timedelta(**delta)


@pytest.fixture
def clock():
    return FakeClock()


@pytest.fixture
def owner(db):
    return User.objects.create(email="owner@correo.es")


@pytest.fixture
def interested(db):
    return User.objects.create(email="interested@correo.es")


@pytest.fixture
def stranger(db):
    return User.objects.create(email="stranger@correo.es")


@pytest.fixture
def make_user(db):
    counter = iter(range(1, 1000))

    def build():
        return User.objects.create(email=f"user{next(counter)}@correo.es")

    return build


@pytest.fixture
def make_asset(owner):
    def build(*, owner_user=None, status="active", title="Taladro"):
        created = create_asset(
            now=NOW,
            owner_id=(owner_user or owner).pk,
            category_id=Category.objects.get(slug="pool").pk,
            title=title,
            description="Taladro de percusion en buen estado",
            price="12.34",
            price_unit="day",
            latitude=40.4168,
            longitude=-3.7038,
        )
        # El alta deja el bien pausado: se activa con el servicio de cambios
        if status == "active":
            return update_asset(now=NOW, asset_id=created.pk, status="active")
        return created

    return build


@pytest.fixture
def asset(make_asset):
    return make_asset()


@pytest.fixture
def make_conversation(asset, owner, interested):
    def build(*, the_asset=None, the_interested=None, the_owner=None, **fields):
        return Conversation.objects.create(
            asset=the_asset or asset,
            interested=the_interested or interested,
            owner=the_owner or owner,
            created_at=NOW,
            **fields,
        )

    return build


@pytest.fixture
def conversation(make_conversation):
    return make_conversation()


@pytest.fixture
def make_message(conversation, interested):
    def build(*, the_conversation=None, sender=None, text="hola", **fields):
        values = {
            "client_id": uuid.uuid4(),
            "created_at": NOW,
            **fields,
        }
        message = Message.objects.create(
            conversation=the_conversation or conversation,
            sender=sender or interested,
            text=text,
            **values,
        )
        # Una conversación con mensajes lleva la hora del último
        Conversation.objects.filter(pk=message.conversation_id).update(
            last_message_at=message.created_at
        )
        return message

    return build


async def _keep_connections(*args, **kwargs):
    return None


@pytest.fixture
def layer(monkeypatch):
    # Channels cierra las conexiones de BD en cada evento: aquí no hay BD que cerrar,
    # y en un test con BD rompería su transacción
    for module in ("channels.consumer", "channels.generic.websocket"):
        monkeypatch.setattr(f"{module}.aclose_old_connections", _keep_connections)
    # La capa en memoria es una sola por proceso: cada test empieza con una vacía
    channel_layers.backends.clear()
    yield get_channel_layer()
    channel_layers.backends.clear()


def detach(conversation, **keys):
    # Lo que deja el borrado de una cuenta: claves nulas, sin pasar por el servicio
    Conversation.objects.filter(pk=conversation.pk).update(**keys)


@pytest.fixture
def owner_gone(conversation, make_message, interested, owner):
    owner.display_name = "Marta"
    owner.save()
    make_message(sender=owner, text="hola desde el propietario")
    make_message(sender=interested, text="gracias")
    detach(conversation, owner=None, asset=None)
    return conversation


@pytest.fixture
def interested_gone(conversation, make_message, interested, owner):
    interested.display_name = "Pablo"
    interested.save()
    make_message(sender=interested, text="hola")
    make_message(sender=owner, text="te respondo")
    detach(conversation, interested=None)
    return conversation
