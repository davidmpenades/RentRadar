from dataclasses import dataclass
from enum import StrEnum

from django.contrib.auth import get_user_model
from django.contrib.gis.db.models import GeometryField
from django.db.models import BooleanField, Case, FloatField, Func, Q, Value, When
from django.db.models.functions import Cast

from apps.assets.filters import NO_FILTERS, Filters
from apps.assets.models import Asset, AssetStatus
from apps.assets.visibility import visible_asset_condition
from apps.assets.zone import Zone
from apps.photos.selectors import first_photo_public_id
from apps.places.selectors import municipality_center_at

# Lista blanca: nunca se pide la ubicación exacta ni el id interno
PUBLIC_FIELDS = (
    "public_id",
    "title",
    "category__slug",
    "category__name",
    "price",
    "currency",
    "price_unit",
    "privacy_radius",
    "latitude",
    "longitude",
    "photo_id",
)


# Lista blanca de la cuenta propietaria: sin ubicación, radio, propietario ni id
# interno; la marca dice si el punto es el centro de un municipio sin sacarlo
OWN_FIELDS = (
    "public_id",
    "title",
    "category__slug",
    "category__name",
    "price",
    "currency",
    "price_unit",
    "status",
    "location_is_municipality_center",
)


# Lista blanca de la ficha pública: sin ubicaciones, propietario, estado ni ids
DETAIL_FIELDS = (
    "title",
    "category__slug",
    "category__name",
    "description",
    "price",
    "currency",
    "price_unit",
    "privacy_radius",
)


def visible_asset_detail(*, public_id) -> dict | None:
    # Pausado, de propietario desactivado e inexistente son lo mismo: None
    return (
        Asset.objects.filter(visible_asset_condition(), public_id=public_id)
        .values(*DETAIL_FIELDS)
        .first()
    )


def assets_owned_by(*, owner_id: int, limit: int) -> tuple[list[dict], bool]:
    # Sin filtro de estado: la persona ve sus bienes pausados y activos
    # Solo en pausa: es lo que usa la confirmación de publicar y ahorra el recorrido
    # de los municipios en los activos
    is_center = Case(
        When(status=AssetStatus.PAUSED, then=municipality_center_at("exact_location")),
        default=Value(False),
        output_field=BooleanField(),
    )
    queryset = (
        Asset.objects.filter(owner_id=owner_id)
        .annotate(location_is_municipality_center=is_center)
        .order_by("-created_at", "-id")
        .values(*OWN_FIELDS)
    )
    # Una fila de más indica que quedan bienes sin devolver, sin contar
    rows = list(queryset[: limit + 1])
    return rows[:limit], len(rows) > limit


def visible_assets_in_zone(
    *, zone: Zone, limit: int, filters: Filters = NO_FILTERS
) -> tuple[list[dict], bool]:
    # Mismo cast a geometry que el CHECK del modelo, para comparar en grados
    geometry = Cast("public_location", GeometryField())
    queryset = (
        Asset.objects.filter(visible_asset_condition())
        .annotate(
            longitude=Func(geometry, function="ST_X", output_field=FloatField()),
            latitude=Func(geometry, function="ST_Y", output_field=FloatField()),
            photo_id=first_photo_public_id(),
        )
        .filter(
            longitude__range=(zone.west, zone.east),
            latitude__range=(zone.south, zone.north),
        )
    )
    # Los filtros se suman a la zona y a la visibilidad: nunca las amplían
    if filters.category_slug is not None:
        queryset = queryset.filter(category__slug=filters.category_slug)
    if filters.title_fragment is not None:
        queryset = queryset.filter(title_folded__contains=filters.title_fragment)
    queryset = queryset.order_by("-created_at", "-id").values(*PUBLIC_FIELDS)
    # Una fila de más indica que quedan bienes sin devolver, sin contar
    rows = list(queryset[: limit + 1])
    return rows[:limit], len(rows) > limit


class AccessLevel(StrEnum):
    NOT_VISIBLE = "not_visible"
    VISIBLE = "visible"
    OWNER = "owner"


@dataclass(frozen=True)
class AssetAccess:
    level: AccessLevel
    # Solo para el propietario: quien solo ve el bien no recibe su id interno
    asset_id: int | None


def asset_access(*, public_id, user_id) -> AssetAccess:
    # Un bien inexistente y uno ajeno y pausado no dejan ningún rastro distinto
    row = (
        Asset.objects.filter(public_id=public_id)
        .filter(Q(owner_id=user_id) | visible_asset_condition())
        .values_list("pk", "owner_id")
        .first()
    )
    if row is None:
        return AssetAccess(AccessLevel.NOT_VISIBLE, None)
    asset_id, owner_id = row
    if owner_id == user_id:
        return AssetAccess(AccessLevel.OWNER, asset_id)
    return AssetAccess(AccessLevel.VISIBLE, None)


def contactable_asset(*, public_id) -> dict | None:
    # Pausado, de propietario desactivado e inexistente son lo mismo: None
    return (
        Asset.objects.filter(visible_asset_condition(), public_id=public_id)
        .values("pk", "owner_id")
        .first()
    )


def owned_asset_exists(*, public_id, user_id) -> bool:
    # Sin filtro de estado: un bien propio pausado también es propio
    return Asset.objects.filter(public_id=public_id, owner_id=user_id).exists()


def lock_asset_row(*, asset_id) -> bool:
    # Sirve para serializar las altas de fotos de un bien; debe ir dentro de atomic
    locked = (
        Asset.objects.select_for_update()
        .filter(pk=asset_id)
        .values_list("pk", flat=True)
        .first()
    )
    return locked is not None


def lock_owner_row(*, owner_id) -> bool:
    # Serializa las altas de una cuenta; solo vale dentro de atomic. NO KEY UPDATE
    # no choca con las filas que referencian a la cuenta por clave foránea
    locked = (
        get_user_model()
        .objects.select_for_update(no_key=True)
        .filter(pk=owner_id)
        .values_list("pk", flat=True)
        .first()
    )
    return locked is not None


def asset_ids_by_title(*, owner_email, titles) -> dict[str, int]:
    return dict(
        Asset.objects.filter(owner__email=owner_email, title__in=titles).values_list(
            "title", "pk"
        )
    )


def owned_asset_count(*, owner_id) -> int:
    return Asset.objects.filter(owner_id=owner_id).count()
