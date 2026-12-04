import logging
from io import StringIO
from pathlib import Path

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import DatabaseError, IntegrityError

from apps.places.models import Municipality
from apps.places.services import load_municipalities
from apps.places.tests.files import (
    HEADER,
    build_file,
    make_municipality_row,
    make_row,
    make_rows,
)

pytestmark = pytest.mark.django_db

COMMAND = "load_municipalities"
REAL_FILE = (
    Path(__file__).resolve().parents[1] / "data" / "municipalities_ngmep_2026.csv"
)
SENTINEL = "marker-9f3a"
MIN_ROWS = 8000
FEW_ROWS = 40
COMMAND_MODULE = "apps.places.management.commands.load_municipalities"


def run(path):
    out, err = StringIO(), StringIO()
    call_command(COMMAND, str(path), stdout=out, stderr=err)
    return out.getvalue(), err.getvalue()


def run_failing(path):
    with pytest.raises(CommandError) as caught:
        run(path)
    return caught.value


def write(tmp_path, content, name="municipios.csv"):
    path = tmp_path / name
    path.write_bytes(content)
    return path


def snapshot():
    return {
        item.ine_code: (item.pk, item.name, item.population, item.location.coords)
        for item in Municipality.objects.all()
    }


def preload():
    load_municipalities([make_municipality_row(index) for index in range(3)])
    return snapshot()


def file_with(**columns):
    rows = [make_row(index) for index in range(FEW_ROWS)]
    rows[5] = make_row(5, **columns)
    return build_file(rows)


# el fichero real


def test_the_real_file_loads_8132_municipalities_and_a_second_run_changes_nothing():
    first, _ = run(REAL_FILE)
    second, _ = run(REAL_FILE)

    assert (
        first
        == "Municipios cargados: 8132. Nuevos: 8132. Cambian: 0. Dejan de estar: 0.\n"
    )
    assert (
        second
        == "Municipios cargados: 8132. Nuevos: 0. Cambian: 0. Dejan de estar: 0.\n"
    )
    assert Municipality.objects.count() == 8132


def test_a_reload_reports_what_changed_and_what_is_gone(tmp_path):
    rows = make_rows(MIN_ROWS + 1)
    run(write(tmp_path, build_file(rows)))
    rows[0] = make_row(0, POBLACION_MUNI="1")
    del rows[-1]

    out, _ = run(write(tmp_path, build_file(rows), "reload.csv"))

    assert (
        out == "Municipios cargados: 8000. Nuevos: 0. Cambian: 1. Dejan de estar: 1.\n"
    )


# sin red


def test_the_command_runs_with_the_network_blocked_and_takes_the_path_as_argument(
    tmp_path,
):
    # La guarda de red de conftest está activa en todo test: una llamada a la red falla
    path = write(tmp_path, build_file(make_rows(MIN_ROWS)))

    out, _ = run(path)

    assert "Municipios cargados: 8000." in out


def test_the_path_is_required():
    with pytest.raises(CommandError):
        call_command(COMMAND)


# un fichero malo no cambia nada


BAD_FILES = {
    "header": build_file(make_rows(FEW_ROWS), header=HEADER.replace("COD_INE", "X", 1)),
    "too_few_rows": build_file(make_rows(MIN_ROWS - 1)),
    "column_count": build_file([*make_rows(10), [*make_row(10), "extra"]]),
    "ine_code_repeated": build_file([*make_rows(10), make_row(3)]),
    "ine_code_invalid": file_with(COD_INE="01006000001"),
    "name_invalid_character": file_with(NOMBRE_ACTUAL="Ali\x07cante"),
    "name_empty": file_with(NOMBRE_ACTUAL=""),
    "province_invalid_character": file_with(PROVINCIA="Ali\x85cante"),
    "coordinates_out_of_bounds": file_with(
        LONGITUD_ETRS89_REGCAN95="-15,0", LATITUD_ETRS89_REGCAN95="33,0"
    ),
    "coordinates_invalid": file_with(LATITUD_ETRS89_REGCAN95="abc"),
    "population_invalid": file_with(POBLACION_MUNI="-1"),
    "area_invalid": file_with(SUPERFICIE="0"),
}


@pytest.mark.parametrize("content", BAD_FILES.values(), ids=BAD_FILES.keys())
def test_a_bad_file_ends_with_an_error_and_leaves_what_was_loaded(tmp_path, content):
    before = preload()

    run_failing(write(tmp_path, content))

    assert snapshot() == before


@pytest.mark.parametrize(
    ("content", "message"),
    [
        (BAD_FILES["header"], "header, fila 1"),
        (BAD_FILES["too_few_rows"], "too_few_rows"),
        (BAD_FILES["name_invalid_character"], "name_invalid_character, fila 7"),
        (BAD_FILES["population_invalid"], "population_invalid, fila 7"),
        (BAD_FILES["ine_code_repeated"], "ine_code_repeated, fila 12"),
    ],
    ids=["header", "too-few-rows", "name", "population", "repeated"],
)
def test_the_message_says_the_kind_of_failure_and_the_row(tmp_path, content, message):
    error = run_failing(write(tmp_path, content))

    assert str(error) == f"Fichero de municipios no válido: {message}."


# privacidad de los mensajes


def test_the_message_never_repeats_the_content_of_the_file_or_the_path(
    tmp_path, caplog, capsys
):
    caplog.set_level(logging.DEBUG)
    folder = tmp_path / f"folder-{SENTINEL}"
    folder.mkdir()
    path = write(folder, file_with(POBLACION_MUNI=SENTINEL), f"file-{SENTINEL}.csv")

    error = run_failing(path)

    shown = capsys.readouterr()
    for text in (str(error), shown.out, shown.err, caplog.text):
        assert SENTINEL not in text
    assert str(error) == "Fichero de municipios no válido: population_invalid, fila 7."
    assert error.__cause__ is None
    assert error.__context__ is None


def test_an_unreadable_file_says_so_without_the_path(tmp_path, caplog, capsys):
    caplog.set_level(logging.DEBUG)

    error = run_failing(tmp_path / f"missing-{SENTINEL}.csv")

    shown = capsys.readouterr()
    assert str(error) == "Fichero de municipios no válido: unreadable."
    for text in (str(error), shown.out, shown.err, caplog.text):
        assert SENTINEL not in text
    assert error.__cause__ is None
    assert error.__context__ is None


def test_a_folder_instead_of_a_file_is_unreadable(tmp_path):
    error = run_failing(tmp_path)

    assert str(error) == "Fichero de municipios no válido: unreadable."


@pytest.mark.parametrize(
    ("raised", "code"),
    [
        (IntegrityError(SENTINEL), "constraint_violated"),
        (DatabaseError(SENTINEL), "database_error"),
        (RuntimeError(SENTINEL), "unexpected_error"),
    ],
    ids=["integrity", "database", "unexpected"],
)
def test_a_failure_of_the_load_shows_only_its_code(
    tmp_path, monkeypatch, caplog, capsys, raised, code
):
    caplog.set_level(logging.DEBUG)

    def explode(rows):
        raise raised

    monkeypatch.setattr(f"{COMMAND_MODULE}.load_municipalities", explode)
    path = write(tmp_path, build_file(make_rows(MIN_ROWS)))

    error = run_failing(path)

    shown = capsys.readouterr()
    assert str(error) == f"La carga de municipios ha fallado: {code}."
    for text in (str(error), shown.out, shown.err, caplog.text):
        assert SENTINEL not in text
    assert error.__cause__ is None
    assert error.__context__ is None
