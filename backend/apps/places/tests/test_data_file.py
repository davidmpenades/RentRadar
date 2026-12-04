import hashlib
from pathlib import Path

from apps.places.parsing import parse_municipality_file
from apps.places.rules import MAX_NAME_LENGTH, MAX_PROVINCE_LENGTH
from apps.places.tests.files import HEADER

DATA = Path(__file__).resolve().parents[1] / "data"
CSV = DATA / "municipalities_ngmep_2026.csv"
CITATION = DATA / "ATTRIBUTION.txt"
# La misma huella que el plan: cualquier cambio del fichero la rompe
SHA256 = "00784dfae9d601fd1d3cf2ac7e00e497e755922b260a103b6f01705041bb65a5"
SIZE = 1_311_940
LINES = 8_133
ROWS = 8_132


def test_the_versioned_file_is_the_one_published_by_the_ign():
    content = CSV.read_bytes()

    assert hashlib.sha256(content).hexdigest() == SHA256
    assert len(content) == SIZE


def test_every_line_ends_with_crlf_and_there_is_no_loose_line_feed():
    content = CSV.read_bytes()

    assert content.count(b"\r\n") == LINES
    assert content.count(b"\n") == LINES
    assert content.count(b"\r") == LINES


def test_the_file_has_no_byte_order_mark():
    content = CSV.read_bytes()

    assert not content.startswith(b"\xef\xbb\xbf")
    assert not content.startswith((b"\xff\xfe", b"\xfe\xff"))


def test_the_header_is_the_documented_one():
    first_line = CSV.read_bytes().split(b"\r\n", 1)[0]

    assert first_line == HEADER.encode("iso-8859-1")


def test_the_citation_is_a_single_line_next_to_the_data():
    assert CITATION.read_text(encoding="utf-8").splitlines() == [
        "NGMEP CC-BY 4.0 ign.es"
    ]


def test_the_real_rows_are_parsed_without_error():
    rows = parse_municipality_file(CSV.read_bytes())

    assert isinstance(rows, list)
    assert len(rows) == ROWS


def test_the_real_rows_are_what_the_spec_describes():
    rows = parse_municipality_file(CSV.read_bytes())

    assert len({row.ine_code for row in rows}) == ROWS
    assert max(len(row.name) for row in rows) == 47
    assert max(len(row.name) for row in rows) <= MAX_NAME_LENGTH
    assert max(len(row.province) for row in rows) <= MAX_PROVINCE_LENGTH
    assert max(row.population for row in rows) == 3_477_497
