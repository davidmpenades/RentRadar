from dataclasses import dataclass

from django.contrib.gis.geos import Point
from django.db import transaction

from apps.places.models import Municipality
from apps.places.rules import folded_name, search_text_of

BATCH_SIZE = 1000
COMPARED_FIELDS = (
    "name",
    "province",
    "population",
    "area_hectares",
    "search_text",
    "name_folded",
)


@dataclass(frozen=True, slots=True)
class LoadSummary:
    total: int
    added: int
    changed: int
    removed: int


def _municipality_of(row):
    return Municipality(
        ine_code=row.ine_code,
        name=row.name,
        province=row.province,
        location=Point(row.longitude, row.latitude, srid=4326),
        population=row.population,
        area_hectares=row.area_hectares,
        search_text=search_text_of(row.name),
        name_folded=folded_name(row.name),
    )


def _is_unchanged(stored, wanted):
    # El punto se compara como (x, y): es lo que la BD devuelve tal cual
    return stored.location.coords == wanted.location.coords and all(
        getattr(stored, field) == getattr(wanted, field) for field in COMPARED_FIELDS
    )


def load_municipalities(rows):
    wanted = {row.ine_code: _municipality_of(row) for row in rows}
    with transaction.atomic():
        stored = {item.ine_code: item for item in Municipality.objects.all()}
        added = [item for code, item in wanted.items() if code not in stored]
        changed = [
            item
            for code, item in wanted.items()
            if code in stored and not _is_unchanged(stored[code], item)
        ]
        removed = stored.keys() - wanted.keys()
        # Un upsert por código conserva la clave primaria de lo que ya estaba
        Municipality.objects.bulk_create(
            [*added, *changed],
            batch_size=BATCH_SIZE,
            update_conflicts=True,
            unique_fields=["ine_code"],
            update_fields=[*COMPARED_FIELDS, "location"],
        )
        Municipality.objects.filter(ine_code__in=removed).delete()
    return LoadSummary(
        total=len(wanted),
        added=len(added),
        changed=len(changed),
        removed=len(removed),
    )
