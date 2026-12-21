from datetime import UTC, datetime
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.assets.demo import DEMO_EMAIL, DEMO_PHOTOS
from apps.assets.selectors import asset_ids_by_title
from apps.photos.errors import PhotoInputError, ServiceBusy
from apps.photos.selectors import photo_count
from apps.photos.services import add_photos_if_none, render_whole_photo
from apps.photos.storage import photo_storage
from apps.photos.upload import MAX_FILE_BYTES

# Tupla y no conjunto: un valor no hashable no debe lanzar TypeError
ALLOWED_ENVIRONMENTS = ("development", "test")
ENVIRONMENT_MESSAGE = (
    "El comando de fotos de demostración solo se ejecuta en development o test."
)
FOLDER_MESSAGE = "La carpeta de fotos no existe."
ASSETS_MESSAGE = (
    "No existen los bienes de demostración; ejecuta antes create_demo_assets."
)


class Command(BaseCommand):
    help = "Añade fotos a los dos bienes de demostración que tienen una carpeta."

    def add_arguments(self, parser):
        parser.add_argument("folder", help="Carpeta con las fotos de demostración.")

    # La hora entra por un método para poder sustituirla en los tests
    def current_time(self):
        return datetime.now(UTC)

    def handle(self, *args, **options):
        # Primera sentencia: sin entorno permitido no se toca la base de datos
        if getattr(settings, "ENVIRONMENT", None) not in ALLOWED_ENVIRONMENTS:
            raise CommandError(ENVIRONMENT_MESSAGE)
        folder = Path(options["folder"])
        if not folder.is_dir():
            raise CommandError(FOLDER_MESSAGE)
        rendered = {title: _render_all(folder, names) for title, names in DEMO_PHOTOS}
        ids = asset_ids_by_title(owner_email=DEMO_EMAIL, titles=list(rendered))
        if len(ids) != len(rendered):
            raise CommandError(ASSETS_MESSAGE)
        now = self.current_time()
        for title, photos in rendered.items():
            self.stdout.write(
                _add_to(ids[title], title, photos, now=now, storage=photo_storage())
            )


def _render_all(folder, names):
    # Los nombres salen de la lista, nunca del disco; no se escribe nada hasta validar
    paths = []
    for name in names:
        path = folder / name
        if not path.is_file():
            raise CommandError(f"Falta la foto {name}.")
        paths.append((name, path))
    return [_render_one(name, path) for name, path in paths]


def _render_one(name, path):
    invalid = CommandError(f"La foto {name} no es válida.")
    if path.stat().st_size > MAX_FILE_BYTES:
        raise invalid
    try:
        return render_whole_photo(path.read_bytes())
    except PhotoInputError:
        raise invalid from None
    except ServiceBusy:
        raise CommandError(f"Sin memoria para procesar la foto {name}.") from None


def _add_to(asset_id, title, photos, *, now, storage):
    if photo_count(asset_id=asset_id) == 0 and add_photos_if_none(
        asset_id=asset_id, rendered=photos, now=now, storage=storage
    ):
        return f"{title}: tenía 0 fotos; se han añadido {len(photos)}."
    return f"{title}: tenía {_photos(photo_count(asset_id=asset_id))}; no se ha tocado."


def _photos(count):
    return f"{count} foto" if count == 1 else f"{count} fotos"
