import csv
import io
import re
from dataclasses import dataclass
from decimal import Decimal

from apps.core.text import contains_control_or_format_character
from apps.places.rules import (
    MAX_NAME_LENGTH,
    MAX_PROVINCE_LENGTH,
    MIN_FILE_ROWS,
    is_inside_spain,
)

HEADER = (
    "COD_INE",
    "ID_REL",
    "COD_GEO",
    "COD_PROV",
    "PROVINCIA",
    "NOMBRE_ACTUAL",
    "POBLACION_MUNI",
    "SUPERFICIE",
    "PERIMETRO",
    "COD_INE_CAPITAL",
    "CAPITAL",
    "POBLACION_CAPITAL",
    "HOJA_MTN25",
    "LONGITUD_ETRS89_REGCAN95",
    "LATITUD_ETRS89_REGCAN95",
    "ORIGENCOOR",
    "ALTITUD",
    "ORIGENALTITUD",
)

HEADER_ERROR = "header"
COLUMN_COUNT = "column_count"
INE_CODE_INVALID = "ine_code_invalid"
INE_CODE_REPEATED = "ine_code_repeated"
NAME_EMPTY = "name_empty"
NAME_TOO_LONG = "name_too_long"
NAME_INVALID_CHARACTER = "name_invalid_character"
PROVINCE_EMPTY = "province_empty"
PROVINCE_TOO_LONG = "province_too_long"
PROVINCE_INVALID_CHARACTER = "province_invalid_character"
COORDINATES_INVALID = "coordinates_invalid"
COORDINATES_OUT_OF_BOUNDS = "coordinates_out_of_bounds"
POPULATION_INVALID = "population_invalid"
AREA_INVALID = "area_invalid"
TOO_FEW_ROWS = "too_few_rows"

# [0-9] y no \d: \d acepta dígitos de otros alfabetos
INE_CODE_PATTERN = re.compile(r"[0-9]{5}000000")
PROVINCE_CODE_PATTERN = re.compile(r"[0-9]{2}")
POPULATION_PATTERN = re.compile(r"[0-9]{1,7}")
AREA_PATTERN = re.compile(r"[0-9]{1,6}(?:,[0-9]{1,4})?")
COORDINATE_PATTERN = re.compile(r"-?[0-9]{1,3}(?:,[0-9]{1,9})?")
LAST_PROVINCE = 52


@dataclass(frozen=True, slots=True)
class MunicipalityRow:
    ine_code: str
    name: str
    province: str
    longitude: float
    latitude: float
    population: int
    area_hectares: Decimal


@dataclass(frozen=True, slots=True)
class FileError:
    # Sin línea cuando el fallo no es de una fila: solo el recuento
    code: str
    line: int | None


class _InvalidRow(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def _ine_code(row, seen):
    code, province = row["COD_INE"], row["COD_PROV"]
    valid = (
        INE_CODE_PATTERN.fullmatch(code)
        and PROVINCE_CODE_PATTERN.fullmatch(province)
        and code[:2] == province
        and 1 <= int(province) <= LAST_PROVINCE
    )
    if not valid:
        raise _InvalidRow(INE_CODE_INVALID)
    if code[:5] in seen:
        raise _InvalidRow(INE_CODE_REPEATED)
    return code[:5]


def _text(value, *, max_length, codes):
    empty, too_long, invalid_character = codes
    if not value.strip():
        raise _InvalidRow(empty)
    if len(value) > max_length:
        raise _InvalidRow(too_long)
    if contains_control_or_format_character(value):
        raise _InvalidRow(invalid_character)
    return value


def _coordinate(value):
    if not COORDINATE_PATTERN.fullmatch(value):
        raise _InvalidRow(COORDINATES_INVALID)
    return float(Decimal(value.replace(",", ".")))


def _population(value):
    if not POPULATION_PATTERN.fullmatch(value):
        raise _InvalidRow(POPULATION_INVALID)
    return int(value)


def _area(value):
    if not AREA_PATTERN.fullmatch(value):
        raise _InvalidRow(AREA_INVALID)
    area = Decimal(value.replace(",", "."))
    if area <= 0:
        raise _InvalidRow(AREA_INVALID)
    return area


def _municipality(fields, seen):
    row = dict(zip(HEADER, fields, strict=True))
    ine_code = _ine_code(row, seen)
    name = _text(
        row["NOMBRE_ACTUAL"],
        max_length=MAX_NAME_LENGTH,
        codes=(NAME_EMPTY, NAME_TOO_LONG, NAME_INVALID_CHARACTER),
    )
    province = _text(
        row["PROVINCIA"],
        max_length=MAX_PROVINCE_LENGTH,
        codes=(PROVINCE_EMPTY, PROVINCE_TOO_LONG, PROVINCE_INVALID_CHARACTER),
    )
    longitude = _coordinate(row["LONGITUD_ETRS89_REGCAN95"])
    latitude = _coordinate(row["LATITUD_ETRS89_REGCAN95"])
    if not is_inside_spain(longitude, latitude):
        raise _InvalidRow(COORDINATES_OUT_OF_BOUNDS)
    return MunicipalityRow(
        ine_code=ine_code,
        name=name,
        province=province,
        longitude=longitude,
        latitude=latitude,
        population=_population(row["POBLACION_MUNI"]),
        area_hectares=_area(row["SUPERFICIE"]),
    )


def parse_municipality_file(data: bytes) -> list[MunicipalityRow] | FileError:
    # ISO-8859-1 nunca falla al decodificar; el fichero versionado lo guarda su huella
    # Con newline="" solo \r y \n parten líneas: el byte 0x85 sigue dentro de su campo
    reader = csv.reader(
        io.StringIO(data.decode("iso-8859-1"), newline=""),
        delimiter=";",
        quoting=csv.QUOTE_NONE,
        strict=True,
    )
    rows = []
    seen = set()
    try:
        if next(reader, None) != list(HEADER):
            return FileError(HEADER_ERROR, 1)
        for fields in reader:
            if len(fields) != len(HEADER):
                return FileError(COLUMN_COUNT, reader.line_num)
            try:
                municipality = _municipality(fields, seen)
            except _InvalidRow as invalid:
                return FileError(invalid.code, reader.line_num)
            rows.append(municipality)
            seen.add(municipality.ine_code)
    except csv.Error:
        # Un campo que el lector no puede partir tampoco deja las columnas del formato
        return FileError(COLUMN_COUNT, reader.line_num)
    if len(rows) < MIN_FILE_ROWS:
        return FileError(TOO_FEW_ROWS, None)
    return rows
