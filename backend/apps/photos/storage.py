from django.conf import settings
from django.core.files.storage import FileSystemStorage


def photo_storage():
    # La raíz se lee al llamar: los tests la cambian sin tocar el volumen real
    return FileSystemStorage(
        location=settings.PHOTO_STORAGE_ROOT,
        file_permissions_mode=0o600,
        directory_permissions_mode=0o700,
    )


def file_names(storage_key):
    return f"{storage_key}-large.webp", f"{storage_key}-thumb.webp"
