from datetime import datetime

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.assets.models import Asset
from apps.assets.rules import MAX_ASSETS_PER_OWNER
from apps.assets.selectors import lock_owner_row
from apps.assets.services import ERROR_CODES, create_owned_asset
from apps.assets.tests.conftest import NOW
from apps.core.errors import DomainValidationError
from apps.users.models import User

pytestmark = pytest.mark.django_db


@pytest.fixture
def fields(body):
    return {**body, "privacy_radius": 500}


def rejection_of(owner, fields):
    with pytest.raises(DomainValidationError) as caught:
        create_owned_asset(now=NOW, owner_id=owner.pk, fields=fields)
    errors = caught.value.message_dict
    assert {code for codes in errors.values() for code in codes} <= ERROR_CODES
    return errors


def fill_up_to(owner, category, make_asset, count):
    Asset.objects.bulk_create(
        [make_asset(owner=owner, category=category) for _ in range(count)]
    )


def statements_of(action):
    with CaptureQueriesContext(connection) as captured:
        action()
    return [query["sql"].strip() for query in captured.captured_queries]


def index_of(statements, matches):
    return next(position for position, sql in enumerate(statements) if matches(sql))


def test_a_valid_body_creates_a_paused_asset_of_the_given_owner(owner, fields):
    asset = create_owned_asset(now=NOW, owner_id=owner.pk, fields=fields)

    stored = Asset.objects.get()
    assert stored.pk == asset.pk
    assert (stored.owner_id, stored.category.slug, stored.status) == (
        owner.pk,
        "pool",
        "paused",
    )
    assert (stored.title, str(stored.price), stored.price_unit) == (
        "Taladro",
        "12.50",
        "day",
    )
    assert (stored.currency, stored.privacy_radius) == ("EUR", 500)
    assert (stored.exact_location.y, stored.exact_location.x) == (40.4168, -3.7038)


def test_the_radius_is_optional_and_defaults_to_1000(owner, fields):
    del fields["privacy_radius"]

    asset = create_owned_asset(now=NOW, owner_id=owner.pk, fields=fields)

    assert Asset.objects.get(pk=asset.pk).privacy_radius == 1000


@pytest.mark.parametrize(
    "extra",
    ["owner", "owner_id", "status", "currency", "public_location", "exact_location"],
)
def test_any_key_outside_the_whitelist_is_rejected_and_nothing_is_created(
    owner, fields, extra
):
    errors = rejection_of(owner, {**fields, extra: "active"})

    assert errors == {"__all__": ["field_unknown"]}
    assert Asset.objects.count() == 0


def test_an_unknown_key_is_never_reflected_in_the_error(owner, fields):
    with pytest.raises(DomainValidationError) as caught:
        create_owned_asset(
            now=NOW, owner_id=owner.pk, fields={**fields, "Kqzv_clave": 1}
        )

    assert "Kqzv" not in str(caught.value.message_dict) + repr(caught.value)


def test_the_owner_comes_only_from_the_argument(owner, fields):
    other = User.objects.create(email="other@correo.es")

    asset = create_owned_asset(now=NOW, owner_id=other.pk, fields=fields)

    assert Asset.objects.get(pk=asset.pk).owner_id == other.pk


@pytest.mark.parametrize(
    ("category", "code"),
    [
        (None, "category_required"),
        ("Pool", "category_invalid"),
        (" pool", "category_invalid"),
        ("pool\n", "category_invalid"),
        ("pool--x", "category_invalid"),
        ("-pool", "category_invalid"),
        ("", "category_invalid"),
        ("a" * 51, "category_invalid"),
        (1, "category_invalid"),
        (True, "category_invalid"),
        (["pool"], "category_invalid"),
        ("sin-categoria", "category_not_found"),
        ("a" * 50, "category_not_found"),
    ],
)
def test_the_category_slug_gets_the_code_of_its_field(owner, fields, category, code):
    fields["category"] = category

    errors = rejection_of(owner, fields)

    assert errors == {"category": [code]}


def test_a_missing_category_key_is_required(owner, fields):
    del fields["category"]

    assert rejection_of(owner, fields) == {"category": ["category_required"]}


@pytest.mark.parametrize(
    ("name", "code"),
    [
        ("title", "title_required"),
        ("description", "description_required"),
        ("price", "price_required"),
        ("price_unit", "price_unit_required"),
        ("latitude", "location_required"),
        ("longitude", "location_required"),
    ],
)
def test_every_missing_required_key_has_its_code(owner, fields, name, code):
    del fields[name]
    field = "location" if name in ("latitude", "longitude") else name

    assert rejection_of(owner, fields) == {field: [code]}


def test_a_price_that_is_not_a_string_is_invalid(owner, fields):
    fields["price"] = 12.5

    assert rejection_of(owner, fields) == {"price": ["price_invalid"]}


@pytest.mark.parametrize("value", [True, float("nan"), float("inf"), "40.4", None])
def test_a_coordinate_that_is_not_a_finite_number_is_not_a_location(
    owner, fields, value
):
    fields["latitude"] = value

    errors = rejection_of(owner, fields)

    assert list(errors) == ["location"]
    assert Asset.objects.count() == 0


def test_every_field_error_arrives_at_once(owner, fields):
    fields.update(
        category="no-existe",
        title="a",
        description="corta",
        price="0",
        price_unit="year",
        privacy_radius=700,
        latitude=10.0,
    )

    assert set(rejection_of(owner, fields)) == {
        "category",
        "title",
        "description",
        "price",
        "price_unit",
        "privacy_radius",
        "location",
    }


def test_the_clock_must_be_aware(owner, fields):
    with pytest.raises(ValueError):
        create_owned_asset(
            now=datetime(2026, 10, 27, 12, 0), owner_id=owner.pk, fields=fields
        )


def test_an_account_that_does_not_exist_is_reported_as_the_owner(fields):
    with pytest.raises(DomainValidationError) as caught:
        create_owned_asset(now=NOW, owner_id=999_999, fields=fields)

    assert caught.value.message_dict == {"owner": ["owner_not_found"]}
    assert Asset.objects.count() == 0


def test_the_account_that_does_not_exist_is_not_locked_in():
    assert lock_owner_row(owner_id=999_999) is False


def test_the_cap_lets_the_asset_number_fifty_in(owner, category, make_asset, fields):
    fill_up_to(owner, category, make_asset, MAX_ASSETS_PER_OWNER - 1)

    create_owned_asset(now=NOW, owner_id=owner.pk, fields=fields)

    assert Asset.objects.filter(owner=owner).count() == MAX_ASSETS_PER_OWNER


def test_the_cap_stops_the_asset_number_fifty_one(owner, category, make_asset, fields):
    fill_up_to(owner, category, make_asset, MAX_ASSETS_PER_OWNER)

    errors = rejection_of(owner, fields)

    assert errors == {"__all__": ["asset_limit_reached"]}
    assert Asset.objects.filter(owner=owner).count() == MAX_ASSETS_PER_OWNER


def test_the_cap_counts_only_the_assets_of_the_account(
    owner, category, make_asset, fields
):
    other = User.objects.create(email="other@correo.es")
    fill_up_to(other, category, make_asset, MAX_ASSETS_PER_OWNER)

    create_owned_asset(now=NOW, owner_id=owner.pk, fields=fields)

    assert Asset.objects.filter(owner=owner).count() == 1


def test_the_cap_is_fifty():
    assert MAX_ASSETS_PER_OWNER == 50


def test_the_account_is_locked_before_the_count_and_the_insert(owner, fields):
    statements = statements_of(
        lambda: create_owned_asset(now=NOW, owner_id=owner.pk, fields=fields)
    )

    savepoint = index_of(statements, lambda sql: sql.startswith("SAVEPOINT"))
    lock = index_of(statements, lambda sql: sql.endswith("FOR NO KEY UPDATE"))
    count = index_of(statements, lambda sql: "COUNT(*)" in sql)
    insert = index_of(statements, lambda sql: sql.startswith('INSERT INTO "assets_'))
    release = index_of(statements, lambda sql: sql.startswith("RELEASE SAVEPOINT"))
    assert '"users_user"' in statements[lock]
    assert savepoint < lock < count < insert < release


def test_the_lock_is_on_the_account_row_and_not_on_the_asset_table(owner, fields):
    statements = statements_of(
        lambda: create_owned_asset(now=NOW, owner_id=owner.pk, fields=fields)
    )

    locks = [sql for sql in statements if "FOR " in sql and "UPDATE" in sql]
    assert len(locks) == 1
    assert '"users_user"' in locks[0]
