from apps.photos.models import Photo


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
