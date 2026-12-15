import secrets
from datetime import timedelta

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.assets.models import Asset
from apps.categories.models import Category
from apps.messaging.models import Conversation
from apps.messaging.selectors import (
    conversation_detail,
    inbox_cursor_position,
    inbox_page,
    messages_page,
)
from apps.messaging.tests.conftest import MISSING, NOW
from apps.photos.models import Photo

pytestmark = pytest.mark.django_db

DETAIL_KEYS = {
    "public_id",
    "role",
    "interested_id",
    "owner_id",
    "other_display_name",
    "asset_public_id",
    "asset_title",
    "asset_category_slug",
    "asset_status",
    "asset_owner_active",
    "photo_id",
}
ITEM_KEYS = DETAIL_KEYS | {
    "activity_at",
    "unread_count",
    "last_preview",
    "last_created_at",
    "last_sender_id",
}


@pytest.fixture
def make_photo():
    def build(the_asset):
        return Photo.objects.create(
            asset=the_asset,
            storage_key=secrets.token_hex(16),
            width=1600,
            height=1200,
            created_at=NOW,
        )

    return build


@pytest.fixture
def several(conversation, make_asset, make_conversation, make_message):
    # Una conversación por bien, de más antigua a más reciente; la primera es
    # la del fixture, que make_message ya crea
    def build(count):
        made = [conversation]
        for number in range(1, count):
            the_asset = make_asset(title=f"Bien {number}")
            made.append(make_conversation(the_asset=the_asset))
        for number, made_one in enumerate(made):
            make_message(
                the_conversation=made_one, created_at=NOW + timedelta(minutes=number)
            )
        return made

    return build


def page(user, *, after=None, limit=30):
    return inbox_page(user_id=user.pk, after=after, limit=limit)


def ids(rows):
    return [row["public_id"] for row in rows]


# Detalle


def test_the_detail_has_exactly_the_planned_keys(conversation, interested, asset):
    row = conversation_detail(public_id=conversation.public_id, user_id=interested.pk)

    assert set(row) == DETAIL_KEYS
    assert row["public_id"] == conversation.public_id
    assert row["role"] == "interested"
    assert row["interested_id"] == interested.pk
    assert row["owner_id"] == conversation.owner_id
    assert row["asset_public_id"] == asset.public_id
    assert row["asset_title"] == asset.title
    assert row["asset_category_slug"] == "pool"
    assert row["asset_status"] == "active"
    assert row["asset_owner_active"] is True
    assert row["photo_id"] is None


def test_the_detail_of_the_owner_has_the_owner_role(conversation, owner, make_message):
    make_message()

    row = conversation_detail(public_id=conversation.public_id, user_id=owner.pk)

    assert row["role"] == "owner"


def test_a_third_person_the_missing_and_the_empty_for_the_owner_get_none(
    conversation, stranger, owner
):
    assert (
        conversation_detail(public_id=conversation.public_id, user_id=stranger.pk)
        is None
    )
    assert conversation_detail(public_id=MISSING.public_id, user_id=stranger.pk) is None
    assert (
        conversation_detail(public_id=conversation.public_id, user_id=owner.pk) is None
    )


def test_the_detail_carries_the_state_of_the_asset_and_of_its_owner(
    conversation, interested, asset, owner
):
    Asset.objects.filter(pk=asset.pk).update(status="paused")
    owner.is_active = False
    owner.save()

    row = conversation_detail(public_id=conversation.public_id, user_id=interested.pk)

    assert row["asset_status"] == "paused"
    assert row["asset_owner_active"] is False


def test_the_detail_gives_the_first_photo_of_a_visible_asset(
    conversation, interested, asset, make_photo
):
    first = make_photo(asset)
    Photo.objects.filter(pk=first.pk).update(created_at=NOW - timedelta(days=1))
    make_photo(asset)

    row = conversation_detail(public_id=conversation.public_id, user_id=interested.pk)

    assert row["photo_id"] == first.public_id


def test_the_photo_is_null_when_the_asset_is_not_visible(
    conversation, interested, asset, make_photo
):
    make_photo(asset)
    Asset.objects.filter(pk=asset.pk).update(status="paused")

    row = conversation_detail(public_id=conversation.public_id, user_id=interested.pk)

    assert row["photo_id"] is None


# Bandeja


def test_the_inbox_has_exactly_the_planned_keys(several, interested):
    several(1)

    rows, has_more = page(interested)

    assert set(rows[0]) == ITEM_KEYS
    assert has_more is False


def test_an_empty_inbox_is_an_empty_page(interested):
    assert page(interested) == ([], False)


def test_the_inbox_is_ordered_by_activity_from_the_most_recent(several, interested):
    made = several(3)

    rows, _ = page(interested)

    assert ids(rows) == [made[2].public_id, made[1].public_id, made[0].public_id]


def test_a_conversation_without_messages_is_in_no_inbox(
    several, interested, owner, make_asset, make_conversation
):
    made = several(1)
    make_conversation(the_asset=make_asset(title="Sin mensajes"))

    for user in (interested, owner):
        rows, has_more = page(user)
        assert ids(rows) == [made[0].public_id]
        assert has_more is False


def test_a_conversation_without_messages_enters_both_inboxes_with_its_first_message(
    conversation, interested, owner, make_message
):
    assert page(interested) == ([], False)
    assert page(owner) == ([], False)

    make_message(sender=interested, created_at=NOW + timedelta(hours=1))

    for user in (interested, owner):
        rows, _ = page(user)
        assert ids(rows) == [conversation.public_id]
        assert rows[0]["activity_at"] == NOW + timedelta(hours=1)
        assert rows[0]["last_preview"] == "hola"


def test_equal_activity_is_broken_by_the_internal_id_descending(several, interested):
    made = several(3)
    Conversation.objects.update(last_message_at=NOW)

    rows, _ = page(interested)

    assert ids(rows) == [made[2].public_id, made[1].public_id, made[0].public_id]


def test_the_pages_skip_the_empty_conversations_without_repeating_or_losing_any(
    several, interested, make_asset, make_conversation
):
    made = several(5)
    for number in range(3):
        make_conversation(the_asset=make_asset(title=f"Vacía {number}"))

    first, more = page(interested, limit=2)
    position = inbox_cursor_position(
        user_id=interested.pk, public_id=first[-1]["public_id"]
    )
    second, _ = page(interested, after=(first[-1]["activity_at"], position), limit=10)

    assert more is True
    assert ids(first) + ids(second) == [one.public_id for one in reversed(made)]


def test_a_third_person_sees_nothing(several, stranger):
    several(2)

    assert page(stranger) == ([], False)


def test_a_person_sees_the_conversations_as_interested_and_as_owner_together(
    several, interested, owner, make_asset, make_conversation, make_message
):
    mine = several(1)[0]
    their_asset = make_asset(owner_user=interested, title="De la persona")
    received = make_conversation(
        the_asset=their_asset, the_interested=owner, the_owner=interested
    )
    make_message(
        the_conversation=received, sender=owner, created_at=NOW + timedelta(hours=1)
    )

    rows, _ = page(interested)

    assert [(row["public_id"], row["role"]) for row in rows] == [
        (received.public_id, "owner"),
        (mine.public_id, "interested"),
    ]


def test_the_last_message_and_the_unread_count_come_with_the_row(
    conversation, interested, owner, make_message
):
    make_message(sender=owner, text="primero", created_at=NOW)
    make_message(sender=owner, text="segundo", created_at=NOW + timedelta(seconds=1))
    make_message(sender=owner, text="leido", read_at=NOW)
    last = make_message(
        sender=interested, text="el último", created_at=NOW + timedelta(seconds=2)
    )

    rows, _ = page(interested)

    assert rows[0]["last_preview"] == "el último"
    assert rows[0]["last_created_at"] == last.created_at
    assert rows[0]["last_sender_id"] == interested.pk
    assert rows[0]["unread_count"] == 2


def test_the_unread_count_is_zero_without_unread_messages(
    conversation, interested, make_message
):
    make_message(sender=interested)

    rows, _ = page(interested)

    assert rows[0]["unread_count"] == 0


def test_the_unread_count_of_the_owner_is_what_the_interested_wrote(
    conversation, owner, make_message
):
    make_message()
    make_message()

    rows, _ = page(owner)

    assert rows[0]["unread_count"] == 2


def test_the_preview_is_cut_at_120_code_points(conversation, interested, make_message):
    # Un emoji fuera del plano básico cuenta como un solo punto de código
    make_message(text="\U0001f600" * 200)

    rows, _ = page(interested)

    assert rows[0]["last_preview"] == "\U0001f600" * 120


def test_a_text_of_120_code_points_is_not_cut(conversation, interested, make_message):
    make_message(text="a" * 120)

    rows, _ = page(interested)

    assert rows[0]["last_preview"] == "a" * 120


def test_the_photo_of_the_row_is_null_when_the_asset_is_paused(
    several, interested, make_photo
):
    made = several(2)
    shown = make_photo(made[0].asset)
    make_photo(made[1].asset)
    Asset.objects.filter(pk=made[1].asset_id).update(status="paused")

    rows, _ = page(interested)

    assert {row["public_id"]: row["photo_id"] for row in rows} == {
        made[0].public_id: shown.public_id,
        made[1].public_id: None,
    }


def test_a_page_is_thirty_and_says_there_are_more(several, interested):
    made = several(31)

    rows, has_more = page(interested)

    assert len(rows) == 30
    assert has_more is True
    assert rows[-1]["public_id"] == made[1].public_id


def test_the_page_size_is_the_one_asked(several, interested):
    several(5)

    rows, has_more = page(interested, limit=2)

    assert len(rows) == 2
    assert has_more is True


def test_the_next_page_goes_on_after_the_cursor(several, interested):
    made = several(31)
    first, _ = page(interested)

    after = (
        first[-1]["activity_at"],
        inbox_cursor_position(user_id=interested.pk, public_id=first[-1]["public_id"]),
    )
    rows, has_more = page(interested, after=after)

    assert ids(rows) == [made[0].public_id]
    assert has_more is False


def test_the_pages_do_not_repeat_or_skip_when_other_conversations_get_messages(
    several, interested, owner, make_message
):
    made = several(7)
    seen = []
    after = None
    for turn in range(4):
        rows, has_more = page(interested, after=after, limit=2)
        seen.extend(ids(rows))
        # Entre página y página llega actividad a una conversación ya vista
        make_message(
            the_conversation=made[6],
            sender=owner,
            created_at=NOW + timedelta(days=1 + turn),
        )
        if not has_more:
            break
        last = rows[-1]
        after = (
            last["activity_at"],
            inbox_cursor_position(user_id=interested.pk, public_id=last["public_id"]),
        )

    assert seen == [made[number].public_id for number in (6, 5, 4, 3, 2, 1, 0)]


def test_the_page_after_a_cursor_uses_the_activity_the_cursor_carried(
    several, interested, owner, make_message
):
    made = several(4)
    first, _ = page(interested, limit=2)
    cursor_row = first[-1]
    position = inbox_cursor_position(
        user_id=interested.pk, public_id=cursor_row["public_id"]
    )
    # La conversación del cursor recibe un mensaje y sube al principio de la bandeja
    make_message(
        the_conversation=made[2], sender=owner, created_at=NOW + timedelta(days=1)
    )

    rows, _ = page(interested, after=(cursor_row["activity_at"], position), limit=2)

    assert ids(rows) == [made[1].public_id, made[0].public_id]


def test_the_cursor_position_is_the_internal_id_of_a_conversation_of_the_person(
    conversation, interested, make_message
):
    make_message()

    position = inbox_cursor_position(
        user_id=interested.pk, public_id=conversation.public_id
    )

    assert position == conversation.pk


def test_the_cursor_position_of_a_foreign_or_missing_conversation_is_none(
    conversation, stranger, interested, make_message
):
    make_message()

    assert (
        inbox_cursor_position(user_id=stranger.pk, public_id=conversation.public_id)
        is None
    )
    assert (
        inbox_cursor_position(user_id=interested.pk, public_id=MISSING.public_id)
        is None
    )


def test_the_cursor_position_of_a_conversation_without_messages_is_none_for_both(
    conversation, owner, interested
):
    for user in (owner, interested):
        assert (
            inbox_cursor_position(user_id=user.pk, public_id=conversation.public_id)
            is None
        )


def test_the_inbox_makes_the_same_queries_with_one_and_with_six_conversations(
    interested, owner, make_asset, make_conversation, make_message, make_photo
):
    def queries():
        with CaptureQueriesContext(connection) as captured:
            page(interested)
        return len(captured.captured_queries)

    def add(number):
        category = Category.objects.exclude(slug="pool").first()
        the_asset = make_asset(title=f"Bien {number}")
        if number % 2:
            Asset.objects.filter(pk=the_asset.pk).update(category=category)
        made = make_conversation(the_asset=the_asset)
        make_message(the_conversation=made, sender=owner)
        make_photo(the_asset)

    add(0)
    one = queries()
    for number in range(1, 6):
        add(number)

    assert queries() == one == 1


def test_the_page_with_a_cursor_adds_no_query_per_conversation(several, interested):
    several(6)
    position = inbox_cursor_position(
        user_id=interested.pk,
        public_id=Conversation.objects.order_by("-pk").first().public_id,
    )

    with CaptureQueriesContext(connection) as captured:
        page(interested, after=(NOW + timedelta(days=1), position))

    assert len(captured.captured_queries) == 1


# Mensajes


def test_the_messages_come_in_ascending_order_with_the_last_ones_first_page(
    conversation, make_message
):
    made = [make_message(text=f"m{number}") for number in range(5)]

    rows, has_more = messages_page(
        conversation_id=conversation.pk, before_id=None, limit=3
    )

    assert [row["text"] for row in rows] == ["m2", "m3", "m4"]
    assert [row["pk"] for row in rows] == [made[2].pk, made[3].pk, made[4].pk]
    assert has_more is True


def test_the_message_rows_have_exactly_the_planned_keys(
    conversation, make_message, interested
):
    make_message()

    rows, _ = messages_page(conversation_id=conversation.pk, before_id=None, limit=30)

    assert set(rows[0]) == {"pk", "public_id", "text", "created_at", "sender_id"}
    assert rows[0]["sender_id"] == interested.pk


def test_the_page_before_a_message_has_only_the_older_ones(conversation, make_message):
    made = [make_message(text=f"m{number}") for number in range(5)]

    rows, has_more = messages_page(
        conversation_id=conversation.pk, before_id=made[3].pk, limit=2
    )

    assert [row["text"] for row in rows] == ["m1", "m2"]
    assert has_more is True


def test_the_last_page_says_there_are_no_more(conversation, make_message):
    made = [make_message(text=f"m{number}") for number in range(3)]

    rows, has_more = messages_page(
        conversation_id=conversation.pk, before_id=made[2].pk, limit=2
    )

    assert [row["text"] for row in rows] == ["m0", "m1"]
    assert has_more is False


def test_a_conversation_without_messages_gives_an_empty_page(conversation):
    assert messages_page(conversation_id=conversation.pk, before_id=None, limit=30) == (
        [],
        False,
    )


def test_the_pages_do_not_overlap_or_leave_gaps_when_messages_arrive_between(
    conversation, make_message
):
    made = [make_message(text=f"m{number}") for number in range(7)]
    seen = []
    before = None
    while True:
        rows, has_more = messages_page(
            conversation_id=conversation.pk, before_id=before, limit=3
        )
        seen = [row["pk"] for row in rows] + seen
        # Llega un mensaje nuevo entre página y página
        make_message(text="nuevo")
        if not has_more:
            break
        before = rows[0]["pk"]

    assert seen == [message.pk for message in made]


def test_the_messages_of_other_conversations_never_appear(
    conversation, make_conversation, make_asset, make_message
):
    other = make_conversation(the_asset=make_asset(title="Otro"))
    make_message(the_conversation=other, text="ajeno")
    make_message(text="propio")

    rows, _ = messages_page(conversation_id=conversation.pk, before_id=None, limit=30)

    assert [row["text"] for row in rows] == ["propio"]


def test_the_messages_make_one_query_whatever_their_number(conversation, make_message):
    def queries():
        with CaptureQueriesContext(connection) as captured:
            messages_page(conversation_id=conversation.pk, before_id=None, limit=30)
        return len(captured.captured_queries)

    make_message()
    one = queries()
    for _ in range(10):
        make_message()

    assert queries() == one == 1
