import uuid
from decimal import Decimal

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.assets.selectors import DETAIL_FIELDS, visible_asset_detail
from apps.users.models import User

EXPECTED_KEYS = {
    "title",
    "category__slug",
    "category__name",
    "description",
    "price",
    "currency",
    "price_unit",
    "privacy_radius",
}
# Lo que nunca debe llegar a la consulta de la ficha pública
FORBIDDEN_IN_SELECT = (
    "exact_location",
    "public_location",
    "owner_id",
    '"assets_asset"."id"',
    "public_id",
    "status",
    "created_at",
    "updated_at",
    "users_user",
)


@pytest.fixture
def save_asset(make_asset):
    def build(**overrides):
        asset = make_asset(**overrides)
        asset.save()
        return asset

    return build


def test_the_whitelist_has_exactly_the_planned_fields():
    assert set(DETAIL_FIELDS) == EXPECTED_KEYS


def test_an_active_asset_of_an_active_owner_has_a_detail(save_asset, category):
    asset = save_asset(
        title="Piscina con césped",
        description="Una descripción\ncon salto de línea",
        status="active",
        price=Decimal("25.00"),
        price_unit="hour",
        privacy_radius=2000,
    )

    row = visible_asset_detail(public_id=asset.public_id)

    assert row == {
        "title": "Piscina con césped",
        "category__slug": category.slug,
        "category__name": category.name,
        "description": "Una descripción\ncon salto de línea",
        "price": Decimal("25.00"),
        "currency": "EUR",
        "price_unit": "hour",
        "privacy_radius": 2000,
    }


def test_a_paused_asset_has_no_detail(save_asset):
    asset = save_asset(status="paused")

    assert visible_asset_detail(public_id=asset.public_id) is None


def test_an_asset_of_an_inactive_owner_has_no_detail(owner, save_asset):
    asset = save_asset(status="active")
    User.objects.filter(pk=owner.pk).update(is_active=False)

    assert visible_asset_detail(public_id=asset.public_id) is None


def test_an_unknown_asset_has_no_detail(db):
    assert visible_asset_detail(public_id=uuid.uuid4()) is None


def test_the_detail_is_one_read_without_forbidden_columns(save_asset):
    asset = save_asset(status="active")

    with CaptureQueriesContext(connection) as captured:
        visible_asset_detail(public_id=asset.public_id)

    assert len(captured.captured_queries) == 1
    select_clause = captured.captured_queries[0]["sql"].split(" FROM ")[0]
    for forbidden in FORBIDDEN_IN_SELECT:
        assert forbidden not in select_clause
