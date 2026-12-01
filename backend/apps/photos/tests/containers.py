"""Lectura mínima de las cajas ISOBMFF de un fichero HEIC o AVIF."""

import struct

NESTED_BOXES = (b"meta", b"iprp", b"ipco")


def read_boxes(data, prefix=""):
    """Recorre las cajas y las anidadas, con su ruta (``meta/iprp/ipco/irot``)."""
    position = 0
    while position + 8 <= len(data):
        size, kind = struct.unpack(">I4s", data[position : position + 8])
        header = 8
        if size == 1:
            size = struct.unpack(">Q", data[position + 8 : position + 16])[0]
            header = 16
        elif size == 0:
            size = len(data) - position
        if size < header:
            break
        body = data[position + header : position + size]
        name = prefix + kind.decode("latin-1")
        yield name, body
        if kind in NESTED_BOXES:
            # meta es una caja completa: lleva cuatro bytes de versión y banderas
            yield from read_boxes(body[4:] if kind == b"meta" else body, name + "/")
        position += size


def brands(data):
    """Marca principal y marcas compatibles de la caja ftyp."""
    body = dict(read_boxes(data))["ftyp"]
    compatible = [body[i : i + 4].decode("latin-1") for i in range(8, len(body), 4)]
    return body[:4].decode("latin-1"), compatible


def container_transformations(data):
    """Rotación (cuartos de vuelta) y eje del espejo que el contenedor declara."""
    found = {name.rsplit("/", 1)[-1]: body for name, body in read_boxes(data)}
    return {
        "irot": found["irot"][0] & 3 if "irot" in found else None,
        "imir": found["imir"][0] & 1 if "imir" in found else None,
    }
