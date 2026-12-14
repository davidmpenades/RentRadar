import unicodedata
from pathlib import Path

import pytest

from apps.users import display_name as rules
from apps.users.display_name import (
    Changed,
    Rejected,
    Unchanged,
    display_name_change,
    display_name_error,
    folded_display_name,
    normalize_display_name,
)

ACUTE = chr(0x0301)


def error_of(raw):
    result = display_name_change("", raw)
    return result.code if isinstance(result, Rejected) else None


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Ana", "Ana"),
        ("  Ana   López  ", "Ana López"),
        ("   ", ""),
        ("", ""),
        ("e" + ACUTE, "é"),
    ],
)
def test_normalization_composes_trims_and_collapses_plain_spaces(raw, expected):
    assert normalize_display_name(raw) == expected


@pytest.mark.parametrize("separator", ["\t", "\n", chr(0xA0), chr(0x2003), chr(0x3000)])
def test_only_the_plain_space_is_trimmed_so_other_spaces_are_rejected(separator):
    assert normalize_display_name(separator + "Ana") == separator + "Ana"
    assert error_of(separator + "Ana") == rules.CHARACTER_NOT_ALLOWED


@pytest.mark.parametrize(
    "valid",
    [
        "Ana",
        "Ana López",
        "Juan-Carlos",
        "J. Pérez",
        "mi_alias",
        "Pepe1990",
        "Ñandú Çatalà",
        "AB",
        "x" * 30,
        "ß ẞ ø ł đ ħ þ ð æ œ",
        "ñ ç ș ő İ",
        "1" * 29 + "a",
        "Propietarios",
        "Interesadoss",
    ],
)
def test_a_valid_alias_has_no_error(valid):
    assert error_of(valid) is None


def test_thirty_composed_letters_are_valid_and_thirty_one_are_too_long():
    thirty = ("e" + ACUTE) * 30
    assert display_name_change("", thirty) == Changed("é" * 30)
    assert error_of(("e" + ACUTE) * 31) == rules.TOO_LONG


def test_the_length_counts_code_points_after_composition():
    assert display_name_error("a" * 30) is None
    assert display_name_error("a" * 31) == rules.TOO_LONG
    assert display_name_error("a") == rules.TOO_SHORT


def test_an_empty_alias_is_not_an_error_and_removes_the_alias():
    assert display_name_change("Ana", "") == Changed("")
    assert display_name_change("Ana", "     ") == Changed("")
    assert display_name_change("", "     ") == Unchanged("")


@pytest.mark.parametrize(
    "raw", ["a@b.c", "@", "ana@example.com", "x" * 40 + "@example.com"]
)
def test_the_at_sign_has_its_own_reason_even_when_the_text_is_too_long(raw):
    assert error_of(raw) == rules.HAS_AT_SIGN


@pytest.mark.parametrize(
    "raw",
    [
        "Иван",
        "Iv" + chr(0x0430) + "n",
        "Ana" + chr(0x0294),
        chr(0xFB01) + "ne",
        chr(0xFF21) + "na",
        "q" + ACUTE,
        "Ana" + chr(0x0131),
        "Ana" + chr(0x017F),
        "Ana" + chr(0x202E),
        "Ana" + chr(0x200B),
        "Ana" + chr(0x200E),
        "Ana" + chr(0x2066),
        "Ana" + chr(0xFEFF),
        "Ana" + chr(0x3164),
        "Ana" + chr(0xA0),
        "An" + chr(0x2003) + "a",
        "An\ta",
        "An\na",
        "An" + chr(0) + "a",
        "An" + chr(0xE000) + "a",
        "An" + chr(0xD800) + "a",
        chr(0x663) + "ab",
        "ab²",
        "Ana" + chr(0x1F600),
        "Ana!",
        "Ana/López",
        chr(0x1D5BA) + "na",
        "Adm" + chr(0x0131) + "nistrador",
    ],
)
def test_characters_outside_the_latin_list_are_rejected(raw):
    assert error_of(raw) == rules.CHARACTER_NOT_ALLOWED


def test_a_lone_surrogate_is_rejected_before_normalizing_even_with_an_at_sign():
    assert error_of("a@" + chr(0xD800)) == rules.CHARACTER_NOT_ALLOWED


@pytest.mark.parametrize("raw", ["1234", "_.-", "12 34", "- -"])
def test_an_alias_needs_at_least_one_letter(raw):
    assert error_of(raw) == rules.NEEDS_LETTER


@pytest.mark.parametrize(
    "raw",
    [
        "Propietario",
        "PROPIETARIO",
        "Pro-pie.ta_rio",
        "Própietario",
        "Interesado",
        "Inte resado",
        "RentRadar fan",
        "r.e.n.t-radar",
        "Ádmin",
        "soporte técnico",
        "SOPORTE",
        "Mi admin",
    ],
)
def test_reserved_words_are_rejected_ignoring_case_accents_and_separators(raw):
    assert error_of(raw) == rules.RESERVED


def test_the_exact_words_only_block_the_exact_word():
    assert error_of("Propietarios") is None
    assert error_of("El propietario") is None
    assert error_of("Interesada") is None


def test_the_reason_is_the_first_rule_that_fails_in_order():
    assert error_of("a") == rules.TOO_SHORT
    assert error_of("Иван" * 10) == rules.TOO_LONG
    assert error_of("Иван@") == rules.HAS_AT_SIGN
    assert error_of("Иван") == rules.CHARACTER_NOT_ALLOWED
    assert error_of("12") == rules.NEEDS_LETTER


def test_the_extra_letters_each_have_a_fold():
    for char, folded in rules.EXTRA_LETTERS.items():
        assert folded_display_name(char) == folded
        assert rules.is_latin_letter(char)


def test_folding_drops_accents_case_and_separators():
    assert folded_display_name("Sópórte") == "soporte"
    assert folded_display_name("A.d-m_i n") == "admin"
    assert folded_display_name("İ") == "i"


def test_the_extras_have_no_canonical_decomposition():
    # Si Unicode los descompusiera, la lista cerrada sobraría o se contradiría
    for char in rules.EXTRA_LETTERS:
        assert unicodedata.normalize("NFD", char) == char
    assert unicodedata.normalize("NFD", chr(0x0131)) == chr(0x0131)
    assert unicodedata.normalize("NFD", chr(0x017F)) == chr(0x017F)
    assert unicodedata.normalize("NFD", "İ") == "I" + chr(0x0307)


def test_change_tells_apart_rejected_unchanged_and_changed():
    assert display_name_change("Ana", "  Ana ") == Unchanged("Ana")
    assert display_name_change("Ana", "Luis") == Changed("Luis")
    assert display_name_change("", "Luis") == Changed("Luis")
    assert display_name_change("Ana", "@") == Rejected(rules.HAS_AT_SIGN)


def test_the_stored_form_is_composed_and_never_the_folded_one():
    assert display_name_change("", "Ádmira") == Changed("Ádmira")
    assert display_name_change("", "Ana" + " " + "e" + ACUTE) == Changed("Ana é")


def test_the_rules_module_does_not_import_django():
    source = Path(rules.__file__).read_text(encoding="utf-8")
    assert "django" not in source
