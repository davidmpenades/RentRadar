"""Genera los ficheros HEIC y AVIF sintéticos de los tests de fotos.

Se ejecuta en la imagen del backend, con esta carpeta montada en escritura:
    python -I /fixtures/make_fixtures.py /fixtures
Con las mismas versiones de las bibliotecas, cada ejecución da los mismos bytes.
"""

import sys
from pathlib import Path

import pillow_heif
from PIL import Image

pillow_heif.register_heif_opener()

SIZE = (64, 48)
SECOND_SIZE = (48, 36)
QUALITY = 30
THUMBNAIL_SIDE = 24
# Arriba a la izquierda, arriba a la derecha, abajo a la izquierda y abajo a la derecha
COLORS = ((230, 30, 30), (30, 200, 30), (30, 30, 230), (240, 220, 30))
EXIF_ORIENTATION = 0x0112


def quadrants(size):
    width, height = size
    image = Image.new("RGB", size)
    for index, color in enumerate(COLORS):
        left, top = (index % 2) * (width // 2), (index // 2) * (height // 2)
        image.paste(color, (left, top, left + width // 2, top + height // 2))
    return image


def exif_with_orientation(orientation):
    exif = Image.Exif()
    exif[EXIF_ORIENTATION] = orientation
    return exif.tobytes()


def main(folder):
    # El codificador convierte la orientación EXIF en rotación y espejo del contenedor
    for orientation in range(1, 9):
        quadrants(SIZE).save(
            folder / f"orientation-{orientation}.heic",
            format="HEIF",
            quality=QUALITY,
            exif=exif_with_orientation(orientation),
        )
    quadrants(SIZE).save(
        folder / "with-thumbnail.heic",
        format="HEIF",
        quality=QUALITY,
        thumbnails=[THUMBNAIL_SIDE],
    )
    # La imagen principal es la segunda, de otro tamaño
    quadrants(SIZE).save(
        folder / "two-images.heic",
        format="HEIF",
        quality=QUALITY,
        save_all=True,
        append_images=[quadrants(SECOND_SIZE)],
        primary_index=1,
    )
    # Pillow trae libavif; el codificador de pillow-heif no escribe AVIF
    quadrants(SIZE).save(folder / "sample.avif", format="AVIF", quality=QUALITY)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
