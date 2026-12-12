import uuid

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.messaging.errors import (
    AssetNotOpenable,
    LimitReached,
    MessageInputError,
    OwnAsset,
)
from apps.messaging.models import Conversation, Message
from apps.messaging.rules import sender_lock_key
from apps.messaging.services import open_conversation, send_message
from apps.messaging.tests.conftest import MISSING, NOW

pytestmark = pytest.mark.django_db


def send(user, conversation, clock, *, text="hola", client_id=None):
    return send_message(
        user_id=user.pk,
        conversation_public_id=conversation.public_id,
        client_id=client_id or str(uuid.uuid4()),
        raw_text=text,
        clock=clock,
    )


def open_for(user, asset, clock):
    return open_conversation(
        user_id=user.pk, asset_public_id=asset.public_id, clock=clock
    )


def fill_the_minute(user, conversation, clock, count=20):
    for number in range(count):
        send(user, conversation, clock, text=f"mensaje {number}")


# --- Mensajes: 20 por minuto -------------------------------------------------


def test_the_twenty_first_message_in_a_minute_is_refused_without_storing_it(
    conversation, interested, clock
):
    fill_the_minute(interested, conversation, clock)

    with pytest.raises(LimitReached) as refused:
        send(interested, conversation, clock, text="el veintiuno")

    assert refused.value.wait_seconds == 60
    assert Message.objects.count() == 20
    assert not Message.objects.filter(text="el veintiuno").exists()


def test_the_refused_message_does_not_move_the_activity(
    conversation, interested, clock
):
    fill_the_minute(interested, conversation, clock)
    clock.advance(seconds=10)

    with pytest.raises(LimitReached):
        send(interested, conversation, clock)

    conversation.refresh_from_db()
    assert conversation.last_message_at == NOW


def test_the_wait_counts_down_to_the_first_message_leaving_the_window(
    conversation, interested, clock
):
    fill_the_minute(interested, conversation, clock)
    clock.advance(seconds=45)

    with pytest.raises(LimitReached) as refused:
        send(interested, conversation, clock)

    assert refused.value.wait_seconds == 15


def test_it_works_again_exactly_sixty_seconds_after_the_first(
    conversation, interested, clock
):
    fill_the_minute(interested, conversation, clock)
    clock.advance(seconds=59)
    with pytest.raises(LimitReached):
        send(interested, conversation, clock)

    clock.advance(seconds=1)
    _, created = send(interested, conversation, clock)

    assert created is True


def test_the_window_is_a_sliding_one_not_a_calendar_minute(
    conversation, interested, clock
):
    for number in range(10):
        send(interested, conversation, clock, text=f"a {number}")
    clock.advance(seconds=30)
    for number in range(10):
        send(interested, conversation, clock, text=f"b {number}")
    clock.advance(seconds=30)

    # Los diez primeros ya salieron; quedan diez dentro de la ventana
    for number in range(10):
        send(interested, conversation, clock, text=f"c {number}")
    with pytest.raises(LimitReached):
        send(interested, conversation, clock)


def test_the_limit_is_per_account_not_per_conversation(
    conversation, make_asset, make_conversation, interested, clock
):
    other = make_conversation(the_asset=make_asset(title="Martillo"))
    fill_the_minute(interested, conversation, clock, count=10)
    fill_the_minute(interested, other, clock, count=10)

    with pytest.raises(LimitReached):
        send(interested, other, clock)


def test_two_accounts_do_not_affect_each_other(conversation, interested, owner, clock):
    send(interested, conversation, clock)
    fill_the_minute(interested, conversation, clock, count=19)

    _, created = send(owner, conversation, clock, text="respuesta")

    assert created is True
    with pytest.raises(LimitReached):
        send(interested, conversation, clock)


def test_a_rejected_text_does_not_spend_the_limit(conversation, interested, clock):
    fill_the_minute(interested, conversation, clock, count=19)
    for text in ("", "\U0000200b", "a" * 2001, "\x00"):
        with pytest.raises(MessageInputError):
            send(interested, conversation, clock, text=text)

    _, created = send(interested, conversation, clock, text="el veinte")

    assert created is True


def test_a_retry_of_the_same_attempt_does_not_spend_the_limit(
    conversation, interested, clock
):
    client_id = str(uuid.uuid4())
    send(interested, conversation, clock, client_id=client_id)
    fill_the_minute(interested, conversation, clock, count=18)
    for _ in range(5):
        _, created = send(interested, conversation, clock, client_id=client_id)
        assert created is False

    _, created = send(interested, conversation, clock, text="el veinte")

    assert created is True


def test_a_retry_is_answered_even_when_the_limit_is_reached(
    conversation, interested, clock
):
    client_id = str(uuid.uuid4())
    send(interested, conversation, clock, client_id=client_id)
    fill_the_minute(interested, conversation, clock, count=19)

    row, created = send(interested, conversation, clock, client_id=client_id)

    assert created is False
    assert row["text"] == "hola"


def test_a_refused_message_does_not_spend_the_limit_either(
    conversation, interested, clock
):
    fill_the_minute(interested, conversation, clock)
    for _ in range(3):
        with pytest.raises(LimitReached):
            send(interested, conversation, clock)

    clock.advance(seconds=60)
    _, created = send(interested, conversation, clock)

    assert created is True
    assert Message.objects.count() == 21


# --- Conversaciones: 10 por 24 horas -----------------------------------------


@pytest.fixture
def assets(make_asset):
    return [make_asset(title=f"Bien {number}") for number in range(12)]


def test_the_eleventh_conversation_in_a_day_is_refused(assets, interested, clock):
    for asset in assets[:10]:
        open_for(interested, asset, clock)

    with pytest.raises(LimitReached) as refused:
        open_for(interested, assets[10], clock)

    assert refused.value.wait_seconds == 24 * 3600
    assert Conversation.objects.count() == 10


def test_it_opens_again_after_twenty_four_hours(assets, interested, clock):
    for asset in assets[:10]:
        open_for(interested, asset, clock)
    clock.advance(hours=23, minutes=59, seconds=59)
    with pytest.raises(LimitReached) as refused:
        open_for(interested, assets[10], clock)
    assert refused.value.wait_seconds == 1

    clock.advance(seconds=1)
    _, created = open_for(interested, assets[10], clock)

    assert created is True


def test_reopening_an_existing_conversation_does_not_spend_or_hit_the_limit(
    assets, interested, clock
):
    for asset in assets[:10]:
        open_for(interested, asset, clock)

    row, created = open_for(interested, assets[0], clock)

    assert created is False
    assert row["role"] == "interested"
    assert Conversation.objects.count() == 10


def test_the_reopening_does_not_leave_room_for_an_eleventh(assets, interested, clock):
    for asset in assets[:9]:
        open_for(interested, asset, clock)
    for _ in range(5):
        open_for(interested, assets[0], clock)

    open_for(interested, assets[9], clock)
    with pytest.raises(LimitReached):
        open_for(interested, assets[10], clock)


def test_a_refused_opening_does_not_spend_the_limit(
    assets, make_asset, owner, interested, clock
):
    paused = make_asset(status="paused", title="Pausado")
    own = make_asset(title="Mío")
    for asset in assets[:9]:
        open_for(interested, asset, clock)
    for target, error in ((paused, AssetNotOpenable), (MISSING, AssetNotOpenable)):
        with pytest.raises(error):
            open_for(interested, target, clock)
    with pytest.raises(OwnAsset):
        open_for(owner, own, clock)

    _, created = open_for(interested, assets[9], clock)

    assert created is True


def test_two_accounts_open_their_own_ten(assets, interested, stranger, clock):
    for asset in assets[:10]:
        open_for(interested, asset, clock)

    _, created = open_for(stranger, assets[0], clock)

    assert created is True


def test_the_limit_of_messages_and_of_conversations_are_independent(
    assets, interested, conversation, clock
):
    fill_the_minute(interested, conversation, clock)

    _, created = open_for(interested, assets[0], clock)

    assert created is True


# --- Orden de las operaciones y del reloj ------------------------------------


def statements_of(call):
    with CaptureQueriesContext(connection) as captured:
        call()
    return [query["sql"].strip() for query in captured.captured_queries]


def position(statements, matches, *, after=-1):
    return next(
        index for index, sql in enumerate(statements) if index > after and matches(sql)
    )


def is_the_lock(user):
    expected = f"pg_advisory_xact_lock({sender_lock_key(user.pk)})"
    return lambda sql: expected in sql


def counts(table):
    return lambda sql: "COUNT(" in sql and f'"{table}"' in sql


def inserts(table):
    return lambda sql: sql.startswith(f'INSERT INTO "{table}"')


def savepoints_around(statements, first, last):
    opened = max(
        index for index in range(first) if statements[index].startswith("SAVEPOINT")
    )
    released = position(
        statements, lambda sql: sql.startswith("RELEASE SAVEPOINT"), after=last
    )
    return statements[opened + 1 : released]


def test_sending_locks_the_account_then_counts_then_inserts_in_one_savepoint(
    conversation, interested, clock
):
    statements = statements_of(lambda: send(interested, conversation, clock))

    lock = position(statements, is_the_lock(interested))
    count = position(statements, counts("messaging_message"), after=lock)
    insert = position(statements, inserts("messaging_message"), after=count)
    between = savepoints_around(statements, lock, insert)
    assert lock < count < insert
    assert not any(
        sql.startswith(("SAVEPOINT", "RELEASE", "ROLLBACK")) for sql in between
    )


def test_opening_locks_the_account_then_counts_then_inserts_in_one_savepoint(
    asset, interested, clock
):
    statements = statements_of(lambda: open_for(interested, asset, clock))

    lock = position(statements, is_the_lock(interested))
    count = position(statements, counts("messaging_conversation"), after=lock)
    insert = position(statements, inserts("messaging_conversation"), after=count)
    between = savepoints_around(statements, lock, insert)
    assert lock < count < insert
    assert not any(
        sql.startswith(("SAVEPOINT", "RELEASE", "ROLLBACK")) for sql in between
    )


def test_the_conversation_is_looked_up_under_the_lock_when_opening(
    asset, interested, clock
):
    statements = statements_of(lambda: open_for(interested, asset, clock))

    lock = position(statements, is_the_lock(interested))
    lookup = position(
        statements, lambda sql: '"messaging_conversation"' in sql, after=lock
    )
    assert lookup > lock


def test_the_clock_of_a_send_is_read_after_the_lock(conversation, interested):
    after_the_lock = []

    with CaptureQueriesContext(connection) as captured:

        def read():
            seen = [query["sql"] for query in captured.captured_queries]
            after_the_lock.append(any(is_the_lock(interested)(sql) for sql in seen))
            return NOW

        send_message(
            user_id=interested.pk,
            conversation_public_id=conversation.public_id,
            client_id=str(uuid.uuid4()),
            raw_text="hola",
            clock=read,
        )

    assert after_the_lock == [True]


def test_the_clock_of_an_opening_is_read_after_the_lock(asset, interested):
    after_the_lock = []

    with CaptureQueriesContext(connection) as captured:

        def read():
            seen = [query["sql"] for query in captured.captured_queries]
            after_the_lock.append(any(is_the_lock(interested)(sql) for sql in seen))
            return NOW

        open_conversation(
            user_id=interested.pk, asset_public_id=asset.public_id, clock=read
        )

    assert after_the_lock == [True]


def test_the_clock_is_read_once_per_send(conversation, interested):
    reads = []

    def read():
        reads.append(1)
        return NOW

    send_message(
        user_id=interested.pk,
        conversation_public_id=conversation.public_id,
        client_id=str(uuid.uuid4()),
        raw_text="hola",
        clock=read,
    )

    assert len(reads) == 1


def test_a_retry_does_not_read_the_clock(conversation, interested, clock):
    client_id = str(uuid.uuid4())
    send(interested, conversation, clock, client_id=client_id)

    def forbidden():
        raise AssertionError("un reintento no necesita la hora")

    row, created = send_message(
        user_id=interested.pk,
        conversation_public_id=conversation.public_id,
        client_id=client_id,
        raw_text="hola",
        clock=forbidden,
    )

    assert created is False
    assert row["text"] == "hola"
