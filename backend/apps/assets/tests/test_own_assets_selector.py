from datetime import timedelta
from decimal import Decimal
from uuid import UUID

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.assets.models import Asset
from apps.assets.selectors import OWN_FIELDS, assets_owned_by
from apps.assets.tests.conftest import NOW
from apps.users.models import User

LIMIT = 200
EXPECTED_KEYS = {
    "public_id",
    "title",
    "category__slug",
    "category__name",
    "price",
    "currency",
    "price_unit",
    "status",
    "location_is_municipality_center",
}
# Columnas y tablas que nunca deben llegar a la consulta de la lista de la cuenta
FORBIDDEN_IN_SELECT = (
    "exact_location",
    "public_location",
    "privacy_radius",
    "owner_id",
    '"assets_asset"."id"',
    "description",
    "created_at",
    "updated_at",
    "users_user",
)


@pytest.fixture
def other_owner(db):
    return User.objects.create(email="other@correo.es")


@pytest.fixture
def save_asset(make_asset):
    def build(**overrides):
        asset = make_asset(**overrides)
        asset.save()
        return asset

    return build


def test_the_whitelist_has_exactly_the_planned_fields():
    assert set(OWN_FIELDS) == EXPECTED_KEYS


def test_another_accounts_active_and_paused_assets_never_appear(
    owner, other_owner, save_asset
):
    mine_active = save_asset(title="Mi taladro", status="active")
    mine_paused = save_asset(title="Mi sierra", status="paused")
    save_asset(owner=other_owner, title="Ajeno activo", status="active")
    save_asset(owner=other_owner, title="Ajeno pausado", status="paused")

    rows, incomplete = assets_owned_by(owner_id=owner.pk, limit=LIMIT)

    assert {row["public_id"] for row in rows} == {
        mine_active.public_id,
        mine_paused.public_id,
    }
    assert incomplete is False


def test_an_account_without_assets_gets_an_empty_complete_list(other_owner, save_asset):
    save_asset(title="De otra cuenta", status="active")

    assert assets_owned_by(owner_id=other_owner.pk, limit=LIMIT) == ([], False)


def test_active_and_paused_assets_both_come_with_their_status(owner, save_asset):
    save_asset(title="Activo", status="active", created_at=NOW)
    save_asset(title="Pausado", status="paused", created_at=NOW - timedelta(minutes=1))

    rows, _ = assets_owned_by(owner_id=owner.pk, limit=LIMIT)

    assert [(row["title"], row["status"]) for row in rows] == [
        ("Activo", "active"),
        ("Pausado", "paused"),
    ]


def test_the_newest_asset_comes_first_and_the_id_breaks_ties(owner, save_asset):
    oldest = save_asset(title="Antiguo", created_at=NOW - timedelta(days=2))
    first_of_tie = save_asset(title="Empate uno", created_at=NOW)
    second_of_tie = save_asset(title="Empate dos", created_at=NOW)
    newest = save_asset(title="Reciente", created_at=NOW + timedelta(days=1))

    rows, _ = assets_owned_by(owner_id=owner.pk, limit=LIMIT)

    assert [row["public_id"] for row in rows] == [
        newest.public_id,
        second_of_tie.public_id,
        first_of_tie.public_id,
        oldest.public_id,
    ]


def test_a_row_has_exactly_the_whitelisted_keys_and_values(owner, category, save_asset):
    asset = save_asset(
        title="Taladro",
        price=Decimal("12.34"),
        price_unit="week",
        status="active",
    )

    rows, _ = assets_owned_by(owner_id=owner.pk, limit=LIMIT)

    assert len(rows) == 1
    assert set(rows[0]) == EXPECTED_KEYS
    assert rows[0] == {
        "public_id": asset.public_id,
        "title": "Taladro",
        "category__slug": category.slug,
        "category__name": category.name,
        "price": Decimal("12.34"),
        "currency": "EUR",
        "price_unit": "week",
        "status": "active",
        "location_is_municipality_center": False,
    }
    assert isinstance(rows[0]["public_id"], UUID)


def test_one_query_without_location_radius_owner_or_internal_id(owner, save_asset):
    for index in range(3):
        save_asset(title=f"Bien {index}")

    with CaptureQueriesContext(connection) as queries:
        assets_owned_by(owner_id=owner.pk, limit=LIMIT)

    assert len(queries) == 1
    select_clause = queries[0]["sql"].split(" FROM ")[0]
    for forbidden in FORBIDDEN_IN_SELECT:
        assert forbidden not in select_clause


def test_one_asset_beyond_the_limit_marks_the_list_as_incomplete(owner, make_asset):
    Asset.objects.bulk_create(
        [
            make_asset(title=f"Bien {index}", created_at=NOW + timedelta(minutes=index))
            for index in range(4)
        ]
    )

    rows, incomplete = assets_owned_by(owner_id=owner.pk, limit=3)

    assert [row["title"] for row in rows] == ["Bien 3", "Bien 2", "Bien 1"]
    assert incomplete is True


def test_exactly_the_limit_is_a_complete_list(owner, make_asset):
    Asset.objects.bulk_create(
        [
            make_asset(title=f"Bien {index}", created_at=NOW + timedelta(minutes=index))
            for index in range(3)
        ]
    )

    rows, incomplete = assets_owned_by(owner_id=owner.pk, limit=3)

    assert len(rows) == 3
    assert incomplete is False
