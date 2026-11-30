import secrets

import pytest

from apps.assets.services import create_asset
from apps.assets.tests.conftest import NOW
from apps.categories.models import Category
from apps.photos.models import Photo
from apps.users.models import User


@pytest.fixture
def owner(db):
    return User.objects.create(email="owner@correo.es")


@pytest.fixture
def stranger(db):
    return User.objects.create(email="stranger@correo.es")


@pytest.fixture
def make_asset(owner):
    # Un bien creado por el servicio de alta, para colgarle fotos
    def build(title="Taladro"):
        return create_asset(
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

    return build


@pytest.fixture
def asset(make_asset):
    return make_asset()


@pytest.fixture
def make_photo(asset):
    def build(**overrides):
        fields = {
            "asset_id": asset.pk,
            "storage_key": secrets.token_hex(16),
            "width": 1600,
            "height": 1200,
            "created_at": NOW,
        }
        return Photo.objects.create(**{**fields, **overrides})

    return build
