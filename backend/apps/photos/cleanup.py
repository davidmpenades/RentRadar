import logging
import os
import re
import stat
from datetime import timedelta

from apps.photos.storage import file_names

logger = logging.getLogger("apps.photos")

STORED_NAME = re.compile(r"^[0-9a-f]{32}-(large|thumb)\.webp$")
KEY_LENGTH = 32
DELETED, SKIPPED, FAILED = "deleted", "skipped", "failed"


def key_of(name):
    return name[:KEY_LENGTH]


def open_root(root):
    # Sin seguir enlaces en el último componente; None si no sirve como raíz
    path = os.fspath(root)
    if not os.path.isabs(path):
        return None
    try:
        return os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    except OSError:
        return None


def list_candidates(root_fd):
    # Ficheros con nombre de foto y su mtime, y cuántas entradas se ignoran
    candidates, ignored = [], 0
    with os.scandir(root_fd) as entries:
        for entry in entries:
            if entry.is_file(follow_symlinks=False) and STORED_NAME.fullmatch(
                entry.name
            ):
                try:
                    modified = entry.stat(follow_symlinks=False).st_mtime
                except FileNotFoundError:
                    # Se fue entre el listado y su stat: ya no hay nada que borrar
                    continue
                candidates.append((entry.name, modified))
            else:
                ignored += 1
    return candidates, ignored


def cutoff_of(now, min_age_hours):
    return now - timedelta(hours=min_age_hours)


def find_orphans(entries, existing_keys, *, now, min_age_hours):
    # Solo lo estrictamente más antiguo que el corte: con la edad exacta se conserva
    cutoff = cutoff_of(now, min_age_hours).timestamp()
    return [
        name
        for name, mtime in entries
        if mtime < cutoff and key_of(name) not in existing_keys
    ]


def count_records_without_files(keys, present_names):
    present = set(present_names)
    return sum(1 for key in keys if not set(file_names(key)) <= present)


def delete_orphan(root_fd, name, cutoff):
    # Se repite la comprobación: el fichero pudo cambiar desde que se listó
    try:
        found = os.stat(name, dir_fd=root_fd, follow_symlinks=False)
        if stat.S_ISREG(found.st_mode) and found.st_mtime < cutoff:
            os.unlink(name, dir_fd=root_fd)
            outcome = DELETED
        else:
            outcome = SKIPPED
    except FileNotFoundError:
        # Otro proceso lo borró entre el listado y aquí: el resultado es el buscado
        outcome = SKIPPED
    except OSError as error:
        logger.error("orphan photo delete failed: %s", type(error).__name__)
        outcome = FAILED
    return outcome
