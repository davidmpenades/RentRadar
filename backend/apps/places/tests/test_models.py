import math
from decimal import Decimal

import psycopg.errors
import pytest
from django.contrib.gis.db import models as gis_models
from django.contrib.gis.geos import GEOSGeometry, Point
from django.db import IntegrityError, connection, models, transaction

from apps.places.models import Municipality

UNIQUE_NAME = "places_municipality_ine_code_unique"
CHECK_NAMES = {
    "places_municipality_ine_code_length",
    "places_municipality_name_length",
    "places_municipality_province_length",
    "places_municipality_population_range",
    "places_municipality_area_range",
    "places_municipality_location_in_spain",
}
EXPECTED_FIELDS = {
    "id": models.BigAutoField,
    "ine_code": models.CharField,
    "name": models.TextField,
    "province": models.TextField,
    "location": gis_models.PointField,
    "population": models.IntegerField,
    "area_hectares": models.DecimalField,
    "search_text": models.TextField,
    "name_folded": models.TextField,
}
EXPECTED_COLUMNS = {
    "id": "int8",
    "ine_code": "varchar",
    "name": "text",
    "province": "text",
    "location": "geography",
    "population": "int4",
    "area_hectares": "numeric",
    "search_text": "text",
    "name_folded": "text",
}
CHECK_VIOLATIONS = {
    "ine_code_four_digits": (
        {"ine_code": "4600"},
        "places_municipality_ine_code_length",
    ),
    "ine_code_empty": ({"ine_code": ""}, "places_municipality_ine_code_length"),
    "name_empty": ({"name": ""}, "places_municipality_name_length"),
    "name_too_long": ({"name": "a" * 101}, "places_municipality_name_length"),
    "province_empty": ({"province": ""}, "places_municipality_province_length"),
    "province_too_long": (
        {"province": "a" * 51},
        "places_municipality_province_length",
    ),
    "population_negative": (
        {"population": -1},
        "places_municipality_population_range",
    ),
    "population_too_high": (
        {"population": 10_000_000},
        "places_municipality_population_range",
    ),
    "area_zero": ({"area_hectares": Decimal("0")}, "places_municipality_area_range"),
    "area_negative": (
        {"area_hectares": Decimal("-1")},
        "places_municipality_area_range",
    ),
}
OUTSIDE_SPAIN = {
    "atlantic_between": Point(-15.0, 33.0, srid=4326),
    "atlantic_west": Point(-11.5, 32.0, srid=4326),
    "null_island": Point(0.0, 0.0, srid=4326),
    "east_of_the_peninsula": Point(5.5, 40.0, srid=4326),
    "south_of_canarias": Point(-16.0, 26.5, srid=4326),
    "swapped": Point(40.0, -3.0, srid=4326),
    "nan_latitude": Point(-3.7, math.nan, srid=4326),
    "nan_longitude": Point(math.nan, 40.4, srid=4326),
    "infinite": Point(math.inf, 40.4, srid=4326),
    "empty": GEOSGeometry("SRID=4326;POINT EMPTY"),
}
ON_THE_BORDER = [(-10, 35), (-10, 44), (5, 35), (5, 44), (-19, 27), (-13, 30)]


def make_municipality(**overrides):
    values = {
        "ine_code": "46250",
        "name": "València",
        "province": "València/Valencia",
        "location": Point(-0.3763, 39.4699, srid=4326),
        "population": 807_693,
        "area_hectares": Decimal("13465.0000"),
        "search_text": "\nvalencia\n",
        "name_folded": "valencia",
    }
    return Municipality(**{**values, **overrides})


def violated_constraint(caught):
    return caught.value.__cause__.diag.constraint_name


def test_the_model_has_exactly_these_fields():
    fields = {field.name: type(field) for field in Municipality._meta.concrete_fields}

    assert fields == EXPECTED_FIELDS


def test_no_field_is_nullable_or_has_a_default():
    for field in Municipality._meta.concrete_fields:
        assert field.null is False, field.name
        assert field.has_default() is False, field.name


def test_the_code_is_unique_by_a_named_constraint_and_not_by_the_field():
    field = Municipality._meta.get_field("ine_code")
    uniques = [
        constraint
        for constraint in Municipality._meta.constraints
        if isinstance(constraint, models.UniqueConstraint)
    ]

    assert field.unique is False
    assert [(item.name, item.fields) for item in uniques] == [
        (UNIQUE_NAME, ("ine_code",))
    ]


def test_the_other_constraints_are_the_named_checks():
    checks = [
        constraint
        for constraint in Municipality._meta.constraints
        if isinstance(constraint, models.CheckConstraint)
    ]

    assert {check.name for check in checks} == CHECK_NAMES
    assert len(checks) == len(CHECK_NAMES)


def test_the_location_is_a_geography_point_without_a_spatial_index():
    field = Municipality._meta.get_field("location")

    assert field.geography is True
    assert field.srid == 4326
    assert field.spatial_index is False


def test_the_area_has_ten_digits_and_four_decimals():
    field = Municipality._meta.get_field("area_hectares")

    assert (field.max_digits, field.decimal_places) == (10, 4)


def test_str_shows_the_name_and_the_province_and_no_coordinates():
    municipality = make_municipality(location=Point(-0.3763, 39.4699, srid=4326))

    assert str(municipality) == "València (València/Valencia)"
    assert "0.3763" not in repr(municipality)


@pytest.mark.django_db
def test_a_valid_municipality_is_saved_and_read_back():
    make_municipality().save()

    stored = Municipality.objects.get(ine_code="46250")

    assert stored.name == "València"
    assert stored.province == "València/Valencia"
    assert stored.location.coords == (-0.3763, 39.4699)
    assert stored.population == 807_693
    assert stored.area_hectares == Decimal("13465.0000")
    assert stored.search_text == "\nvalencia\n"
    assert stored.name_folded == "valencia"


@pytest.mark.django_db
def test_two_municipalities_with_the_same_code_violate_the_unique_constraint():
    make_municipality().save()

    with pytest.raises(IntegrityError) as caught, transaction.atomic():
        make_municipality(name="Otro").save()

    assert violated_constraint(caught) == UNIQUE_NAME


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("overrides", "name"), CHECK_VIOLATIONS.values(), ids=CHECK_VIOLATIONS.keys()
)
def test_each_check_rejects_its_violation_by_name(overrides, name):
    with pytest.raises(IntegrityError) as caught, transaction.atomic():
        make_municipality(**overrides).save()

    assert violated_constraint(caught) == name


@pytest.mark.django_db
def test_a_nan_area_is_rejected_by_the_database_range():
    # El campo decimal de Django ya rechaza NaN: se prueba el CHECK, sin el campo
    sql = (
        "INSERT INTO places_municipality (ine_code, name, province, location,"
        " population, area_hectares, search_text, name_folded)"
        " VALUES ('46250', 'a', 'b', ST_GeogFromText('SRID=4326;POINT(-0.37 39.46)'),"
        " 1, 'NaN'::numeric, '', '')"
    )

    with (
        pytest.raises(IntegrityError) as caught,
        transaction.atomic(),
        connection.cursor() as cursor,
    ):
        cursor.execute(sql)

    assert violated_constraint(caught) == "places_municipality_area_range"


@pytest.mark.django_db
def test_the_length_checks_count_code_points_and_not_bytes():
    make_municipality(name="ñ" * 100, province="ñ" * 50).save()

    with pytest.raises(IntegrityError) as caught, transaction.atomic():
        make_municipality(ine_code="46251", name="ñ" * 101).save()

    assert violated_constraint(caught) == "places_municipality_name_length"


@pytest.mark.django_db
def test_the_limits_of_population_and_area_are_accepted():
    make_municipality(
        ine_code="00001", population=0, area_hectares=Decimal("0.0001")
    ).save()
    make_municipality(
        ine_code="00002", population=9_999_999, area_hectares=Decimal("999999.9999")
    ).save()

    assert Municipality.objects.count() == 2


@pytest.mark.django_db
@pytest.mark.parametrize("point", OUTSIDE_SPAIN.values(), ids=OUTSIDE_SPAIN.keys())
def test_a_point_outside_spain_or_not_finite_or_empty_is_rejected_by_name(point):
    with pytest.raises(IntegrityError) as caught, transaction.atomic():
        make_municipality(location=point).save()

    assert violated_constraint(caught) == "places_municipality_location_in_spain"


@pytest.mark.django_db
@pytest.mark.parametrize(("longitude", "latitude"), ON_THE_BORDER)
def test_a_point_on_the_border_of_the_two_rectangles_is_accepted(longitude, latitude):
    make_municipality(location=Point(longitude, latitude, srid=4326)).save()

    assert Municipality.objects.count() == 1


@pytest.mark.django_db
def test_a_null_location_is_rejected_as_not_null():
    with pytest.raises(IntegrityError) as caught, transaction.atomic():
        make_municipality(location=None).save()

    assert isinstance(caught.value.__cause__, psycopg.errors.NotNullViolation)


@pytest.mark.django_db
def test_columns_have_the_expected_types_and_none_is_nullable():
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT column_name, udt_name, is_nullable, character_maximum_length,"
            " numeric_precision, numeric_scale FROM information_schema.columns"
            " WHERE table_name = 'places_municipality'"
        )
        columns = {row[0]: row[1:] for row in cursor.fetchall()}
        cursor.execute(
            "SELECT f_geography_column, type, srid FROM geography_columns"
            " WHERE f_table_name = 'places_municipality'"
        )
        geographies = cursor.fetchall()

    assert {name: values[0] for name, values in columns.items()} == EXPECTED_COLUMNS
    assert {values[1] for values in columns.values()} == {"NO"}
    assert columns["ine_code"][2] == 5
    assert columns["area_hectares"][3:] == (10, 4)
    assert geographies == [("location", "Point", 4326)]


@pytest.mark.django_db
def test_the_only_indexes_are_the_primary_key_and_the_unique_code():
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT indexdef FROM pg_indexes WHERE tablename = 'places_municipality'"
        )
        definitions = [row[0] for row in cursor.fetchall()]

    assert len(definitions) == 2
    assert any("UNIQUE" in item and "(ine_code)" in item for item in definitions)
    assert any("(id)" in item for item in definitions)
    assert not any("gist" in item.lower() for item in definitions)
