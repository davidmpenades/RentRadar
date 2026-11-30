import math
import re
import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal

from apps.photos.errors import PhotoInputError

UPLOADS_PER_WINDOW = 30
UPLOAD_WINDOW = timedelta(hours=1)

LARGE_MAX_SIZE = (1600, 1200)
THUMB_SIZE = (400, 300)
# El recorte vertical mínimo es el mismo con los ejes cambiados
MIN_HORIZONTAL_CROP = (400, 300)
PREVIEW_SIZES = (1024, 2048)
DEFAULT_PREVIEW_SIZE = 1024

CropShape = Literal["horizontal", "vertical"]


@dataclass(frozen=True)
class WindowDecision:
    window_start: datetime
    count: int
    # None si la subida se cuenta; si no, segundos hasta que acabe la ventana
    wait_seconds: int | None


def window_decision(
    window_start: datetime, count: int, now: datetime
) -> WindowDecision:
    window_end = window_start + UPLOAD_WINDOW
    if now >= window_end:
        return WindowDecision(now, 1, None)
    if count >= UPLOADS_PER_WINDOW:
        remaining = (window_end - now).total_seconds()
        return WindowDecision(window_start, count, max(1, math.ceil(remaining)))
    return WindowDecision(window_start, count + 1, None)


_PUBLIC_ID = re.compile(r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}")


def parse_public_id(value: str) -> uuid.UUID | None:
    # Solo la forma canónica: uuid.UUID aceptaría llaves, mayúsculas o sin guiones
    if _PUBLIC_ID.fullmatch(value) is None:
        return None
    return uuid.UUID(value)


@dataclass(frozen=True)
class CropBox:
    left: int
    top: int
    width: int
    height: int


_CROP_FIELDS = ("crop_left", "crop_top", "crop_width", "crop_height")
_CROP_INTEGER = re.compile(r"-?[0-9]{1,6}")


def parse_crop_fields(raw: Mapping[str, str | None]) -> CropBox:
    left, top, width, height = (_crop_number(raw, field) for field in _CROP_FIELDS)
    return CropBox(left, top, width, height)


def _crop_number(raw: Mapping[str, str | None], field: str) -> int:
    text = raw.get(field)
    if text is None:
        raise PhotoInputError(field, "crop_required")
    if _CROP_INTEGER.fullmatch(text) is None:
        raise PhotoInputError(field, "crop_not_integer")
    number = int(text)
    if number < 0:
        raise PhotoInputError(field, "crop_negative")
    return number


def check_crop(crop: CropBox, image_size: tuple[int, int]) -> CropShape:
    image_width, image_height = image_size
    fits = (
        crop.left >= 0
        and crop.top >= 0
        and crop.left + crop.width <= image_width
        and crop.top + crop.height <= image_height
    )
    if not fits:
        raise PhotoInputError("crop", "crop_outside_image")
    shape = _crop_shape(crop)
    if shape is None:
        raise PhotoInputError("crop", "crop_aspect_invalid")
    minimum_width, minimum_height = MIN_HORIZONTAL_CROP
    if shape == "vertical":
        minimum_width, minimum_height = minimum_height, minimum_width
    if crop.width < minimum_width or crop.height < minimum_height:
        raise PhotoInputError("crop", "crop_too_small")
    return shape


def _crop_shape(crop: CropBox) -> CropShape | None:
    # 4:3 o 3:4 con un píxel de tolerancia, sin dividir
    if abs(3 * crop.width - 4 * crop.height) <= 3:
        return "horizontal"
    if abs(3 * crop.height - 4 * crop.width) <= 3:
        return "vertical"
    return None


def canvas_size(crop: CropBox, shape: CropShape) -> tuple[int, int]:
    if shape == "horizontal":
        return crop.width, crop.height
    # Cuatro tercios de la altura, redondeados hacia arriba en la mitad
    return (8 * crop.height + 3) // 6, crop.height


def large_size(canvas: tuple[int, int]) -> tuple[int, int]:
    # Un lienzo mayor es 4:3 salvo el redondeo, así que se lleva al tamaño exacto
    if max(canvas) <= max(LARGE_MAX_SIZE):
        return canvas
    return LARGE_MAX_SIZE


_ORIENTATION_TAG = 0x0112
_EXIF_SHORT = 3
_EXIF_BYTE_ORDERS = {b"II*\x00": "little", b"MM\x00*": "big"}
_ENTRY_SIZE = 12


def orientation_from_exif(raw: bytes) -> int:
    # Ante cualquier duda, 1: la imagen se queda como está
    order = _EXIF_BYTE_ORDERS.get(raw[:4])
    if order is None or len(raw) < 8:
        return 1
    directory = int.from_bytes(raw[4:8], order)
    if directory < 8 or directory + 2 > len(raw):
        return 1
    entries = int.from_bytes(raw[directory : directory + 2], order)
    first = directory + 2
    end = first + entries * _ENTRY_SIZE
    if end > len(raw):
        return 1
    starts = [
        start
        for start in range(first, end, _ENTRY_SIZE)
        if int.from_bytes(raw[start : start + 2], order) == _ORIENTATION_TAG
    ]
    if len(starts) != 1:
        return 1
    (start,) = starts
    kind = int.from_bytes(raw[start + 2 : start + 4], order)
    count = int.from_bytes(raw[start + 4 : start + 8], order)
    if kind != _EXIF_SHORT or count != 1:
        return 1
    value = int.from_bytes(raw[start + 8 : start + 10], order)
    return value if 1 <= value <= 8 else 1


# Nombres de Image.Transpose, la misma tabla que ImageOps.exif_transpose
_TRANSPOSITIONS = {
    1: None,
    2: "FLIP_LEFT_RIGHT",
    3: "ROTATE_180",
    4: "FLIP_TOP_BOTTOM",
    5: "TRANSPOSE",
    6: "ROTATE_270",
    7: "TRANSVERSE",
    8: "ROTATE_90",
}


def _check_orientation(orientation: int) -> None:
    if orientation not in _TRANSPOSITIONS:
        raise ValueError("orientation outside 1 to 8")


def transpose_name(orientation: int) -> str | None:
    _check_orientation(orientation)
    return _TRANSPOSITIONS[orientation]


def oriented_size(size: tuple[int, int], orientation: int) -> tuple[int, int]:
    _check_orientation(orientation)
    width, height = size
    return (height, width) if orientation >= 5 else (width, height)


def source_box(
    crop: CropBox, orientation: int, source_size: tuple[int, int]
) -> CropBox:
    # Pasa un rectángulo de la imagen orientada al fichero original
    _check_orientation(orientation)
    source_width, source_height = source_size
    right = crop.left + crop.width
    bottom = crop.top + crop.height
    width, height = crop.width, crop.height
    match orientation:
        case 1:
            return crop
        case 2:
            return CropBox(source_width - right, crop.top, width, height)
        case 3:
            return CropBox(source_width - right, source_height - bottom, width, height)
        case 4:
            return CropBox(crop.left, source_height - bottom, width, height)
        case 5:
            return CropBox(crop.top, crop.left, height, width)
        case 6:
            return CropBox(crop.top, source_height - right, height, width)
        case 7:
            return CropBox(source_width - bottom, source_height - right, height, width)
        case _:
            return CropBox(source_width - bottom, crop.left, height, width)


def parse_preview_size(values: Sequence[str]) -> int:
    # Una lista y no un texto: un parámetro repetido tiene que verse
    if not values:
        return DEFAULT_PREVIEW_SIZE
    allowed = [str(size) for size in PREVIEW_SIZES]
    if len(values) > 1 or values[0] not in allowed:
        raise PhotoInputError("size", "size_invalid")
    return int(values[0])
