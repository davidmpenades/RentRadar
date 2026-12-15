import uuid
from datetime import UTC, datetime

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.assets.services import create_asset
from apps.categories.models import Category
from apps.messaging.models import Conversation, Message
from apps.photos.models import Photo
from apps.users.deletion import AccountGone, StaffAccount, deletion_summary
from apps.users.models import User

pytestmark = pytest.mark.django_db

NOW = datetime(2026, 12, 11, 12, 0, tzinfo=UTC)


@pytest.fixture
def victim(db):
    return User.objects.create(email="victima@correo.es")


@pytest.fixture
def other(db):
    return User.objects.create(email="otra@correo.es")


def make_asset(owner, title="Taladro"):
    return create_asset(
        now=NOW,
        owner_id=owner.pk,
        category_id=Category.objects.get(slug="pool").pk,
        title=title,
        description="Taladro de percusion en buen estado",
        price="12.34",
        price_unit="day",
        latitude=40.4168,
        longitude=-3.7038,
    )


def make_photo(asset, number):
    return Photo.objects.create(
        asset_id=asset.pk,
        storage_key=f"{number:032x}",
        width=1600,
        height=1200,
        created_at=NOW,
    )


def talk(conversation, sender, text="hola"):
    return Message.objects.create(
        conversation=conversation,
        sender=sender,
        text=text,
        client_id=uuid.uuid4(),
        created_at=NOW,
    )


def test_an_empty_account_counts_zero_of_everything(victim):
    summary = deletion_summary(user_id=victim.pk)

    assert summary.email == victim.email
    assert (
        summary.assets,
        summary.photos,
        summary.messages,
        summary.conversations_deleted,
        summary.conversations_kept,
    ) == (0, 0, 0, 0, 0)


def test_it_counts_only_what_belongs_to_the_account(victim, other):
    mine = make_asset(victim)
    theirs = make_asset(other)
    make_photo(mine, 1)
    make_photo(mine, 2)
    make_photo(theirs, 3)
    # Conservada: la otra parte escribió
    kept = Conversation.objects.create(
        asset=theirs, interested=victim, owner=other, created_at=NOW
    )
    talk(kept, victim)
    talk(kept, other)
    # Borrada: solo escribió la cuenta
    only_mine = Conversation.objects.create(
        asset=mine, interested=other, owner=victim, created_at=NOW
    )
    talk(only_mine, victim)
    # Borrada: abierta sin escribir
    third = make_asset(other, "Otro")
    Conversation.objects.create(
        asset=third, interested=victim, owner=other, created_at=NOW
    )
    # Ajena
    stranger = User.objects.create(email="tercera@correo.es")
    foreign = Conversation.objects.create(
        asset=third, interested=stranger, owner=other, created_at=NOW
    )
    talk(foreign, stranger)

    summary = deletion_summary(user_id=victim.pk)

    assert summary.assets == 1
    assert summary.photos == 2
    assert summary.messages == 2
    assert summary.conversations_kept == 1
    assert summary.conversations_deleted == 2


def test_it_does_not_write_anything(victim, other):
    make_asset(victim)

    with CaptureQueriesContext(connection) as captured:
        deletion_summary(user_id=victim.pk)

    assert not [
        query
        for query in captured
        if query["sql"].lstrip().upper().startswith(("INSERT", "UPDATE", "DELETE"))
    ]


def test_the_query_count_is_fixed_for_an_empty_and_for_a_large_account(victim, other):
    def count():
        with CaptureQueriesContext(connection) as captured:
            deletion_summary(user_id=victim.pk)
        return len(captured)

    empty = count()
    for number in range(6):
        asset = make_asset(victim, f"Bien {number}")
        make_photo(asset, number + 10)
        conversation = Conversation.objects.create(
            asset=make_asset(other, f"Ajeno {number}"),
            interested=victim,
            owner=other,
            created_at=NOW,
        )
        talk(conversation, victim)
        talk(conversation, other)

    assert count() == empty == 5


def test_a_staff_account_is_rejected(other):
    staff = User.objects.create(email="staff@correo.es", is_staff=True)

    with pytest.raises(StaffAccount):
        deletion_summary(user_id=staff.pk)


def test_a_superuser_is_rejected(other):
    boss = User.objects.create(email="boss@correo.es", is_superuser=True)

    with pytest.raises(StaffAccount):
        deletion_summary(user_id=boss.pk)


def test_a_missing_account_is_reported():
    with pytest.raises(AccountGone):
        deletion_summary(user_id=987654)
