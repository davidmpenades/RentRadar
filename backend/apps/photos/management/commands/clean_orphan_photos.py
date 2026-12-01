import os

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.photos import cleanup
from apps.photos.selectors import existing_storage_keys, storage_keys_created_before

ROOT_MESSAGE = (
    "La raíz de las fotos debe ser un directorio absoluto y no un enlace simbólico."
)
AGE_MESSAGE = "--min-age-hours debe ser un entero de 1 o más."
FAILED_MESSAGE = "No se pudieron borrar todos los ficheros huérfanos."


class Command(BaseCommand):
    help = "Busca los ficheros de fotos que ningún registro referencia."

    def add_arguments(self, parser):
        parser.add_argument("--delete", action="store_true")
        parser.add_argument("--min-age-hours", type=int, default=24)

    def handle(self, *args, **options):
        if options["min_age_hours"] < 1:
            raise CommandError(AGE_MESSAGE)
        root_fd = cleanup.open_root(settings.PHOTO_STORAGE_ROOT)
        if root_fd is None:
            raise CommandError(ROOT_MESSAGE)
        try:
            counts = self.clean(root_fd, options["delete"], options["min_age_hours"])
        finally:
            os.close(root_fd)
        self.report(counts)
        if counts["fallidos"]:
            raise CommandError(FAILED_MESSAGE)

    def clean(self, root_fd, delete, min_age_hours):
        now = timezone.now()
        cutoff = cleanup.cutoff_of(now, min_age_hours)
        # Primero el directorio y después la BD: un registro nuevo conserva su fichero
        candidates, ignored = cleanup.list_candidates(root_fd)
        existing = existing_storage_keys({cleanup.key_of(n) for n, _ in candidates})
        orphans = cleanup.find_orphans(
            candidates, existing, now=now, min_age_hours=min_age_hours
        )
        without_files = cleanup.count_records_without_files(
            storage_keys_created_before(cutoff), [name for name, _ in candidates]
        )
        outcomes = []
        for name in orphans:
            self.stdout.write(name)
            if delete:
                outcomes.append(
                    cleanup.delete_orphan(root_fd, name, cutoff.timestamp())
                )
        return {
            "huérfanos": len(orphans),
            "borrados": outcomes.count(cleanup.DELETED),
            "fallidos": outcomes.count(cleanup.FAILED),
            "ignorados": ignored,
            "registros sin ficheros": without_files,
        }

    def report(self, counts):
        for label, count in counts.items():
            self.stdout.write(f"{label}: {count}")
