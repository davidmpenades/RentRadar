# Validación 010 — Fotos de los bienes
Estado: en curso (T1 hecha, pendiente de visto bueno)
Spec: specs/010-asset-photos/spec.md · Plan: specs/010-asset-photos/plan.md · Tareas: specs/010-asset-photos/tasks.md

Este fichero se completa tarea a tarea. Hoy recoge la plataforma de imagen (T1). Quedan para las tareas siguientes: la plataforma de pillow-heif (T2), las pruebas de mecanismo (T3, T6, T7, T8, T9 y T10), la medición del peor caso (T10) y el veredicto de los 14 RF (T10).

## T1. Plataforma de imagen

### Cómo se ha comprobado
- Las versiones y las licencias salen de la imagen `rentradar-backend` ya construida (Python 3.13), leídas en contenedores desechables sin volúmenes: `PIL.features.pilinfo()`, `pillow_heif.libheif_info()`, los metadatos de cada rueda (`dist-info`) y, dentro de ellos, `LICENSE`, `LICENSES_bundled.txt` y los SBOM `sboms/*.cdx.json` de la rueda de Pillow.
- Lo que no figura en ninguno de esos ficheros se anota como «sin confirmar». No se ha escrito ninguna licencia de memoria.
- Instalación: `pip install --require-hashes --only-binary=:all:` y `pip download --only-binary=:all: --no-deps` resuelven los 17 paquetes del lock con ruedas (12 `py3-none-any` y 5 `cp313` manylinux x86_64: Pillow, pillow-heif, psycopg-binary, pyyaml y rpds-py).
- Almacenamiento: con el contenedor recreado, `/var/lib/rentradar/photos` es del UID 10001, modo 0700, vive en el volumen `rentradar_photos-data` y el proceso (`app`, UID 10001) crea y borra ficheros en él.

### Versiones
| Paquete | Versión | Licencia declarada en sus metadatos |
|---|---|---|
| Pillow | 13.0.0 | MIT-CMU (`License-Expression`) |
| pillow-heif | 1.9.0 | BSD-3-Clause para el código; las ruedas, GPLv2 «due to base library licenses» (`LICENSES_bundled.txt`) |

### Bibliotecas de la rueda de Pillow 13.0.0
Están en `pillow.libs/` o compiladas dentro de los módulos. La versión y la licencia son las del SBOM de la rueda salvo donde se indica.

| Biblioteca | Versión | Licencia | Fuente y notas |
|---|---|---|---|
| FreeType | 2.14.3 | FTL | SBOM; `pilinfo` informa 2.14.3 |
| HarfBuzz | 14.5.0 | MIT | SBOM; sección HARFBUZZ de `LICENSE` («Old MIT») |
| Little CMS 2 | 2.19.1 | MIT | SBOM; `pilinfo` informa 2.19 |
| libjpeg-turbo | 3.2.0 | IJG y BSD-3-Clause | SBOM; `pilinfo`: «compiled for libjpeg-turbo 3.2.0» |
| libwebp | 1.6.0 | BSD-3-Clause | SBOM; `pilinfo` informa 1.6.0. Ficheros presentes: libwebp, libwebpdemux, libwebpmux y libsharpyuv |
| libavif | 1.4.2 | BSD-2-Clause | SBOM; `pilinfo` informa 1.4.2. `LICENSE` incluye además textos de AOM, dav1d y libyuv; sus versiones: sin confirmar |
| OpenJPEG | 2.5.4 | BSD-2-Clause | SBOM; `pilinfo` informa 2.5.4 |
| libtiff | 4.7.2 | «libtiff» (identificador del SBOM) | SBOM; `pilinfo` informa 4.7.2 |
| zlib-ng (compatible con zlib) | 2.3.3 | Zlib | SBOM; `pilinfo`: «loaded 1.3.1, compiled for zlib-ng 2.3.3» |
| libxcb | 1.17.0 | X11 | SBOM |
| libXau | 1.0.9-3.el8 | sin confirmar (el SBOM de auditwheel no la declara; `LICENSE` trae un texto de The Open Group en la sección XAU) | versión del SBOM de auditwheel |
| libpng | sin confirmar (fichero `libpng16.so.16.58.0`) | texto «PNG Reference Library License version 2» en la sección LIBPNG de `LICENSE`; identificador: sin confirmar | |
| Brotli | sin confirmar (ficheros `libbrotlicommon` y `libbrotlidec`, `.so.1.2.0`) | sin confirmar; la sección BROTLI de `LICENSE` empieza «Permission is hereby granted, free of charge…» | |
| liblzma | sin confirmar (fichero `liblzma.so.5.8.4`) | sección LIBLZMA de `LICENSE`: «liblzma is in the public domain» | |
| zstd | sin confirmar (fichero `libzstd.so.1.5.7`) | sección ZSTD de `LICENSE`, encabezada «BSD License»; identificador: sin confirmar | |

El SBOM de Pillow lista también libimagequant (GPL-3.0-or-later), FriBiDi (LGPL-2.1-or-later) y raqm (MIT), pero no van en esta rueda: `pilinfo` da RAQM y LIBIMAGEQUANT como «not installed» y `pillow.libs/` no tiene ficheros de ninguna de las tres. La rueda tampoco usa Tk (`pilinfo`: «TKINTER support not installed»), aunque `LICENSE` lleva su texto.

### Bibliotecas de la rueda de pillow-heif 1.9.0
Tres ficheros en `pillow_heif.libs/`. Versiones de `libheif_info()`; licencias de `LICENSES_bundled.txt`.

| Biblioteca | Versión | Licencia |
|---|---|---|
| libheif | 1.23.7 | LGPLv3 |
| libde265 (descodificador HEVC) | 1.1.3 | LGPLv3 |
| x265 (codificador HEVC) | 4.3 («4.3+1-e9b8812» en `libheif_info`) | GPLv2 |

- `libheif_info()` informa `AVIF: ''` y ningún descodificador AV1: pillow-heif descodifica HEIC con libde265 y no abre AVIF. El codificador x265 va en la rueda y esta spec no lo usa.
- La nota de licencias y patentes aceptada en el plan (D2) sigue en pie: ruedas GPLv2 por x265, libheif y libde265 LGPLv3, patentes HEVC, y revisión legal antes de lanzar.

### Qué fijan los tests de plataforma
Tests en `backend/apps/photos/tests/test_pillow_platform.py`, con las imágenes y contenedores armados a mano en `images.py`. Son pruebas de caracterización: pasan desde el primer momento porque Pillow ya está instalado en la imagen, y fijan cómo se comporta esta versión.

| Qué se comprueba | Resultado en Pillow 13.0.0 | Qué implica para las tareas siguientes |
|---|---|---|
| Abrir con lista blanca no descodifica | Con JPEG, PNG, WebP, GIF, BMP y TIFF, `Image.open` no llega a `ImageFile.load_prepare`; `load()` sí | HEIF queda para la T2, cuando exista su abridor |
| Límites de bombas de descompresión | `MAX_IMAGE_PIXELS` vale 89 478 485 y `LOAD_TRUNCATED_IMAGES` es falso. Declarar 9000 × 9000 abre sin aviso, 10 000 × 10 000 solo avisa (`DecompressionBombWarning`) y 20 000 × 20 000 falla al abrir (`DecompressionBombError`) | El tope de 40 millones de píxeles es de la app, no de Pillow; el rechazo con `image_too_large` se hace antes de descodificar |
| JPEG con varias imágenes (MPO) | `formats=["JPEG"]` lo admite y devuelve un objeto con `format == "MPO"` y 2 fotogramas; `formats=["MPO"]` da `KeyError` | La identificación (T6) debe tratar `"MPO"` como JPEG y no pedirlo en la lista |
| AVIF | Pillow 13.0.0 abre y escribe AVIF (libavif 1.4.2); la lista blanca sin AVIF da `UnidentifiedImageError` | La lista blanca es lo único que excluye AVIF. El AVIF sintético de la T2 puede fabricarse con Pillow, porque pillow-heif no escribe AVIF en esta rueda |
| `formats` con `"HEIF"` sin abridor registrado | Observado en un contenedor desechable (sin test, porque la T2 registra el abridor): con un contenido que ninguna entrada anterior reconoce, `Image.open` lanza `KeyError` en vez de `UnidentifiedImageError` | La T2 debe registrar el abridor en `ready()` antes de que se use la lista, y su test debe cubrir este caso |
| GIF con un fotograma mayor que la pantalla lógica | Pillow declara y descodifica el mismo tamaño: el del fotograma (6 × 6 con pantalla 2 × 2), o desplazamiento más tamaño (9 × 9 con desplazamiento 3, 3). Con pantalla mayor que el fotograma, la pantalla (6 × 6) | Ningún GIF de los probados da un tamaño descodificado distinto del declarado. Como prevé el plan (conflicto g), la T6 prueba ese rechazo con un descodificador sustituto |
| Metadatos en WebP y JPEG | Aunque `info` lleve `exif` e `icc_profile`, guardar sin pasarlos no escribe EXIF, ICC ni XMP: el WebP solo tiene el fragmento `VP8 ` y el JPEG solo el marcador JFIF (APP0), sin APP1, APP2 ni COM, y el valor centinela no aparece en los bytes. Pasándolos expresamente sí se escriben (control del test) | La T6 mantiene el guardado sin pasar `exif` ni `icc_profile`; esta comprobación no cubre PNG |
| Conversión de color con `ImageCms` | Un perfil de matriz de gama ancha (los colorantes D50 de Display P3, escritos a mano en el test) se convierte a sRGB con `profileToProfile(..., outputMode="RGB")`: negro y blanco no cambian, el gris cambia como mucho 2 niveles y un naranja gana saturación (rojo sube, azul baja) | El perfil de los tests es sintético, no el fichero oficial de Display P3; la T6 lo vuelve a probar con sus propios cuadrantes |
| Perfil inválido o truncado | `ImageCms.ImageCmsProfile` lanza `OSError` («cannot open profile from string»), no `PyCMSError` | La T6 debe capturar `OSError` para tratar el perfil como sRGB (plan D14) |
| Aplanado sobre blanco | `Image.alpha_composite` sobre un lienzo blanco da RGB: alfa 0 es blanco, alfa 255 conserva el color y alfa 128 mezcla (100, 50, 0) en (177, 152, 127) con tolerancia de 1 | El orden entre conversión de color y aplanado, y `ImageCms` con canal alfa, se fijan en la T6 |
| `Image.getdata` | Pillow 13.0.0 emite `DeprecationWarning`: se elimina en Pillow 14 (2027-10-15) y su sustituto es `get_flattened_data` | El código y los tests de la spec no deben usar `getdata` |

### Estado de la T1
- App `photos` vacía e instalada (`apps/photos/__init__.py`, `apps.py` sin `ready()` y una línea en `INSTALLED_APPS`); sin modelos ni migraciones.
- Tests de la app y suite completa en verde; `ruff check`, `ruff format --check` y `manage.py check` sin incidencias.
- `backend/Dockerfile` instala `requirements-dev.txt` sin `--only-binary=:all:`; en este build todo se resolvió con ruedas. Se aborda en la 019 (cadena de suministro).
