from datetime import UTC, datetime, timedelta

import pytest

from apps.messaging.rules import (
    CONVERSATION_WINDOW,
    CONVERSATIONS_PER_WINDOW,
    MESSAGE_WINDOW,
    MESSAGES_PER_WINDOW,
    MESSAGING_LOCK_NAMESPACE,
    limit_wait,
    sender_lock_key,
)

NOW = datetime(2026, 12, 11, 12, 0, tzinfo=UTC)


def test_the_limits_are_the_ones_of_the_spec():
    assert MESSAGES_PER_WINDOW == 20
    assert timedelta(seconds=60) == MESSAGE_WINDOW
    assert CONVERSATIONS_PER_WINDOW == 10
    assert timedelta(hours=24) == CONVERSATION_WINDOW


def test_below_the_maximum_there_is_nothing_to_wait():
    assert limit_wait(NOW - timedelta(seconds=5), 19, NOW, MESSAGE_WINDOW, 20) is None
    assert limit_wait(None, 0, NOW, MESSAGE_WINDOW, 20) is None


def test_at_the_maximum_the_wait_is_until_the_oldest_leaves_the_window():
    oldest = NOW - timedelta(seconds=45)

    assert limit_wait(oldest, 20, NOW, MESSAGE_WINDOW, 20) == 15


def test_a_fraction_of_a_second_rounds_up():
    oldest = NOW - timedelta(seconds=59, milliseconds=100)

    assert limit_wait(oldest, 20, NOW, MESSAGE_WINDOW, 20) == 1


def test_the_wait_is_never_less_than_one_second():
    oldest = NOW - MESSAGE_WINDOW

    assert limit_wait(oldest, 20, NOW, MESSAGE_WINDOW, 20) == 1


def test_a_day_window_waits_in_seconds():
    oldest = NOW - timedelta(hours=23)

    assert limit_wait(oldest, 10, NOW, CONVERSATION_WINDOW, 10) == 3600


def test_the_lock_key_puts_the_namespace_above_the_user_id():
    assert sender_lock_key(7) == (MESSAGING_LOCK_NAMESPACE << 32) | 7


def test_the_lock_key_is_fixed():
    # Cambiarla dejaría sin efecto el bloqueo de los procesos ya en marcha
    assert MESSAGING_LOCK_NAMESPACE == 0x4D534700
    assert sender_lock_key(1) == 5571875229313007617


def test_the_lock_key_fits_in_a_signed_bigint():
    assert sender_lock_key(2**31 - 1) < 2**63


def test_different_accounts_have_different_keys():
    assert sender_lock_key(1) != sender_lock_key(2)


@pytest.mark.parametrize("user_id", [-1, 2**31, 2**32, 2**40])
def test_a_user_id_that_does_not_fit_in_31_bits_is_refused(user_id):
    with pytest.raises(ValueError):
        sender_lock_key(user_id)
