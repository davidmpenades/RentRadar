from decimal import Decimal

from apps.places.parsing import MunicipalityRow

HEADER = (
    "COD_INE;ID_REL;COD_GEO;COD_PROV;PROVINCIA;NOMBRE_ACTUAL;POBLACION_MUNI;"
    "SUPERFICIE;PERIMETRO;COD_INE_CAPITAL;CAPITAL;POBLACION_CAPITAL;HOJA_MTN25;"
    "LONGITUD_ETRS89_REGCAN95;LATITUD_ETRS89_REGCAN95;ORIGENCOOR;ALTITUD;"
    "ORIGENALTITUD"
)
COLUMNS = HEADER.split(";")
MUNICIPALITIES_PER_PROVINCE = 900


def make_row(index=0, **columns):
    # Una fila válida y distinta de las demás: hasta 900 municipios por provincia
    province = index // MUNICIPALITIES_PER_PROVINCE + 1
    number = index % MUNICIPALITIES_PER_PROVINCE + 1
    code = f"{province:02d}{number:03d}000000"
    values = {
        "COD_INE": code,
        "ID_REL": "1010014",
        "COD_GEO": "01010",
        "COD_PROV": f"{province:02d}",
        "PROVINCIA": f"Provincia {province}",
        "NOMBRE_ACTUAL": f"Municipio {index}",
        "POBLACION_MUNI": "2961",
        "SUPERFICIE": "1994,5872",
        "PERIMETRO": "35069",
        "COD_INE_CAPITAL": code,
        "CAPITAL": f"Municipio {index}",
        "POBLACION_CAPITAL": "2842",
        "HOJA_MTN25": "0113-3",
        "LONGITUD_ETRS89_REGCAN95": "-2,512507724",
        "LATITUD_ETRS89_REGCAN95": "42,84045247",
        "ORIGENCOOR": "Detección automática",
        "ALTITUD": "568",
        "ORIGENALTITUD": "MDT",
    }
    unknown = columns.keys() - values.keys()
    assert not unknown, unknown
    values.update(columns)
    return [values[name] for name in COLUMNS]


def make_rows(count):
    return [make_row(index) for index in range(count)]


def build_file(rows, *, header=HEADER, ending="\r\n"):
    # Como el del IGN: ISO-8859-1, «;» y CRLF también en la última línea
    lines = [header, *(";".join(row) for row in rows)]
    return "".join(line + ending for line in lines).encode("iso-8859-1")


def make_municipality_row(index=0, **overrides):
    # Una fila ya validada, como las que entrega el analizador: código de cinco cifras
    values = {
        "ine_code": f"{index + 1:05d}",
        "name": f"Municipio {index}",
        "province": "Provincia",
        "longitude": -2.5 + (index % 100) / 100,
        "latitude": 40.0 + (index % 40) / 10,
        "population": 1000 + index,
        "area_hectares": Decimal("10.5"),
    }
    return MunicipalityRow(**{**values, **overrides})
