from datetime import UTC, datetime, timedelta
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.assets.demo_catalog import DEMO_CATALOG, DEMO_OWNER_EMAIL
from apps.assets.selectors import asset_ids_by_title
from apps.assets.services import create_asset, update_asset
from apps.categories.models import Category
from apps.photos.errors import PhotoInputError, ServiceBusy
from apps.photos.selectors import photo_count
from apps.photos.services import add_photos_if_none, render_whole_photo
from apps.photos.storage import photo_storage
from apps.photos.upload import MAX_FILE_BYTES
from apps.users.models import User
from apps.users.services import create_user_without_password

FOLDER_MESSAGE = "La carpeta de fotos no existe."
EXISTING_MESSAGE = (
    "La cuenta de demostración ya existe; no se ha creado ningún anuncio."
)


class Command(BaseCommand):
    help = (
        "Carga la cuenta de demostración y sus anuncios; se puede repetir "
        "sin duplicar nada."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--photos", help="Carpeta con las fotos de los anuncios que las tienen."
        )

    # La hora entra por un método para poder sustituirla en los tests
    def current_time(self):
        return datetime.now(UTC)

    def handle(self, *args, **options):
        # Las fotos se validan enteras antes de escribir nada
        rendered = _render_photos(options["photos"])
        now = self.current_time()
        if _create_catalog(now=now):
            self.stdout.write(f"Creados {len(DEMO_CATALOG)} anuncios de demostración.")
        else:
            self.stdout.write(EXISTING_MESSAGE)
        ids = asset_ids_by_title(owner_email=DEMO_OWNER_EMAIL, titles=list(rendered))
        for title, photos in rendered.items():
            self.stdout.write(
                _add_to(ids[title], title, photos, now=now, storage=photo_storage())
            )


def _create_catalog(*, now):
    with transaction.atomic():
        if User.objects.filter(email=DEMO_OWNER_EMAIL).exists():
            return False
        owner = create_user_without_password(email=DEMO_OWNER_EMAIL)
        category_ids = dict(Category.objects.values_list("slug", "pk"))
        for index, entry in enumerate(DEMO_CATALOG):
            # Cada anuncio un minuto más antiguo que el anterior, para un orden estable
            moment = now - timedelta(minutes=index)
            asset = create_asset(
                now=moment,
                owner_id=owner.pk,
                category_id=category_ids[entry.category_slug],
                title=entry.title,
                description=entry.description,
                price=entry.price,
                price_unit=entry.price_unit,
                privacy_radius=entry.privacy_radius,
                latitude=entry.latitude,
                longitude=entry.longitude,
            )
            update_asset(now=moment, asset_id=asset.pk, status="active")
    return True


def _render_photos(folder_name):
    if folder_name is None:
        return {}
    folder = Path(folder_name)
    if not folder.is_dir():
        raise CommandError(FOLDER_MESSAGE)
    # Los nombres salen del catálogo, nunca del disco
    return {
        entry.title: [_render_one(folder, name) for name in entry.photos]
        for entry in DEMO_CATALOG
        if entry.photos
    }


def _render_one(folder, name):
    path = folder / name
    if not path.is_file():
        raise CommandError(f"Falta la foto {name}.")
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
    return f"{title}: ya tenía fotos; no se ha tocado."
