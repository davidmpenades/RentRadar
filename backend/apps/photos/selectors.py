from django.db.models import OuterRef, Q, Subquery

from apps.assets.models import AssetStatus
from apps.photos.models import Photo

# La única definición de qué fotos ve el público: las de un bien activo de un
# propietario activo
_VISIBLE = Q(asset__status=AssetStatus.ACTIVE, asset__owner__is_active=True)


def first_photo_public_id() -> Subquery:
    # Para anotar cada bien con su primera foto en la misma consulta, sin una por bien
    return Subquery(
        Photo.objects.filter(_VISIBLE, asset_id=OuterRef("pk"))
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
