import statistics
import time
from pathlib import Path

import pytest

from apps.places.parsing import parse_municipality_file
from apps.places.rules import MAX_SUGGESTIONS, normalize_for_search
from apps.places.selectors import suggest_municipalities
from apps.places.services import load_municipalities

pytestmark = [pytest.mark.measurement, pytest.mark.django_db]

REAL_FILE = (
    Path(__file__).resolve().parents[1] / "data" / "municipalities_ngmep_2026.csv"
)
REPETITIONS = 100
MEDIAN_LIMIT_MS = 20
MAXIMUM_LIMIT_MS = 100
# Dos letras, una palabra completa y un texto sin resultados
TEXTS = ["sa", "valencia", "zzzz"]


def timed_milliseconds(text):
    started = time.perf_counter()
    suggest_municipalities(text=normalize_for_search(text), limit=MAX_SUGGESTIONS)
    return (time.perf_counter() - started) * 1000


def test_the_query_over_the_real_file_stays_under_the_limits(capsys):
    rows = parse_municipality_file(REAL_FILE.read_bytes())
    assert isinstance(rows, list)
    load_municipalities(rows)
    report = []

    for text in TEXTS:
        timed_milliseconds(text)
        samples = [timed_milliseconds(text) for _ in range(REPETITIONS)]
        median, maximum = statistics.median(samples), max(samples)
        report.append(
            f"{text!r}: mediana {median:.2f} ms, máximo {maximum:.2f} ms"
            f" ({REPETITIONS} peticiones, {len(rows)} municipios)"
        )
        assert median <= MEDIAN_LIMIT_MS, report[-1]
        assert maximum <= MAXIMUM_LIMIT_MS, report[-1]

    with capsys.disabled():
        print()
        print("\n".join(report))
