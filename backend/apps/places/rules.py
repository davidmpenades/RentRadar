import unicodedata
from dataclasses import dataclass

from apps.assets.folding import fold_for_search
from apps.core.text import contains_control_or_format_character

REQUIRED = "required"
REPEATED = "repeated"
EMPTY = "empty"
TOO_SHORT = "too_short"
TOO_LONG = "too_long"
CONTROL_CHAR = "control_char"

MIN_TEXT_LENGTH = 2
MAX_TEXT_LENGTH = 64
MAX_SUGGESTIONS = 8
MIN_FILE_ROWS = 8000
MAX_NAME_LENGTH = 100
MAX_PROVINCE_LENGTH = 50

# El espacio duro no está: no separa palabras
WORD_SEPARATORS = " -/,'\N{RIGHT SINGLE QUOTATION MARK}"
PART_SEPARATORS = ("/", ", ")
_SEPARATORS_TO_SPACE = str.maketrans(dict.fromkeys(WORD_SEPARATORS, " "))

# Dos rectángulos, con el borde dentro: Canarias y el resto
CANARIAS = (-19, -13, 27, 30)
REST_OF_SPAIN = (-10, 5, 35, 44)

ATTRIBUTION = "Obra derivada de NGMEP CC-BY 4.0 ign.es"


@dataclass(frozen=True, slots=True)
class SearchText:
    # Vacío si el texto eran solo separadores: se responde con una lista vacía
    text: str


@dataclass(frozen=True, slots=True)
class PlaceTextError:
    code: str


def normalize_for_search(text: str) -> str:
    folded = fold_for_search(unicodedata.normalize("NFC", text))
    words = folded.translate(_SEPARATORS_TO_SPACE).split(" ")
    # Los trozos vacíos salen al colapsar los espacios y recortar los extremos
    return " ".join(word for word in words if word)


def _parts_of(name: str) -> list[str]:
    parts = [name]
    for separator in PART_SEPARATORS:
        parts = [piece for part in parts for piece in part.split(separator)]
    return parts


def searchable_forms(name: str) -> list[str]:
    candidates = [name, *_parts_of(name)]
    return list(dict.fromkeys(normalize_for_search(item) for item in candidates))


def search_text_of(name: str) -> str:
    # El texto del lugar nunca lleva «\n» (es Cc y se rechaza): delimita las formas
    return "\n" + "\n".join(searchable_forms(name)) + "\n"


def folded_name(name: str) -> str:
    return fold_for_search(unicodedata.normalize("NFC", name))


def _text_error(text: str) -> str | None:
    if not text:
        return EMPTY
    if len(text) < MIN_TEXT_LENGTH:
        return TOO_SHORT
    if len(text) > MAX_TEXT_LENGTH:
        return TOO_LONG
    if contains_control_or_format_character(text):
        return CONTROL_CHAR
    return None


def parse_place_text(values: list[str] | None) -> SearchText | PlaceTextError:
    if not values:
        return PlaceTextError(REQUIRED)
    if len(values) > 1:
        return PlaceTextError(REPEATED)
    text = unicodedata.normalize("NFC", values[0]).strip()
    if code := _text_error(text):
        return PlaceTextError(code)
    return SearchText(normalize_for_search(text))


def _inside(rectangle: tuple[int, int, int, int], longitude, latitude) -> bool:
    west, east, south, north = rectangle
    return west <= longitude <= east and south <= latitude <= north


def is_inside_spain(longitude: float, latitude: float) -> bool:
    return _inside(CANARIAS, longitude, latitude) or _inside(
        REST_OF_SPAIN, longitude, latitude
    )
