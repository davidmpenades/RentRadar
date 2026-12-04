from decimal import Decimal

from django.contrib.gis.db import models as gis_models
from django.contrib.gis.db.models import GeometryField
from django.contrib.gis.db.models.functions import IsEmpty
from django.db import models
from django.db.models import FloatField, Func, Q
from django.db.models.functions import Cast, Length
from django.db.models.lookups import Range

from apps.places.rules import (
    CANARIAS,
    MAX_NAME_LENGTH,
    MAX_PROVINCE_LENGTH,
    REST_OF_SPAIN,
)

INE_CODE_LENGTH = 5
POPULATION_RANGE = (0, 9_999_999)
AREA_RANGE = (Decimal("0.0001"), Decimal("999999.9999"))


def _coordinate(geometry, function):
    return Func(geometry, function=function, output_field=FloatField())


def _inside(geometry, rectangle):
    west, east, south, north = rectangle
    return Q(
        Range(_coordinate(geometry, "ST_X"), (west, east)),
        Range(_coordinate(geometry, "ST_Y"), (south, north)),
    )


# Un punto vacío da NULL y el CHECK lo dejaría pasar; un NaN no cae en ningún rango
def _location_in_spain(field_name):
    geometry = Cast(field_name, GeometryField())
    return Q(
        ~Q(IsEmpty(geometry)),
        _inside(geometry, CANARIAS) | _inside(geometry, REST_OF_SPAIN),
    )


class Municipality(models.Model):
    # Las cinco primeras cifras del código de 11 del fichero
    ine_code = models.CharField(max_length=INE_CODE_LENGTH)
    name = models.TextField()
    province = models.TextField()
    # Solo se lee el punto: no se consulta por distancia, así que sin índice
    location = gis_models.PointField(geography=True, srid=4326, spatial_index=False)
    population = models.IntegerField()
    area_hectares = models.DecimalField(max_digits=10, decimal_places=4)
    # Solo sirven para buscar y las calcula la carga: son las formas y el nombre plegado
    search_text = models.TextField()
    name_folded = models.TextField()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["ine_code"], name="places_municipality_ine_code_unique"
            ),
            models.CheckConstraint(
                condition=Q(
                    Range(Length("ine_code"), (INE_CODE_LENGTH, INE_CODE_LENGTH))
                ),
                name="places_municipality_ine_code_length",
            ),
            models.CheckConstraint(
                condition=Q(Range(Length("name"), (1, MAX_NAME_LENGTH))),
                name="places_municipality_name_length",
            ),
            models.CheckConstraint(
                condition=Q(Range(Length("province"), (1, MAX_PROVINCE_LENGTH))),
                name="places_municipality_province_length",
            ),
            models.CheckConstraint(
                condition=Q(population__range=POPULATION_RANGE),
                name="places_municipality_population_range",
            ),
            models.CheckConstraint(
                condition=Q(area_hectares__range=AREA_RANGE),
                name="places_municipality_area_range",
            ),
            models.CheckConstraint(
                condition=_location_in_spain("location"),
                name="places_municipality_location_in_spain",
            ),
        ]

    def __str__(self):
        return f"{self.name} ({self.province})"
