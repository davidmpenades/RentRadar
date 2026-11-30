from apps.photos.models import Photo


def photo_count(*, asset_id) -> int:
    return Photo.objects.filter(asset_id=asset_id).count()
