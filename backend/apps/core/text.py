import unicodedata

from django.core.exceptions import ValidationError


def contains_control_character(text: str) -> bool:
    return any(unicodedata.category(char) == "Cc" for char in text)


# Control, formato invisible, separadores de línea y párrafo, sustitutos y uso privado
CONTROL_OR_FORMAT_CATEGORIES = frozenset({"Cc", "Cf", "Zl", "Zp", "Cs", "Co"})


def contains_control_or_format_character(text: str) -> bool:
    return any(
        unicodedata.category(char) in CONTROL_OR_FORMAT_CATEGORIES for char in text
    )


def contains_lone_surrogate(text: str) -> bool:
    return any(unicodedata.category(char) == "Cs" for char in text)


def reject_control_characters(value: str) -> None:
    # Sin params: el valor recibido no debe viajar en el error
    if contains_control_character(value):
        raise ValidationError("control_char", code="control_char")
