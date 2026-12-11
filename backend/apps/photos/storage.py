import logging

from django.conf import settings
from django.core.files.storage import FileSystemStorage

from apps.photos.errors import PhotoStorageUnavailable

logger = logging.getLogger("apps.photos")


def photo_storage():
    # La raíz se lee al llamar: los tests la cambian sin tocar el volumen real
    return FileSystemStorage(
        location=settings.PHOTO_STORAGE_ROOT,
        file_permissions_mode=0o600,
        directory_permissions_mode=0o700,
    )


def file_names(storage_key):
    return f"{storage_key}-large.webp", f"{storage_key}-thumb.webp"


def read_photo(storage, storage_key, size):
    # Los nombres salen de file_names: la versión pedida nunca forma una ruta
    large_name, thumb_name = file_names(storage_key)
    name = large_name if size == "large" else thumb_name
    try:
        with storage.open(name) as stored:
            return stored.read()
    except FileNotFoundError as error:
        # Solo el tipo: ni la ruta ni la clave llegan al registro
        logger.warning("Falta el fichero de una foto (%s)", type(error).__name__)
        return None
    except OSError as error:
        logger.error("No se pudo leer un fichero de foto (%s)", type(error).__name__)
        # Sin encadenar: el mensaje del error lleva la ruta del fichero
        raise PhotoStorageUnavailable from None
