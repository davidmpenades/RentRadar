import io
from dataclasses import dataclass

from PIL import Image, ImageCms

from apps.photos.errors import PhotoInputError
from apps.photos.rules import (
    THUMB_SIZE,
    CropBox,
    CropShape,
    canvas_size,
    check_declared_size,
    check_heif_container,
    large_size,
    orientation_from_exif,
    oriented_size,
    png_exif,
    source_box,
    transpose_name,
)

ALLOWED_FORMATS = ["JPEG", "PNG", "WEBP", "GIF", "HEIF", "BMP", "TIFF"]
# Los formatos que el navegador no muestra y tienen vista previa
PREVIEW_FORMATS = ("HEIF", "BMP", "TIFF")
WHITE = (255, 255, 255)
EXIF_PREFIX = b"Exif\x00\x00"
ALPHA_MODES = ("RGBA", "LA", "PA", "RGBa", "La")
SIXTEEN_BIT_MODES = ("I;16", "I;16L", "I;16B", "I;16N", "I")
LARGE_QUALITY = 80
THUMBNAIL_QUALITY = 75
PREVIEW_QUALITY = 85


@dataclass
class IdentifiedImage:
    # Abierta pero sin descodificar los píxeles
    image: Image.Image
    format: str
    size: tuple[int, int]
    orientation: int
    oriented_size: tuple[int, int]


@dataclass(frozen=True)
class RenderedPhoto:
    large: bytes
    thumbnail: bytes
    # Tamaño de la versión grande
    width: int
    height: int


def identify(data: bytes, *, formats: tuple[str, ...] | None = None) -> IdentifiedImage:
    image, code = _open(data)
    if image is None and code == "image_too_large" and formats is not None:
        image, code = _reopen_with(data, formats)
    if image is None:
        raise PhotoInputError("file", code)
    name = "JPEG" if image.format == "MPO" else image.format
    # El formato manda sobre el tamaño declarado
    if formats is not None and name not in formats:
        raise PhotoInputError("file", "file_preview_unsupported")
    if name == "HEIF":
        check_heif_container(data)
    check_declared_size(image.size)
    orientation = _orientation(image, name, data)
    return IdentifiedImage(
        image=image,
        format=name,
        size=image.size,
        orientation=orientation,
        oriented_size=oriented_size(image.size, orientation),
    )


def _reopen_with(data: bytes, formats: tuple[str, ...]):
    # Pillow rechaza una bomba antes de decir qué formato es. Con solo los formatos de
    # la operación, otra bomba es un formato admitido y un fichero que no se reconoce,
    # uno que no lo es
    image, code = _open(data, list(formats))
    if code == "file_format_unsupported":
        code = "file_preview_unsupported"
    return image, code


def _open(data: bytes, formats: list[str] = ALLOWED_FORMATS):
    # Los errores se lanzan fuera del except: no arrastran nada del descodificador
    try:
        return Image.open(io.BytesIO(data), formats=formats), None
    except MemoryError:
        raise
    except Image.DecompressionBombError:
        return None, "image_too_large"
    except Exception:
        return None, "file_format_unsupported"


def _orientation(image: Image.Image, name: str, data: bytes) -> int:
    # En HEIF manda el contenedor; el TIFF lo endereza Pillow al descodificar
    if name not in ("JPEG", "PNG", "WEBP"):
        return 1
    raw = png_exif(data) if name == "PNG" else image.info.get("exif")
    if not raw:
        return 1
    if raw.startswith(EXIF_PREFIX):
        raw = raw[len(EXIF_PREFIX) :]
    return orientation_from_exif(raw)


def render_photo(
    identified: IdentifiedImage, crop: CropBox, shape: CropShape
) -> RenderedPhoto:
    image = identified.image
    _decode(image, identified.size)
    profile = image.info.get("icc_profile")
    region = source_box(crop, identified.orientation, identified.size)
    cut = image.crop(
        (
            region.left,
            region.top,
            region.left + region.width,
            region.top + region.height,
        )
    )
    image.close()
    name = transpose_name(identified.orientation)
    if name is not None:
        cut = cut.transpose(Image.Transpose[name])
    canvas = _on_canvas(_flatten_to_srgb(cut, profile), crop, shape)
    large = canvas
    target = large_size(canvas.size)
    if target != canvas.size:
        large = canvas.resize(target, Image.Resampling.LANCZOS, reducing_gap=3.0)
    thumbnail = large
    if large.size != THUMB_SIZE:
        thumbnail = large.resize(THUMB_SIZE, Image.Resampling.LANCZOS)
    return RenderedPhoto(
        large=_webp(large, LARGE_QUALITY),
        thumbnail=_webp(thumbnail, THUMBNAIL_QUALITY),
        width=large.width,
        height=large.height,
    )


def render_preview(identified: IdentifiedImage, long_side: int) -> bytes:
    # HEIF, BMP y TIFF llegan con orientación 1: no hay nada que girar
    image = identified.image
    _decode(image, identified.size)
    flat = _flatten_to_srgb(image, image.info.get("icc_profile"))
    image.close()
    target = _reduced(flat.size, long_side)
    if target != flat.size:
        flat = flat.resize(target, Image.Resampling.LANCZOS, reducing_gap=3.0)
    return _jpeg(flat)


def _reduced(size: tuple[int, int], long_side: int) -> tuple[int, int]:
    # Sin agrandar: una imagen que ya cabe se queda como está
    width, height = size
    if max(width, height) <= long_side:
        return size
    scale = long_side / max(width, height)
    return max(1, round(width * scale)), max(1, round(height * scale))


def _decode(image: Image.Image, declared: tuple[int, int]) -> None:
    failed = False
    try:
        image.load()
    except MemoryError:
        raise
    except Exception:
        failed = True
    if failed:
        raise PhotoInputError("file", "file_corrupt")
    if image.size != declared:
        check_declared_size(image.size)
        raise PhotoInputError("file", "file_corrupt")


def _flatten_to_srgb(image: Image.Image, profile: bytes | None) -> Image.Image:
    if image.mode == "CMYK":
        return _srgb_from_profile(image, profile) or image.convert("RGB")
    if image.mode in SIXTEEN_BIT_MODES:
        image = image.convert("I").point(lambda value: value * (1 / 256)).convert("L")
    alpha = None
    if image.mode in ALPHA_MODES or "transparency" in image.info:
        rgba = image.convert("RGBA")
        alpha = rgba.getchannel("A")
        rgb = rgba.convert("RGB")
    else:
        rgb = image.convert("RGB")
    rgb = _srgb_from_profile(rgb, profile) or rgb
    if alpha is None:
        return rgb
    return Image.composite(rgb, Image.new("RGB", rgb.size, WHITE), alpha)


def _srgb_from_profile(image: Image.Image, profile: bytes | None):
    # Un perfil ilegible o inaplicable se trata como sRGB, como hacen los navegadores
    if not profile:
        return None
    try:
        source = ImageCms.ImageCmsProfile(io.BytesIO(profile))
        return ImageCms.profileToProfile(
            image, source, ImageCms.createProfile("sRGB"), outputMode="RGB"
        )
    except (OSError, ImageCms.PyCMSError, ValueError, TypeError):
        return None


def _on_canvas(image: Image.Image, crop: CropBox, shape: CropShape) -> Image.Image:
    size = canvas_size(crop, shape)
    if size == image.size:
        return image
    canvas = Image.new("RGB", size, WHITE)
    canvas.paste(image, ((size[0] - image.width) // 2, 0))
    return canvas


def _jpeg(image: Image.Image) -> bytes:
    # Una imagen nueva, sin info: ni exif ni perfil ni comentarios del original
    clean = Image.frombytes("RGB", image.size, image.tobytes())
    buffer = io.BytesIO()
    clean.save(
        buffer,
        "JPEG",
        quality=PREVIEW_QUALITY,
        subsampling="4:2:0",
        progressive=False,
        optimize=False,
    )
    return buffer.getvalue()


def _webp(image: Image.Image, quality: int) -> bytes:
    # Una imagen nueva, sin info: nada del original llega al guardar
    clean = Image.frombytes("RGB", image.size, image.tobytes())
    buffer = io.BytesIO()
    clean.save(
        buffer, "WEBP", quality=quality, method=4, exif=b"", xmp=b"", icc_profile=None
    )
    return buffer.getvalue()
