"""Imágenes y contenedores armados a mano para los tests de plataforma de Pillow."""

import io
import struct
import zlib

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
