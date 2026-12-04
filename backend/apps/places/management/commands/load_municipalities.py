from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError, IntegrityError

from apps.places.parsing import FileError, parse_municipality_file
from apps.places.services import load_municipalities

UNREADABLE = "unreadable"
CONSTRAINT_VIOLATED = "constraint_violated"
DATABASE_ERROR = "database_error"
UNEXPECTED_ERROR = "unexpected_error"


def _invalid_file_message(code, line):
    where = "" if line is None else f", fila {line}"
    return f"Fichero de municipios no válido: {code}{where}."


def _load_failed_message(code):
    return f"La carga de municipios ha fallado: {code}."


def _summary_message(summary):
    return (
        f"Municipios cargados: {summary.total}. Nuevos: {summary.added}."
        f" Cambian: {summary.changed}. Dejan de estar: {summary.removed}."
    )


class Command(BaseCommand):
    help = "Carga los municipios de un fichero NGMEP, sin usar la red."

    def add_arguments(self, parser):
        parser.add_argument("path", help="Ruta del fichero de municipios.")

    def handle(self, *args, **options):
        message = None
        summary = None
        # El except solo guarda un código: el error de la BD lleva el valor del campo
        try:
            parsed = parse_municipality_file(Path(options["path"]).read_bytes())
            if isinstance(parsed, FileError):
                message = _invalid_file_message(parsed.code, parsed.line)
            else:
                summary = load_municipalities(parsed)
        except OSError:
            message = _invalid_file_message(UNREADABLE, None)
        except IntegrityError:
            message = _load_failed_message(CONSTRAINT_VIOLATED)
        except DatabaseError:
            message = _load_failed_message(DATABASE_ERROR)
        except Exception:
            message = _load_failed_message(UNEXPECTED_ERROR)
        if message is not None:
            raise CommandError(message)
        self.stdout.write(_summary_message(summary))
