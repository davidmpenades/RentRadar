from django.db.models import Q

from apps.assets.models import AssetStatus


def visible_asset_condition(prefix: str = "") -> Q:
    # Lo que el público ve: bienes activos de propietarios activos. El prefijo
    # (asset__) sirve para las consultas que llegan al bien desde otro modelo
    return Q(
        **{
            f"{prefix}status": AssetStatus.ACTIVE,
            f"{prefix}owner__is_active": True,
        }
    )
