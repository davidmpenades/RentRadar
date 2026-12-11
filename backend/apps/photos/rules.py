import math
import re
import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal

from apps.photos.errors import PhotoInputError

MAX_PHOTOS_PER_ASSET = 10
UPLOADS_PER_WINDOW = 30
UPLOAD_WINDOW = timedelta(hours=1)

LARGE_MAX_SIZE = (1600, 1200)
THUMB_SIZE = (400, 300)
# El recorte vertical mínimo es el mismo con los ejes cambiados
MIN_HORIZONTAL_CROP = (400, 300)
PREVIEW_SIZES = (1024, 2048)
DEFAULT_PREVIEW_SIZE = 1024

MAX_PIXELS = 40_000_000
MAX_LONG_SIDE = 10_000
MAX_HEIF_BOXES = 10_000
MAX_PNG_CHUNKS = 10_000
_AVIF_BRANDS = frozenset({"avif", "avis"})
_DERIVED_ITEMS = (b"grid", b"iovl")
# De la carga útil de un grid o un iovl solo hace falta el principio, hasta el lienzo
_DERIVED_HEAD = 32
_PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"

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


def whole_image_crop(oriented_size: tuple[int, int]) -> CropBox:
    # El mayor 4:3 (u 3:4 en una vertical) centrado: la foto entera salvo los bordes
    width, height = oriented_size
    if width >= height:
        crop_height = min(height, width * 3 // 4)
        crop_width = crop_height * 4 // 3
    else:
        crop_width = min(width, height * 3 // 4)
        crop_height = crop_width * 4 // 3
    return CropBox(
        (width - crop_width) // 2, (height - crop_height) // 2, crop_width, crop_height
    )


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


def png_exif(data: bytes) -> bytes | None:
    # Pillow no enseña un eXIf que va tras los datos hasta descodificar; se busca a mano
    if data[:8] != _PNG_SIGNATURE:
        return None
    position = 8
    for _ in range(MAX_PNG_CHUNKS):
        body = position + 8
        if body > len(data):
            return None
        size = int.from_bytes(data[position : position + 4], "big")
        kind = data[position + 4 : body]
        if body + size > len(data):
            return None
        if kind == b"eXIf":
            return data[body : body + size]
        if kind == b"IEND":
            return None
        position = body + size + 4
    return None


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


# Las dos versiones que se guardan y que la ruta pública puede pedir
PHOTO_SIZES = ("large", "thumb")


def parse_photo_size(value: str) -> str | None:
    return value if value in PHOTO_SIZES else None


def check_declared_size(size: tuple[int, int]) -> None:
    width, height = size
    if width * height > MAX_PIXELS or max(width, height) > MAX_LONG_SIDE:
        raise PhotoInputError("file", "image_too_large")


@dataclass(frozen=True)
class HeifLayout:
    # Marca principal y marcas compatibles de ftyp
    brands: tuple[str, ...]
    # Ancho y alto de cada caja ispe: lo que de verdad hay que descodificar
    extents: tuple[tuple[int, int], ...]
    # Lienzo de cada ítem grid o iovl, leído de su carga útil
    canvases: tuple[tuple[int, int], ...] = ()


def _unreadable() -> PhotoInputError:
    return PhotoInputError("file", "file_format_unsupported")


def _boxes(data: bytes, start: int, end: int, seen: list[int]):
    # Cajas de un contenedor, como (tipo, inicio del cuerpo, fin); cuenta todas
    position = start
    while position < end:
        seen[0] += 1
        if seen[0] > MAX_HEIF_BOXES or end - position < 8:
            raise _unreadable()
        size = int.from_bytes(data[position : position + 4], "big")
        kind = bytes(data[position + 4 : position + 8])
        header = 8
        if size == 1:
            if end - position < 16:
                raise _unreadable()
            size = int.from_bytes(data[position + 8 : position + 16], "big")
            header = 16
        elif size == 0:
            size = end - position
        if size < header or position + size > end:
            raise _unreadable()
        yield kind, position + header, position + size
        position += size


def _brands(body: bytes) -> tuple[str, ...]:
    if len(body) < 8:
        raise _unreadable()
    major = body[:4]
    compatible = [body[at : at + 4] for at in range(8, len(body) - 3, 4)]
    return tuple(brand.decode("latin-1") for brand in (major, *compatible))


def _ispe_extents(data: bytes, start: int, end: int, seen: list[int]):
    # Solo iprp e ipco: es donde viven las ispe
    for inner, inner_body, inner_stop in _boxes(data, start, end, seen):
        if inner != b"ipco":
            continue
        for prop, prop_body, prop_stop in _boxes(data, inner_body, inner_stop, seen):
            if prop != b"ispe":
                continue
            if prop_stop - prop_body < 12:
                raise _unreadable()
            yield (
                int.from_bytes(data[prop_body + 4 : prop_body + 8], "big"),
                int.from_bytes(data[prop_body + 8 : prop_body + 12], "big"),
            )


def _number(data: bytes, at: int, size: int) -> int:
    return int.from_bytes(data[at : at + size], "big")


def _item_types(data: bytes, start: int, end: int, seen: list[int]) -> dict[int, bytes]:
    # Tipo de cada ítem de iinf: grid, iovl, hvc1...
    if end - start < 4:
        raise _unreadable()
    count_size = 2 if data[start] == 0 else 4
    types: dict[int, bytes] = {}
    for kind, body, stop in _boxes(data, start + 4 + count_size, end, seen):
        if kind != b"infe":
            continue
        if stop - body < 4:
            raise _unreadable()
        version = data[body]
        if version < 2:
            continue
        id_size = 2 if version == 2 else 4
        at = body + 4
        if stop - at < id_size + 2 + 4:
            raise _unreadable()
        item = _number(data, at, id_size)
        if item in types:
            raise _unreadable()
        types[item] = bytes(data[at + id_size + 2 : at + id_size + 6])
    return types


def _item_locations(
    data: bytes, start: int, end: int, seen: list[int]
) -> dict[int, tuple[int, int, int, int]]:
    # Método de construcción, desplazamiento base y primera extensión de cada ítem
    if end - start < 8:
        raise _unreadable()
    version = data[start]
    if version > 2:
        raise _unreadable()
    offset_size, length_size = data[start + 4] >> 4, data[start + 4] & 15
    base_size = data[start + 5] >> 4
    index_size = data[start + 5] & 15 if version else 0
    if {offset_size, length_size, base_size, index_size} - {0, 4, 8}:
        raise _unreadable()
    id_size = 2 if version < 2 else 4
    at = start + 6
    if end - at < id_size:
        raise _unreadable()
    count = _number(data, at, id_size)
    at += id_size
    locations: dict[int, tuple[int, int, int, int]] = {}
    for _ in range(count):
        seen[0] += 1
        fixed = id_size + (2 if version else 0) + 2 + base_size + 2
        if seen[0] > MAX_HEIF_BOXES or end - at < fixed:
            raise _unreadable()
        item = _number(data, at, id_size)
        at += id_size
        method = 0
        if version:
            method = _number(data, at, 2) & 15
            at += 2
        # Se salta la referencia de datos
        at += 2
        base = _number(data, at, base_size)
        at += base_size
        extents = _number(data, at, 2)
        at += 2
        per_extent = index_size + offset_size + length_size
        if end - at < extents * per_extent:
            raise _unreadable()
        first = (0, 0) if extents else None
        if extents and per_extent:
            first = (
                _number(data, at + index_size, offset_size),
                _number(data, at + index_size + offset_size, length_size),
            )
        at += extents * per_extent
        if item in locations:
            raise _unreadable()
        if first is not None:
            locations[item] = (method, base, *first)
    return locations


def _derived_canvas(
    data: bytes,
    kind: bytes,
    location: tuple[int, int, int, int] | None,
    idat: tuple[int, int] | None,
) -> tuple[int, int]:
    # El lienzo de un grid o un iovl está en su carga útil, no en su ispe
    if location is None:
        raise _unreadable()
    method, base, offset, length = location
    if method == 0:
        container = (0, len(data))
    elif method == 1 and idat is not None:
        container = idat
    else:
        raise _unreadable()
    first = container[0] + base + offset
    if length == 0 or first + length > container[1]:
        raise _unreadable()
    payload = data[first : first + min(length, _DERIVED_HEAD)]
    # Versión y banderas; después, filas y columnas (grid) o color de relleno (iovl)
    skip = 4 if kind == b"grid" else 10
    if len(payload) < 2 or payload[0] != 0:
        raise _unreadable()
    size = 4 if payload[1] & 1 else 2
    if len(payload) < skip + 2 * size:
        raise _unreadable()
    return (
        _number(payload, skip, size),
        _number(payload, skip + size, size),
    )


def _meta_contents(data: bytes, start: int, end: int, seen: list[int]):
    # Solo iprp, iinf, iloc e idat: las ispe y los lienzos de los ítems derivados
    if end - start < 4:
        raise _unreadable()
    extents: list[tuple[int, int]] = []
    found: dict[bytes, tuple[int, int]] = {}
    for kind, body, stop in _boxes(data, start + 4, end, seen):
        if kind == b"iprp":
            extents.extend(_ispe_extents(data, body, stop, seen))
        elif kind in (b"iinf", b"iloc", b"idat"):
            if kind in found:
                raise _unreadable()
            found[kind] = (body, stop)
    types = _item_types(data, *found[b"iinf"], seen) if b"iinf" in found else {}
    locations = _item_locations(data, *found[b"iloc"], seen) if b"iloc" in found else {}
    canvases = [
        _derived_canvas(data, kind, locations.get(item), found.get(b"idat"))
        for item, kind in types.items()
        if kind in _DERIVED_ITEMS
    ]
    return extents, canvases


def read_heif_layout(data: bytes) -> HeifLayout:
    seen = [0]
    brands = None
    extents: list[tuple[int, int]] = []
    canvases: list[tuple[int, int]] = []
    for kind, body, end in _boxes(data, 0, len(data), seen):
        if brands is None:
            if kind != b"ftyp":
                raise _unreadable()
            brands = _brands(data[body:end])
        elif kind == b"meta":
            found, derived = _meta_contents(data, body, end, seen)
            extents.extend(found)
            canvases.extend(derived)
    if brands is None or not extents:
        raise _unreadable()
    return HeifLayout(brands, tuple(extents), tuple(canvases))


def check_heif_container(data: bytes) -> None:
    # Pillow informa el tamaño recortado por clap; se descodifica el de ispe, y el
    # de un grid o un iovl es el de su lienzo
    layout = read_heif_layout(data)
    if _AVIF_BRANDS & set(layout.brands):
        raise _unreadable()
    for size in (*layout.extents, *layout.canvases):
        check_declared_size(size)
