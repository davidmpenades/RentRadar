import logging
import secrets
import time
from datetime import UTC, datetime

import pytest
from django.contrib.admin.models import DELETION, LogEntry
from django.contrib.sessions.models import Session
from django.core.files.base import ContentFile
from django.core.files.storage import FileSystemStorage
from django.db import DatabaseError, connection
from django.db.models import ProtectedError
from django.test import Client

from apps.assets.models import Asset
from apps.assets.services import create_asset
from apps.categories.models import Category
from apps.messaging import services as messaging_services
from apps.messaging.models import Conversation, Message
from apps.photos.models import Photo, PhotoUploadWindow
from apps.photos.storage import file_names
from apps.users import deletion
from apps.users.deletion import AccountGone, StaffAccount, delete_account
from apps.users.models import User

pytestmark = pytest.mark.django_db

NOW = datetime(2026, 12, 11, 12, 0, tzinfo=UTC)
ALIAS = "alias-centinela-de-la-cuenta"
TEXT = "texto-centinela-de-la-cuenta"
EMAIL = "borrada-centinela@correo.es"


class RecordingStorage(FileSystemStorage):
    # Anota el estado de la base en el momento de cada borrado de fichero
    def __init__(self, *args, check, **kwargs):
        super().__init__(*args, **kwargs)
        self.check = check
        self.deleted = []

    def delete(self, name):
        self.check()
        self.deleted.append(name)
        super().delete(name)


class FailingStorage(FileSystemStorage):
    def __init__(self, *args, fail_on, **kwargs):
        super().__init__(*args, **kwargs)
        self.fail_on = fail_on

    def delete(self, name):
        if self.fail_on(name):
            raise OSError(f"fallo en {self.location}/{name} {TEXT}")
        super().delete(name)


@pytest.fixture
def root(tmp_path):
    folder = tmp_path / "photos"
    folder.mkdir()
    return folder


@pytest.fixture
def storage(root):
    return FileSystemStorage(location=root)


@pytest.fixture
def actor(db):
    return User.objects.create(email="su@correo.es", is_staff=True, is_superuser=True)


@pytest.fixture
def victim(db):
    return User.objects.create(email=EMAIL, display_name=ALIAS)


@pytest.fixture
def survivor(db):
    return User.objects.create(email="survivor@correo.es", display_name="Marta")


@pytest.fixture
def make_asset():
    def build(owner, title="Taladro"):
        created = create_asset(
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
        return created

    return build


@pytest.fixture
def make_photo(storage):
    def build(asset):
        key = secrets.token_hex(16)
        for name in file_names(key):
            storage.save(name, ContentFile(b"webp"))
        return Photo.objects.create(
            asset_id=asset.pk, storage_key=key, width=1600, height=1200, created_at=NOW
        )

    return build


@pytest.fixture
def world(victim, survivor, make_asset, make_photo):
    # La cuenta tiene dos bienes con fotos y conversa con la otra de las dos maneras
    mine = make_asset(victim, "Mío")
    other_mine = make_asset(victim, "Otro mío")
    survivors = make_asset(survivor, "De ella")
    photos = [make_photo(mine), make_photo(mine), make_photo(other_mine)]
    survivor_photo = make_photo(survivors)
    PhotoUploadWindow.objects.create(user=victim, window_start=NOW, count=3)
    as_owner = Conversation.objects.create(
        asset=mine, interested=survivor, owner=victim, created_at=NOW
    )
    as_interested = Conversation.objects.create(
        asset=survivors, interested=victim, owner=survivor, created_at=NOW
    )
    only_victim = Conversation.objects.create(
        asset=survivors,
        interested=User.objects.create(email="tercera@correo.es"),
        owner=survivor,
        created_at=NOW,
    )
    Message.objects.create(
        conversation=as_owner,
        sender=survivor,
        text="hola",
        client_id=_uuid(),
        created_at=NOW,
    )
    Message.objects.create(
        conversation=as_owner,
        sender=victim,
        text=TEXT,
        client_id=_uuid(),
        created_at=NOW,
    )
    Message.objects.create(
        conversation=as_interested,
        sender=victim,
        text=TEXT,
        client_id=_uuid(),
        created_at=NOW,
    )
    Message.objects.create(
        conversation=as_interested,
        sender=survivor,
        text="respondo",
        client_id=_uuid(),
        created_at=NOW,
    )
    return {
        "assets": [mine, other_mine],
        "photos": photos,
        "survivor_asset": survivors,
        "survivor_photo": survivor_photo,
        "as_owner": as_owner,
        "as_interested": as_interested,
        "only_victim": only_victim,
    }


def _uuid():
    import uuid

    return uuid.uuid4()


def stored(root):
    return sorted(path.name for path in root.iterdir())


def remove(victim, actor, storage):
    return delete_account(user_id=victim.pk, actor_id=actor.pk, storage=storage)


# Lo que se borra y lo que se conserva


def test_the_account_its_assets_photos_and_messages_are_deleted(
    world, victim, actor, storage, root
):
    failed = remove(victim, actor, storage)

    assert failed == 0
    assert not User.objects.filter(pk=victim.pk).exists()
    assert not Asset.objects.filter(owner_id=victim.pk).exists()
    assert Photo.objects.count() == 1
    assert not PhotoUploadWindow.objects.exists()
    assert not Message.objects.filter(text=TEXT).exists()
    assert stored(root) == sorted(file_names(world["survivor_photo"].storage_key))


def test_what_belongs_to_others_stays(world, victim, actor, storage, survivor):
    remove(victim, actor, storage)

    assert Asset.objects.filter(owner_id=survivor.pk).count() == 1
    kept_as_owner = Conversation.objects.get(pk=world["as_owner"].pk)
    kept_as_interested = Conversation.objects.get(pk=world["as_interested"].pk)
    assert (kept_as_owner.owner_id, kept_as_owner.asset_id) == (None, None)
    assert kept_as_owner.interested_id == survivor.pk
    assert kept_as_interested.interested_id is None
    assert kept_as_interested.owner_id == survivor.pk
    assert list(
        Message.objects.filter(conversation=kept_as_owner).values_list(
            "text", flat=True
        )
    ) == ["hola"]
    assert Conversation.objects.filter(pk=world["only_victim"].pk).exists()


def test_a_conversation_left_without_messages_is_deleted(
    world, victim, actor, storage, survivor, make_asset
):
    only_victim_wrote = Conversation.objects.create(
        asset=make_asset(survivor, "Extra"),
        interested=victim,
        owner=survivor,
        created_at=NOW,
    )
    Message.objects.create(
        conversation=only_victim_wrote,
        sender=victim,
        text=TEXT,
        client_id=_uuid(),
        created_at=NOW,
    )

    remove(victim, actor, storage)

    assert not Conversation.objects.filter(pk=only_victim_wrote.pk).exists()
    # Las que ya tenían mensajes de la otra parte se conservan
    assert Conversation.objects.filter(pk=world["as_interested"].pk).exists()


def test_nothing_of_the_account_is_left_in_the_messaging_tables(
    world, victim, actor, storage
):
    remove(victim, actor, storage)

    with connection.cursor() as cursor:
        cursor.execute("SELECT count(*) FROM messaging_message WHERE text = %s", [TEXT])
        assert cursor.fetchone()[0] == 0
    assert not Message.objects.filter(sender_id=victim.pk).exists()


# El rastro en el historial del panel


def test_the_history_entry_names_the_account_by_its_number_only(
    world, victim, actor, storage
):
    victim_id = victim.pk

    remove(victim, actor, storage)

    entry = LogEntry.objects.get()
    assert entry.action_flag == DELETION
    assert entry.user_id == actor.pk
    assert entry.object_id == str(victim_id)
    assert entry.object_repr == f"User {victim_id}"
    assert entry.change_message == ""
    stored_text = " ".join(
        str(value) for value in LogEntry.objects.values_list().first()
    )
    assert EMAIL not in stored_text
    assert ALIAS not in stored_text


# Los ficheros se borran con todo ya confirmado


def test_each_file_is_deleted_with_its_record_already_gone(world, victim, actor, root):
    baseline = len(connection.savepoint_ids)
    keys = {photo.storage_key for photo in world["photos"]}
    seen = []

    def check():
        seen.append(
            (
                Photo.objects.filter(storage_key__in=keys).exists(),
                User.objects.filter(pk=victim.pk).exists(),
                len(connection.savepoint_ids),
            )
        )

    recording = RecordingStorage(location=root, check=check)

    remove(victim, actor, recording)

    assert len(recording.deleted) == 6
    assert seen == [(False, False, baseline)] * 6


def test_a_file_that_fails_is_counted_and_logged_without_its_key(
    world, victim, actor, root, caplog
):
    keys = [photo.storage_key for photo in world["photos"]]
    failing = FailingStorage(
        location=root, fail_on=lambda name: name == file_names(keys[0])[0]
    )
    caplog.set_level(logging.DEBUG)

    failed = remove(victim, actor, failing)

    assert failed == 1
    assert not User.objects.filter(pk=victim.pk).exists()
    assert keys[0] not in caplog.text
    assert TEXT not in caplog.text
    assert str(root) not in caplog.text
    assert "OSError" in caplog.text


def test_two_files_that_fail_are_two(world, victim, actor, root):
    failing = FailingStorage(
        location=root, fail_on=lambda name: name.endswith("thumb.webp")
    )

    assert remove(victim, actor, failing) == 3


def test_a_file_that_is_already_missing_does_not_count(
    world, victim, actor, storage, root
):
    for name in file_names(world["photos"][0].storage_key):
        (root / name).unlink()

    assert remove(victim, actor, storage) == 0


def test_a_failed_transaction_leaves_the_files_alone(
    world, victim, actor, storage, root, monkeypatch
):
    before = stored(root)

    def boom(**kwargs):
        raise DatabaseError("fallo forzado")

    monkeypatch.setattr(deletion, "delete_owned_assets", boom)

    with pytest.raises(DatabaseError):
        remove(victim, actor, storage)

    assert stored(root) == before


# Un fallo no deja nada a medias


def test_a_forced_failure_deletes_and_changes_nothing(
    world, victim, actor, storage, monkeypatch
):
    def boom(**kwargs):
        raise DatabaseError("fallo forzado")

    monkeypatch.setattr(deletion, "delete_owned_assets", boom)
    before = (
        User.objects.count(),
        Asset.objects.count(),
        Photo.objects.count(),
        Message.objects.count(),
        sorted(
            Conversation.objects.values_list(
                "pk", "interested_id", "owner_id", "asset_id"
            )
        ),
    )

    with pytest.raises(DatabaseError):
        remove(victim, actor, storage)

    assert before == (
        User.objects.count(),
        Asset.objects.count(),
        Photo.objects.count(),
        Message.objects.count(),
        sorted(
            Conversation.objects.values_list(
                "pk", "interested_id", "owner_id", "asset_id"
            )
        ),
    )
    assert not LogEntry.objects.exists()


# Quién no se borra


@pytest.mark.parametrize(
    "flags",
    [
        {"is_staff": True},
        {"is_superuser": True},
        {"is_staff": True, "is_superuser": True},
    ],
)
def test_a_staff_account_is_not_deleted(flags, world, actor, storage):
    staff = User.objects.create(email="staff@correo.es", **flags)

    with pytest.raises(StaffAccount):
        remove(staff, actor, storage)

    assert User.objects.filter(pk=staff.pk).exists()
    assert not LogEntry.objects.exists()


def test_the_actor_cannot_delete_their_own_account(actor, storage):
    with pytest.raises(StaffAccount):
        remove(actor, actor, storage)

    assert User.objects.filter(pk=actor.pk).exists()


def test_a_missing_account_is_reported_and_nothing_is_written(actor, storage):
    with pytest.raises(AccountGone):
        delete_account(user_id=987654, actor_id=actor.pk, storage=storage)

    assert not LogEntry.objects.exists()


def test_deleting_twice_reports_the_account_as_gone(world, victim, actor, storage):
    remove(victim, actor, storage)

    with pytest.raises(AccountGone):
        delete_account(user_id=victim.pk, actor_id=actor.pk, storage=storage)

    assert LogEntry.objects.count() == 1


# Sesiones y bloqueo


def test_the_old_cookie_no_longer_authenticates_and_its_session_row_goes(
    victim, actor, storage
):
    client = Client()
    client.force_login(victim)
    assert client.get("/api/v1/auth/session/").status_code == 200
    sessions = Session.objects.count()

    remove(victim, actor, storage)

    assert client.get("/api/v1/auth/session/").json() == {"user": None}
    assert Session.objects.count() == sessions - 1


def session_key_of(user):
    client = Client()
    client.force_login(user)
    return client.session.session_key


def test_every_session_of_the_account_goes_and_no_other_does(
    victim, survivor, actor, storage
):
    gone = [session_key_of(victim), session_key_of(victim)]
    expired = session_key_of(victim)
    Session.objects.filter(session_key=expired).update(
        expire_date=NOW.replace(year=2020)
    )
    kept = session_key_of(survivor)
    unreadable = Session.objects.create(
        session_key="u" * 32, session_data="no-es-una-sesion", expire_date=NOW
    )

    remove(victim, actor, storage)

    left = set(Session.objects.values_list("session_key", flat=True))
    assert left == {kept, unreadable.session_key}
    assert not left & {*gone, expired}


def test_a_staff_account_keeps_its_sessions(actor, storage):
    key = session_key_of(actor)

    with pytest.raises(StaffAccount):
        delete_account(user_id=actor.pk, actor_id=actor.pk, storage=storage)

    assert Session.objects.filter(session_key=key).exists()


def test_the_sessions_go_in_the_same_transaction_as_the_account(
    victim, actor, storage, monkeypatch
):
    key = session_key_of(victim)
    real = deletion.delete_sessions_of

    def delete_then_fail(*, user_id):
        real(user_id=user_id)
        raise DatabaseError("fallo tras borrar las sesiones")

    monkeypatch.setattr(deletion, "delete_sessions_of", delete_then_fail)

    with pytest.raises(DatabaseError):
        remove(victim, actor, storage)

    assert User.objects.filter(pk=victim.pk).exists()
    assert Session.objects.filter(session_key=key).exists()


def test_the_account_lock_is_taken_before_anything_is_deleted(
    world, victim, actor, storage, monkeypatch
):
    order = []
    real = messaging_services.lock_account

    def lock(user_id):
        order.append(("lock", User.objects.filter(pk=user_id).exists()))
        real(user_id)

    monkeypatch.setattr(deletion, "lock_account", lock)

    remove(victim, actor, storage)

    assert order == [("lock", True)]


def test_a_direct_delete_is_still_stopped_by_the_protected_keys(world, victim):
    with pytest.raises(ProtectedError):
        victim.delete()

    assert User.objects.filter(pk=victim.pk).exists()


def test_no_realtime_notice_is_published(world, victim, actor, storage, monkeypatch):
    def refuse(**kwargs):
        raise AssertionError("borrar una cuenta no avisa en tiempo real")

    monkeypatch.setattr(messaging_services, "announce_after_commit", refuse)

    remove(victim, actor, storage)


# Lo que ve la superviviente después


def test_the_survivor_never_sees_the_alias_nor_the_text_of_the_deleted_account(
    world, victim, actor, storage, survivor
):
    remove(victim, actor, storage)
    client = Client()
    client.force_login(survivor)
    urls = [
        "/api/v1/conversations/",
        f"/api/v1/conversations/{world['as_owner'].public_id}/",
        f"/api/v1/conversations/{world['as_owner'].public_id}/messages/",
        f"/api/v1/conversations/{world['as_interested'].public_id}/",
        f"/api/v1/conversations/{world['as_interested'].public_id}/messages/",
        "/api/v1/me/unread-conversations/",
    ]

    for url in urls:
        response = client.get(url)
        assert response.status_code == 200
        text = response.content.decode() + str(sorted(response.headers.items()))
        assert ALIAS not in text
        assert TEXT not in text
        assert EMAIL not in text


# Medición: se ejecuta solo con --run-measurement


@pytest.mark.measurement
def test_a_large_account_is_deleted_within_a_few_seconds(
    victim, actor, storage, root, make_asset, make_photo
):
    for number in range(25):
        asset = make_asset(victim, f"Bien {number}")
        for _ in range(10):
            make_photo(asset)

    started = time.perf_counter()
    failed = remove(victim, actor, storage)
    elapsed = time.perf_counter() - started

    print(f"borrado de 25 bienes con 250 fotos: {elapsed:.2f} s")
    assert failed == 0
    assert stored(root) == []
    assert elapsed < 5
