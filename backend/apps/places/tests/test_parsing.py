from decimal import Decimal

import pytest

from apps.places.parsing import FileError, MunicipalityRow, parse_municipality_file
from apps.places.tests.files import HEADER, build_file, make_row, make_rows

MIN_ROWS = 8000
FEW_ROWS = 40


def with_row(index, *, count=FEW_ROWS, **columns):
    # La fila 0 está en la línea 2; un fallo de fila sale antes que el recuento
    rows = make_rows(count)
    rows[index] = make_row(index, **columns)
    return build_file(rows)


def line_of(index):
    return index + 2


def utf8_bytes_read_as_latin1(character):
    return character.encode("utf-8").decode("latin-1")


# lo que devuelve


def test_a_valid_file_returns_one_row_per_municipality():
    rows = parse_municipality_file(build_file(make_rows(MIN_ROWS)))

    assert isinstance(rows, list)
    assert len(rows) == MIN_ROWS
    assert all(isinstance(row, MunicipalityRow) for row in rows)


def test_a_row_carries_the_fields_that_are_loaded_and_nothing_else():
    rows = make_rows(MIN_ROWS)
    rows[0] = make_row(
        0,
        PROVINCIA="Araba/Álava",
        NOMBRE_ACTUAL="Alegría-Dulantzi",
        POBLACION_MUNI="2961",
        SUPERFICIE="1994,5872",
        LONGITUD_ETRS89_REGCAN95="-2,512507724",
        LATITUD_ETRS89_REGCAN95="42,84045247",
    )

    row = parse_municipality_file(build_file(rows))[0]

    assert row == MunicipalityRow(
        ine_code="01001",
        name="Alegría-Dulantzi",
        province="Araba/Álava",
        longitude=-2.512507724,
        latitude=42.84045247,
        population=2961,
        area_hectares=Decimal("1994.5872"),
    )


def test_the_latin1_accents_are_decoded():
    row = parse_municipality_file(
        with_row(0, count=MIN_ROWS, NOMBRE_ACTUAL="Peñíscola ñandú")
    )[0]

    assert row.name == "Peñíscola ñandú"


def test_double_quotes_are_ordinary_characters():
    row = parse_municipality_file(with_row(0, count=MIN_ROWS, NOMBRE_ACTUAL='A"B'))[0]

    assert row.name == 'A"B'


def test_the_last_line_may_come_without_line_ending():
    content = build_file(make_rows(MIN_ROWS)).removesuffix(b"\r\n")

    assert len(parse_municipality_file(content)) == MIN_ROWS


# cabecera y número de filas


def test_the_exact_header_is_required():
    rows = make_rows(FEW_ROWS)
    other = HEADER.replace("SUPERFICIE", "SUPERFICIE_OFICIAL")

    assert parse_municipality_file(build_file(rows, header=other)) == FileError(
        "header", 1
    )


@pytest.mark.parametrize(
    "header",
    [
        HEADER.rsplit(";", 1)[0],
        HEADER + ";EXTRA",
        HEADER.lower(),
        ";".join(reversed(HEADER.split(";"))),
        "",
    ],
    ids=["one-column-less", "one-column-more", "lowercase", "reversed", "empty"],
)
def test_any_other_header_is_rejected(header):
    content = build_file(make_rows(FEW_ROWS), header=header)

    assert parse_municipality_file(content) == FileError("header", 1)


def test_a_file_with_a_byte_order_mark_has_another_header():
    content = b"\xef\xbb\xbf" + build_file(make_rows(FEW_ROWS))

    assert parse_municipality_file(content) == FileError("header", 1)


def test_an_empty_file_has_no_header():
    assert parse_municipality_file(b"") == FileError("header", 1)


def test_7999_rows_are_too_few_and_8000_are_enough():
    assert parse_municipality_file(build_file(make_rows(MIN_ROWS - 1))) == FileError(
        "too_few_rows", None
    )
    assert len(parse_municipality_file(build_file(make_rows(MIN_ROWS)))) == MIN_ROWS


def test_a_file_with_only_the_header_has_too_few_rows():
    assert parse_municipality_file(build_file([])) == FileError("too_few_rows", None)


def test_the_checks_run_header_then_rows_then_the_count():
    wrong_header = HEADER.replace("COD_INE", "CODIGO", 1)
    few_rows = make_rows(5)
    few_rows[3] = make_row(3, POBLACION_MUNI="-1")

    assert parse_municipality_file(build_file(few_rows, header=wrong_header)) == (
        FileError("header", 1)
    )
    assert parse_municipality_file(build_file(few_rows)) == FileError(
        "population_invalid", line_of(3)
    )


# columnas


def test_a_row_with_one_column_more_is_rejected_with_its_line():
    rows = make_rows(FEW_ROWS)
    rows[7] = [*make_row(7), "extra"]

    assert parse_municipality_file(build_file(rows)) == FileError(
        "column_count", line_of(7)
    )


def test_a_row_with_one_column_less_is_rejected_with_its_line():
    rows = make_rows(FEW_ROWS)
    rows[11] = make_row(11)[:-1]

    assert parse_municipality_file(build_file(rows)) == FileError(
        "column_count", line_of(11)
    )


def test_a_blank_line_is_a_row_with_the_wrong_number_of_columns():
    rows = make_rows(FEW_ROWS)
    content = build_file(rows).replace(b"\r\n", b"\r\n\r\n", 3)

    assert parse_municipality_file(content) == FileError("column_count", 2)


def test_a_field_larger_than_the_reader_limit_is_a_malformed_row():
    content = with_row(4, NOMBRE_ACTUAL="a" * 200_000)

    assert parse_municipality_file(content) == FileError("column_count", line_of(4))


# código INE


@pytest.mark.parametrize(
    "columns",
    [
        {"COD_INE": "01001000001"},
        {"COD_INE": "0100100000"},
        {"COD_INE": "010010000000"},
        {"COD_INE": "01001A00000"},
        {"COD_INE": ""},
        {"COD_INE": "01001000000 "},
        {"COD_INE": "00001000000", "COD_PROV": "00"},
        {"COD_INE": "53001000000", "COD_PROV": "53"},
        {"COD_INE": "99001000000", "COD_PROV": "99"},
        {"COD_INE": "01001000000", "COD_PROV": "02"},
        {"COD_INE": "01001000000", "COD_PROV": "1"},
        {"COD_INE": "01001000000", "COD_PROV": ""},
    ],
    ids=[
        "does-not-end-in-six-zeros",
        "ten-digits",
        "twelve-digits",
        "not-a-digit",
        "empty",
        "trailing-space",
        "province-00",
        "province-53",
        "province-99",
        "province-does-not-match",
        "province-with-one-digit",
        "province-empty",
    ],
)
def test_an_invalid_ine_code_is_rejected_with_its_line(columns):
    assert parse_municipality_file(with_row(9, **columns)) == FileError(
        "ine_code_invalid", line_of(9)
    )


def test_provinces_01_and_52_are_valid():
    rows = make_rows(MIN_ROWS)
    rows[0] = make_row(0, COD_INE="01001000000", COD_PROV="01")
    rows[1] = make_row(1, COD_INE="52001000000", COD_PROV="52")

    parsed = parse_municipality_file(build_file(rows))

    assert [parsed[0].ine_code, parsed[1].ine_code] == ["01001", "52001"]


def test_a_repeated_ine_code_is_rejected_at_its_second_appearance():
    rows = make_rows(FEW_ROWS)
    rows[20] = make_row(5)

    assert parse_municipality_file(build_file(rows)) == FileError(
        "ine_code_repeated", line_of(20)
    )


# nombres y provincias


@pytest.mark.parametrize(
    ("column", "value", "code"),
    [
        ("NOMBRE_ACTUAL", "", "name_empty"),
        ("NOMBRE_ACTUAL", "   ", "name_empty"),
        ("NOMBRE_ACTUAL", "a" * 101, "name_too_long"),
        ("NOMBRE_ACTUAL", "Alicante\x07", "name_invalid_character"),
        ("NOMBRE_ACTUAL", "Ali\x85cante", "name_invalid_character"),
        ("NOMBRE_ACTUAL", "Ali\xadcante", "name_invalid_character"),
        (
            "NOMBRE_ACTUAL",
            "Ali" + utf8_bytes_read_as_latin1(chr(0x202E)) + "cante",
            "name_invalid_character",
        ),
        ("PROVINCIA", "", "province_empty"),
        ("PROVINCIA", "a" * 51, "province_too_long"),
        ("PROVINCIA", "Alicante\x07", "province_invalid_character"),
        ("PROVINCIA", "Ali\x85cante", "province_invalid_character"),
        ("PROVINCIA", "Ali\xadcante", "province_invalid_character"),
    ],
    ids=[
        "name-empty",
        "name-blank",
        "name-101",
        "name-bell",
        "name-next-line",
        "name-soft-hyphen",
        "name-right-to-left-override-in-utf8",
        "province-empty",
        "province-51",
        "province-bell",
        "province-next-line",
        "province-soft-hyphen",
    ],
)
def test_an_invalid_name_or_province_is_rejected_with_its_line(column, value, code):
    assert parse_municipality_file(with_row(13, **{column: value})) == FileError(
        code, line_of(13)
    )


def test_the_byte_0x85_is_a_character_of_the_name_and_not_a_line_break():
    content = with_row(13, NOMBRE_ACTUAL="Ali\x85cante")

    assert b"\x85" in content
    assert parse_municipality_file(content) == FileError(
        "name_invalid_character", line_of(13)
    )


def test_a_name_of_100_and_a_province_of_50_characters_are_accepted():
    rows = make_rows(MIN_ROWS)
    rows[0] = make_row(0, NOMBRE_ACTUAL="a" * 100, PROVINCIA="b" * 50)

    row = parse_municipality_file(build_file(rows))[0]

    assert (len(row.name), len(row.province)) == (100, 50)


# coordenadas


@pytest.mark.parametrize(
    "columns",
    [
        {"LONGITUD_ETRS89_REGCAN95": "abc"},
        {"LATITUD_ETRS89_REGCAN95": "abc"},
        {"LONGITUD_ETRS89_REGCAN95": ""},
        {"LATITUD_ETRS89_REGCAN95": ""},
        {"LONGITUD_ETRS89_REGCAN95": "-2.51"},
        {"LONGITUD_ETRS89_REGCAN95": "1e1"},
        {"LONGITUD_ETRS89_REGCAN95": "nan"},
        {"LATITUD_ETRS89_REGCAN95": "inf"},
        {"LONGITUD_ETRS89_REGCAN95": "--2,5"},
        {"LONGITUD_ETRS89_REGCAN95": "+2,5"},
        {"LONGITUD_ETRS89_REGCAN95": "2,"},
        {"LONGITUD_ETRS89_REGCAN95": ",5"},
        {"LONGITUD_ETRS89_REGCAN95": "-2,1234567890"},
        {"LONGITUD_ETRS89_REGCAN95": "1234,5"},
        {"LONGITUD_ETRS89_REGCAN95": "-2,5 "},
    ],
    ids=[
        "longitude-text",
        "latitude-text",
        "longitude-empty",
        "latitude-empty",
        "decimal-point",
        "exponent",
        "nan",
        "inf",
        "double-sign",
        "plus-sign",
        "no-decimals",
        "no-integer-part",
        "ten-decimals",
        "four-integer-digits",
        "trailing-space",
    ],
)
def test_a_coordinate_that_is_not_a_number_is_rejected_with_its_line(columns):
    assert parse_municipality_file(with_row(5, **columns)) == FileError(
        "coordinates_invalid", line_of(5)
    )


@pytest.mark.parametrize(
    ("longitude", "latitude"),
    [
        ("-15,0", "33,0"),
        ("-11,5", "32,0"),
        ("0,0", "0,0"),
        ("-30,0", "28,0"),
        ("5,5", "40,0"),
        ("40,0", "-3,0"),
    ],
    ids=[
        "atlantic-between",
        "atlantic-west",
        "null-island",
        "far-west",
        "east",
        "swapped",
    ],
)
def test_a_point_outside_spain_is_rejected_with_its_line(longitude, latitude):
    content = with_row(
        8,
        LONGITUD_ETRS89_REGCAN95=longitude,
        LATITUD_ETRS89_REGCAN95=latitude,
    )

    assert parse_municipality_file(content) == FileError(
        "coordinates_out_of_bounds", line_of(8)
    )


@pytest.mark.parametrize(
    ("longitude", "latitude"),
    [("-10", "35"), ("5", "44"), ("-19", "27"), ("-13", "30"), ("-0,0", "40")],
)
def test_a_point_on_the_border_is_accepted(longitude, latitude):
    content = with_row(
        8,
        count=MIN_ROWS,
        LONGITUD_ETRS89_REGCAN95=longitude,
        LATITUD_ETRS89_REGCAN95=latitude,
    )

    assert isinstance(parse_municipality_file(content), list)


# población y superficie


@pytest.mark.parametrize(
    "value",
    ["-1", "-0", "abc", "", "1,5", "1.5", "12345678", " 5", "5 ", "+5", "1e3"],
)
def test_an_invalid_population_is_rejected_with_its_line(value):
    assert parse_municipality_file(with_row(2, POBLACION_MUNI=value)) == FileError(
        "population_invalid", line_of(2)
    )


@pytest.mark.parametrize(
    ("value", "expected"), [("0", 0), ("6", 6), ("9999999", 9999999)]
)
def test_a_non_negative_integer_population_is_accepted(value, expected):
    assert parse_municipality_file(with_row(2, count=MIN_ROWS, POBLACION_MUNI=value))[
        2
    ].population == (expected)


@pytest.mark.parametrize(
    "value",
    ["0", "0,0", "0,0000", "-1", "-0,5", "abc", "", "1.5", "1234567", "1,12345", ",5"],
)
def test_an_invalid_area_is_rejected_with_its_line(value):
    assert parse_municipality_file(with_row(6, SUPERFICIE=value)) == FileError(
        "area_invalid", line_of(6)
    )


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("0,0001", Decimal("0.0001")),
        ("175022,91", Decimal("175022.91")),
        ("999999,9999", Decimal("999999.9999")),
        ("12", Decimal("12")),
    ],
)
def test_a_positive_area_is_accepted_as_an_exact_decimal(value, expected):
    assert parse_municipality_file(with_row(6, count=MIN_ROWS, SUPERFICIE=value))[
        6
    ].area_hectares == (expected)


# solo el primer fallo


def test_only_the_first_failure_is_reported():
    rows = make_rows(FEW_ROWS)
    rows[30] = make_row(30, POBLACION_MUNI="-1")
    rows[10] = make_row(10, SUPERFICIE="0")

    assert parse_municipality_file(build_file(rows)) == FileError(
        "area_invalid", line_of(10)
    )


def test_the_error_never_carries_the_content_of_the_file():
    marker = "marker-9f3a"
    error = parse_municipality_file(with_row(3, POBLACION_MUNI=marker))

    assert error == FileError("population_invalid", line_of(3))
    assert marker not in repr(error)
