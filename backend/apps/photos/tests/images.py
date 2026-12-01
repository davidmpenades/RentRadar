"""Imágenes y contenedores armados a mano para los tests de plataforma de Pillow."""

import io
import struct
import zlib

from PIL import Image

CLEAR_CODE = 4
END_CODE = 5
D50_WHITE = (0.9642, 1.0, 0.8249)


def encode(image, image_format, **options):
    buffer = io.BytesIO()
    image.save(buffer, format=image_format, **options)
    return buffer.getvalue()


def png_declaring(width, height):
    # Cabecera y un fragmento de datos: a Pillow le basta para leer el tamaño
    def chunk(kind, data):
        checksum = zlib.crc32(kind + data)
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", checksum)

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", b"\x00")


def bmp_declaring(width, height):
    # Cabecera de 54 bytes y ningún píxel: a Pillow le basta para leer el tamaño
    info = struct.pack("<IiiHHIIiiII", 40, width, height, 1, 24, 0, 0, 2835, 2835, 0, 0)
    return b"BM" + struct.pack("<IHHI", 54, 0, 0, 54) + info


def gif_with_frame(screen, frame, offset=(0, 0)):
    data = _lzw_of_zeros(frame[0] * frame[1])
    blocks = b"".join(
        bytes([len(data[start : start + 255])]) + data[start : start + 255]
        for start in range(0, len(data), 255)
    )
    return (
        b"GIF89a"
        + struct.pack("<HHBBB", *screen, 0x80, 0, 0)
        + bytes([0, 0, 0, 255, 255, 255])
        + b","
        + struct.pack("<HHHHB", *offset, *frame, 0)
        + bytes([2])
        + blocks
        + b"\x00;"
    )


def _lzw_of_zeros(pixel_count):
    # Un código de borrado cada dos píxeles mantiene todos los códigos en 3 bits
    codes = []
    while pixel_count > 0:
        take = min(2, pixel_count)
        codes += [CLEAR_CODE, *[0] * take]
        pixel_count -= take
    codes.append(END_CODE)
    packed, pending, pending_bits = bytearray(), 0, 0
    for code in codes:
        pending |= code << pending_bits
        pending_bits += 3
        while pending_bits >= 8:
            packed.append(pending & 0xFF)
            pending >>= 8
            pending_bits -= 8
    if pending_bits:
        packed.append(pending)
    return bytes(packed)


def riff_chunks(data):
    chunks, position = [], 12
    while position + 8 <= len(data):
        size = struct.unpack("<I", data[position + 4 : position + 8])[0]
        chunks.append(data[position : position + 4].decode("ascii"))
        position += 8 + size + (size & 1)
    return chunks


def jpeg_markers(data):
    markers, position = [], 2
    while position + 4 <= len(data) and data[position] == 0xFF:
        marker = data[position + 1]
        markers.append(marker)
        if marker == 0xDA:
            break
        position += 2 + struct.unpack(">H", data[position + 2 : position + 4])[0]
    return markers


def matrix_profile(red, green, blue, gamma):
    """Perfil ICC v2 de matriz y curva simple, con columnas XYZ ya adaptadas a D50."""

    def fixed(value):
        return struct.pack(">i", round(value * 65536))

    def xyz(values):
        return b"XYZ \0\0\0\0" + b"".join(fixed(value) for value in values)

    def curve():
        return b"curv\0\0\0\0" + struct.pack(">IH", 1, round(gamma * 256)) + b"\0\0"

    def text(content):
        return b"text\0\0\0\0" + content + b"\0"

    def description(content):
        ascii_text = content + b"\0"
        return (
            b"desc\0\0\0\0"
            + struct.pack(">I", len(ascii_text))
            + ascii_text
            + struct.pack(">IIHB", 0, 0, 0, 0)
            + b"\0" * 67
        )

    tags = [
        (b"desc", description(b"test")),
        (b"cprt", text(b"test")),
        (b"wtpt", xyz(D50_WHITE)),
        (b"rXYZ", xyz(red)),
        (b"gXYZ", xyz(green)),
        (b"bXYZ", xyz(blue)),
        (b"rTRC", curve()),
        (b"gTRC", curve()),
        (b"bTRC", curve()),
    ]
    table, body = struct.pack(">I", len(tags)), b""
    body_start = 128 + 4 + 12 * len(tags)
    for signature, data in tags:
        table += signature + struct.pack(">II", body_start + len(body), len(data))
        body += data + b"\0" * (-len(data) % 4)
    size = body_start + len(body)
    header = (
        struct.pack(">I4sI4s4s4s", size, b"", 0x02400000, b"mntr", b"RGB ", b"XYZ ")
        + struct.pack(">6H", 2026, 1, 1, 0, 0, 0)
        + b"acsp"
        + b"\0" * 28
        + b"".join(fixed(value) for value in D50_WHITE)
        + b"\0" * 48
    )
    assert len(header) == 128
    return header + table + body


# --- Imágenes de cuadrantes y orientación

# Arriba a la izquierda, arriba a la derecha, abajo a la izquierda y abajo a la derecha
COLORS = ((230, 30, 30), (30, 200, 30), (30, 30, 230), (240, 220, 30))
EXIF_ORIENTATION = 0x0112
# Lo que hay que hacer al original para que, al aplicar la orientación, salga derecho
UNDO_ORIENTATION = {
    1: None,
    2: Image.Transpose.FLIP_LEFT_RIGHT,
    3: Image.Transpose.ROTATE_180,
    4: Image.Transpose.FLIP_TOP_BOTTOM,
    5: Image.Transpose.TRANSPOSE,
    6: Image.Transpose.ROTATE_90,
    7: Image.Transpose.TRANSVERSE,
    8: Image.Transpose.ROTATE_270,
}
DISPLAY_P3_PRIMARIES = (
    (0.5151, 0.2412, -0.0011),
    (0.2920, 0.6922, 0.0419),
    (0.1571, 0.0666, 0.7841),
)


def quadrants(size):
    width, height = size
    image = Image.new("RGB", size)
    for index, color in enumerate(COLORS):
        left, top = (index % 2) * (width // 2), (index // 2) * (height // 2)
        image.paste(color, (left, top, left + width // 2, top + height // 2))
    return image


def quadrant_points(left, top, width, height):
    """Un punto bien dentro de cada cuadrante de una región, en el orden de COLORS."""
    xs = (left + width // 4, left + 3 * width // 4)
    ys = (top + height // 4, top + 3 * height // 4)
    return [(x, y) for y in ys for x in xs]


def sampled(image, points):
    rgb = image.convert("RGB")
    return [rgb.getpixel(point) for point in points]


def close_to(color, expected, tolerance):
    return all(abs(a - b) <= tolerance for a, b in zip(color, expected, strict=True))


def jpeg_with_orientation(upright, orientation, **options):
    """JPEG que, con su orientación EXIF aplicada, se ve como ``upright``."""
    undo = UNDO_ORIENTATION[orientation]
    stored = upright if undo is None else upright.transpose(undo)
    exif = Image.Exif()
    exif[EXIF_ORIENTATION] = orientation
    return encode(stored, "JPEG", exif=exif.tobytes(), quality=95, **options)


def heic_with_orientation(upright, orientation, exif=None, **options):
    """HEIC que, con la rotación y el espejo del contenedor, se ve como ``upright``."""
    undo = UNDO_ORIENTATION[orientation]
    stored = upright if undo is None else upright.transpose(undo)
    if exif is None:
        tags = Image.Exif()
        tags[EXIF_ORIENTATION] = orientation
        exif = tags.tobytes()
    return encode(stored, "HEIF", exif=exif, quality=90, **options)


def p3_profile():
    return matrix_profile(*DISPLAY_P3_PRIMARIES, 2.2)


# --- Cajas ISOBMFF armadas a mano (HEIC)


def box(kind, body=b"", *, large=False, to_end=False):
    if to_end:
        return struct.pack(">I4s", 0, kind) + body
    if large:
        return struct.pack(">I4sQ", 1, kind, 16 + len(body)) + body
    return struct.pack(">I4s", 8 + len(body), kind) + body


def ispe(width, height):
    return box(b"ispe", struct.pack(">III", 0, width, height))


def ftyp(major=b"heic", compatible=(b"mif1", b"heic")):
    return box(b"ftyp", major + b"\0\0\0\0" + b"".join(compatible))


def heif_file(
    *extents, major=b"heic", compatible=(b"mif1", b"heic"), properties=(), mdat=b""
):
    """ftyp, meta (con las ispe dadas y las propiedades extra) y mdat."""
    inside = [ispe(*size) for size in extents] + list(properties)
    ipco = box(b"ipco", b"".join(inside))
    # Una caja de referencias como las de una grid, que el lector debe saltar
    iref = box(b"iref", b"\0\0\0\0" + box(b"dimg", b"\0" * 12))
    meta = box(b"meta", b"\0\0\0\0" + box(b"iprp", ipco) + iref)
    return ftyp(major, compatible) + meta + box(b"mdat", mdat)


def grid_file(canvas, tile, tiles=4):
    """Una imagen grid: su lienzo y su tesela llevan cada una su ispe."""
    return heif_file(canvas, *[tile] * tiles)


def with_ispe(data, width, height, index=0):
    """Cambia a mano la ispe número ``index`` de un fichero ya hecho."""
    positions = [at for at in range(len(data)) if data.startswith(b"ispe", at)]
    out = bytearray(data)
    out[positions[index] + 8 : positions[index] + 16] = struct.pack(
        ">II", width, height
    )
    return bytes(out)


def without_ispe(data):
    assert b"ispe" in data
    return data.replace(b"ispe", b"xspe")


def with_last_brand(data, brand):
    size = struct.unpack(">I", data[:4])[0]
    return data[: size - 4] + brand + data[size:]


def with_exif_orientation(data, orientation):
    """Cambia la orientación del EXIF que lleva el HEIC, sin tocar su contenedor."""
    for header, order in (
        (b"MM\x00*\x00\x00\x00\x08", ">"),
        (b"II*\x00\x08\x00\x00\x00", "<"),
    ):
        start = data.find(header)
        if start < 0:
            continue
        tag = struct.pack(order + "H", EXIF_ORIENTATION)
        entries = start + 10
        for position in range(entries, entries + 12 * 8, 12):
            if data[position : position + 2] == tag:
                out = bytearray(data)
                out[position + 8 : position + 10] = struct.pack(
                    order + "H", orientation
                )
                return bytes(out)
    raise AssertionError("el fichero no lleva EXIF con orientación")


def full_box(kind, body=b"", *, version=0, flags=0):
    return box(kind, struct.pack(">I", version << 24 | flags) + body)


LOCATIONS = ("mdat", "mdat_v1", "idat")


def derived_payload(kind, canvas, *, wide, version=0):
    fields = ">II" if wide else ">HH"
    flags = 1 if wide else 0
    if kind == b"grid":
        # Versión, banderas, filas y columnas menos uno, y el lienzo
        return struct.pack(">BBBB", version, flags, 0, 0) + struct.pack(fields, *canvas)
    # Versión, banderas, color de relleno, lienzo y el desplazamiento de una imagen
    return (
        struct.pack(">BB4H", version, flags, 0, 0, 0, 0)
        + struct.pack(fields, *canvas)
        + struct.pack(fields, 0, 0)
    )


def derived_items_file(
    items,
    *,
    where="mdat",
    wide=False,
    shown=(64, 48),
    method=None,
    keep=None,
    reach=0,
    shift=0,
    located=True,
    payload_version=0,
):
    """HEIC con ítems grid o iovl: ispe pequeña y el lienzo en cada carga útil.

    items: pares (tipo, lienzo); un lienzo None es un ítem codificado cualquiera.
    where: mdat (iloc 0), mdat_v1 (iloc 1, método 0) o idat (iloc 1, método 1).
    method: método de construcción del primer ítem derivado, en vez del que toca.
    keep: bytes que se guardan de esa primera carga útil, con su longitud declarada.
    reach: bytes que su longitud declarada se pasa de lo guardado.
    shift: bytes que se corre su desplazamiento.
    located: False la deja sin entrada en iloc.
    """
    version = 0 if where == "mdat" else 1
    first = next(n for n, (_, canvas) in enumerate(items) if canvas is not None)
    payloads = [
        b"\0" * 8
        if canvas is None
        else derived_payload(
            kind,
            canvas,
            wide=wide,
            version=payload_version if n == first else 0,
        )
        for n, (kind, canvas) in enumerate(items)
    ]
    if keep is not None:
        payloads[first] = payloads[first][:keep]
    infe = b"".join(
        full_box(b"infe", struct.pack(">HH4s", n + 1, 0, kind) + b"\0", version=2)
        for n, (kind, _) in enumerate(items)
    )
    iinf = full_box(b"iinf", struct.pack(">H", len(items)) + infe)
    hdlr = full_box(b"hdlr", b"\0" * 4 + b"pict" + b"\0" * 13)
    ipma = full_box(b"ipma", struct.pack(">IHBB", 1, 1, 1, 1))
    iprp = box(b"iprp", box(b"ipco", ispe(*shown)) + ipma)

    def iloc(base):
        # Desplazamiento y longitud de cuatro bytes, sin desplazamiento base
        entries, position = b"", 0
        for n, payload in enumerate(payloads):
            if n != first or located:
                length = len(payload) + (reach if n == first else 0)
                offset = base + position + (shift if n == first else 0)
                construction = 1 if where == "idat" else 0
                if n == first and method is not None:
                    construction = method
                if version == 0:
                    entries += struct.pack(">HHHII", n + 1, 0, 1, offset, length)
                else:
                    entries += struct.pack(
                        ">HHHHII", n + 1, construction, 0, 1, offset, length
                    )
            position += len(payload)
        count = len(items) - (0 if located else 1)
        body = bytes([0x44, 0x00]) + struct.pack(">H", count) + entries
        return full_box(b"iloc", body, version=version)

    stored = b"".join(payloads)
    head = ftyp()
    if where == "idat":
        # Los desplazamientos de idat cuentan desde el principio de sus datos
        meta = full_box(b"meta", hdlr + iinf + iloc(0) + box(b"idat", stored) + iprp)
        return head + meta
    # La carga útil empieza tras la cabecera de la caja mdat
    offset = len(head) + len(full_box(b"meta", hdlr + iinf + iloc(0) + iprp)) + 8
    meta = full_box(b"meta", hdlr + iinf + iloc(offset) + iprp)
    return head + meta + box(b"mdat", stored)


def derived_item_file(kind, canvas, *, shown=(64, 48), wide=False, **options):
    """HEIC con un solo ítem grid o iovl."""
    return derived_items_file([(kind, canvas)], shown=shown, wide=wide, **options)


def with_png_chunks_after_the_data(png, *chunks):
    """Mete los chunks en bruto tras el último IDAT, en lugar del IEND."""
    end = png.rindex(b"IEND") - 4
    return png[:end] + b"".join(chunks)


def png_chunk(kind, data):
    return (
        struct.pack(">I", len(data))
        + kind
        + data
        + struct.pack(">I", zlib.crc32(kind + data))
    )


def with_png_exif_after_the_data(png, exif):
    """Mete el chunk eXIf tras el último IDAT, donde Pillow no lo ve al abrir."""
    if exif.startswith(b"Exif\x00\x00"):
        exif = exif[6:]
    end = png.rindex(b"IEND") - 4
    return png[:end] + png_chunk(b"eXIf", exif) + png[end:]


def cmyk_profile():
    """Perfil ICC v2 mínimo de CMYK a Lab, con una tabla de 2 puntos por canal."""

    def fixed(value):
        return struct.pack(">i", round(value * 65536))

    def tag_text(text):
        return b"text" + bytes(4) + text.encode("ascii") + b"\0"

    def tag_desc(text):
        raw = text.encode("ascii") + b"\0"
        return (
            b"desc"
            + bytes(4)
            + struct.pack(">I", len(raw))
            + raw
            + bytes(4 + 4 + 2 + 1 + 67)
        )

    white = b"XYZ " + bytes(4) + b"".join(fixed(x) for x in (0.9642, 1.0, 0.8249))
    ramp = bytes(range(256))
    clut = bytearray()
    for c in (0, 1):
        for m in (0, 1):
            for y in (0, 1):
                for k in (0, 1):
                    clut.append(round(255 * (1 - 0.85 * k) * (1 - 0.1 * (c + m + y))))
                    clut.append(128 + 40 * (m - c))
                    clut.append(128 + 40 * (y - m))
    identity = b"".join(
        fixed(1.0 if row == col else 0.0) for row in range(3) for col in range(3)
    )
    lut = (
        b"mft1"
        + bytes(4)
        + bytes([4, 3, 2, 0])
        + identity
        + ramp * 4
        + bytes(clut)
        + ramp * 3
    )
    tags = {
        b"desc": tag_desc("CMYK de prueba"),
        b"cprt": tag_text("sin copyright"),
        b"wtpt": white,
        b"A2B0": lut,
    }
    table = struct.pack(">I", len(tags))
    body = b""
    offset = 128 + 4 + 12 * len(tags)
    for signature, data in tags.items():
        padded = data + bytes(-len(data) % 4)
        table += signature + struct.pack(">II", offset + len(body), len(data))
        body += padded
    header = (
        struct.pack(">I", 128 + len(table) + len(body))
        + b"lcms"
        + struct.pack(">I", 0x02100000)
        + b"prtrCMYKLab "
        + struct.pack(">6H", 2026, 12, 1, 0, 0, 0)
        + b"acsp"
        + bytes(4 + 4 + 4 + 4 + 8 + 4)
        + b"".join(fixed(x) for x in (0.9642, 1.0, 0.8249))
        + bytes(4 + 16 + 28)
    )
    assert len(header) == 128, len(header)
    return header + table + body
