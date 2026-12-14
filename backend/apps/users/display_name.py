import re
import unicodedata
from dataclasses import dataclass

DISPLAY_NAME_MIN = 2
DISPLAY_NAME_MAX = 30

HAS_AT_SIGN = "display_name_has_at_sign"
TOO_SHORT = "display_name_too_short"
TOO_LONG = "display_name_too_long"
CHARACTER_NOT_ALLOWED = "display_name_character_not_allowed"
NEEDS_LETTER = "display_name_needs_letter"
RESERVED = "display_name_reserved"

SEPARATORS = " -._"
ASCII_DIGITS = "0123456789"
ASCII_LETTERS = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"

# Letras latinas sin descomposición canónica en una base ASCII y su plegado
EXTRA_LETTERS = {
    "ß": "ss",
    "ẞ": "ss",
    "æ": "ae",
    "Æ": "ae",
    "ø": "o",
    "Ø": "o",
    "œ": "oe",
    "Œ": "oe",
    "ł": "l",
    "Ł": "l",
    "đ": "d",
    "Đ": "d",
    "ħ": "h",
    "Ħ": "h",
    "þ": "th",
    "Þ": "th",
    "ð": "d",
    "Ð": "d",
}

RESERVED_EXACT = frozenset({"propietario", "interesado"})
RESERVED_CONTAINED = ("rentradar", "admin", "soporte")

_RUNS_OF_SPACES = re.compile(" {2,}")


@dataclass(frozen=True)
class Rejected:
    code: str


@dataclass(frozen=True)
class Unchanged:
    value: str


@dataclass(frozen=True)
class Changed:
    value: str


def normalize_display_name(raw: str) -> str:
    # Solo el espacio ordinario se recorta y se colapsa: un tabulador o un espacio
    # de otra clase se queda y lo rechazan los caracteres permitidos
    composed = unicodedata.normalize("NFC", raw)
    return _RUNS_OF_SPACES.sub(" ", composed.strip(" "))


def is_latin_letter(char: str) -> bool:
    if char in EXTRA_LETTERS:
        return True
    decomposed = unicodedata.normalize("NFD", char)
    return decomposed[0] in ASCII_LETTERS and all(
        unicodedata.category(mark) == "Mn" for mark in decomposed[1:]
    )


def is_allowed(char: str) -> bool:
    return is_latin_letter(char) or char in ASCII_DIGITS or char in SEPARATORS


def folded_display_name(text: str) -> str:
    # Sin mayúsculas, acentos ni separadores: para comparar con las reservadas
    folded = []
    for char in text:
        if char in EXTRA_LETTERS:
            folded.append(EXTRA_LETTERS[char])
            continue
        base = unicodedata.normalize("NFD", char)
        folded.append(
            "".join(c for c in base if unicodedata.category(c) != "Mn").casefold()
        )
    return "".join(c for c in "".join(folded) if c not in SEPARATORS)


def _is_reserved(text: str) -> bool:
    folded = folded_display_name(text)
    return folded in RESERVED_EXACT or any(
        word in folded for word in RESERVED_CONTAINED
    )


def display_name_error(normalized: str) -> str | None:
    # El «@» va primero: así un correo largo recibe su motivo y no «demasiado largo»
    if normalized == "":
        return None
    if "@" in normalized:
        return HAS_AT_SIGN
    if len(normalized) < DISPLAY_NAME_MIN:
        return TOO_SHORT
    if len(normalized) > DISPLAY_NAME_MAX:
        return TOO_LONG
    if not all(is_allowed(char) for char in normalized):
        return CHARACTER_NOT_ALLOWED
    if not any(is_latin_letter(char) for char in normalized):
        return NEEDS_LETTER
    if _is_reserved(normalized):
        return RESERVED
    return None


def display_name_change(current: str, raw: str) -> Rejected | Unchanged | Changed:
    # Un sustituto suelto se rechaza antes de normalizar: la BD no lo acepta
    if any(unicodedata.category(char) == "Cs" for char in raw):
        return Rejected(CHARACTER_NOT_ALLOWED)
    normalized = normalize_display_name(raw)
    error = display_name_error(normalized)
    if error is not None:
        return Rejected(error)
    if normalized == current:
        return Unchanged(normalized)
    return Changed(normalized)
