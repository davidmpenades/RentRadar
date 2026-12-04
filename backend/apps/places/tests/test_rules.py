import unicodedata

import pytest

from apps.places.rules import (
    ATTRIBUTION,
    PlaceTextError,
    SearchText,
    folded_name,
    is_inside_spain,
    normalize_for_search,
    parse_place_text,
    search_text_of,
    searchable_forms,
)

NBSP = chr(0xA0)
RIGHT_QUOTE = chr(0x2019)


# parse_place_text: cada código de error


def test_a_missing_value_is_required():
    assert parse_place_text(None) == PlaceTextError("required")
    assert parse_place_text([]) == PlaceTextError("required")


def test_a_repeated_value_is_rejected_before_anything_else():
    assert parse_place_text(["aro", "aro"]) == PlaceTextError("repeated")
    assert parse_place_text(["", ""]) == PlaceTextError("repeated")


@pytest.mark.parametrize(
    "value",
    ["", " ", "   ", "\t", NBSP, " " + NBSP + " "],
    ids=["empty", "space", "spaces", "tab", "no-break-space", "mixed"],
)
def test_a_text_that_is_empty_after_trimming_is_empty(value):
    assert parse_place_text([value]) == PlaceTextError("empty")


@pytest.mark.parametrize("value", ["a", " a ", "ñ", "a" + NBSP])
def test_a_text_of_one_character_after_trimming_is_too_short(value):
    assert parse_place_text([value]) == PlaceTextError("too_short")


def test_two_characters_are_enough():
    assert parse_place_text(["Ea"]) == SearchText("ea")


def test_64_characters_are_accepted_and_65_are_too_long():
    assert parse_place_text(["a" * 64]) == SearchText("a" * 64)
    assert parse_place_text(["a" * 65]) == PlaceTextError("too_long")


def test_the_length_is_counted_after_trimming():
    assert parse_place_text([" " * 5 + "a" * 64 + " " * 5]) == SearchText("a" * 64)
    assert parse_place_text([" " + "a" * 65 + " "]) == PlaceTextError("too_long")


def test_the_length_is_counted_after_nfc():
    decomposed = unicodedata.normalize("NFD", "á" * 64)

    assert len(decomposed) == 128
    assert parse_place_text([decomposed]) == SearchText("a" * 64)
    assert parse_place_text([unicodedata.normalize("NFD", "á" * 65)]) == (
        PlaceTextError("too_long")
    )


@pytest.mark.parametrize(
    "character",
    [
        chr(0x00),
        chr(0x07),
        chr(0x0A),
        chr(0x85),
        chr(0x200B),
        chr(0x202E),
        chr(0xFEFF),
        chr(0x2028),
        chr(0x2029),
        chr(0xD800),
        chr(0xE000),
    ],
    ids=[
        "nul",
        "bell",
        "line-feed",
        "next-line",
        "zero-width-space",
        "right-to-left-override",
        "byte-order-mark",
        "line-separator",
        "paragraph-separator",
        "lone-surrogate",
        "private-use",
    ],
)
def test_a_control_or_invisible_format_character_is_rejected(character):
    assert parse_place_text(["ay" + character + "ala"]) == (
        PlaceTextError("control_char")
    )


def test_the_checks_run_in_the_documented_order():
    bell = chr(0x07)

    assert parse_place_text([bell]) == PlaceTextError("too_short")
    assert parse_place_text(["a" * 65 + bell]) == PlaceTextError("too_long")
    assert parse_place_text(["a" + bell]) == PlaceTextError("control_char")


def test_the_error_carries_only_a_code():
    error = parse_place_text(["marker-9f3a" + chr(0x07)])

    assert error == PlaceTextError("control_char")
    assert "marker" not in repr(error)


# parse_place_text: el texto que devuelve


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("Valencia", "valencia"),
        ("  VALÈNCIA  ", "valencia"),
        ("A Coruña", "a coruña"),
        ("Logroño", "logroño"),
        ("d'aro", "d aro"),
        ("-aro", "aro"),
        ("Ayala/Aiara", "ayala aiara"),
    ],
)
def test_the_returned_text_is_trimmed_folded_and_normalized(value, expected):
    assert parse_place_text([value]) == SearchText(expected)


def test_a_text_of_only_separators_is_valid_and_empty():
    assert parse_place_text(["--"]) == SearchText("")
    assert parse_place_text(["''"]) == SearchText("")
    assert parse_place_text([" / , "]) == SearchText("")


def test_a_decomposed_text_gives_the_same_result_as_a_composed_one():
    decomposed = unicodedata.normalize("NFD", "València")

    assert parse_place_text([decomposed]) == parse_place_text(["València"])


# normalize_for_search


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("aro", "aro"),
        ("d'aro", "d aro"),
        ("d" + RIGHT_QUOTE + "aro", "d aro"),
        ("ayala/aiara", "ayala aiara"),
        ("-aro", "aro"),
        ("a-", "a"),
        ("--", ""),
        ("''", ""),
        ("", ""),
        ("a  b", "a b"),
        ("a - b", "a b"),
        ("Platja d'Aro, Castell", "platja d aro castell"),
        ("Ñandú", "ñandu"),
        ("Logroño", "logroño"),
    ],
)
def test_normalize_for_search_gives_the_declared_result(text, expected):
    assert normalize_for_search(text) == expected


def test_normalize_for_search_turns_nfd_into_nfc_and_keeps_the_enye():
    decomposed = unicodedata.normalize("NFD", "Logroño")

    assert normalize_for_search(decomposed) == "logroño"
    assert normalize_for_search(decomposed) == normalize_for_search("Logroño")


def test_the_no_break_space_is_not_a_separator():
    text = "a" + NBSP + "b"

    assert normalize_for_search(text) == text


# searchable_forms y search_text_of


def test_the_forms_of_a_simple_name_are_only_the_name():
    assert searchable_forms("València") == ["valencia"]


def test_the_forms_of_a_double_name_are_the_whole_and_each_part():
    assert searchable_forms("Ayala/Aiara") == ["ayala aiara", "ayala", "aiara"]


def test_the_forms_of_a_name_with_commas():
    name = "Castell d'Aro, Platja d'Aro i s'Agaró"

    assert searchable_forms(name) == [
        "castell d aro platja d aro i s agaro",
        "castell d aro",
        "platja d aro i s agaro",
    ]


def test_the_forms_have_no_repeats():
    assert searchable_forms("Lleida/Lleida") == ["lleida lleida", "lleida"]


def test_the_search_text_delimits_every_form_with_line_feeds():
    assert search_text_of("Ayala/Aiara") == "\nayala aiara\nayala\naiara\n"
    assert search_text_of("València") == "\nvalencia\n"


def test_no_form_contains_a_line_feed():
    forms = searchable_forms("Castell d'Aro, Platja d'Aro i s'Agaró")

    assert all("\n" not in form for form in forms)


# folded_name


def test_folded_name_folds_after_nfc():
    assert folded_name("València") == "valencia"
    assert folded_name(unicodedata.normalize("NFD", "València")) == "valencia"


def test_folded_name_keeps_the_enye_and_does_not_split_the_name():
    assert folded_name("Logroño") == "logroño"
    assert folded_name(unicodedata.normalize("NFD", "Logroño")) == "logroño"
    assert folded_name("A Coruña") == "a coruña"
    assert folded_name("Ayala/Aiara") == "ayala/aiara"


# is_inside_spain


@pytest.mark.parametrize(
    ("longitude", "latitude"),
    [
        (-0.3763, 39.4699),
        (-15.4134, 28.1235),
        (-5.3, 35.89),
        (2.17, 41.38),
        (-10, 35),
        (-10, 44),
        (5, 35),
        (5, 44),
        (-19, 27),
        (-19, 30),
        (-13, 27),
        (-13, 30),
    ],
    ids=[
        "valencia",
        "las-palmas",
        "ceuta",
        "barcelona",
        "peninsula-south-west",
        "peninsula-north-west",
        "peninsula-south-east",
        "peninsula-north-east",
        "canarias-south-west",
        "canarias-north-west",
        "canarias-south-east",
        "canarias-north-east",
    ],
)
def test_the_points_inside_and_on_the_border_are_inside_spain(longitude, latitude):
    assert is_inside_spain(longitude, latitude) is True


@pytest.mark.parametrize(
    ("longitude", "latitude"),
    [
        (-10.0001, 40),
        (5.0001, 40),
        (0, 34.9999),
        (0, 44.0001),
        (-19.0001, 28),
        (-12.9999, 28),
        (-16, 26.9999),
        (-16, 30.0001),
        (-15, 33),
        (-11.5, 32),
        (0, 0),
        (-30, 28),
    ],
    ids=[
        "west-of-the-peninsula",
        "east-of-the-peninsula",
        "south-of-the-peninsula",
        "north-of-the-peninsula",
        "west-of-canarias",
        "east-of-canarias",
        "south-of-canarias",
        "north-of-canarias",
        "atlantic-between-the-two",
        "atlantic-west-of-the-peninsula",
        "null-island",
        "far-in-the-atlantic",
    ],
)
def test_the_points_outside_the_two_rectangles_are_not_inside_spain(
    longitude, latitude
):
    assert is_inside_spain(longitude, latitude) is False


def test_the_longitude_goes_first():
    assert is_inside_spain(-0.3763, 39.4699) is True
    assert is_inside_spain(39.4699, -0.3763) is False


@pytest.mark.parametrize(
    "value", [float("nan"), float("inf"), float("-inf")], ids=["nan", "inf", "-inf"]
)
def test_a_non_finite_coordinate_is_not_inside_spain(value):
    assert is_inside_spain(value, 40) is False
    assert is_inside_spain(-3, value) is False
    assert is_inside_spain(value, value) is False


# ATTRIBUTION


def test_the_attribution_is_the_derived_work_line():
    assert ATTRIBUTION == "Obra derivada de NGMEP CC-BY 4.0 ign.es"
