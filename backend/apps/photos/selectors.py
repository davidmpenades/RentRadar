from collections import defaultdict

from django.db.models import OuterRef, Subquery

from apps.assets.visibility import visible_asset_condition
from apps.photos.models import Photo
from apps.photos.rules import MAX_PHOTOS_PER_ASSET

_VISIBLE = visible_asset_condition("asset__")


def first_photo_public_id(outer: str = "pk") -> Subquery:
    # Para anotar cada bien con su primera foto en la misma consulta, sin una por
    # bien; «outer» es la columna del bien en la consulta de fuera
    return Subquery(
        Photo.objects.filter(_VISIBLE, asset_id=OuterRef(outer))
        .order_by("created_at", "id")
        .values("public_id")[:1]
    )


def photos_of_visible_asset(*, asset_public_id) -> list[dict]:
    return list(
        Photo.objects.filter(_VISIBLE, asset__public_id=asset_public_id)
        .order_by("created_at", "id")
        .values("public_id", "width", "height")
    )


def visible_photo_key(*, asset_public_id, photo_public_id) -> str | None:
    # La foto debe ser de ese bien: con el id de otro bien no existe
    return (
        Photo.objects.filter(
            _VISIBLE,
            public_id=photo_public_id,
            asset__public_id=asset_public_id,
        )
        .values_list("storage_key", flat=True)
        .first()
    )


def photos_of_owned_assets(*, owner_id, asset_public_ids) -> dict:
    # El propietario se filtra aquí y no en quien llama: un id ajeno no devuelve nada
    rows = (
        Photo.objects.filter(
            asset__owner_id=owner_id, asset__public_id__in=asset_public_ids
        )
        .order_by("created_at", "id")
        .values("asset__public_id", "public_id", "width", "height")
    )
    grouped = defaultdict(list)
    for row in rows:
        photos = grouped[row["asset__public_id"]]
        if len(photos) < MAX_PHOTOS_PER_ASSET:
            photos.append({key: row[key] for key in ("public_id", "width", "height")})
    return dict(grouped)


def owned_photo_key(*, owner_id, asset_public_id, photo_public_id) -> str | None:
    # Sin filtro de estado: el propietario lee también las fotos de un bien en pausa;
    # la foto debe ser de ese bien y no de otro de la misma cuenta
    return (
        Photo.objects.filter(
            asset__owner_id=owner_id,
            asset__public_id=asset_public_id,
            public_id=photo_public_id,
        )
        .values_list("storage_key", flat=True)
        .first()
    )


def photo_count(*, asset_id) -> int:
    return Photo.objects.filter(asset_id=asset_id).count()


def existing_storage_keys(keys):
    return set(
        Photo.objects.filter(storage_key__in=keys).values_list("storage_key", flat=True)
    )


def storage_keys_created_before(cutoff):
    return set(
        Photo.objects.filter(created_at__lt=cutoff).values_list(
            "storage_key", flat=True
        )
    )


def owned_photo_count(*, owner_id) -> int:
    return Photo.objects.filter(asset__owner_id=owner_id).count()
