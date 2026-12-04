from decimal import Decimal

import pytest
from django.contrib.gis.geos import Point

from apps.places.models import Municipality
from apps.places.rules import ATTRIBUTION, folded_name, search_text_of

pytestmark = pytest.mark.django_db

URL = "/api/v1/public/municipalities/"
ROOT_KEYS = {"results", "attribution"}
RESULT_KEYS = {
    "ine_code",
    "name",
    "province",
    "latitude",
    "longitude",
    "area_hectares",
}
SENTINEL = "marker-9f3a"


def add(name, *, code, province="Provincia", population=1000, **overrides):
    values = {
        "location": Point(-0.3763, 39.4699, srid=4326),
        "area_hectares": Decimal("13465.0000"),
    }
    values.update(overrides)
    return Municipality.objects.create(
        ine_code=code,
        name=name,
        province=province,
        population=population,
        search_text=search_text_of(name),
        name_folded=folded_name(name),
        **values,
    )


@pytest.fixture
def valencia():
    return add(
        "València", code="46250", province="València/Valencia", population=807693
    )


# la respuesta


def test_the_answer_has_the_results_and_the_attribution_and_nothing_else(
    client, valencia
):
    response = client.get(URL, {"q": "valencia"})

    assert response.status_code == 200
    body = response.json()
    assert set(body) == ROOT_KEYS
    assert body["attribution"] == ATTRIBUTION


def test_each_result_has_exactly_the_six_public_fields_and_no_total(client, valencia):
    body = client.get(URL, {"q": "valencia"}).json()

    (result,) = body["results"]
    assert set(result) == RESULT_KEYS
    assert result == {
        "ine_code": "46250",
        "name": "València",
        "province": "València/Valencia",
        "latitude": 39.4699,
        "longitude": -0.3763,
        "area_hectares": 13465.0,
    }
    assert all(word not in body for word in ("count", "total", "incomplete", "next"))


def test_the_numbers_are_json_numbers_and_the_code_is_a_string(client, valencia):
    (result,) = client.get(URL, {"q": "valencia"}).json()["results"]

    assert isinstance(result["ine_code"], str)
    for name in ("latitude", "longitude", "area_hectares"):
        assert isinstance(result[name], float), name


def test_the_population_never_leaves(client, valencia):
    response = client.get(URL, {"q": "valencia"})

    assert "population" not in response.json()["results"][0]
    assert "807693" not in response.content.decode()


def test_no_match_is_an_empty_list_and_not_an_error(client, valencia):
    response = client.get(URL, {"q": "zzzz"})

    assert response.status_code == 200
    assert response.json() == {"results": [], "attribution": ATTRIBUTION}


def test_a_text_of_only_separators_is_an_empty_list_without_querying_places(
    client, valencia, django_assert_num_queries
):
    with django_assert_num_queries(0):
        response = client.get(URL, {"q": "--"})

    assert response.status_code == 200
    assert response.json() == {"results": [], "attribution": ATTRIBUTION}


def test_at_most_eight_come_back_in_order(client):
    for number in range(12):
        add(f"Villa {number:02d}", code=f"{number + 1:05d}", population=1000 + number)

    results = client.get(URL, {"q": "villa"}).json()["results"]

    assert [item["name"] for item in results] == [
        f"Villa {number:02d}" for number in range(11, 3, -1)
    ]


def test_the_text_is_trimmed_folded_and_may_be_unicode(client, valencia):
    for text in ["  valencia  ", "VALÈNCIA", "Val%C3%A8ncia", "va"]:
        response = client.get(f"{URL}?q={text.replace(' ', '%20')}")

        assert response.status_code == 200, text
        assert response.json()["results"][0]["name"] == "València", text


def test_other_parameters_are_ignored(client, valencia):
    response = client.get(URL, {"q": "valencia", "category": "x", "limit": "100"})

    assert response.status_code == 200
    assert len(response.json()["results"]) == 1


def test_the_attribution_is_the_derived_work_line(client, valencia):
    body = client.get(URL, {"q": "valencia"}).json()

    assert body["attribution"] == "Obra derivada de NGMEP CC-BY 4.0 ign.es"


# los errores de q


def get_raw(client, query):
    return client.get(f"{URL}?{query}")


REJECTED = {
    "required": "",
    "required_other_parameter": "limit=3",
    "repeated": "q=ab&q=cd",
    "repeated_empty": "q=&q=",
    "empty": "q=",
    "only_spaces": "q=%20%20%20",
    "too_short": "q=a",
    "too_short_with_spaces": "q=%20a%20",
    "too_long": "q=" + "a" * 65,
    "too_long_with_spaces": "q=%20" + "a" * 65 + "%20",
    "control_nul": "q=ay%00ala",
    "control_bell": "q=ay%07ala",
    "control_line_feed": "q=ay%0Aala",
    "format_right_to_left": "q=ay%E2%80%AEala",
    "format_zero_width": "q=ay%E2%80%8Bala",
    "line_separator": "q=ay%E2%80%A8ala",
    "private_use": "q=ay%EE%80%80ala",
}
CODES = {
    "required": "required",
    "required_other_parameter": "required",
    "repeated": "repeated",
    "repeated_empty": "repeated",
    "empty": "empty",
    "only_spaces": "empty",
    "too_short": "too_short",
    "too_short_with_spaces": "too_short",
    "too_long": "too_long",
    "too_long_with_spaces": "too_long",
    "control_nul": "control_char",
    "control_bell": "control_char",
    "control_line_feed": "control_char",
    "format_right_to_left": "control_char",
    "format_zero_width": "control_char",
    "line_separator": "control_char",
    "private_use": "control_char",
}


@pytest.mark.parametrize("case", REJECTED, ids=REJECTED)
def test_an_invalid_text_is_a_400_with_its_code(client, valencia, case):
    response = get_raw(client, REJECTED[case])

    assert response.status_code == 400
    assert response.json() == {
        "code": "invalid_parameters",
        "params": {"q": CODES[case]},
    }


@pytest.mark.parametrize("case", REJECTED, ids=REJECTED)
def test_an_invalid_text_does_not_query_the_database(
    client, valencia, django_assert_num_queries, case
):
    with django_assert_num_queries(0):
        get_raw(client, REJECTED[case])


def test_64_characters_are_accepted_and_65_are_not(client):
    assert get_raw(client, "q=" + "a" * 64).status_code == 200
    assert get_raw(client, "q=" + "a" * 65).status_code == 400


def test_an_error_never_repeats_the_text_received(client):
    for query in (
        f"q={SENTINEL}" + "a" * 60,
        f"q={SENTINEL}%00",
        f"q={SENTINEL}&q={SENTINEL}",
    ):
        response = get_raw(client, query)

        assert response.status_code == 400, query
        assert SENTINEL not in response.content.decode(), query
