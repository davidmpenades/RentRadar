import itertools
import unicodedata
from decimal import Decimal
from pathlib import Path

import pytest
from django.contrib.gis.geos import Point

from apps.places.models import Municipality
from apps.places.parsing import parse_municipality_file
from apps.places.rules import (
    MAX_SUGGESTIONS,
    SearchText,
    folded_name,
    parse_place_text,
    search_text_of,
)
from apps.places.selectors import SUGGESTION_FIELDS, suggest_municipalities
from apps.places.services import load_municipalities

pytestmark = pytest.mark.django_db

REAL_FILE = (
    Path(__file__).resolve().parents[1] / "data" / "municipalities_ngmep_2026.csv"
)
codes = itertools.count(1)


def add(
    name,
    *,
    province="Provincia",
    population=1000,
    code=None,
    area=Decimal("10"),
    longitude=-3.0,
    latitude=40.0,
):
    return Municipality.objects.create(
        ine_code=code or f"{next(codes):05d}",
        name=name,
        province=province,
        location=Point(longitude, latitude, srid=4326),
        population=population,
        area_hectares=area,
        search_text=search_text_of(name),
        name_folded=folded_name(name),
    )


def search(raw, limit=MAX_SUGGESTIONS):
    # Como la vista: el selector recibe el texto que devuelve parse_place_text
    parsed = parse_place_text([raw])
    assert isinstance(parsed, SearchText), parsed
    return suggest_municipalities(text=parsed.text, limit=limit)


def names(results):
    return [item["name"] for item in results]


# qué encuentra


@pytest.mark.parametrize("text", ["valencia", "VALENCIA", "València", "val", "Va"])
def test_the_text_is_found_without_caring_about_case_or_accents(text):
    add("València")

    assert names(search(text)) == ["València"]


def test_a_double_name_is_found_by_the_whole_and_by_each_part():
    add("Ayala/Aiara")

    for text in ["ayala", "aiara", "ayala/aiara", "ayala aiara", "AIARA"]:
        assert names(search(text)) == ["Ayala/Aiara"], text


def test_a_name_with_commas_is_found_by_any_of_its_parts_and_words():
    add("Castell d'Aro, Platja d'Aro i s'Agaró")

    for text in ["platja", "castell", "aro", "d'aro", "d aro", "agaro", "s'agaró"]:
        assert len(search(text)) == 1, text


def test_the_article_is_part_of_the_name_and_a_word_may_start_the_search():
    add("A Coruña")

    assert names(search("a coruña")) == ["A Coruña"]
    assert names(search("coruña")) == ["A Coruña"]


def test_the_enye_is_not_the_n():
    add("A Coruña")
    add("Logroño")

    assert search("coruna") == []
    assert search("logrono") == []
    assert names(search("logroño")) == ["Logroño"]


def test_a_decomposed_text_finds_the_same_as_a_composed_one():
    add("Logroño")
    decomposed = unicodedata.normalize("NFD", "Logroño")

    assert names(search(decomposed)) == ["Logroño"]


def test_two_letters_are_enough():
    add("Ea")
    add("Bilbao")

    assert names(search("Ea")) == ["Ea"]


def test_the_text_must_start_a_word_and_not_be_in_the_middle_of_one():
    add("A Coruña")

    assert search("oruña") == []
    assert search("runa") == []


def test_a_text_with_spaces_inside_is_compared_as_it_is():
    add("Las Palmas de Gran Canaria")
    add("Gran Alacant")

    assert names(search("palmas de gran")) == ["Las Palmas de Gran Canaria"]
    assert names(search("gran")) == ["Gran Alacant", "Las Palmas de Gran Canaria"]


def test_a_text_of_only_separators_finds_nothing_and_asks_nothing(
    django_assert_num_queries,
):
    add("Aro")

    with django_assert_num_queries(0):
        assert search("--") == []
        assert search("''") == []


def test_an_empty_text_does_not_query_the_database(django_assert_num_queries):
    with django_assert_num_queries(0):
        assert suggest_municipalities(text="", limit=MAX_SUGGESTIONS) == []


def test_nothing_loaded_gives_an_empty_list():
    assert search("valencia") == []


def test_homonyms_come_one_per_province_each_with_its_own():
    add("La Zarza", province="Badajoz", population=3000, code="06150")
    add("La Zarza", province="Madrid", population=500, code="28001")

    results = search("la zarza")

    assert [(item["name"], item["province"]) for item in results] == [
        ("La Zarza", "Badajoz"),
        ("La Zarza", "Madrid"),
    ]


# el orden


def test_an_equal_form_goes_before_a_form_that_starts_with_the_text_and_before_a_word():
    add("Sant Aro", population=9000)
    add("Aroma", population=20)
    add("Aroca", population=500)
    add("Aro", population=10)

    assert names(search("aro")) == ["Aro", "Aroca", "Aroma", "Sant Aro"]


def test_an_equal_part_of_a_double_name_goes_first():
    add("Ayala/Aiara", population=100)
    add("Aiaraldea", population=90000)

    assert names(search("aiara")) == ["Ayala/Aiara", "Aiaraldea"]


def test_inside_a_group_the_most_populated_goes_first():
    add("Alfa uno", population=10)
    add("Alfa dos", population=300)
    add("Alfa tres", population=20)

    assert names(search("alfa")) == ["Alfa dos", "Alfa tres", "Alfa uno"]


def test_with_the_same_population_the_folded_name_decides():
    add("Alfa Zeta", population=50)
    add("Alfa Árbol", population=50)
    add("Alfa Beta", population=50)

    assert names(search("alfa")) == ["Alfa Árbol", "Alfa Beta", "Alfa Zeta"]


def test_the_folded_name_orders_by_bytes_and_not_by_the_locale():
    add("Zuñoa Mar", population=50)
    add("Ñuñoa Mar", population=50)
    add("Nuñoa Mar", population=50)

    assert names(search("mar")) == ["Nuñoa Mar", "Zuñoa Mar", "Ñuñoa Mar"]


def test_with_everything_equal_the_ine_code_decides():
    add("Igual", population=50, code="30002")
    add("Igual", population=50, code="10001")
    add("Igual", population=50, code="20003")

    assert [item["ine_code"] for item in search("igual")] == ["10001", "20003", "30002"]


def test_at_most_eight_come_back_and_they_are_the_first_eight_in_order():
    for number in range(12):
        add(f"Villa {number:02d}", population=1000 + number)

    results = search("villa")

    assert len(results) == MAX_SUGGESTIONS
    assert names(results) == [f"Villa {number:02d}" for number in range(11, 3, -1)]


def test_the_limit_is_the_one_asked_for():
    for number in range(5):
        add(f"Villa {number}")

    assert len(suggest_municipalities(text="villa", limit=3)) == 3


# qué devuelve


def test_each_result_has_exactly_the_six_public_fields():
    add(
        "València",
        province="València/Valencia",
        code="46250",
        area=Decimal("13465.0000"),
        longitude=-0.3763,
        latitude=39.4699,
        population=807693,
    )

    (result,) = search("valencia")

    assert tuple(result) == SUGGESTION_FIELDS
    assert set(result) == {
        "ine_code",
        "name",
        "province",
        "latitude",
        "longitude",
        "area_hectares",
    }
    assert result["ine_code"] == "46250"
    assert result["province"] == "València/Valencia"
    assert (result["longitude"], result["latitude"]) == (-0.3763, 39.4699)
    assert result["area_hectares"] == Decimal("13465.0000")
    assert "population" not in result


# comodines y caracteres especiales como texto literal


LITERAL_CASES = {
    "percent": ("5%Gamma", "50 Delta", "5%"),
    "underscore": ("A_B", "AxB", "a_"),
    "backslash": ("C\\D", "CD", "c\\"),
    "backslash-then-letter": ("C\\D", "CD", "c\\d"),
    "regex-star": ("Pre.*Fix", "PreFix", "pre.*"),
    "regex-dot": ("Pre.Fix", "PreXFix", "pre."),
    "regex-bracket": ("Pre[a]Fix", "PreaFix", "pre["),
    "double-quote": ('X"Y', "XY", 'x"'),
    "regex-anchor": ("Fin$", "Fin", "fin$"),
}


@pytest.mark.parametrize(
    ("literal", "other", "text"), LITERAL_CASES.values(), ids=LITERAL_CASES.keys()
)
def test_the_special_characters_are_searched_as_plain_text(literal, other, text):
    add(literal)
    add(other)

    assert names(search(text)) == [literal]


def test_a_text_with_a_quote_and_sql_is_just_text_and_changes_nothing():
    add("Aro")

    assert search("a' or 1=1 --") == []
    assert search('a"; drop table places_municipality; --') == []
    assert Municipality.objects.count() == 1


# unos pocos contra el fichero real


@pytest.fixture
def real_municipalities():
    rows = parse_municipality_file(REAL_FILE.read_bytes())
    assert isinstance(rows, list)
    load_municipalities(rows)


def test_the_real_file_finds_valencia_by_any_spelling(real_municipalities):
    for text in ["valencia", "VALÈNCIA", "València"]:
        results = search(text)
        assert results[0]["name"] == "València", text
        assert results[0]["ine_code"] == "46250", text


def test_the_real_file_has_homonyms_with_their_own_province(real_municipalities):
    results = search("la zarza")

    zarzas = [item for item in results if item["name"] == "La Zarza"]
    assert len(zarzas) >= 2
    assert len({item["province"] for item in zarzas}) == len(zarzas)


def test_the_real_file_finds_ea_and_the_double_names(real_municipalities):
    assert "Ea" in names(search("Ea"))
    assert "Ayala/Aiara" in names(search("aiara"))
    assert "Ayala/Aiara" in names(search("ayala"))
    assert "A Coruña" in names(search("coruña"))
    assert search("coruna") == []
    assert search("zzzz") == []
