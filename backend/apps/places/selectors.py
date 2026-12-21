from django.contrib.gis.db.models import GeometryField
from django.db.models import (
    BooleanField,
    Case,
    Exists,
    FloatField,
    Func,
    IntegerField,
    OuterRef,
    Q,
    Value,
    When,
)
from django.db.models.functions import Cast, Collate

from apps.places.models import Municipality

# Lista blanca: nunca se pide la población ni nada más del municipio
SUGGESTION_FIELDS = (
    "ine_code",
    "name",
    "province",
    "latitude",
    "longitude",
    "area_hectares",
)

# Grados: la geography de PostGIS devuelve las coordenadas con un error menor
CENTER_TOLERANCE_DEGREES = 1e-6


def municipality_center_at(outer: str) -> Exists:
    # Para anotar cada bien con si su punto es el centro de algún municipio, en la
    # misma consulta; «outer» es la columna geography del punto en la consulta de fuera
    in_degrees = Cast(OuterRef(outer), GeometryField())
    at_the_point = Func(
        Cast("location", GeometryField()),
        in_degrees,
        Value(CENTER_TOLERANCE_DEGREES),
        function="ST_DWithin",
        output_field=BooleanField(),
    )
    return Exists(Municipality.objects.filter(at_the_point))


def suggest_municipalities(*, text: str, limit: int) -> list[dict]:
    # El texto es el que devolvió parse_place_text; vacío (solo separadores) no consulta
    if not text:
        return []
    # Cada forma va entre saltos de línea: «\n» abre una forma y « » abre una palabra
    starts_form = Q(search_text__contains="\n" + text)
    starts_word = Q(search_text__contains=" " + text)
    equals_form = Q(search_text__contains="\n" + text + "\n")
    # Los mismos Q filtran y ordenan: el rango no se desfasa de lo que coincide
    rank = Case(
        When(equals_form, then=Value(0)),
        When(starts_form, then=Value(1)),
        default=Value(2),
        output_field=IntegerField(),
    )
    geometry = Cast("location", GeometryField())
    queryset = (
        Municipality.objects.filter(starts_form | starts_word)
        .annotate(
            rank=rank,
            longitude=Func(geometry, function="ST_X", output_field=FloatField()),
            latitude=Func(geometry, function="ST_Y", output_field=FloatField()),
        )
        # Collation C: el orden no depende de la configuración regional de la BD
        .order_by("rank", "-population", Collate("name_folded", "C"), "ine_code")
        .values(*SUGGESTION_FIELDS)
    )
    return list(queryset[:limit])
