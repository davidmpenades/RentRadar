import pytest

from apps.messaging.text import message_text_error, normalize_message_text


def test_exactly_2000_code_points_pass_and_2001_do_not():
    assert message_text_error("a" * 2000) is None
    assert message_text_error("a" * 2001) == "text_too_long"


def test_the_length_counts_code_points_after_trimming():
    assert message_text_error("  " + "a" * 2000 + "\n ") is None


def test_emoji_count_as_one_code_point_each():
    assert message_text_error("\U0001f600" * 2000) is None
    assert message_text_error("\U0001f600" * 2001) == "text_too_long"


@pytest.mark.parametrize(
    "text",
    [
        "\U0001f468\U0000200d\U0001f469\U0000200d\U0001f467",
        "\U00002764\U0000fe0f",
        "\U00002764\U0000fe0e",
        "hola\nque tal",
        "<b>x</b>",
        "caf\U000000e9",
    ],
    ids=["zwj_sequence", "vs16", "vs15", "newline", "html", "accent"],
)
def test_legitimate_text_is_accepted(text):
    assert message_text_error(text) is None


@pytest.mark.parametrize(
    "text",
    [
        "\U0000200b",
        "\U00003164",
        "\U00002800",
        "\U0000115f",
        "\U00001160",
        "\U0000ffa0",
        "\U0000200d",
        "\U0000fe0f",
    ],
    ids=[
        "zero_width_space",
        "hangul_filler",
        "braille_blank",
        "choseong_filler",
        "jungseong_filler",
        "halfwidth_filler",
        "zwj_alone",
        "variation_selector_alone",
    ],
)
def test_text_without_a_visible_character_is_invisible(text):
    assert message_text_error(text) == "text_invisible"
    assert message_text_error(f" \n{text} \U000000a0\U00002003\n") == "text_invisible"


@pytest.mark.parametrize(
    "text", ["", " ", "\n\n", " \U000000a0\U00002003\U00002028 ", "\r\n"]
)
def test_text_that_is_empty_after_trimming_is_empty(text):
    assert message_text_error(text) == "text_empty"


@pytest.mark.parametrize(
    "text",
    [
        "\U0000202e",
        "a\U0000202eb",
        "\U0000202a",
        "\U0000202d",
        "\U00002066",
        "\U00002069",
        "\U0000061c",
        "\U0000200e",
        "\U0000200f",
        "a\tb",
        "\t",
        "a\x00b",
        "\x00",
        "a\x7fb",
        "a\x85b",
        "a\x9fb",
        "a\x1bb",
        "a\x0bb",
        "a\x0cb",
        "a\ud800b",
        "\udfff",
    ],
    ids=lambda text: ascii(text),
)
def test_forbidden_characters_are_rejected_wherever_they_are(text):
    assert message_text_error(text) == "text_forbidden_character"


def test_a_forbidden_character_at_the_edges_is_not_saved_by_trimming():
    assert message_text_error("hola\t") == "text_forbidden_character"
    assert message_text_error("\x00hola") == "text_forbidden_character"


def test_the_forbidden_check_comes_before_the_empty_and_length_checks():
    assert message_text_error("\x00") == "text_forbidden_character"
    assert message_text_error("a" * 3000 + "\U0000202e") == "text_forbidden_character"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("a\r\nb", "a\nb"),
        ("a\rb", "a\nb"),
        ("a\r\n\r\nb", "a\n\nb"),
        ("  \n hola \n  ", "hola"),
        ("a  b", "a  b"),
        ("a\n\n\nb", "a\n\n\nb"),
        ("\U000000a0hola\U00002003", "hola"),
    ],
)
def test_normalization_unifies_line_endings_and_trims_the_edges(raw, expected):
    assert normalize_message_text(raw) == expected


def test_a_text_that_ends_in_a_carriage_return_is_normalized_before_the_check():
    assert message_text_error("hola\r") is None
    assert normalize_message_text("hola\r") == "hola"
