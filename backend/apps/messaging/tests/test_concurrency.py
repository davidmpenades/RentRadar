import socket
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest
from django.conf import settings
from django.db import connection

from apps.messaging.errors import LimitReached
from apps.messaging.models import Conversation, Message
from apps.messaging.services import open_conversation, send_message
from apps.messaging.tests.conftest import NOW

pytestmark = pytest.mark.django_db(transaction=True, serialized_rollback=True)

THREADS = 24
# Antes de que el fixture de red lo sustituya
REAL_GETADDRINFO = socket.getaddrinfo


@pytest.fixture(autouse=True)
def block_internet_sockets(block_internet_sockets):
    # Cada hilo abre su propia conexión a la BD de test: solo se resuelve ese servidor
    database_host = settings.DATABASES["default"]["HOST"]
    blocked = socket.getaddrinfo

    def getaddrinfo(host, *args, **kwargs):
        if host == database_host:
            return REAL_GETADDRINFO(host, *args, **kwargs)
        return blocked(host, *args, **kwargs)

    socket.getaddrinfo = getaddrinfo
    yield
    socket.getaddrinfo = blocked


def run_together(jobs):
    # Todos esperan a los demás en la barrera y salen a la vez
    barrier = threading.Barrier(len(jobs))

    def run(job):
        try:
            barrier.wait(timeout=10)
            return job()
        except LimitReached as error:
            return error
        finally:
            connection.close()

    with ThreadPoolExecutor(max_workers=len(jobs)) as pool:
        return list(pool.map(run, jobs))


def sender(user, conversation, number):
    def job():
        return send_message(
            user_id=user.pk,
            conversation_public_id=conversation.public_id,
            client_id=str(uuid.uuid4()),
            raw_text=f"mensaje {number}",
            clock=lambda: NOW,
        )

    return job


def test_simultaneous_sends_of_one_account_never_exceed_twenty(
    conversation, interested
):
    results = run_together(
        [sender(interested, conversation, number) for number in range(THREADS)]
    )

    refused = [result for result in results if isinstance(result, LimitReached)]
    assert len(refused) == THREADS - 20
    assert Message.objects.count() == 20


def test_simultaneous_sends_of_two_accounts_each_get_their_twenty(
    conversation, interested, owner
):
    interested_message = sender(interested, conversation, 0)()
    assert interested_message[1] is True

    jobs = [sender(interested, conversation, n) for n in range(1, THREADS)]
    jobs += [sender(owner, conversation, n) for n in range(THREADS)]
    run_together(jobs)

    assert Message.objects.filter(sender=interested).count() == 20
    assert Message.objects.filter(sender=owner).count() == 20


def test_simultaneous_retries_of_one_attempt_store_one_message(
    conversation, interested
):
    client_id = str(uuid.uuid4())

    def retry():
        return send_message(
            user_id=interested.pk,
            conversation_public_id=conversation.public_id,
            client_id=client_id,
            raw_text="hola",
            clock=lambda: NOW,
        )

    results = run_together([retry] * 8)

    assert Message.objects.count() == 1
    assert sorted(created for _, created in results) == [False] * 7 + [True]
    assert len({row["public_id"] for row, _ in results}) == 1


def opener(user, asset):
    def job():
        return open_conversation(
            user_id=user.pk, asset_public_id=asset.public_id, clock=lambda: NOW
        )

    return job


def test_simultaneous_openings_of_one_pair_give_a_single_conversation(
    asset, interested
):
    results = run_together([opener(interested, asset)] * 8)

    assert Conversation.objects.count() == 1
    assert sorted(created for _, created in results) == [False] * 7 + [True]
    assert len({row["public_id"] for row, _ in results}) == 1


def test_simultaneous_openings_of_one_account_never_exceed_ten(make_asset, interested):
    assets = [make_asset(title=f"Bien {number}") for number in range(14)]

    results = run_together([opener(interested, asset) for asset in assets])

    refused = [result for result in results if isinstance(result, LimitReached)]
    assert len(refused) == 4
    assert Conversation.objects.count() == 10
