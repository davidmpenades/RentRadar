import uuid
from datetime import UTC, datetime, timedelta

import pytest

from apps.messaging.rules import (
    CONVERSATION_WINDOW,
    CONVERSATIONS_PER_WINDOW,
    INBOX_PAGE,
    MESSAGE_WINDOW,
    MESSAGES_PER_WINDOW,
    MESSAGING_LOCK_NAMESPACE,
    PAGE_DEFAULT,
    PAGE_MAX,
    availability_for,
    encode_inbox_cursor,
    limit_wait,
    parse_inbox_cursor,
    parse_page_limit,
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


def test_the_page_sizes_are_the_ones_of_the_spec():
    assert (PAGE_DEFAULT, PAGE_MAX, INBOX_PAGE) == (30, 50, 30)


@pytest.mark.parametrize(
    ("role", "status", "owner_active", "expected"),
    [
        ("interested", "active", True, "available"),
        ("interested", "paused", True, "unavailable"),
        ("interested", "active", False, "unavailable"),
        # Pausado y propietario inactivo dan lo mismo: no se revela cuál es
        ("interested", "paused", False, "unavailable"),
        ("owner", "active", True, "active"),
        ("owner", "paused", True, "paused"),
    ],
)
def test_the_availability_depends_on_the_role(role, status, owner_active, expected):
    assert availability_for(role, status=status, owner_active=owner_active) == expected


def test_the_owner_never_sees_the_state_of_their_own_account():
    # Una cuenta inactiva no tiene sesión: el valor no se puede observar
    assert availability_for("owner", status="active", owner_active=False) == "active"


def test_an_unknown_role_is_refused():
    with pytest.raises(ValueError):
        availability_for("staff", status="active", owner_active=True)


@pytest.mark.parametrize(
    ("values", "expected"),
    [([], 30), (["1"], 1), (["30"], 30), (["50"], 50), (["07"], 7)],
)
def test_the_page_limit_defaults_and_accepts_one_to_fifty(values, expected):
    assert parse_page_limit(values) == expected


@pytest.mark.parametrize(
    "values",
    [
        [""],
        ["0"],
        ["00"],
        ["51"],
        ["100"],
        ["-1"],
        ["+5"],
        ["1x"],
        [" 5"],
        ["5 "],
        ["5\n"],
        ["1.0"],
        ["\u0661"],
        ["\uff15"],
        ["1", "2"],
        ["1", "1"],
    ],
)
def test_a_page_limit_that_is_not_one_to_fifty_ascii_digits_is_refused(values):
    with pytest.raises(ValueError, match="limit_invalid"):
        parse_page_limit(values)


PUBLIC_ID = uuid.UUID("0a1b2c3d-4e5f-4a6b-8c7d-9e0f1a2b3c4d")
ACTIVITY = datetime(2026, 12, 11, 12, 0, 0, 123456, tzinfo=UTC)


def test_the_cursor_is_the_microseconds_and_the_id():
    cursor = encode_inbox_cursor(ACTIVITY, PUBLIC_ID)

    assert cursor == f"1796990400123456.{PUBLIC_ID}"
    assert len(cursor) <= 60


def test_a_cursor_survives_a_round_trip():
    parsed = parse_inbox_cursor(encode_inbox_cursor(ACTIVITY, PUBLIC_ID))

    assert parsed == (ACTIVITY, PUBLIC_ID)


def test_the_activity_of_the_cursor_keeps_its_zone_aware():
    activity, _ = parse_inbox_cursor(f"1.{PUBLIC_ID}")

    assert activity == datetime(1970, 1, 1, 0, 0, 0, 1, tzinfo=UTC)
    assert activity.utcoffset() == timedelta(0)


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "abc",
        f".{PUBLIC_ID}",
        f"{PUBLIC_ID}",
        "1796990400123456.",
        "1796990400123456.1",
        f"-1.{PUBLIC_ID}",
        f"+1.{PUBLIC_ID}",
        f"1 .{PUBLIC_ID}",
        f"1.{str(PUBLIC_ID).upper()}",
        f"1.{{{PUBLIC_ID}}}",
        f"1.{PUBLIC_ID}\n",
        f"1.{PUBLIC_ID} ",
        f"1.{str(PUBLIC_ID).replace('-', '')}",
        f"123456789012345678.{PUBLIC_ID}",
        f"\u0661.{PUBLIC_ID}",
        f"1.{PUBLIC_ID}.2",
    ],
)
def test_a_cursor_with_a_wrong_form_is_refused(raw):
    assert parse_inbox_cursor(raw) is None


def test_a_cursor_longer_than_sixty_characters_is_refused():
    assert parse_inbox_cursor(f"1.{PUBLIC_ID}" + "0" * 30) is None
