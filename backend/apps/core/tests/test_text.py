import pytest
from django.core.exceptions import ValidationError

from apps.core.text import (
    contains_control_character,
    contains_control_or_format_character,
    contains_lone_surrogate,
    reject_control_characters,
)

HIGH_SURROGATE = chr(0xD800)
LOW_SURROGATE = chr(0xDFFF)


@pytest.mark.parametrize(
    "text",
    ["a\x00b", "a\tb", "a\nb", "a\x01b", "a\x7fb", "\x00"],
    ids=["nul", "inner-tab", "newline", "x01", "del", "only-nul"],
)
def test_detects_control_characters(text):
    assert contains_control_character(text) is True


@pytest.mark.parametrize(
    "text",
    ["", "ana@correo.es", "Jardín", "a\u00a0b", "ñandú ☃"],
    ids=["empty", "plain", "accents", "nbsp", "unicode"],
)
def test_ignores_text_without_control_characters(text):
    assert contains_control_character(text) is False


def test_validator_accepts_clean_text():
    reject_control_characters("Jardín")


def test_validator_raises_control_char_without_params():
    with pytest.raises(ValidationError) as excinfo:
        reject_control_characters("a\x00b")

    error = excinfo.value
    assert error.code == "control_char"
    assert error.message == "control_char"
    assert error.params is None


@pytest.mark.parametrize(
    "text",
    [
        HIGH_SURROGATE,
        LOW_SURROGATE,
        "ana@" + HIGH_SURROGATE + ".es",
        "ana" + LOW_SURROGATE,
        LOW_SURROGATE + HIGH_SURROGATE,
    ],
    ids=["high", "low", "in-the-middle", "low-at-the-end", "reversed-pair"],
)
def test_detects_lone_surrogates(text):
    assert contains_lone_surrogate(text) is True


@pytest.mark.parametrize(
    "text",
    ["", "ana@correo.es", "Jardín", "ñandú ☃", chr(0x1F600), "a" + chr(0x1F600) + "b"],
    ids=["empty", "plain", "accents", "unicode", "emoji", "emoji-in-the-middle"],
)
def test_ignores_text_without_lone_surrogates(text):
    assert contains_lone_surrogate(text) is False


@pytest.mark.parametrize(
    "character",
    [
        chr(0x00),
        chr(0x07),
        chr(0x85),
        chr(0xAD),
        chr(0x200B),
        chr(0x200D),
        chr(0x202E),
        chr(0xFEFF),
        chr(0x2028),
        chr(0x2029),
        chr(0xD800),
        chr(0xDFFF),
        chr(0xE000),
    ],
    ids=[
        "nul",
        "bell",
        "next-line",
        "soft-hyphen",
        "zero-width-space",
        "zero-width-joiner",
        "right-to-left-override",
        "byte-order-mark",
        "line-separator",
        "paragraph-separator",
        "high-surrogate",
        "low-surrogate",
        "private-use",
    ],
)
def test_detects_control_format_separator_surrogate_and_private_use(character):
    assert contains_control_or_format_character("a" + character + "b") is True
    assert contains_control_or_format_character(character) is True


@pytest.mark.parametrize(
    "text",
    [
        "",
        "València",
        "Castell d'Aro, Platja d'Aro",
        "ñandú",
        "a" + chr(0xA0) + "b",
        "d" + chr(0x2019) + "aro",
        "☃",
        chr(0x1F600),
        "ayala/aiara",
    ],
    ids=[
        "empty",
        "accents",
        "commas-and-apostrophes",
        "enye",
        "no-break-space",
        "right-single-quote",
        "symbol",
        "emoji",
        "slash",
    ],
)
def test_ignores_visible_text_and_the_no_break_space(text):
    assert contains_control_or_format_character(text) is False
