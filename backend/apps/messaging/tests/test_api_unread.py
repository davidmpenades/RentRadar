import pytest

from apps.messaging.tests.conftest import NOW
from apps.messaging.tests.helpers import UNREAD, logged_in, use_timer

pytestmark = pytest.mark.django_db


def test_a_person_without_conversations_has_zero(interested):
    response = logged_in(interested).get(UNREAD)

    assert response.status_code == 200
    assert response.json() == {"unread_conversations": 0}


def test_it_counts_conversations_and_not_messages(
    conversation, interested, owner, make_asset, make_conversation, make_message
):
    make_message(sender=owner)
    make_message(sender=owner)
    other = make_conversation(the_asset=make_asset(title="Otro"))
    make_message(the_conversation=other, sender=owner)

    assert logged_in(interested).get(UNREAD).json() == {"unread_conversations": 2}


def test_it_ignores_the_own_messages_and_the_empty_conversation(
    conversation, interested, owner, make_message
):
    assert logged_in(owner).get(UNREAD).json() == {"unread_conversations": 0}
    make_message(sender=interested, created_at=NOW)

    assert logged_in(interested).get(UNREAD).json() == {"unread_conversations": 0}
    assert logged_in(owner).get(UNREAD).json() == {"unread_conversations": 1}


def test_a_third_person_counts_nothing(conversation, stranger, make_message):
    make_message()

    assert logged_in(stranger).get(UNREAD).json() == {"unread_conversations": 0}


def test_it_counts_against_the_read_allowance(monkeypatch, interested):
    use_timer(monkeypatch)
    client = logged_in(interested)
    for _ in range(120):
        assert client.get(UNREAD).status_code == 200

    response = client.get(UNREAD)

    assert response.status_code == 429
    assert response["Retry-After"] == str(response.json()["retry_after"])


def test_two_accounts_do_not_share_the_read_allowance(monkeypatch, interested, owner):
    use_timer(monkeypatch)
    for _ in range(121):
        logged_in(interested).get(UNREAD)

    assert logged_in(owner).get(UNREAD).status_code == 200
