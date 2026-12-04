from dataclasses import replace
from decimal import Decimal

import pytest
from django.db import DatabaseError, connection
from django.test.utils import CaptureQueriesContext

from apps.places.models import Municipality
from apps.places.rules import folded_name, search_text_of
from apps.places.services import LoadSummary, load_municipalities
from apps.places.tests.files import make_municipality_row

pytestmark = pytest.mark.django_db


def make_rows(count, start=0):
    return [make_municipality_row(index) for index in range(start, start + count)]


def snapshot():
    return {
        item.ine_code: (
            item.pk,
            item.name,
            item.province,
            item.location.coords,
            item.population,
            item.area_hectares,
            item.search_text,
            item.name_folded,
        )
        for item in Municipality.objects.all()
    }


def writes(queries):
    return [
        query["sql"]
        for query in queries
        if query["sql"].startswith(("INSERT", "UPDATE", "DELETE", "TRUNCATE"))
    ]


def fail_on(prefix, *, occurrence=1):
    # Un envoltorio de ejecución que lanza en la sentencia que empieza por el prefijo
    seen = []

    def wrapper(execute, sql, params, many, context):
        if sql.startswith(prefix):
            seen.append(sql)
            if len(seen) == occurrence:
                raise DatabaseError("simulated failure")
        return execute(sql, params, many, context)

    return wrapper


# recuentos y contenido


def test_the_first_load_adds_every_row_and_reports_it():
    summary = load_municipalities(make_rows(5))

    assert summary == LoadSummary(total=5, added=5, changed=0, removed=0)
    assert Municipality.objects.count() == 5


def test_a_loaded_row_keeps_every_field_and_the_computed_search_columns():
    row = make_municipality_row(
        0,
        ine_code="46250",
        name="Ayala/Aiara",
        province="Araba/Álava",
        longitude=-3.0,
        latitude=43.0,
        population=2961,
        area_hectares=Decimal("1994.5872"),
    )

    load_municipalities([row])

    stored = Municipality.objects.get(ine_code="46250")
    assert stored.name == "Ayala/Aiara"
    assert stored.province == "Araba/Álava"
    assert stored.location.coords == (-3.0, 43.0)
    assert stored.population == 2961
    assert stored.area_hectares == Decimal("1994.5872")
    assert stored.search_text == search_text_of("Ayala/Aiara")
    assert stored.name_folded == folded_name("Ayala/Aiara")


def test_the_table_ends_with_exactly_the_municipalities_of_the_rows():
    load_municipalities(make_rows(6))

    load_municipalities(make_rows(4, start=3))

    assert set(snapshot()) == {row.ine_code for row in make_rows(4, start=3)}


def test_added_changed_and_removed_are_counted_apart():
    load_municipalities(make_rows(6))
    rows = make_rows(6)
    rows[0] = replace(rows[0], name="Otro nombre")
    rows[1] = replace(rows[1], population=5)
    rows = rows[:5] + make_rows(2, start=10)

    summary = load_municipalities(rows)

    assert summary == LoadSummary(total=7, added=2, changed=2, removed=1)


@pytest.mark.parametrize(
    "change",
    [
        {"name": "Otro nombre"},
        {"province": "Otra provincia"},
        {"population": 1},
        {"area_hectares": Decimal("99.9999")},
        {"longitude": -2.4999},
        {"latitude": 40.0001},
    ],
    ids=["name", "province", "population", "area", "longitude", "latitude"],
)
def test_a_change_of_any_field_is_counted_and_stored(change):
    load_municipalities([make_municipality_row(0)])

    summary = load_municipalities([replace(make_municipality_row(0), **change)])

    assert summary == LoadSummary(total=1, added=0, changed=1, removed=0)
    stored = Municipality.objects.get(ine_code="00001")
    for field, value in change.items():
        if field in {"longitude", "latitude"}:
            assert stored.location.coords[field == "latitude"] == value
        else:
            assert getattr(stored, field) == value


def test_a_change_of_only_the_point_is_a_change():
    load_municipalities([make_municipality_row(0)])
    moved = replace(make_municipality_row(0), longitude=-2.4999)

    assert load_municipalities([moved]).changed == 1
    assert load_municipalities([moved]).changed == 0


@pytest.mark.parametrize("column", ["search_text", "name_folded"])
def test_a_stale_search_column_is_a_change_and_is_repaired(column):
    load_municipalities([make_municipality_row(0)])
    Municipality.objects.update(**{column: "obsoleto"})

    summary = load_municipalities([make_municipality_row(0)])

    assert summary == LoadSummary(total=1, added=0, changed=1, removed=0)
    stored = Municipality.objects.get()
    assert stored.search_text == search_text_of("Municipio 0")
    assert stored.name_folded == folded_name("Municipio 0")


def test_two_merged_municipalities_leave_only_the_survivor():
    load_municipalities(
        [
            make_municipality_row(0, ine_code="11111", name="Uno"),
            make_municipality_row(1, ine_code="22222", name="Dos"),
        ]
    )

    summary = load_municipalities(
        [make_municipality_row(0, ine_code="11111", name="Uno-Dos")]
    )

    assert summary == LoadSummary(total=1, added=0, changed=1, removed=1)
    assert list(Municipality.objects.values_list("ine_code", "name")) == [
        ("11111", "Uno-Dos")
    ]


# idempotencia y claves primarias


def test_a_second_pass_with_the_same_rows_reports_zero_and_writes_nothing():
    load_municipalities(make_rows(30))
    before = snapshot()

    with CaptureQueriesContext(connection) as captured:
        summary = load_municipalities(make_rows(30))

    assert summary == LoadSummary(total=30, added=0, changed=0, removed=0)
    assert writes(captured.captured_queries) == []
    assert snapshot() == before


def test_the_primary_keys_of_the_municipalities_that_stay_are_kept():
    load_municipalities(make_rows(10))
    before = snapshot()
    rows = make_rows(10)
    rows[2] = replace(rows[2], name="Cambiado")
    rows[3] = replace(rows[3], population=7)

    load_municipalities([*rows[:9], *make_rows(3, start=20)])

    after = snapshot()
    for code in [row.ine_code for row in rows[:9]]:
        assert after[code][0] == before[code][0], code
    assert "00010" not in after


# el SQL y los lotes


def test_the_write_is_an_upsert_on_the_code_that_writes_the_point():
    with CaptureQueriesContext(connection) as captured:
        load_municipalities(make_rows(3))

    (insert,) = [sql for sql in writes(captured.captured_queries) if "INSERT" in sql]
    assert 'ON CONFLICT("ine_code") DO UPDATE SET' in insert
    assert '"location" = EXCLUDED."location"' in insert
    assert "TRUNCATE" not in " ".join(writes(captured.captured_queries))


def test_the_rows_are_written_in_batches_of_a_thousand():
    with CaptureQueriesContext(connection) as captured:
        load_municipalities(make_rows(2500))

    inserts = [sql for sql in writes(captured.captured_queries) if "INSERT" in sql]
    assert len(inserts) == 3
    assert Municipality.objects.count() == 2500


def test_the_delete_names_the_removed_codes_and_is_never_unconditional():
    load_municipalities(make_rows(5))

    with CaptureQueriesContext(connection) as captured:
        load_municipalities(make_rows(3))

    (delete,) = [sql for sql in writes(captured.captured_queries) if "DELETE" in sql]
    assert "WHERE" in delete


# el fallo a mitad no deja nada cambiado


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_a_failure_in_the_second_batch_leaves_the_table_as_it_was():
    load_municipalities(make_rows(1500))
    before = snapshot()
    changed = [replace(row, population=row.population + 1) for row in make_rows(1500)]

    failing_second_batch = fail_on('INSERT INTO "places_municipality"', occurrence=2)
    with (
        connection.execute_wrapper(failing_second_batch),
        pytest.raises(DatabaseError),
    ):
        load_municipalities([*changed, *make_rows(5, start=3000)])

    assert snapshot() == before


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_a_failure_in_the_delete_leaves_the_table_as_it_was():
    load_municipalities(make_rows(10))
    before = snapshot()
    rows = [replace(row, name="Nuevo") for row in make_rows(6)]

    failing_delete = fail_on('DELETE FROM "places_municipality"')
    with connection.execute_wrapper(failing_delete), pytest.raises(DatabaseError):
        load_municipalities([*rows, *make_rows(2, start=50)])

    assert snapshot() == before
