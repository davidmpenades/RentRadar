import unicodedata

from apps.core.text import contains_lone_surrogate

MESSAGE_MAX_CODE_POINTS = 2000

# Marcas de dirección que cambian cómo se pinta el texto que las rodea
_DIRECTION_MARKS = frozenset(
    ["\u061c", "\u200e", "\u200f"]
    + [chr(code) for code in range(0x202A, 0x202F)]
    + [chr(code) for code in range(0x2066, 0x206A)]
)
# Rellenos que se pintan en blanco aunque no sean de formato ni de espacio
_BLANK_FILLERS = frozenset(["\u115f", "\u1160", "\u3164", "\uffa0", "\u2800"])
_BLANK_CATEGORIES = frozenset({"Zs", "Zl", "Zp", "Cf", "Mn", "Me"})


def _unify_line_endings(raw: str) -> str:
    return raw.replace("\r\n", "\n").replace("\r", "\n")


def normalize_message_text(raw: str) -> str:
    return _unify_line_endings(raw).strip()


def _is_forbidden(char: str) -> bool:
    if char in _DIRECTION_MARKS:
        return True
    # Controles C0, DEL y C1 salvo el salto de línea; incluye el nulo
    return unicodedata.category(char) == "Cc" and char != "\n"


def _is_visible(char: str) -> bool:
    if char == "\n" or char in _BLANK_FILLERS:
        return False
    return unicodedata.category(char) not in _BLANK_CATEGORIES


def message_text_error(raw: str) -> str | None:
    unified = _unify_line_endings(raw)
    # Antes de recortar: un tabulador o un nulo en los extremos tampoco vale
    if contains_lone_surrogate(unified) or any(map(_is_forbidden, unified)):
        return "text_forbidden_character"
    text = unified.strip()
    if not text:
        return "text_empty"
    if not any(map(_is_visible, text)):
        return "text_invisible"
    if len(text) > MESSAGE_MAX_CODE_POINTS:
        return "text_too_long"
    return None
