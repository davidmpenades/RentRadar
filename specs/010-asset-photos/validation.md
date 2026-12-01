# Validación 010 — Fotos de los bienes
Estado: T1 a T10 hechas; `/sdd-validate` hecho y vuelta de correcciones cerrada
Spec: specs/010-asset-photos/spec.md · Plan: specs/010-asset-photos/plan.md · Tareas: specs/010-asset-photos/tasks.md

Este fichero se ha completado tarea a tarea. Recoge la plataforma de Pillow (T1), la de pillow-heif (T2), las piezas de core con sus pruebas de mecanismo (T3), los modelos, los selectores de acceso y el contador horario (T4), las reglas puras (T5), el procesado de imagen (T6), la lectura del formulario en memoria (T7a), la subida de punta a punta (T7b), la vista previa (T8a), el borrado (T8b) y la limpieza de huérfanos y el cierre (T10). Al final están la medición del peor caso, `pip-audit`, la prueba de punta a punta con ficheros reales, el índice de las pruebas de mecanismo, el veredicto de los 14 RF, la validación con tres revisores (`/sdd-validate`) con su vuelta de correcciones y los hallazgos y su estado.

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

## T2. Plataforma de pillow-heif

### Cómo se generaron los ficheros
- Script versionado: `backend/apps/photos/tests/fixtures/make_fixtures.py`. Se ejecuta en un contenedor desechable de la imagen `rentradar-backend`, con solo esa carpeta montada y con el usuario del anfitrión (`--user`), de modo que no hace falta cambiar permisos del repositorio.
- Versiones con las que se generaron: Pillow 13.0.0 (libavif 1.4.2), pillow-heif 1.9.0 con libheif 1.23.7, libde265 1.1.3 y x265 4.3, sobre Python 3.13.
- Determinismo: dos ejecuciones en contenedores distintos dieron los mismos sha256 en los 11 ficheros. Con otras versiones de las bibliotecas los bytes pueden cambiar; los tests no comparan bytes, comprueban lo que el fichero contiene.
- Los 11 ficheros suman 6534 bytes.

| Fichero | Bytes | Contenido |
|---|---|---|
| `orientation-N.heic` (N de 1 a 8) | 581 a 601 | Imagen de 64 × 48 con cuatro cuadrantes de color y la orientación N escrita como rotación y espejo del contenedor |
| `two-images.heic` | 660 | Dos imágenes (64 × 48 y 48 × 36); la principal es la segunda |
| `with-thumbnail.heic` | 802 | Una imagen con una miniatura incrustada de 24 px |
| `sample.avif` | 334 | AVIF real escrito por Pillow (libavif), de 64 × 48 |

### Firma de `register_heif_opener` y nombres de las opciones
- Firma (pillow-heif 1.9.0, `as_plugin.py`): `register_heif_opener(**kwargs) -> None`.
- Nombres que reconoce: `thumbnails`, `depth_images`, `aux_images`, `decode_threads`, `quality`, `save_to_12bit`, `save_nclx_profile`, `preferred_encoder`, `preferred_decoder` y `grid_tile_size`. Valores por defecto de las cuatro que usa la app: miniaturas, profundidad y auxiliares activadas y 4 hilos.
- Un nombre desconocido no falla: emite `UserWarning: Unknown option: <nombre>` y deja el valor por defecto. Por eso los tests comprueban los valores de las opciones y no solo que la llamada termine.
- `import pillow_heif` no registra el formato. Solo lo hace llamar a `register_heif_opener()` o importar `pillow_heif.HeifImagePlugin`. La app lo llama en `PhotosConfig.ready()` con `thumbnails=False`, `depth_images=False`, `aux_images=False` y `decode_threads=2`.

### Qué fija cada test
Tests en `backend/apps/photos/tests/test_heif_platform.py` (43 con las parametrizaciones), con el lector de cajas de `containers.py`.

| Test | Qué fija |
|---|---|
| Rotación y espejo en el contenedor (8) | Los ficheros llevan las cajas `irot` e `imir` de la tabla de abajo, y la marca principal es `heic` |
| pillow-heif aplica rotación y espejo (8) | Al abrir, la imagen es idéntica píxel a píxel a `ImageOps.exif_transpose` de la imagen de la orientación 1 con esa etiqueta |
| Orientación EXIF a 1 (8) | `getexif()` da 1 y `info["original_orientation"]` guarda N (`None` en la 1) |
| Tamaño ya orientado (8) | `image.size`, antes de descodificar, ya es el orientado: 64 × 48 en las orientaciones 1 a 4 y 48 × 64 en la 5 a 8; sigue igual tras `load()` |
| Imagen principal | Con dos imágenes se abre la principal (la segunda, 48 × 36): `n_frames` es 2 y `tell()` es 1 |
| Miniatura no expuesta | Con la opción desactivada `info["thumbnails"]` es `[]`; con ella activada (control) es `[24]` |
| Opciones de la app | Miniaturas, profundidad y auxiliares desactivadas y `DECODE_THREADS` en 2; ejecutar `ready()` con los avisos como error no avisa |
| Formatos registrados | `HEIF` es de pillow-heif y `AVIF` sigue siendo el de Pillow (`PIL.AvifImagePlugin`) |
| Marca `ftyp` | El HEIC es `heic`, el AVIF es `avif` y el HEIC no lista `avif` entre las compatibles |
| AVIF real | Pillow lo abre sin lista blanca: formato AVIF, 64 × 48 |
| Lista blanca real | Contenido que nadie reconoce da `UnidentifiedImageError`, no `KeyError`; el AVIF real da también `UnidentifiedImageError` |
| Sin temporales | Abrir, descodificar y convertir un HEIC no crea nada en el directorio temporal (`tempfile.tempdir` y `TMPDIR` redirigidos) |
| Tamaño de los ficheros | Hay 11, cada uno pesa menos de 4 KiB y todos juntos menos de 16 KiB |

| Orientación | Giro del contenedor (cuartos de vuelta) | Espejo del contenedor (eje) |
|---|---|---|
| 1 | ninguno | ninguno |
| 2 | ninguno | 1 |
| 3 | 2 | ninguno |
| 4 | ninguno | 0 |
| 5 | 3 | 1 |
| 6 | 3 | ninguno |
| 7 | 3 | 0 |
| 8 | 1 | ninguno |

### Hallazgos para las tareas siguientes
- **Tamaño (T5 y T6):** en HEIC el tamaño que informa Pillow ya está orientado, antes de descodificar. No hay que volver a intercambiar los ejes: encaja con que `orientation_from_exif` dé 1 para HEIF. Las cajas no sirven para saberlo: `ispe` dice 64 × 64 (tamaño codificado) y una caja `clap` recorta a 64 × 48.
- **Orientación EXIF (T6):** pillow-heif deja a 1 la orientación que expone y guarda la original en `info["original_orientation"]`. El EXIF que va dentro de cada fichero coincide con la rotación del contenedor (6 en `orientation-6.heic`, 8 en `orientation-8.heic`). El caso «EXIF distinto del contenedor» que pide la T6 no está cubierto por estos ficheros: el codificador deriva el contenedor del EXIF, así que habría que tocar los bytes del EXIF de un fichero ya generado.
- **AVIF (T6):** el aceptador de pillow-heif rechaza la cabecera del AVIF de prueba (observado con su función interna `_is_supported_heif`, sin test, porque es una función privada). La comprobación de la marca `ftyp` que prevé el plan queda como defensa en profundidad; decide la T6 si la mantiene.
- **Varias imágenes (T6):** un HEIC con varias imágenes se abre por la principal y `n_frames` es mayor que 1. El plan no accede a `n_frames`, y con esto no hace falta.
- **Miniaturas:** con la opción activa, `draft` y `thumbnail()` pueden descodificar una miniatura incrustada en lugar de la imagen (según la documentación de las opciones de pillow-heif). Se deja desactivada.
- **Sin cubrir:** no hay fichero de prueba con imagen de profundidad ni auxiliar, así que de esas dos opciones solo se comprueba su valor. El test de temporales solo cubre lo que pasa por `tempfile` y `TMPDIR`, y abre desde memoria, no desde una ruta.
- **Lista de la T1:** el `KeyError` de la lista con `"HEIF"` que se observó en la T1 sin abridor registrado queda cubierto: con `ready()` el contenido no reconocido da `UnidentifiedImageError`.

## T3. Piezas de core

### Qué entra
- `RequestBodyLimitMiddleware` en `MIDDLEWARE[1]`, con el tope en `PHOTO_REQUEST_MAX_BYTES` (15 745 024 bytes). Actúa en `process_view` y solo en las vistas con `limits_request_body = True`: rechaza con 413 por `Content-Length` mayor o por la cabecera `Transfer-Encoding`, sin leer la entrada y también al anónimo.
- `CsrfEnforcedMixin.csrf_before_authentication` (falso por defecto) y `SessionAfterCsrfAuthentication`. Con el atributo activo, el token se exige antes de autenticar, también al anónimo; la autenticación ya no lo comprueba.
- Cuatro códigos nuevos: `not_authenticated` (401), `photo_limit_reached` (409), `service_busy` (503) e `internal_error` (500). Un `ApiError` de 5xx sale en el formato JSON; cualquier otro 5xx sigue yendo a Django.
- `PHOTO_STORAGE_ROOT` (`/var/lib/rentradar/photos`, el directorio que creó la T1) y `declared_length` pública en `request_body.py`.
- Ninguna vista real usa todavía el atributo, el marcador ni la autenticación nueva: lo hace la T7. Las vistas de la 009 no cambian.

### Interpretación del tope del cuerpo
La restricción pide fijar el tope «en la configuración del servidor». Se cumple leyendo «servidor» como el servidor de aplicación Django (settings más middleware), no como el servidor HTTP: ni `runserver` ni gunicorn tienen un ajuste que limite el cuerpo. Aceptado en el plan (conflicto a). El valor se repite como requisito del proxy en la 011, y la línea de docs/security.md es de la T10.

### Pruebas de mecanismo
Cada mutación se hizo sobre el fichero real, con una copia fuera del repositorio, y se restauró desde esa copia con el mismo sha256.

| Mutación | Fichero | Tests que fallan |
|---|---|---|
| El CSRF previo a la autenticación nunca se aplica | `apps/core/csrf.py` | 3: el anónimo sin token recibe 401 y no `csrf_failed`; lo mismo con un token erróneo; el cuerpo se lee antes de rechazar |
| `RequestBodyLimitMiddleware` fuera de `MIDDLEWARE` | `config/settings/base.py` | 10, todos de `test_body_limit.py` |

- `csrf.py`: sha256 antes y después de restaurar `8904d391cbd7231b0fee8c5fedae85ce13530c1706bff2433fc20244acaa7bca`; mutado `350e69a3fa691f77e2127fd2fa0041dcc48a3b65e5e4daf3a358c3379deccf23`.
- `base.py`: sha256 antes y después de restaurar `b723736c99707bb8a092e1bd10ed857ce71030a41facc5a452a26bd830f6ef7b`; mutado `f25d98a6ba9d3b01a52fc36874c8c473d3a1b99fa27b991594f95de914c1e5f7`.
- Ninguna mutación sobrevivió.

### Qué fija cada grupo de tests
- `test_body_limit.py`:
  - el límite exacto pasa y un byte más da 413, con POST y con DELETE;
  - la cabecera `Transfer-Encoding` da 413 con cualquier valor, también vacío;
  - un `Content-Length` que no es un número cuenta como cuerpo vacío;
  - el 413 llega antes que el CSRF, y con el mismo cuerpo bajo el tope la petición sí llega al CSRF;
  - el rechazo no carga la sesión, no pone cookies ni `Vary`;
  - una vista sin marcar queda como estaba, y una petición troceada a una vista con límite de tasa sigue dando 429;
  - los bytes, el `Content-Type` y `Cache-Control` coinciden con los del mismo error dado por una vista de DRF;
  - posición en `MIDDLEWARE`, valor del tope y ruta del almacenamiento.
- `test_csrf.py`: el anónimo sin token o con uno erróneo recibe `csrf_failed`; con token recibe 401 con `WWW-Authenticate: Session`; un método seguro no pide token pero sí sesión; una cuenta desactivada recibe 401; un método que la vista no sirve recibe 405 tras autenticar (el anónimo recibe antes 401); el valor por defecto del mixin conserva el orden de la 009.
- `test_csrf_guard.py`: toda vista con `SessionAfterCsrfAuthentication` debe tener el atributo en verdadero y el mixin, aunque solo sirva métodos seguros; se detecta también si `as_view` cambia el atributo o la autenticación. El recorrido del proyecto real pasa sin vistas que lo incumplan; los recorridos de las tres vistas de fotos se añaden en la T7.
- `test_api.py`: la tabla de códigos y sus estados (los tres tests que cambian), el 401 con código propio y los 5xx con formato.

### Hallazgos para las tareas siguientes
- **Bytes del 413 (T7 y T8):** `JsonResponse` escribe `{"code": "x"}` con espacio y DRF lo escribe compacto. El middleware usa el renderizador de DRF, y un test compara los bytes con los de una vista; el contrato de 413 de la T7 no verá dos formas.
- **401 (T7):** DRF solo responde 401 si el primer autenticador define `authenticate_header`; si no, convierte el error en 403. Por eso `SessionAfterCsrfAuthentication` devuelve `Session`.
- **Marcador (T7):** nada obliga a marcar una vista con `limits_request_body`. Las tres vistas de fotos deben llevarlo, y el test del contrato de la T7 debe comprobar el 413 en cada una.
- **Orden con límites de tasa:** con `csrf_before_authentication` el token se comprueba antes que cualquier límite de DRF, al revés que en el orden por defecto, donde un 429 gana al 403. Las vistas de fotos no usan límites de DRF (el contador es propio, T4), así que no cambia nada hoy.
- **5xx y transacciones:** el manejador llama a `set_rollback()` también con un 5xx. Hoy `ATOMIC_REQUESTS` no está activo, así que no tiene efecto; las vistas de fotos abren sus propias transacciones.
- **Sin cubrir:** no hay prueba con gunicorn ni con un cuerpo troceado real: bajo WSGI de prueba se simula con la cabecera, como en la 009.

## T4. Modelos, selectores de acceso y contador horario

### Qué entra
- `photos.Photo` y `photos.PhotoUploadWindow`, con la migración `0001_initial` (solo `CREATE`, sin tocar `assets` ni `users`). El SQL de `sqlmigrate photos 0001` sobre la configuración de test se revisó y aprobó antes de probar nada con BD. No se ha ejecutado `migrate` en ninguna base de datos del stack.
- `asset_access` y `lock_asset_row` en `assets/selectors.py`, y `photo_count` en `photos/selectors.py`.
- `window_decision` (pura), `UploadWindowExceeded` y `count_upload`, con transacción propia y duradera.
- El resultado final: `apps/photos` y `apps/assets`, 1363 pasados y 2 omitidos; `apps/core`, 397 pasados; suite completa, 2903 pasados y 2 omitidos; `ruff check`, `ruff format --check` y `manage.py check` sin incidencias.

### Excepción a la lista de ficheros de tasks.md
- La T4 crea en `backend/apps/photos/tests/` cinco ficheros que `tasks.md` no nombra: `conftest.py`, `test_models.py`, `test_rules.py`, `test_upload_counter.py` y `test_selectors.py`. La tabla de archivos del plan cubre esa carpeta con «un módulo por capa». Queda como excepción acordada a la regla de tocar solo los ficheros que nombra la tarea.
- `test_rules.py` nace aquí con los tests de `window_decision`; la T5 lo amplía con las reglas puras restantes.

### Plataforma: `atomic(durable=True)` dentro de `django_db`
- Comprobado con un test temporal, ya borrado: en un test con `django_db`, `transaction.atomic(durable=True)` se abre sin error en el nivel superior del test y falla con `RuntimeError` si se anida dentro de otro `atomic`.
- Implica que `count_upload` se puede probar sin transacciones reales y que el test de «no se puede anidar» detecta que se deje de abrir una transacción propia.

### Rangos de los CHECK de `Photo` frente a la spec
- La spec fija el tamaño de salida en la tabla de valores («Lado largo máximo de la versión grande: 1600 px (1600 × 1200), sin agrandar», con el mínimo de recorte de 400 × 300 en horizontal y 300 × 400 en vertical) y en RF-9. `width` y `height` guardan el tamaño de la versión grande, así que los CHECK son 400 a 1600 y 300 a 1200.
- Comprobado por recorrido exhaustivo, sin la BD: los 33 602 rectángulos válidos con la imagen de entrada de hasta 10 000 px de lado largo (tolerancia de un píxel incluida), con el relleno de los verticales a `(8h + 3) // 6` y la reducción a 1600 × 1200 cuando el lado largo pasa de 1600. Los anchos de salida van de 400 a 1600 y los altos de 300 a 1200; ninguno cae fuera. El caso más pequeño, un recorte vertical de 300 × 400, sale de 533 × 400.
- La comprobación usa las fórmulas del plan, aún sin implementar (T5 y T6): cuando existan, sus tests deben seguir dentro de estos rangos.

### Hallazgos para las tareas siguientes
- **`count_upload` no puede llamarse dentro de otro `atomic` (T7):** abre su propia transacción con `durable=True`, así que dentro de otra `atomic` lanza `RuntimeError`; lo fija `test_the_counter_has_its_own_transaction_and_cannot_be_nested`. La T7 debe llamarlo en el nivel superior del servicio, antes de abrir ninguna `atomic`, y no envolver el servicio ni la vista en una (hoy `ATOMIC_REQUESTS` no está activo). Ese orden coincide con el del plan: el contador (paso 3) se confirma antes de leer el formulario y el bloqueo del bien (paso 9) va en otra transacción. Un test con `django_db` no lo detecta por sí solo, porque la transacción del test no cuenta como anidada.
- **Corrección de un test de redondeo (T4):** el caso `(3598 s, 999 999 µs)` de `test_the_wait_is_rounded_up_to_whole_seconds` esperaba una espera de 1 segundo y era un error del test, no del código. El tiempo transcurrido es 3598,999999 s, así que quedan 3600 − 3598,999999 = 1,000001 s, y el redondeo hacia arriba da 2. Se corrigió la expectativa a 2. El caso que quería probar, con 1 µs restante, es `(3599 s, 999 999 µs)` (quedan 0,000001 s y se espera 1 s) y ya estaba en la tabla. El código de `window_decision` no cambió.

### Qué fija cada grupo de tests
- `assets/tests/test_selectors.py`:
  - `asset_access` da tres resultados: propietario (con el bien `active` o `paused`), visible sin ser propietario y no visible;
  - cada resultado cuesta una sola consulta, y un bien inexistente, uno ajeno y pausado, y uno activo de un propietario desactivado son el mismo valor;
  - el resultado solo lleva el nivel y el id interno, este último solo para el propietario;
  - `lock_asset_row` emite un único `SELECT … FOR UPDATE` sobre `assets_asset`, sin uniones, y dice si la fila existe.
- `photos/tests/test_models.py`:
  - campos exactos, sin nulos ni valores por defecto salvo el id público;
  - los cuatro CHECK con su nombre, y cada violación probada contra la restricción concreta (clave en mayúsculas, de 31 o 33 caracteres, no hexadecimal, vacía, con espacio inicial o con salto de línea final; anchos 399 y 1601; altos 299 y 1201; contador negativo);
  - unicidad de la clave y del id público, FK al bien protegida, contador borrado en cascada con la cuenta, una sola ventana por cuenta.
- `photos/tests/test_rules.py`: `window_decision` con 3599, 3600 y 3601 s, el redondeo de la espera hacia arriba con mínimo de 1, la ventana que se reinicia sea cual sea su contador, y que el módulo solo importe `dataclasses`, `datetime` y `math`.
- `photos/tests/test_upload_counter.py`:
  - `count_upload` con reloj inyectado: la 30 se acepta y la 31 se rechaza sin tocar la ventana;
  - a 3599 s sigue rechazada y a 3600 s abre otra ventana; otra cuenta no se ve afectada;
  - un `now` sin zona horaria o que no es una fecha da `ValueError` y no crea fila;
  - el rechazo se lanza sin contexto;
  - orden del SQL: savepoint, bloqueo, `UPDATE` y liberación; en la primera subida, `INSERT` antes del bloqueo; un rechazo bloquea y no escribe;
  - no se puede llamar dentro de otra `atomic`.
- `photos/tests/test_selectors.py`: `photo_count` cuenta solo las fotos del bien, con una sola lectura y sin bloqueo.

### Pruebas de mecanismo
Cada mutación se hizo sobre el fichero real, con una copia fuera del repositorio, y se restauró desde esa copia con el mismo sha256. Se ejecutó `pytest -q apps/photos` tras cada una.

| Mutación | Fichero | Tests que fallan |
|---|---|---|
| Quitar `select_for_update` del contador | `apps/photos/services.py` | 3: el bloqueo antes del `UPDATE`, el `INSERT` antes del bloqueo en la primera subida y el rechazo que bloquea sin escribir |
| Quitar `durable=True` de la transacción propia | `apps/photos/services.py` | 1: `test_the_counter_has_its_own_transaction_and_cannot_be_nested` |

- Original y restaurado, los dos: `eb1fa6462ad76c9f90e97982ee6498cb6ca727ddff471a82f023b4530fb2f916`.
- Mutado sin `select_for_update`: `51789035799b3689f5e26d86750926e4043dadec76c9f856549ef963780e6219`.
- Mutado sin `durable=True`: `5326923c976bc1f688d2ecd563f69a15a4452c3286a946a7aab82eb47d3bae23`.
- Ninguna mutación sobrevivió.

### Sin cubrir
- **Concurrencia del contador:** solo se prueba por el orden del SQL (el `SELECT … FOR UPDATE` va antes del `UPDATE`, en la misma transacción), no con dos procesos. Los tests no pueden abrir una segunda conexión, así que la serialización real depende de que PostgreSQL bloquee la fila.
- **Primera subida de una cuenta:** la carrera de `get_or_create` cuando dos peticiones crean a la vez la primera fila no tiene test. Se apoya en la unicidad de `user_id` y en que `get_or_create` recupera la fila tras el `IntegrityError`; ninguno de los dos está probado aquí.

## T5. Reglas puras

### Qué entra
- `photos/errors.py`: `PhotoInputError(field, code)`, con solo el campo y el código. `super().__init__()` va sin argumentos, así que `str()` sale vacío y `args` es `()`.
- `photos/rules.py`, sin Django ni Pillow (solo `re`, `uuid`, `math`, `dataclasses`, `datetime`, `typing`, `collections.abc` y `PhotoInputError`):
  - constantes: `LARGE_MAX_SIZE` (1600 × 1200), `THUMB_SIZE` (400 × 300), `MIN_HORIZONTAL_CROP` (400 × 300), `PREVIEW_SIZES` (1024, 2048) y `DEFAULT_PREVIEW_SIZE` (1024);
  - `parse_public_id`, `CropBox`, `parse_crop_fields` y `check_crop` (devuelve `"horizontal"` o `"vertical"`);
  - `canvas_size`, `large_size` y la miniatura, que es siempre `THUMB_SIZE`;
  - `orientation_from_exif`, `oriented_size`, `transpose_name` y `source_box`;
  - `parse_preview_size`, que recibe una lista para distinguir «ausente» de «repetido».
- `photos/tests/test_rules.py` pasa a 320 tests con sus parametrizaciones, sin base de datos; los de la T4 (`window_decision`) no cambian.
- No se toca `models.py`: tasks.md no lo nombra para la T5. Sus CHECK siguen con los literales 400 a 1600 y 300 a 1200, y `rules.py` repite esas cifras en `LARGE_MAX_SIZE` y `THUMB_SIZE`. Un test las mantiene a la vista (ver abajo).

### Decisiones que ni la spec ni el plan fijan
1. **Orden de los errores de campo.** Manda el primer campo con problema, en el orden `crop_left`, `crop_top`, `crop_width`, `crop_height`; dentro de un campo, `crop_required`, `crop_not_integer` y `crop_negative`.
2. **Cadena vacía.** `crop_left=""` da `crop_not_integer`; solo la clave ausente o con valor `None` da `crop_required`.
3. **Enteros con formas raras.** `"-0"` se acepta como 0 y `"007"` como 7: la gramática del plan (`-?[0-9]{1,6}`) lo permite, y «negativo» significa menor que 0. Más de seis dígitos, signo `+`, espacios, saltos de línea, notación científica y dígitos no ASCII dan `crop_not_integer`.
4. **Lector EXIF estricto.** La tabla de entradas del primer directorio debe caber entera, aunque la etiqueta esté antes del corte; la etiqueta debe ser un único SHORT; se ignora el puntero al siguiente directorio; con el prefijo `Exif\0\0` delante, la cabecera no se reconoce. Ante cualquier duda, 1.
5. **`check_crop` y los negativos.** También rechaza `left` o `top` negativos con `crop_outside_image`, aunque `parse_crop_fields` ya los habría parado con `crop_negative`.
6. **Test de pureza.** El de la T4 solo admitía `dataclasses`, `datetime` y `math`. Ahora mira los nombres completos de los módulos importados y admite además `re`, `uuid`, `typing`, `collections.abc` y `apps.photos.errors`; un test nuevo exige que `errors.py` no importe nada.
7. **Tipo de error.** Una sola excepción con campo y código, y no una clase por código: es lo que la T7 copiará a `invalid_fields`.

Además, una orientación fuera de 1 a 8 en `oriented_size`, `transpose_name` y `source_box` lanza `ValueError`: solo puede llegar por un error de programación, porque `orientation_from_exif` nunca la devuelve. `parse_public_id` solo acepta el UUID canónico en minúsculas con guiones; no mira la versión.

### Qué fijan los tests
- Identificadores: la forma canónica, el UUID nulo, y como `None` las mayúsculas (también una sola), sin guiones, con llaves, con `urn:uuid:`, con espacios o salto de línea, con una longitud distinta, con un carácter no hexadecimal, con dígitos árabes o de ancho completo y la cadena vacía.
- Lectura del rectángulo: los tres códigos para cada uno de los cuatro campos, `"-0"`, `"007"`, y que manda el primer campo con problema.
- Geometría: los casos del criterio de RF-8 (1601 × 1200 y 1200 × 1601 sí; 1602 × 1200 y 1200 × 1602 no; 399 × 299 y 299 × 399 demasiado pequeños; 400 × 300, 300 × 400 y la imagen entera sí), el orden «fuera de la imagen, proporción, tamaño», y que el mínimo depende de la forma.
- Tamaños: el ancho del lienzo vertical (533, 535 y 536 para alturas de 400, 401 y 402; 1600 para 1200), que la versión grande no se agranda y que se lleva a 1600 × 1200 con 1601 o más de lado largo.
- Recorrido completo: los 33 602 rectángulos válidos con lados de hasta 10 000 px (la misma cifra que contó la T4 a mano) pasan `check_crop` y su versión grande cae en 400 a 1600 de ancho y 300 a 1200 de alto, que son los CHECK de `Photo`; la miniatura nunca es una ampliación. Cumple lo que anotó la T4.
- Orientación EXIF: las ocho en los dos órdenes de bytes, con otras etiquetas delante, con un hueco antes del directorio, los 0, 9, 255 y 65535, la etiqueta repetida (con el mismo valor y con otro), sin etiqueta, con un tipo o un contador distintos de un SHORT, todos los cortes de una tabla de dos entradas, un recuento enorme, desplazamientos fuera de los datos y cabeceras erróneas (incluido BigTIFF y el prefijo `Exif`). Los bytes que escribe Pillow (`Exif.tobytes()` sin sus 6 primeros bytes) dan las ocho orientaciones.
- Coordenadas: contra `ImageOps.exif_transpose` como oráculo, en dos tamaños no cuadrados (6 × 4 y 3 × 5) y para las 8 orientaciones: el tamaño orientado, la imagen que deja la transposición y, para cada caja posible de la imagen orientada, que recortar el original con `source_box` y transponer da los mismos píxeles. Una tabla calculada a mano con las siete orientaciones que cambian algo comprueba además `source_box` con un tamaño asimétrico.
- Tamaño de la vista previa: ausente, 1024 y 2048; 1536, 0, negativos, con ceros, con signo, con espacios, vacío y un dígito de ancho completo dan `size_invalid`, y un parámetro repetido también, aunque repita el mismo valor.

### Por qué no hay pruebas de mecanismo
tasks.md no fija ninguna para la T5 y las pruebas de mecanismo se reservan para lo que toca privacidad o seguridad. Las reglas puras de esta tarea no guardan ni protegen nada por sí solas: los mecanismos de RF-2, RF-4, RF-9, RF-10, RF-11 y RF-12 se prueban en las tareas que los montan. No hay mutaciones ni sha256 en esta sección.

### Resultado
- `test_rules.py`: 320 pasados. `apps/photos`: 440. Suite completa: 3200 pasados y 2 omitidos. `ruff check`, `ruff format --check` y `manage.py check` sin incidencias.
- Primera ejecución de los tests nuevos, sin implementar: error de recolección por `ImportError: cannot import name 'PhotoInputError'`. Tras implementar, pasaron todos a la primera.

### Hallazgos para las tareas siguientes
- **T6, HEIC y orientación (b):** pillow-heif ya aplica la rotación del contenedor y deja la orientación EXIF que expone en 1 (T2). Los bytes de `info["exif"]` que quedan en un HEIC pueden conservar la orientación original (en los ficheros de la T2, el EXIF coincide con la rotación del contenedor), y no se ha comprobado aquí qué deja pillow-heif en ellos. La T6 debe comprobarlo antes de pasarlos por `orientation_from_exif`: si los bytes conservan la orientación, pasarlos giraría la imagen dos veces. El plan ya prevé 1 para HEIF sin leer el EXIF, y un test de la T6 debe fijarlo.
- **T6, entrada de `orientation_from_exif`:** sin el prefijo `Exif\0\0`. `Exif.tobytes()` de Pillow lo antepone (comprobado en esta tarea) y en `info["exif"]` de JPEG se espera lo mismo (sin comprobar aquí); el llamador lo quita. Con el prefijo la función devuelve 1 sin avisar, y los tests de las ocho orientaciones en JPEG de la T6 lo detectarían.
- **T6, nombre de la transposición:** `transpose_name` devuelve el nombre del miembro; la T6 hace `Image.Transpose[nombre]` y trata `None` como «sin transposición».
- **T7, identificadores (c):** `asset_access` no valida el texto del identificador, y el ORM convierte con `uuid.UUID`, que acepta formas no canónicas (mayúsculas, llaves, sin guiones y `urn:uuid:`). La T7 debe llamar a `parse_public_id` antes de `asset_access` y no pasarle nunca el texto de la ruta; cuando devuelve `None`, la respuesta la fija el contrato del plan (400 `invalid_fields` con `asset: asset_id_invalid`, o `photo: photo_id_invalid` en el borrado). Hoy ninguna ruta lee un `public_id`, así que no cambia nada existente.
- **T7, el rectángulo:** `parse_crop_fields` recibe un diccionario de textos y `check_crop` el tamaño orientado; la T7 los encadena y el error de dominio lleva el campo y el código que va a `params`.

### Sin cubrir
- **Orientación y navegador (a):** con un EXIF malformado, repetido o de un tipo distinto de SHORT, el servidor usa 1, y el navegador puede girar la imagen igualmente con su propio lector, más tolerante. El recorte que elija el propietario sobre esa imagen girada caería en otro sitio del original. La regla de la spec («se trata como sin orientación») es la del servidor, y el editor de la 021 debería mostrar la imagen tal como la verá el servidor (con la vista previa o sin la orientación del navegador).
- **Constantes duplicadas con `models.py`:** los rangos de los CHECK y las constantes de `rules.py` no comparten código; solo el test del recorrido completo avisa si se separan.
- **Lector EXIF:** solo se ha probado con bytes fabricados a mano y con los de Pillow; no con EXIF de móviles reales (se verá en la prueba de punta a punta de la T10). No lee BigTIFF ni sigue el segundo directorio: en ambos casos da 1.

## T6. Procesado de imagen

### Qué entra
- `photos/rules.py` (puro): `MAX_PIXELS`, `MAX_LONG_SIDE` y `MAX_HEIF_BOXES`; `check_declared_size`; `HeifLayout`, `read_heif_layout` (lector de cajas ISOBMFF) y `check_heif_container`.
- `photos/imaging.py` (Pillow):
  - `identify(data)` abre con la lista blanca sobre un `BytesIO` sin descodificar píxeles y devuelve la imagen abierta, el formato, el tamaño declarado, la orientación y el tamaño orientado;
  - `render_photo(identified, crop, shape)` descodifica, recorta en el original, orienta el recorte, pasa a sRGB, aplana sobre blanco, centra los verticales en un lienzo blanco, reduce sin ampliar y guarda las dos versiones en WebP RGB desde una imagen nueva sin `info`.
- Tests: `test_rules.py` (se amplía), `test_imaging.py` y `test_metadata.py` (nuevos) e `images.py` (se amplía con cuadrantes, JPEG y HEIC con orientación, cajas ISOBMFF y ficheros con la `ispe` o el EXIF cambiados a mano). Sin modelos, servicios ni vistas.
- Resultado: `apps/photos`, 628 pasados; suite completa, 3388 pasados y 2 omitidos; `ruff check`, `ruff format --check` y `manage.py check` sin incidencias.

### Decisiones
- **Tamaño codificado de HEIC (plan, conflicto h).** En HEIF, el tope de 40 MP y 10 000 px se aplica a cada caja `ispe` del fichero, además de al tamaño que informa Pillow, y se decide antes de descodificar. Si la estructura de cajas no se puede leer o no hay ninguna `ispe`, el rechazo es `file_format_unsupported`.
- **`check_heif_container` se llama después de `Image.open`.** Abrir un fichero no reserva sus píxeles (comprobado: los tests de `ispe` pasan con un espía que registra cualquier descodificación y no la ve), y hace falta saber que Pillow lo reconoce como HEIF antes de leer sus cajas.
- **`ftyp` debe ser la primera caja.** Es lo que exige también el abridor de pillow-heif, que mira los bytes 4 a 8.
- **`avif` y `avis` se rechazan también como marca compatible.** El plan decía solo la marca principal.
- **Las cajas se cuentan en todos los niveles**, también las que no se descienden (`mdat`, `iref`, etc.): 10 000 se leen y la 10 001 es una estructura ilegible. El lector solo desciende por `meta`, `iprp` e `ipco`; una caja de tamaño 0 llega hasta el final del contenedor que la lleva; una `ispe` de menos de 12 bytes de cuerpo es ilegible; los tamaños de 32 y de 64 bits se admiten.
- **La orientación de HEIF no se lee del EXIF.** pillow-heif ya aplica la rotación del contenedor y deja en 1 la orientación que expone: se comprobó con los ocho `orientation-N.heic` (el `info["exif"]` trae la orientación 1 y `original_orientation` guarda N), con un EXIF cambiado a mano, y con HEIC de 800 × 600 fabricados al vuelo (pillow-heif sí traslada la orientación EXIF al contenedor al guardar). La salida no se gira dos veces.
- **El `eXIf` de un PNG:** el de antes de los datos de imagen se ve y está probado (orientaciones 6 y 3, comprobando en la entrada que el chunk va antes de `IDAT`); el de después de los datos no se ve (no hay test).
- **TIFF: la orientación es 1**, porque Pillow 13 informa el tamaño ya orientado al abrir y endereza los píxeles al descodificar; lo fija el test de TIFF (sin comprimir y LZW), que se pondrá rojo si una versión de Pillow deja de hacerlo (plan, commit 18b3174). Se descubrió con el test: la primera versión leía la etiqueta del propio fichero y giraba el TIFF dos veces.
- **`orientation_from_exif` recibe los bytes sin `Exif\0\0`:** `identify` quita el prefijo si lo hay.
- **Se añaden el CMYK y el gris de 16 bits**, que la lista de la T6 no pedía: un TIFF o un JPEG así no debe acabar en un 500. El gris de 16 bits se escala a 8 bits (0 → 0, 32 768 → 128, 65 535 → 255).
- **Orden entre color y aplanado:** el perfil ICC se aplica a la parte RGB y después se aplana sobre blanco con el canal alfa. No cambia lo previsto. No hay un test que combine perfil y alfa a la vez.
- **Perfil de color ilegible o inaplicable:** se trata como sRGB (D14). Se captura `OSError`, `PyCMSError`, `ValueError` y `TypeError`.
- **La miniatura es siempre 400 × 300**, salvo que la versión grande ya lo sea. Ningún lienzo válido es menor, así que nunca amplía; los tests que renderizan HEIC lo fabrican al vuelo a 800 × 600 y los ficheros de 64 × 48 de `fixtures/` quedan para `identify`, `ispe` y EXIF.
- **Qué se convierte en `file_corrupt`:** solo cualquier excepción de `image.load()`, y el tamaño descodificado distinto del declarado (si además pasa de los límites, `image_too_large`). Un fallo posterior (recorte, orientación, conversión, reducción o guardado) sale tal cual, y lo prueba un test por paso. `MemoryError` sale tal cual en `_open` y en `_decode`, para que la T7 lo traduzca a `internal_error`.
- **Abrir:** una excepción al abrir es `file_format_unsupported`, salvo `DecompressionBombError`, que es `image_too_large`. No se toca `Image.MAX_IMAGE_PIXELS` ni `LOAD_TRUNCATED_IMAGES`.
- **`render_photo` cierra la imagen** tras recortar para soltar la memoria de los píxeles: el objeto que devuelve `identify` no se puede reutilizar.
- **`render_preview` (RF-11) queda para la T8,** que tendrá que nombrar `imaging.py` entre sus ficheros (hoy no lo hace).

### Medición del HEIC de 12 000 × 9 000 con una `clap` de 64 × 48
Hecha antes de escribir el código, en contenedores desechables sin red, con Pillow 13.0.0 y pillow-heif 1.9.0. Los ficheros se codificaron con x265 como imágenes planas de un solo color (11 KiB cuando se probó la de 8 000 × 6 000) y la caja `clap` se añadió a mano (`ipco`, `ipma` y los desplazamientos de `iloc` corregidos). No se versiona ningún fichero.
- 8 000 × 6 000 sin `clap`: Pillow informa 8 000 × 6 000; pico de memoria al descodificar, 333 MB.
- 8 000 × 6 000 con `clap` de 64 × 48: Pillow informa 64 × 48; carga correcta; pico de 165 MB.
- 12 000 × 9 000 (108 millones de píxeles) con `clap` de 64 × 48: Pillow informa 64 × 48; carga correcta; pico de 370 MB en 0,5 s. Un tope aplicado al tamaño que informa Pillow lo habría dejado pasar.
- Cambiar solo la `ispe` de un fichero pequeño (64 × 48) no obliga a reservar memoria: con 8 000 × 5 000 y 20 000 × 20 000 libheif falla con «Decoded image does not have the size signaled in the file» (menos de 1 MB), y con 40 000 × 40 000 y 70 000 × 70 000, con un límite de seguridad propio.
- Con el código nuevo, un fichero así se rechaza en `identify`: su `ispe` (12 000 × 9 000) supera los 40 megapíxeles. Lo prueban los tests con la `ispe` cambiada a mano en ficheros pequeños y un espía que registra la descodificación; el fichero real de 12 000 × 9 000 no se ha vuelto a pasar por el código.
- Límite de lo medido: son imágenes planas, que comprimen al mínimo y no son representativas del tiempo; el pico de una foto real de más de 32 000 px de lado (el límite de seguridad de libheif) sería de varios GB y no se ha medido. La medición del peor caso admitido (40 MP) es de la T10.

### Pruebas de mecanismo
Cada mutación se hizo sobre el fichero real, con una copia fuera del repositorio, y se restauró desde esa copia con el mismo sha256. Tras cada una se ejecutó `pytest -q apps/photos` completo.
- `imaging.py`, original y restaurado, en las cuatro primeras (versión anterior al arreglo de TIFF): `b782f95e217317cc2305206bfe5b84eefd942bb3c20d0fe7d111fc04f9448737`.
- `rules.py`, original y restaurado: `5d3633842ea2fb484071ffa7d106e3950c25530fe4d4c15f1a6c92e6a151499c`.
- Pasar el `exif` del original al guardar (mutado `a907ef6a6e0a122d5f5bfa1050138872737e6de10c050cf023f44d02a2e58683`): 9 fallos, en `test_metadata.py`.
- Pasar el `icc_profile` del original al guardar (mutado `7dc9e9ecb3bac1a6c11873907ea213f4d043af55b270784b353249c865b4857c`): 9 fallos, en `test_metadata.py`.
- Guardar con canal alfa (mutado `e6fadb9a5aa85aac80c4d4d143d76cf971161eeb2090995619cede7ef5016fd2`): 5 fallos, en `test_imaging.py` (transparencia sobre blanco, paleta transparente y modos) y `test_metadata.py`.
- Quitar la comprobación del tamaño declarado antes de descodificar (mutado `6d8b84611a313c293d892d882ffac1b2c110eda38923e69b55dcb6fed80d8d0a`): 1 fallo, el de los límites declarados con espía.
- No leer las `ispe` del HEIF, sin aplicar el tope a cada una (mutado `a1d5e91a137f2e28f0b59bf559e679b327c8a89f435e8769fbaf28e81a19f345`): 9 fallos, en `test_rules.py` y `test_imaging.py`.
- `imaging.py` tras el arreglo de TIFF, original y restaurado en las dos siguientes: `4b172d8604337122260f935082f58900f234fc1ccd0b805a368681eecb6c345c`.
- `_orientation` devuelve siempre 1 (mutado `1b8834aea36734e213ab4f11256c09d8152e2f72aac8f35cd839cb8e67511058`): 19 fallos, todos en `test_imaging.py`: las siete orientaciones 2 a 8 de JPEG, las siete del recorte de esquina, WebP y PNG con 6 y 3 (4), y el test de que un fallo en `transpose` no sale como `file_corrupt` (necesita una orientación que transponga). No cae ningún test de TIFF ni de HEIC, porque en ellos la orientación ya es 1.
- Vuelve la rama antigua de TIFF, `orientation_from_exif(data)` (mutado `2de7c4ba59096e435f74cb5f73936ce9ccda0eafa69ea29c73918489244ba38b`): 4 fallos, las cuatro variantes del test de TIFF (6 y 3, sin comprimir y LZW).
- Ninguna mutación sobrevivió.

### Hallazgos para las tareas siguientes
- **T7, orden y descodificación:** `identify` no descodifica: la T7 la llama antes de reservar un hueco de descodificación, y `render_photo` es lo que va dentro de `DecodeSlots.reserve()`. `render_photo` recibe la forma que devolvió `check_crop` y cierra la imagen; un `MemoryError` sale sin traducir y la T7 lo convierte en `internal_error`.
- **T7, errores de `PhotoInputError`:** `identify` y `render_photo` lanzan `file_format_unsupported`, `image_too_large` y `file_corrupt` con campo `file`; la T7 los pasa a `invalid_fields`.
- **T8:** `render_preview` no está hecho y la T8 no nombra `imaging.py` entre sus ficheros.
- **T10, memoria de un TIFF con orientación:** Pillow lo endereza después de descodificar y hace una copia, así que el pico de memoria puede ser casi el doble. La medición del peor caso debe incluir un TIFF comprimido de 40 MP con orientación 6.
- **T10, color de HEIC:** un HEIC con color `nclx` (Display P3) sin perfil ICC no se convierte; solo se convierte el perfil ICC. Ya figuraba en los riesgos del plan; la prueba de punta a punta con un HEIC real lo revelaría.

### Sin cubrir
- **Orientación fuera de JPEG:** TIFF (sin comprimir y LZW), WebP y PNG con `eXIf` antes de los datos están probados con las orientaciones 6 y 3; quedan sin probar las otras seis orientaciones en esos formatos, APNG, MPO con orientación y WebP animado.
- **Miniatura EXIF dentro de un JPEG (IFD1):** Pillow no la fabrica. Sí se prueba un HEIC con miniatura incrustada.
- **Combinaciones de color:** no hay test de perfil con alfa, de CMYK con perfil ICC ni de un TIFF de 16 bits (el de 16 bits se prueba con PNG).
- **Ficheros reales de móvil:** todos los de los tests son sintéticos. Se verá en la prueba de punta a punta de la T10.
- **`DecompressionBombWarning`:** entre unos 89 y 179 millones de píxeles Pillow avisa antes de que el tope de 40 megapíxeles rechace el fichero; se deja el aviso como está.
- **Animados:** se prueban el GIF de 3 fotogramas y el TIFF de 2 páginas; no un WebP ni un PNG animados.
- **HEIC en el límite:** la `ispe` puede ser algo mayor que el tamaño visible por el relleno del codificador (los ficheros de 64 × 48 de `fixtures/` llevan una `ispe` de 64 × 64), así que un HEIC justo en el límite puede rechazarse con `image_too_large`. Es el lado prudente; no se ha probado con fotos reales.
- **Imágenes derivadas (grid, iovl):** su lienzo también va escrito en los datos del elemento. No se ha verificado si libheif rechaza que no coincida con la `ispe` antes de reservar memoria; si no lo hace, la comprobación posterior a descodificar lo para, pero después de reservar. Queda para la auditoría de seguridad antes de lanzar.
- **Modos poco comunes (F de TIFF, LAB, I de 32 bits):** sin probar. Un I de 32 bits se escala como si fuera de 16; si una conversión falla después de descodificar, sale tal cual (será `internal_error` en la T7), no `file_corrupt`.

## T7a. Lectura del formulario en memoria

### Qué entra
- `photos/upload.py`:
  - `SinglePhotoUploadHandler`: manejador de subida de Django que guarda el fichero en un `BytesIO`, sin nombre, con un solo fichero y un tope de 15 728 640 bytes;
  - `PhotoForm`: el `BytesIO` del original, su tamaño y los campos de texto en crudo;
  - `read_photo_form(http_request, *, field_names)`: llama directamente a `MultiPartParser` con ese único manejador. No usa `request.POST`, `request.FILES` ni los manejadores de `settings`.
- Errores: un cuerpo que no se puede leer (no es `multipart/form-data`, multipart roto, más de 1000 campos, más de 2,5 MiB de texto, cabecera de parte enorme) da `ApiError("invalid_request")`. El resto da `PhotoInputError(campo, código)`, en este orden: `field_unknown`, `field_repeated`, `file_too_many`, `file_too_large` y `file_required`. Todo se lanza fuera de cualquier `except`.
- Tests: `test_upload.py` (64 casos) y `test_temp_files.py` (15). Sin vista, ruta, servicio ni contrato: nada usa todavía el lector.
- Resultado: `apps/photos`, 707 pasados; suite completa, 3467 pasados y 2 omitidos; `ruff check`, `ruff format --check` y `manage.py check` sin incidencias.
- Primera ejecución sin implementar: error de recolección por `ModuleNotFoundError: apps.photos.upload`, así que todo cayó por importación. Tras implementar, los 79 pasaron a la primera.

### Opción B: los campos que vienen después de un fichero rechazado se leen
- Decisión del 30-11, recogida en el plan (commit 6e22ca4). El plan original cortaba con `StopUpload`.
- Comprobado en `multipartparser.py` de Django 5.2.18 (imagen del backend) y con un manejador mínimo en un contenedor sin red:
  - `SkipFile`, lanzado en `new_file` o en `receive_data_chunk`, lo captura el bucle de partes: cierra los ficheros de los manejadores, vacía solo esa parte y sigue con la siguiente. `file_complete` no se llama para la parte saltada;
  - `StopUpload` sale del bucle y vacía el cuerpo, así que los campos siguientes no se leen. Por eso se descartó.
- Se usa `SkipFile` en el segundo fichero (`new_file`) y al pasar el máximo (`receive_data_chunk`). Con un fichero de 15 728 641 bytes y después un campo desconocido o repetido, sale `field_unknown` o `field_repeated`, y lo mismo después de un segundo fichero.
- Consecuencias:
  - el manejador anota el nombre del campo de cada fichero que llega, también del saltado: un fichero en un campo que no es `file` da `field_unknown` aunque sea el segundo;
  - con un fichero demasiado grande y un segundo fichero sale `file_too_many`, que es el orden de la tabla del plan;
  - al saltar, Django cierra `handler.file`: con un segundo fichero cierra el búfer del primero. No importa, porque el resultado es un error y el búfer no se usa;
  - el manejador libera el búfer al pasar el máximo, y el resto de la parte se lee y se descarta sin guardarlo.

### Qué hace el manejador por defecto de Django (lo que evita este lector)
- Los manejadores por defecto son `MemoryFileUploadHandler` y `TemporaryFileUploadHandler`, con `FILE_UPLOAD_MAX_MEMORY_SIZE` en 2 621 440 bytes.
- El de memoria decide por el tamaño de todo el cuerpo de la petición, no por el del fichero: solo se activa si el cuerpo mide 2 621 440 bytes o menos.
- Pasado ese umbral, el fichero entero se escribe en `tempfile.NamedTemporaryFile(suffix=".upload" + extensión del nombre original, dir=FILE_UPLOAD_TEMP_DIR)` y se queda en disco mientras viva el objeto. La extensión del nombre original viaja en el nombre del temporal.
- Medido en un contenedor sin red, con el fichero «foto-secreta.jpg»: 2 000 000 bytes, nada en disco; 3 000 000 bytes, un fichero `….upload.jpg`; 2 621 440 bytes (justo 2,5 MiB), un fichero, porque el cuerpo con sus cabeceras ya pasa del umbral.
- Lo fijan tres tests de control de `test_temp_files.py`. Los del lector comprueban que con el mismo fichero el directorio está vacío mientras se lee (un espía en `receive_data_chunk` lo lista en cada trozo) y después, con el formulario vivo, y que tampoco queda nada tras un rechazo.

### Nombre de fichero vacío y excepciones del analizador
- Con `filename=""` Django no entrega un fichero, sino un campo de texto llamado `file`. El lector lo trata como «sin fichero» (`file_required`) y no como `field_unknown`. Tampoco cuenta para `TooManyFilesSent`: 101 partes así se leen sin excepción (comprobado).
- `TooManyFilesSent` queda cubierta por `SuspiciousOperation`, la clase base que se captura junto con `MultiPartParserError`. Con este lector no se puede provocar: el segundo fichero se salta antes de llegar a 100 y los de nombre vacío no cuentan como ficheros.
- `UnicodeDecodeError` no se captura: ningún caso con bytes inválidos lo provoca, y capturarlo sería código muerto. Lo que fijan los tests con `\xff`:
  - en el nombre de un campo de texto: Django no puede leer la cabecera de esa parte y la ignora; no sale `field_unknown` y el resto del formulario se lee;
  - en el valor de un campo del rectángulo: llega con un U+FFFD por byte (`"\ufffd\ufffd"`); lo rechazará la T7b como `crop_not_integer`;
  - en el nombre del fichero o en el nombre de su campo: la parte se ignora y sale `file_required`.
- Corrección hallada por la T7b: Django cierra los objetos de `FILES` cuando el analizador falla (`multipartparser.py:130`), y `_ReceivedFile` no tenía `close()`: 1001 campos de texto después de un fichero ya completo daban un `AttributeError` en vez de `invalid_request`. Ahora lo tiene y lo fija un test de `test_upload.py`.
- El texto máximo de 2,5 MiB se cruza un poco antes de lo que dice la cifra (con 2 621 440 bytes de valor ya salta); el test usa 2 621 441 y no fija el límite exacto.

### Pruebas de mecanismo
Cada mutación se hizo sobre `upload.py`, con una copia fuera del repositorio, y se restauró desde esa copia con el mismo sha256. Tras cada una se ejecutó `pytest -q apps/photos` completo.
- `upload.py`, original y restaurado, las tres veces: `0c350a5183fa1a278ed9e5a1d8e68501f9f7a6373dd16efbbaded2f5761ebc48`.
- a) El lector usa los manejadores por defecto de Django (`request.POST` y `request.FILES`; mutado `1d19c7cd65a18e030b4682385db5b749021cc227275f46f6c4a190e85d784711`): 19 fallos. Ocho son del directorio temporal: el espía mientras se lee, el fichero con el formulario vivo, el de justo 2,5 MiB, los cuatro rechazos y el de los manejadores de `settings`. Los otros once son de `test_upload.py`, porque ese lector no aplica los topes ni cuenta los ficheros.
- b) El corte en 15 728 641 en lugar de 15 728 640 (mutado `d93fd133a6383b00e06715e905193a163de192e51445f98eccdab76242f4e103`): 4 fallos, entre ellos `test_one_byte_over_the_maximum_is_too_large`.
- c) Se intercambian las comprobaciones de `field_unknown` y `field_repeated` (mutado `2a3fb2a45d715554b34110c1d56aaf51a63cb07bf27b4eaa26e09064dc8b4072`): 1 fallo, `test_with_several_errors_the_first_in_the_list_wins[unknown over repeated]`.
- Un primer intento de (a) (mutado `12e948002eeeddc2f6d16531df54453396ce93d2735a6b8b6a7aa689429874c9`) dejaba el fichero temporal en el manejador, que se libera al volver, así que el test del formulario vivo no cayó. No era una mutación fiel: se restauró y se rehízo con `request.POST` y `request.FILES`, que viven con la petición, como en Django.
- Ninguna mutación sobrevivió.

### Hallazgos para las tareas siguientes
- **T7b, el búfer:** `PhotoForm.file` es un `BytesIO` sin cerrar; el servicio lo cierra en su `finally`. `identify` recibe bytes: `form.file.getvalue()`.
- **T7b, errores:** el lector ya lanza `PhotoInputError` con el campo (`non_field`, `crop_*` o `file`) y el código, y `ApiError("invalid_request")` para un cuerpo ilegible. Un `MemoryError` sale sin traducir.
- **T8, vista previa:** se llama con `field_names=()`: cualquier campo de texto es `field_unknown`.
- **021, orden del formulario:** con la opción B ya no importa el orden de los campos del `FormData`.
- **Partes ilegibles:** Django ignora en silencio una parte cuya cabecera no puede leer (bytes no UTF-8 en el nombre del campo o del fichero). No se puede avisar de ello con este lector.
- **T7b, CSRF y el cuerpo (sin comprobar):** la comprobación CSRF de Django, en un POST, puede leer `request.POST` para buscar `csrfmiddlewaretoken` antes de mirar la cabecera. Eso analizaría el multipart con los manejadores por defecto (temporal en disco con más de 2,5 MiB) y consumiría el cuerpo antes que el lector. La T7b debe comprobarlo en el código de Django de la imagen y en `CsrfEnforcedMixin`, y probarlo con un fichero de más de 2,5 MiB también en los rechazos.
- **T7b, la petición:** `read_photo_form` recibe la `HttpRequest` de Django. El `content_type` de una petición de DRF lleva el boundary y no pasaría la comprobación.

### Sin cubrir
- Bytes no UTF-8 en otras cabeceras de la parte (`Content-Type` de la parte u otras): se comprobó a mano que no cambian nada, pero no hay test.
- Una parte con `Content-Transfer-Encoding: base64`: Django la decodifica por trozos y el peso que se cuenta es el decodificado; sin probar.
- Cuerpo troceado real, `Content-Length` que miente y gunicorn: sin cubrir, como en la 009.
- Memoria: el original ocupa su tamaño en el `BytesIO`; la copia que haga después `getvalue()` y el pico de `Image.open` se miden en la T10.
- Un cuerpo vacío (`Content-Length` 0): sin test propio.

## T7b. Subida de punta a punta

### Qué entra
- `photos/errors.py` (se amplía): `AssetNotVisible`, `NotTheOwner`, `PhotoLimitReached`, `ServiceBusy` e `InternalPhotoError`, clases vacías, sin HTTP ni valores.
- `photos/services.py` (se amplía): `DecodeSlots` (un `BoundedSemaphore` cuyo `reserve()` no espera) y `upload_photo`, con el orden del plan: identificador, `asset_access`, `count_upload` en el nivel superior, recuento rápido, lectura del formulario, `identify` fuera del hueco, rectángulo, `render_photo` dentro del hueco y, en `atomic(durable=True)`, `lock_asset_row`, recuento e inserción. El `BytesIO` se cierra en un `finally`, y los ficheros se borran si no llega a haber foto.
- `photos/storage.py`: `photo_storage()` (`FileSystemStorage` con la raíz de settings leída al llamar, ficheros 0600 y directorios 0700) y `file_names(key)`.
- `photos/serializers.py`: `PhotoSerializer` (`id`, `width`, `height`; `Serializer`, no `ModelSerializer`), `PhotoErrorSerializer` (400 de `invalid_fields`, con `params` como lista de códigos) y `PhotoUploadSerializer` (solo documenta el multipart; el esquema sale como `PhotoUploadRequest`). El 429 usa `ApiError`, que ya lleva `retry_after`.
- `photos/views.py` y `urls.py`: `AssetPhotoListView`, solo `POST`, en `POST /api/v1/assets/<asset_id>/photos/` (`asset-photo-list`). La ruta usa `<str:>`: un identificador mal formado llega a la vista y da su 400. `config/urls.py` incluye `apps.photos.urls`.
- Tests: once módulos de `photos/tests/` (`test_upload_api`, `test_serializers`, `test_permissions_api`, `test_limits`, `test_concurrency`, `test_window`, `test_temp_files` ampliado, `test_failures`, `test_busy`, `test_order` y `test_contract`) y dos tests del recorrido de la guarda en `core/tests/test_csrf_guard.py`.
- Resultado: `apps/photos`, 889 pasados; suite completa, 3651 pasados y 2 omitidos; `ruff check`, `ruff format --check` y `manage.py check` sin incidencias.
- Primera ejecución sin implementar: 179 fallos y 2 errores de preparación por la ruta ausente; 25 tests que pasaban por casualidad (comprobaban «no se guarda nada») se endurecieron para exigir también el estado y el cuerpo de la respuesta.
- Contrato: `openapi.json` y `schema.gen.ts` no se tocan en esta sección; se regeneran con el visto bueno del diff.

### Decisiones
- **`_guarded`.** Envuelve solo la llamada arriesgada (`identify`, `render_photo` y la escritura con la inserción). Deja pasar tal cual `PhotoInputError`, `ServiceBusy` y `PhotoLimitReached`; cualquier otra excepción, `MemoryError` incluida, se registra solo por su clase y sale como `InternalPhotoError`, lanzado fuera del `except`. `ServiceBusy` sale de `reserve()`, que queda fuera de `_guarded`; `PhotoLimitReached` sale de una devolución `None`, no de una excepción.
- **`cookieAuth` en la operación.** El plan daba por bueno, sin verificar, que una subclase de `SessionAuthentication` se publica como `cookieAuth`. No es así: drf-spectacular avisa («could not resolve authenticator») y, si se registra una extensión con el mismo nombre, avisa de dos componentes `cookieAuth` con distinta identidad; la CI usa `--fail-on-warn`. Se declara la seguridad en la operación con `extend_schema(auth=[{"cookieAuth": []}])`, que reutiliza el esquema que ya publica la 009. Sin extensión nueva. Lo que sí se cumple: `parser_classes = []` no genera avisos.
- **Cortes del JPEG en los tests.** Cuatro tests cortaban el JPEG de 800 × 600 en 300 bytes (`test_busy` dos veces, `test_order` y `test_upload_api`). Ese JPEG pesa 8229 bytes y su cabecera llega hasta el marcador SOS en el byte 609: con 300, 400 o 500 bytes `Image.open` ya falla y el servicio responde, con razón, `file_format_unsupported`, no `file_corrupt`. Con 700 bytes o más (también la mitad) abre y falla `load()`. Era un error de los tests, no del código; se cortan a la mitad (`[:len(data)//2]`) y ninguna expectativa cambia. Dos tests parametrizados que usan el mismo caso pasaban solo porque comprobaban 400 a secas.
- **El 409 por diez fotos cuenta como subida.** El servicio llama a `count_upload` antes de contar las fotos del bien. Lo fija el orden de `spec.md:132` («permiso sobre el bien o la foto, límite horario (RF-12), límite de 10 fotos (RF-5), formato…») y la definición de «subida contada» de `spec.md:43` («toda subida de un usuario con sesión que supera la comprobación de permisos, aunque después se rechace o falle»). La spec no nombra el 409 en esa frase: se entiende como un rechazo posterior a los permisos. Lo prueba `test_the_attempt_over_the_limit_still_counts_as_an_upload` (`test_limits.py`).
- **Solo `POST`.** `http_method_names = ["post"]`: cualquier otro método da 405 tras autenticar, y el anónimo recibe antes el 401.

### El camino del CSRF y el cuerpo
Comprobado en el código de Django 5.2.18 de la imagen y en DRF, sin ejecutar nada:
- `RequestBodyLimitMiddleware` solo mira `META`. El `CsrfViewMiddleware` global sale en `process_view` por `csrf_exempt` antes de `_check_token`, porque toda vista de DRF lo es (`as_view`).
- La línea que podría leer el cuerpo es `request.POST.get("csrfmiddlewaretoken", "")` en `_check_token` (`csrf.py:368` de Django, solo en un `POST`). Aquí la ejecuta únicamente la comprobación propia: `CsrfEnforcedMixin.initial` llama a `enforce_csrf(request._request)`, que asigna `http_request.POST = QueryDict()` antes de `CSRFCheck`. Con `_post` ya fijado, el getter no entra en `_load_post_and_files` y la línea 368 lee un `QueryDict` vacío y pasa a la cabecera `X-CSRFToken`. No se analiza el multipart ni se crea un temporal.
- `SessionAfterCsrfAuthentication` anula `enforce_csrf` de DRF, así que la autenticación tampoco llama a `CSRFCheck`. El resto de `initial` de DRF (negociación, versión, autenticación por sesión, permisos) no toca `POST`, `FILES` ni `data`, y la vista no usa `request.data` (`parser_classes = []`).
- Fuera de los tests, solo `apps/core/csrf.py` menciona `request.POST`, y nadie usa `request.FILES` ni `request.body`.
- **Cómo llega la petición al lector.** Con `request._request`, como ya hace `users/views.py`. El `content_type` de la petición de DRF devuelve la cabecera entera, con el boundary; el de `HttpRequest` solo `multipart/form-data`, que es lo que compara `read_photo_form`. Con la de DRF fallaría siempre; una subida correcta que da 201 lo ata.
- **Lo que lo fija.** `test_temp_files.py` sustituye `HttpRequest._load_post_and_files` por una función que falla, con un fichero de más de 2,5 MiB y la carpeta temporal en una carpeta de prueba: ningún rechazo anterior a la lectura (sin token, token erróneo, anónimo, ajeno que ve el bien, ajeno con el bien pausado, inexistente, identificador mal formado, diez fotos y ventana agotada) ni la subida correcta llaman a esa carga ni dejan nada en disco. La mutación 5 de abajo lo comprueba.

### Excepción a la lista de ficheros de tasks.md
- La T7b toca `photos/tests/conftest.py`, que `tasks.md` no nombra: fixtures comunes (raíz de almacenamiento en una carpeta de prueba, cliente con sesión y CSRF, imágenes, espías del lector y del reloj, guardián, almacenamiento que falla, ventana horaria y segundo bien). Es la misma excepción de la T4 («un módulo por capa» del plan); la alternativa era repetir esos fixtures en once módulos.
- Antes de la T7b se corrigió `upload.py` (T7a) en su propio commit: ver «Corrección hallada por la T7b» en la T7a.

### Pruebas de mutación
Cada mutación se hizo sobre el fichero real, con una copia fuera del repositorio, y se restauró desde esa copia con el mismo sha256. Tras cada una se ejecutó `pytest -q apps/photos` completo (889 tests).
- `services.py`, original y restaurado, las cuatro veces: `3f4ee6fb7a2c91154346823cbbf2d8dafe72f7e146df92b092be5b39fc4fc213`.
- `csrf.py`, original y restaurado: `8904d391cbd7231b0fee8c5fedae85ce13530c1706bff2433fc20244acaa7bca`.

| Mutación | Mutado (sha256) | Fallos |
|---|---|---|
| 1. Quitar la comprobación del propietario | `ef833c69db8959ad9a56eb1bd9e9eeddc3490716bbd896331ed8c01dd516bdab` | 8: el 403 de quien ve el bien (también staff y superusuario), el propietario que sale de la sesión y no del formulario, el rechazo que no lee, guarda ni cuenta, el permiso antes del límite horario, el temporal del ajeno y el contador del ajeno |
| 2. Moverla después de leer el formulario | `5aedeaca1ea357c3068302151f02a2b960eb9b45e30ce5751286afaa6cb99595` | 4: el propietario que sale de la sesión, el rechazo que no lee ni cuenta, el permiso antes del límite horario y el contador del ajeno |
| 3. Quitar el límite horario (la llamada a `count_upload`) | `681d8fe79dc10756755445d573d7147174d7c0f4007e289209bd7d50e3312b16` | 14: diez de `test_window.py` (la 31, la espera, 3599 y 3600 s, el rechazo que no lee, la corrupta que cuenta, el bloqueo del contador, el servicio dentro de otra transacción y el contador confirmado tras un fallo, dos veces), más los de `test_busy`, `test_limits`, `test_order` y `test_temp_files` |
| 4. Quitar el guardián de descodificaciones (`reserve()` solo hace `yield`) | `254bb45282fdbc551c56b95e5397703d6bfd6b66ca2a45150df8d04ccc91b0fa` | 5, todos de `test_busy.py`: las dos reservas y la tercera ocupada, el error de dominio sin valores, el 503 con dos descodificaciones en curso, la misma petición con los huecos libres y el 503 antes que un fichero que no descodifica |
| 5. En `apps/core/csrf.py`, quitar la línea que vacía `http_request.POST` antes de `CSRFCheck` | `b4ed2f3d24fb29b17ab59a1a418522ad15e57e2ee0a26f924e8c73103eaf9c4f` | 80: los de `test_temp_files.py` que sustituyen `_load_post_and_files` (nueve rechazos, la subida correcta de un fichero grande y los tres casos de punta a punta) y todas las subidas con un token válido, porque la comprobación consume el cuerpo antes de que lo lea el lector |

- La mutación 5 se aplicó solo durante la prueba y `csrf.py` volvió a su sha256 original; la T7b no cambia el código de `apps/core` (sí cambia `apps/core/tests/test_csrf_guard.py`).
- Ninguna mutación sobrevivió.

### Hallazgos para las tareas siguientes
- **Para la spec que sirva las fotos (011, 021, 022 o 023):** los ficheros se guardan con modo 0600 y el directorio con 0700, del UID 10001. Un proceso del mismo UID (el backend) los lee; otro contenedor o usuario (un proxy con un volumen compartido) no podría. Hoy el volumen `photos-data` solo está montado en el servicio `backend`. Esa spec debe elegir entre servirlas desde Django (el modo vale tal cual) o cambiar el modo y el volumen si las sirve otro proceso.
- **Para la 011, el tope del cuerpo no cubre las rutas que no existen:** un `POST` con la cookie `csrftoken` bien formada a una URL que no existe (la cookie la elige el propio cliente, así que no hace falta sesión: un anónimo puede provocarlo) hace que la vista 404 de Django (`page_not_found`, con `@requires_csrf_token`) ejecute `_check_token`, que lee `request.POST` antes de mirar la cabecera; eso analiza el multipart con los manejadores por defecto (con más de 2,5 MiB, un temporal en disco). El tope de la T3 solo actúa en las vistas marcadas con `limits_request_body`. Se resuelve con el tope del cuerpo del proxy en todas las rutas o con una vista 404 propia. No comprobado con una petición real.
- **`request._request`:** la vista usa este atributo no documentado de DRF para dar al lector la `HttpRequest` de Django; es la deuda ya anotada en MEMORY.md (con `CSRFCheck`), a revisar al actualizar DRF.
- **T8:** la vista previa y el borrado reutilizan `_guarded`, `DecodeSlots` y la traducción de errores de `views.py`; la vista previa llama a `read_photo_form` con `field_names=()`.

### Sin cubrir
- Dos procesos reales, `Content-Length` que miente y gunicorn: sin cubrir, como en la 009.
- Memoria y tiempo de una subida de 40 MP: se miden en la T10.

## T8a. Vista previa de punta a punta

### Qué entra
- `photos/imaging.py`: `PREVIEW_FORMATS` (HEIF, BMP y TIFF); `identify(data, *, formats=None)`, que sin `formats` queda como estaba; `_reopen_with` (la segunda apertura); `render_preview(identified, long_side)`, con `_reduced` y `_jpeg`.
- `photos/services.py`: `preview_photo`, con el orden de plan.md: identificador, `asset_access`, `count_upload` en el nivel superior, lector, `identify` con los formatos de la vista previa y fuera del hueco, `parse_preview_size`, y `reserve()` solo alrededor de `render_preview`. Reutiliza `_guarded`.
- `photos/serializers.py` (`PhotoPreviewSerializer`, solo `file`), `views.py` (`AssetPhotoPreviewView`, con el `DECODE_SLOTS` de la subida y sus funciones de errores) y `urls.py` (`photo-preview/`).
- Respuesta: `HttpResponse` de Django con `image/jpeg` y `Cache-Control: no-store`; `X-Content-Type-Options: nosniff` lo pone Django. JPEG de calidad 85, 4:2:0, sin progresivo ni optimizado, desde una imagen nueva sin `info`.
- Tests: `test_preview_api.py` (nuevo) y ampliaciones de `test_permissions_api.py`, `test_order.py`, `test_failures.py`, `test_contract.py`, `test_imaging.py` y `apps/core/tests/test_csrf_guard.py`.
- Resultado: `apps/photos`, 1015 pasados; suite completa, 3779 pasados y 2 omitidos; `ruff check`, `ruff format --check` y `manage.py check` sin incidencias.
- Primera ejecución sin implementar: 124 fallos (123 tests nuevos y el recorrido de vistas, que cambia a propósito) y 914 pasados. Tres tests nuevos pasaban sin implementar porque fijan que la subida no cambia (la subida de un PNG de 20 000 × 20 000 y `identify` sin `formats`, dos veces). Cinco tests de rechazos pasaban por casualidad (aceptaban cualquier 400, 401, 403 o 404 y la ruta ausente da 404) y se endurecieron para exigir el estado exacto y `no-store`.
- Contrato: `openapi.json` y `schema.gen.ts` no se tocan en esta sección; se regeneran con el visto bueno del diff.

### Excepciones a la lista de ficheros de tasks.md
- `photos/tests/test_imaging.py`: los tests del parámetro `formats` de `identify` y de la bomba de Pillow (17 casos).
- `photos/tests/images.py`: la función `bmp_declaring`, un BMP de 54 bytes que declara un tamaño, como `png_declaring`; la usan `test_imaging.py` y `test_order.py`.
- `photos/tests/conftest.py`: los fixtures `bmp` y `post_preview`. La T8a ya lo nombra, pero se anota igual: es la misma excepción de la T4 y la T7b («un módulo por capa»).

### Decisiones
- **Formato antes que dimensiones.** `spec.md:132` pone «formato» antes de «peso y dimensiones declaradas» y la vista previa sigue ese orden; `file_preview_unsupported` es un error de formato. Orden tras el lector: `file_format_unsupported`, `file_preview_unsupported`, `image_too_large`, `size_invalid`, `service_busy` y la descodificación. `identify` recibe los formatos de la operación y lanza `file_preview_unsupported` justo después de detectar el formato y antes de comprobar el tamaño, sin descodificar.
- **Segunda apertura en el caso de la bomba.** Pillow comprueba la bomba dentro de `Image.open` (`PIL/Image.py`, `_open_core` llama a `_decompression_bomb_check`) y lanza con más de 178 956 970 píxeles antes de poder decir qué formato es. Con `formats`, `identify` vuelve a abrir solo con los formatos de la operación: si salta otra vez, el formato es admitido y el error es `image_too_large`; si Pillow no lo reconoce, es `file_preview_unsupported`. Solo se vuelve a leer la cabecera: no se descodifica nada ni se toca `MAX_IMAGE_PIXELS`. La subida no cambia (sin `formats` no hay segunda apertura). Casos fijados: PNG y BMP de 12 000 × 9 000 y de 20 000 × 20 000; un `MemoryError` en la segunda apertura sale tal cual.
- **Sin orientación.** `render_preview` no orienta: HEIF, BMP y TIFF llegan con orientación 1 (HEIF y TIFF los endereza la biblioteca; BMP no tiene EXIF), y los demás formatos se rechazan antes. Lo fijan los ocho `orientation-N.heic` y un TIFF y un HEIC con orientación 6. plan.md se alineó en el mismo sentido.
- **`HttpResponse`.** La vista previa devuelve una `HttpResponse` de Django y no una `Response` de DRF: el negociador del proyecto devuelve siempre JSON y una `Response` lo renderizaría. Los errores siguen saliendo como JSON por el manejador.
- **Tamaño.** El cálculo de la reducción es `_reduced`, una función privada de `imaging.py`: `rules.py` no está en la lista de la T8a. No se agranda y redondea a entero con un mínimo de 1.
- **Parámetro `size`.** Se lee con `request.query_params.getlist("size")` y `parse_preview_size` decide; el contrato lo publica como entero opcional con `enum` de 1024 y 2048, y cualquier otro valor da 400 `size_invalid`.
- **Preámbulo repetido.** `preview_photo` repite los pasos de identificador, acceso y contador de `upload_photo`: es la segunda vez. El borrado (T8b) será la tercera y es el momento de extraerlo.

### Los dos tests corregidos tras implementar
Al pasar a verde fallaron dos tests propios, y los dos eran errores del test, no del código. Se cambiaron solo esos dos.
- `test_the_jpeg_comes_out_upright_and_without_metadata[TIFF]`: el TIFF de entrada lleva un perfil Display P3 (para que el control de APP2 tenga mordiente) y la vista previa convierte a sRGB, como dice plan.md:338. El rojo (230, 30, 30) de P3 sale (252, 0, 0) en sRGB, y el test esperaba los colores sin convertir: contradecía plan.md:338 y su propia entrada. Ahora la esperada es `COLORS` convertida de Display P3 a sRGB con `ImageCms`, con la misma tolerancia.
- `test_the_preview_parameters_are_the_asset_the_csrf_header_and_the_size`: esperaba `required: false` en el parámetro `size`, pero drf-spectacular no escribe `required` en un parámetro opcional, porque OpenAPI lo da por falso. Ahora comprueba `parameters["size"].get("required", False) is False`.

### Cómo se comprueban el color y la orientación
- **Color:** contra una conversión explícita con `ImageCms` (`p3_to_srgb` en `test_preview_api.py`): el test vigila que se convierta, no cómo convierte LittleCMS. Solo el TIFF lleva perfil; HEIC y BMP se comparan sin convertir.
- **Orientación:** los ocho `orientation-N.heic` se comprueban contra una tabla escrita a mano (`DISPLAYED_CORNERS`: qué cuadrante de `COLORS` queda en cada esquina tras aplicar cada orientación EXIF) y contra los tamaños esperados (64 × 48 de la 1 a la 4 y 48 × 64 de la 5 a la 8), y no contra lo que Pillow saca del mismo fichero. El HEIC y el TIFF con orientación 6 se construyen girando los cuadrantes y se comparan con `COLORS`.

### Pruebas de mutación
Cada mutación se hizo sobre el fichero real, con una copia fuera del repositorio, y se restauró desde esa copia con el mismo sha256. Tras cada una se ejecutó `pytest -q apps/photos` completo (1015 tests).
- `services.py`, original y restaurado, las cinco veces: `6fdcea13d3c103479067e93532e30a068399ce64669e6293731b386864f49ce8`.
- `imaging.py`, original y restaurado, las cuatro veces: `3c0b7a1c1f405738ab3a8365c598a99e04f291102cf50b64aaf40a8e1f9a154b`.

| Mutación | Mutado (sha256) | Fallos |
|---|---|---|
| P1. Abrir la vista previa a otro usuario: quitar la comprobación del propietario | `8aecf7d34c5f143f12ac9821f40f6bde99b1b4845849b09349aa4cefa337c6c4` | 6: el 403 de quien ve el bien (también staff y superusuario), el propietario que sale de la sesión, el rechazo que no lee ni cuenta y el permiso antes del límite horario |
| P2. Guardar el fichero: `preview_photo` escribe los bytes en el almacenamiento | `e582ed209dec537c0fbed8b9ddb393fd9be26259b41f0fc039ecedc1ca345c1a` | 12: nada en el almacenamiento tras una vista previa correcta, tras un formato sin vista previa, tras un fallo, tras un fichero cortado y tras el 503, y los rechazos |
| P3. Conservar los metadatos: el JPEG sale con el EXIF y el perfil del original | `0787e82b9434bf6288cc90cee028c2e8ca83c3f0d8d7c5fc268e1fdf4dafa916` | 2: HEIC (EXIF) y TIFF (perfil y EXIF); el BMP no lleva metadatos |
| P4. La vista previa deja de contar en la ventana: quitar `count_upload` | `4fac97df9ae8473550d8559c5245986116479fce35ccb253b3ad0e2747e56683` | 6: cuenta como subida (también la rechazada), la 31, el límite horario antes del cuerpo ilegible, el servicio dentro de otra transacción y el 503 que cuenta |
| P5. Quitar el guardián de descodificaciones en la vista previa | `6227416c6726120da95603dbe0f3a94aaddbcdae978e0086d9ecc1591f053261` | 3: el 503 con dos descodificaciones en curso, el 503 antes que un fichero que no descodifica y que solo `render_preview` va dentro del hueco |
| P6. Comprobar el límite horario después de leer el formulario | `55b4164e4a32588b1010fbe25c2268fe48a9a0d519b99f99556d2ca1f109f4f7` | 3: la 31 sin leer el formulario, el límite horario antes del cuerpo ilegible y el servicio dentro de otra transacción |
| P7. Quitar la comprobación de formato (`file_preview_unsupported`) | `e27d3aeab0b50a04edb6a4ae5e09cc746ad29cddadaf72dddd7c92ab3576896b` | 16: JPEG, PNG, WebP y GIF sin vista previa, los que cuentan y no guardan, y los de `identify` |
| P8. Dimensiones antes que el formato en la vista previa | `a01c65889b70794417af830f6ff5fa4a47cbc4ee89d8721c1b96669f1c627146` | 4: el PNG de 12 000 × 9 000 y el de lado 10 001, en `test_order.py` y `test_imaging.py` |
| P9. Quitar la segunda apertura en el caso de la bomba | `75f67677df4b0e24b9a87a6c6d4e94401b3a68105d7414775d11d2008d05cca0` | 3: el PNG de 20 000 × 20 000 (API y `identify`) y el `MemoryError` de la segunda apertura; el BMP de ese tamaño sigue dando `image_too_large` |

- Ninguna mutación sobrevivió.

### Hallazgos
- **T2, prueba de plataforma:** `test_heif_platform.py:62-69` compara los `orientation-N.heic` con `ImageOps.exif_transpose` del `orientation-1.heic`, es decir con una referencia de Pillow. Es una prueba de plataforma y no se cambia. La T6 (`test_imaging.py`) no compara esos ficheros con Pillow: comprueba la orientación expuesta y usa ficheros fabricados al vuelo contra `COLORS`.
- **T10, memoria de la vista previa:** `render_preview` descodifica la imagen entera, la pasa a sRGB y la aplana antes de reducirla, así que el pico de una imagen de 40 MP es el de la imagen completa más la copia. La medición del peor caso (HEIC, TIFF y BMP de 40 MP) es de la T10.
- **Aviso de Pillow:** entre unos 89 y 179 millones de píxeles Pillow avisa (`DecompressionBombWarning`) antes de que se rechace por tamaño; los tests de 12 000 × 9 000 lo silencian con un filtro. Es lo anotado en la T6.

### Sin cubrir
- `Accept: image/jpeg`: con el negociador del proyecto no debería dar 406, pero no hay test.
- Vista previa de un HEIC real de móvil y de un TIFF de varias páginas: se verá en la prueba de punta a punta de la T10.
- Tiempo y memoria de una vista previa de 40 MP: T10.

## T8b. Borrado de punta a punta

### Qué entra
- `photos/errors.py`: `PhotoNotFound`, clase vacía, sin HTTP ni valores. La vista la traduce al mismo `NotFound` que el bien no visible.
- `photos/services.py`: `delete_photo` (identificador del bien, identificador de la foto, permiso, registro y ficheros), `_delete_record` y `_delete_in_transaction`. No recibe la hora ni la lectura del cuerpo: no cuenta en la ventana horaria ni lee el formulario.
- `photos/views.py` y `urls.py`: `AssetPhotoView` (solo `DELETE`, `limits_request_body = True`, CSRF antes de autenticar) en `DELETE /api/v1/assets/<asset_id>/photos/<photo_id>/` (`asset-photo`). Responde 204 sin cuerpo y con `Cache-Control: no-store`.
- Refactor previo, en su propio commit (189f343, solo `services.py`): `_owned_asset_id` reúne el permiso sobre el bien y lo usan `upload_photo`, `preview_photo` y `delete_photo`. Con él salieron los mismos 95 fallos y los mismos 1037 tests en verde que antes. Dos mutaciones en los puntos de llamada, sin tocar el helper: `upload_photo` deja pasar a un no propietario (caen 8 tests: el 403 de quien ve el bien, también staff y superusuario, el permiso antes del límite horario y tres más de la subida) y `preview_photo` lo mismo (caen 6, los equivalentes de la vista previa).
- Ajuste de `plan.md` en su propio commit (2dd71a5): un fallo al confirmar la transacción también cuenta como fallo del borrado del registro.
- Tests: `test_delete_api.py` (nuevo) y ampliaciones de `test_permissions_api.py`, `test_order.py`, `test_failures.py`, `test_contract.py`, `conftest.py` y `apps/core/tests/test_csrf_guard.py`. Entran 95 casos nuevos y cambia un test existente, `test_the_walk_finds_the_photo_views`, que ahora incluye `AssetPhotoView`.
- Resultado: `apps/photos` con la guarda del URLconf, 1133 pasados; suite completa, 3874 pasados y 2 omitidos; `ruff check`, `ruff format --check` y `manage.py check` sin incidencias.
- Primera ejecución sin implementar: 95 fallos y 1037 pasados. Tres casos pasaban por casualidad (comprobaban «no se ha borrado nada» con la ruta ausente) y se endurecieron para exigir el estado y el código. Dos entradas de la tabla `DELETE_REJECTIONS` tenían una forma distinta de las demás y daban un error de preparación en vez de una aserción; se corrigieron antes de implementar y se revisaron el resto de tablas de casos.
- Con la ruta quitada de `urls.py`, 92 de los 95 fallan por aserción de estado o de código. Los otros tres prueban la clase de la vista o el servicio y no la ruta (`test_the_delete_view_limits_the_request_body`, el del anidado y el de la guarda de la vista).
- Contrato: `openapi.json` y `schema.gen.ts` no se tocan en esta sección; se regeneran con el visto bueno del diff. El diff contra los generados solo añade la ruta del borrado y su operación `deleteAssetPhoto`.

### Decisiones
- **Orden.** Tras el tope del cuerpo, el CSRF y la autenticación: identificador del bien (`asset_id_invalid`), identificador de la foto (`photo_id_invalid`, también con un bien que no se ve y sin llamar a `asset_access`), permiso sobre el bien (404 o 403, antes de buscar la foto) y, por último, la foto. Una foto inexistente, ya borrada o de otro bien da el mismo 404 que un bien no visible, byte a byte.
- **Bloqueo y filtro.** La foto se busca con `select_for_update` y filtrada por su identificador y por el bien: un identificador de foto de otro bien no borra nada. Los tests fijan el orden `FOR UPDATE`, `DELETE` y su pertenencia a un mismo punto de guardado.
- **Ficheros.** Se borran con `_discard` después de confirmar el registro y fuera de cualquier transacción. Si alguno falla se registra solo la clase de la excepción, se sigue con el otro y la respuesta es 204. Un fichero ya ausente no es un error.
- **Opción A (confirmación).** `_delete_record` envuelve con `_guarded` el `atomic(durable=True)` entero, como `_write_and_insert` en la subida. Un fallo al confirmar la transacción da 500 JSON `internal_error`, la foto sigue y los dos ficheros siguen. Por lo mismo, anidar el servicio dentro de otra transacción sale como `InternalPhotoError` y no como `RuntimeError`: el test del anidado se cambió antes de implementar. `_guarded` no conserva la causa, a propósito, porque lanza fuera del `except` y sin valores; el log guarda la clase.
- **Vista.** `AssetPhotoView` no declara `parser_classes = []`: no lee `request.data` y un test fija que no analiza el cuerpo.
- **Tests con `transaction=True`.** Solo el de la confirmación fallida (`test_failures.py`, con `serialized_rollback=True` para no vaciar las categorías sembradas). En un test normal el `atomic(durable=True)` del servicio es un punto de guardado dentro de la transacción del test y nunca hay un `COMMIT` real; con `transaction=True` es la transacción más externa y su `COMMIT` es real, y el test lo hace fallar una vez justo después de borrar. Los demás (ficheros fuera de la transacción, reintento tras un fallo, orden del SQL) se quedan con `django_db` normal: lo que comprueban es el orden y el efecto lógico (el registro ya no existe y no hay ningún punto de guardado abierto cuando se borra un fichero; tras el fallo del registro el mismo borrado funciona), que no dependen del `COMMIT` real.

### Límite conocido
Si la base de datos aplica la confirmación y su respuesta se pierde (corte de la conexión justo después del `COMMIT`), el cliente recibe 500 `internal_error` con la foto ya borrada y sus ficheros huérfanos; un reintento da 404. Es el riesgo de fichero huérfano que la spec ya acepta, y el comando de limpieza de la T10 lo recoge. No hay test: no se puede simular una confirmación aplicada con la respuesta perdida.

### Pruebas de mutación
Cada mutación se hizo sobre el fichero real, con una copia fuera del repositorio, y se restauró desde esa copia con el mismo sha256. Tras cada una se ejecutó `pytest -q apps/photos` completo (1108 tests, sin la guarda del URLconf). B1 se aplica en el punto de llamada de `delete_photo` y no en el helper.
- `services.py`, original y restaurado, las diez veces: `b6a6257c16ee5e30cae5367bb7ffbc9b9ebb748a732207321a26995e64dbf987`.

| Mutación | Mutado (sha256) | Fallos |
|---|---|---|
| B1. Quitar la comprobación del propietario en `delete_photo` | `5526cb50800bccb985a580fd52a329a50ab680205ab8ebac4152c1eb4d4853f6` | 7: el 403 de quien ve el bien aunque la foto no exista, staff y superusuario, el caso `stranger sees` de los rechazos, el permiso antes que una foto inexistente y el borrado que no se hace en los rechazos |
| B2. Validar el identificador de la foto después de `asset_access` | `b4fd0675b4a1113ee801e0df0c1dbdb6e6db6e3cea990d7235cf566962f96027` | 12: siete formas de identificador de foto mal formado, tres con un bien que no se ve y los dos de `test_order.py` |
| B3. No filtrar la foto por su bien | `cad07452d8a75464e8f7d0c855f4b08c350c01c9949338415821a968e2891f44` | 1: la foto de otro bien con el identificador de este da 404 y no se borra |
| B4. Quitar el bloqueo de la foto | `dbf0978fa42c82061a8243a4cbe555af67ec1870da1df69f53bb0769be5e70a6` | 2: el `FOR UPDATE` antes del `DELETE` y el mismo punto de guardado |
| B5. Contar el borrado en la ventana horaria | `6ed818f89032581e096dc5b56e5e2e6047c3293651a79078b381e419d1089b78` | 4: la ventana que no se abre, la agotada que no impide borrar, el 404 que no cuenta y el servicio dentro de otra transacción |
| B6. Dejar pasar el fallo del fichero (sin `_discard`) | `69a0beb13658113178e79086b264c8717a2db5cb486041fc0df7b20bf6608961` | 3: el 204 con un fichero que falla, con los dos que fallan y el hueco libre |
| B7a. El registro de fallos incluye `str(exc)` | `de4d96e4a57e1a7c36c4e975ddbc1e471e367257cedefedf744f6b9d5bb63fd8` | 2: los dos del registro de fallos de fichero (uno y dos ficheros) |
| B7b. El registro de fallos incluye la ruta | `79bc8e124ac979ed7b20f8d487324e137889b55a5d5e6c8c743dff70c4b8ddee` | 2: los mismos dos |
| B8. Quitar `durable=True` del `atomic` del borrado | `1546976298127eee8ed861367065b7ae91dc3e5b386566554d7385532ff90c2f` | 1: el del anidado |
| B9. Proteger con `_guarded` solo lo de dentro del `atomic` | `f0042a2597571da2ebe91f4dd79e9f62a3a9232e2473314dc5b70dd68a7bb54f` | 2: el del anidado y el de la confirmación fallida |

- Ninguna mutación sobrevivió, y en todas cayeron solo tests de la T8b.
- En B1, un no propietario no recibe `asset_id` de `asset_access`, así que el borrado no llega a hacerse: la mutación da 404 en vez de 403 y por eso solo caen los tests que fijan el 403.

### Hallazgos
- **T10, huérfanos:** los ficheros que quedan tras un borrado cuyo fichero falla o cuya respuesta se pierde son los que recoge el comando de limpieza.
- **Comentario de `_discard`:** deja de decir que un fallo «no tapa el error de origen» y dice que no cambia el resultado de la petición, porque ahora también lo usa el borrado.
- **Tabla de rechazos:** una tabla de casos con una entrada de forma distinta daba un error de preparación en dos casos y el rojo los contaba igualmente. La mutación que quita la ruta es la comprobación de que cada caso falla por una aserción.

### Sin cubrir
- Dos borrados simultáneos de la misma foto: solo se prueba por el orden del SQL (el bloqueo antes del `DELETE`); los tests no pueden abrir una segunda conexión, así que el segundo recibiendo 404 depende de que PostgreSQL serialice la fila.
- La confirmación fallida se simula con un error en `commit`; no hay un fallo real de base de datos.

## T10. Limpieza de huérfanos

### Qué entra
- `photos/cleanup.py`: `open_root` (raíz absoluta, abierta con `O_DIRECTORY | O_NOFOLLOW`), `list_candidates` (`os.scandir` sobre el descriptor de la raíz; solo ficheros regulares con nombre `^[0-9a-f]{32}-(large|thumb)\.webp$` comprobado con `fullmatch`), `find_orphans` (pura: hora inyectada, solo lo estrictamente más antiguo que el corte y sin registro), `count_records_without_files` (pura) y `delete_orphan` (repite `stat` sin seguir enlaces sobre el descriptor y borra con `os.unlink(nombre, dir_fd=…)`).
- `photos/management/commands/clean_orphan_photos.py`: `--delete` (sin él, solo lista y cuenta) y `--min-age-hours` (24 por defecto). Lista el directorio, después hace las dos consultas y por último borra. Una línea por fichero huérfano, con su nombre y sin ruta, y un resumen con cinco etiquetas: huérfanos, borrados, fallidos, ignorados y registros sin ficheros. Código de salida 0, o `CommandError` tras imprimir el resumen si algún borrado falla.
- `photos/selectors.py`: `existing_storage_keys` y `storage_keys_created_before`, una consulta cada uno.
- Tests: `test_cleanup_command.py` (nuevo), 30 casos. Sin migración, contrato ni Docker. El comando no se ha ejecutado fuera de los tests.
- Resultado: `apps/photos`, 1138 pasados; suite completa, 3904 pasados y 2 omitidos; `ruff check`, `ruff format --check` y `manage.py check` sin incidencias; el esquema generado con `spectacular --validate --fail-on-warn` es idéntico a `openapi.json` (la API no cambia).
- Rojo previo: contra esqueletos que no hacen nada, 30 fallos por aserción de comportamiento y ninguno pasado. Una primera versión con una guarda de «el comando no existe» daba 25 fallos; se quitó porque los tests de rechazo y de edad menor que 1 habrían pasado sin implementar al lanzar el comando desconocido un `CommandError`. Los tests de «se conserva» llevan un huérfano antiguo de control que sí tiene que desaparecer, para que no los satisfaga un comando vacío.

### Decisiones
- **Corte.** El corte es la hora menos la antigüedad. Un fichero se borra solo si su `mtime` es estrictamente menor; con la edad exacta se conserva. El test de frontera usa la hora inyectada en `find_orphans`.
- **Edad menor que 1.** Se rechaza con `CommandError` antes de abrir la raíz y sin tocar nada.
- **Raíz.** Una raíz relativa, que no existe, que no es un directorio o que es un enlace simbólico da el mismo `CommandError` fijo, sin ruta.
- **Registros sin ficheros.** Un registro creado estrictamente antes del corte está sin ficheros si le falta alguno de los dos en el listado. Solo se cuenta. Un fichero que es un enlace simbólico no figura en el listado.
- **Resultado de cada borrado.** `delete_orphan` devuelve borrado, omitido (ya no es un fichero regular o ya no es antiguo) o fallido. El omitido no cuenta como borrado ni como fallido.
- **Registro.** Cada borrado fallido deja un registro ERROR en `apps.photos` con solo la clase de la excepción, sin traza, nombre ni ruta. El `stdout` lleva nombres de fichero y nunca la ruta.
- **Orden.** El directorio se lista antes de consultar la base de datos. Un hook sobre `os.scandir` crea el registro justo al terminar el listado: con el orden contrario el fichero se borraría.

### Pruebas de mutación
Cada mutación se hizo sobre el fichero real, con una copia fuera del repositorio, y se restauró desde esa copia con el mismo sha256. Tras cada una se ejecutó `pytest -q apps/photos` completo (1138 tests).
- `cleanup.py`, original y restaurado, las seis veces: `8b560f67d1eb866073da586c99db43c049fc44a692abf6805a2815bafd2ca3b0`.
- `clean_orphan_photos.py`, original y restaurado, las dos veces: `3238cb910e277f647e4d3ab7c1b3e98f2e72117a78803e84b5672bed8f00b930`.

| Mutación | Mutado (sha256) | Fallos |
|---|---|---|
| M1. No repetir la comprobación antes de borrar | `0f2185add2fe7935851d474fd94802b3cf1bee736ebb27f3aeffa1196b19657e` | 2: el fichero que pasa a ser un enlace simbólico tras el listado y el que se toca tras el listado |
| M2. Consultar la base de datos antes de listar el directorio | `afa3c6274c2cf440e4e7ed093158bd8afcdf9ad9dff7accdf8248f80d09b1fa5` | 1: el registro creado tras el listado conserva su fichero |
| M3. `is_file()` siguiendo enlaces | `96b34c20e5abd1471663cd611e989f07d8bc1127048f87393cdbe26f492c683b` | 1: los enlaces simbólicos (cae por el resumen, que cuenta un huérfano más y un ignorado menos; la repetición de la comprobación salva el fichero) |
| M4. El nombre con `match` en lugar de `fullmatch` | `e2677a943134a02bad1d5989d1ff9f59ce34aa508ab5f6bc61f5371152dee80a` | 1: los nombres fuera del patrón (el del salto de línea final) |
| M5. Borrar con la edad exacta (`<=`) | `0ecf3053b05bf80219953567781ffee9e1c744bd634b66e1cb25295c67c5f37f` | 1: la edad exacta se conserva |
| M6. Aceptar una raíz que es un enlace simbólico | `17c1eccf53dcaa601bbd8405775504b4c83e170b9bf36581af37f82e6ab13f00` | 2: la raíz enlace simbólico, en modo de prueba y con `--delete` |
| M7. El registro del fallo incluye `str(exc)` | `05b025a69196139dd49934ca4940f61d93fde5c567cf72308f30bd255214dab7` | 1: el borrado fallido que no debe filtrar la ruta ni el mensaje |
| M8. El modo por defecto borra | `e1b1f1a91a378096cc1217ceacb9c0b9a4fb0534bf4b98425d5fd4a15a35a07f` | 2: el modo de prueba que no borra y los registros sin ficheros en modo de prueba |

- Ninguna mutación sobrevivió y en todas cayeron solo tests de `test_cleanup_command.py`.
- Para ver qué aserción mata a M3 se repitió esa mutación sobre su test, con la copia y la restauración comprobadas (mismo sha256 original).

### Hallazgos
- **Una ejecución de `apps/photos` terminó con un error fatal de Python** (el volcado de `faulthandler` acababa en `/usr/local/bin/pytest`, con las extensiones nativas de Pillow, pillow-heif y psycopg cargadas), justo después de reescribir los ficheros del comando. Se perdió el principio de la salida y no se reprodujo en las 14 ejecuciones siguientes de `apps/photos` (6 sin mutar, con 1138 pasados cada una, y las 8 de las mutaciones). Queda sin explicar; si vuelve a aparecer, guardar la salida completa.
- **Rojo con aserciones de pytest-django:** dos tests de una consulta fallan con «Expected to perform 1 queries but 0 were done», que no es un `AssertionError` de Python pero sí un fallo de comportamiento.
- **Consultas con muchas claves:** `existing_storage_keys` recibe todas las claves del directorio en un `IN`. Con la escala de la demo no importa; con miles de ficheros habría que trocearlo.
- **Un fichero que desaparece durante la ejecución** (el borrado de una foto o el descarte de una subida fallida a la vez): si desaparece entre el listado y su `stat`, `DirEntry.stat` lanza `FileNotFoundError` y el comando aborta con traza antes de borrar nada; si desaparece antes del borrado, cuenta como fallido y el comando termina con `CommandError`. No se pierde nada. Antes de programar el comando (011) hay que tratar `FileNotFoundError` como omitido.

### Sin cubrir
- Que el comando funcione con el volumen real: no se ha ejecutado fuera de los tests y la raíz de los tests es una carpeta temporal.
- Un fichero presente con nombre válido pero que es un enlace simbólico al contar los registros sin ficheros.
- Dos ejecuciones del comando a la vez, un fallo de permisos al listar y un directorio con millones de entradas.
- El valor de `--min-age-hours` que no es un entero lo rechaza el analizador de argumentos de Django con su propio texto; un entero tan grande que desborda la fecha (`OverflowError`) da una traza y no se borra nada.

## T10. Medición del peor caso
Commit `d2a734c` (`test_measurement.py`, 40 casos que se omiten sin `--run-measurement`) y, en la vuelta de correcciones, `24b242a` (15 casos más: 55 en total). Medido el 01-12-2026.

### Entorno y método
- Portátil de desarrollo: AMD Ryzen 7 5700U, 16 hilos, 22 868 MB de memoria; contenedor del backend con la BD de test; Pillow 13.0.0, pillow-heif 1.9.0, libheif 1.23.7 y libjpeg-turbo 3.2.0. La carga de la máquina durante la tanda fue de 1,6 a 4,9, así que las medidas son ruidosas.
- Ficheros **sintéticos** de 8000 × 5000 (40 000 000 px), generados en un subproceso del contenedor, con ruido de semilla fija (20261201) ampliado y lo más cerca posible del tope de 15 728 640 bytes. Tamaños: JPEG q95 14 620 817 (93 %), PNG 15 324 532 (97 %), TIFF con deflate 14 941 032 (95 %), TIFF con deflate y orientación 6 14 658 212 (93 %), WebP q80 13 088 346 (83 %), GIF 14 066 941 (89 %), BMP de 1 bit 5 000 062 (32 %, es lo que mide) y HEIC con x265 13 334 181 (85 %). Con más detalle, libwebp falló con «encoding error 6» en 40 MP, así que el WebP no llega al tope: es el máximo que se consiguió sin error, no una cota.
- Cinco peticiones seguidas por caso, a través del cliente de test y de la vista real, con almacenamiento en una carpeta temporal. Recortes de 6667 × 5000 (horizontal) y 3750 × 5000 (vertical); vista previa de 2048 con TIFF, TIFF con orientación 6, BMP y HEIC. Además, dos descodificaciones a la vez en dos hilos (`render_photo` y `render_preview`): la petición completa solo se mide de una en una, porque en los tests un segundo hilo abriría su propia conexión a la BD y la red está bloqueada.
- Tiempo de pared y de CPU por petición. Memoria: muestreador de `VmRSS` cada 10 ms (pico propio, el máximo menos el valor justo antes) y `VmHWM` reiniciado antes de cada petición, que coincide con el muestreador con 1 o 2 MB de diferencia. El pico propio incluye el cuerpo de la petición en memoria (unos 30 a 45 MB, sin cuantificar con exactitud).

### Resultados por caso
Horizontal / vertical. Tiempos en segundos; pico propio en MB.

| Caso | Mediana | Máximo | Pico propio |
|---|---|---|---|
| Subida JPEG | 0,90 / 0,80 | 1,09 / 1,03 | 336 / 304 |
| Subida PNG | 1,12 / 1,03 | 1,31 / 1,23 | 341 / 305 |
| Subida TIFF | 0,90 / 0,81 | 1,08 / 0,99 | 343 / 306 |
| Subida TIFF con orientación 6 | 1,06 / 0,97 | 1,24 / 1,13 | 342 / 341 |
| Subida WebP | 1,84 / 1,77 | 2,04 / 1,93 | 655 / 656 |
| Subida GIF | 0,80 / 0,76 | 1,00 / 0,91 | 246 / 252 |
| Subida BMP | 0,64 / 0,62 | 0,80 / 0,74 | 219 / 234 |
| Subida HEIC | 2,03 / 1,96 | 2,26 / 2,18 | 348 / 319 |
| Vista previa TIFF (2048) | 0,73 | 0,88 | 338 |
| Vista previa TIFF con orientación 6 | 0,82 | 1,01 | 341 |
| Vista previa BMP | 0,56 | 0,71 | 219 |
| Vista previa HEIC | 1,97 | 2,12 | 353 |

Dos descodificaciones a la vez (hilo más lento de la ronda más lenta; pico máximo de tres rondas):

| Caso | Mediana | Máximo | Pico propio |
|---|---|---|---|
| Subida JPEG | 0,92 | 1,01 | 603 |
| Subida PNG | 1,13 | 1,25 | 611 |
| Subida TIFF | 0,89 | 1,04 | 615 |
| Subida TIFF con orientación 6 | 1,05 | 1,22 | 614 |
| Subida WebP | 2,08 | 2,13 | 1251 |
| Subida GIF | 0,83 | 0,87 | 425 |
| Subida BMP | 0,69 | 0,72 | 407 |
| Subida HEIC | 2,23 | 2,26 | 625 |
| Vista previa TIFF | 0,76 | 0,82 | 610 |
| Vista previa TIFF con orientación 6 | 0,80 | 0,97 | 643 |
| Vista previa BMP | 0,60 | 0,66 | 415 |
| Vista previa HEIC | 2,04 | 2,10 | 639 |

### Umbral de tiempo
- Objetivo de 10 s y techo de 20 s (plan.md). El máximo medido es **2,26 s** (HEIC, subida, primera petición, en frío): 2,26 × 1,5 = 3,39 s, redondeado hacia arriba al segundo.
- **Umbral fijado: 4 s**, como aserción de `test_measurement.py`. Sirve de alarma de regresión, no de garantía: los ficheros son sintéticos (ruido ampliado, que descodifica rápido) y una foto real con más entropía o la CPU de un VPS pueden tardar más. En la 011 se vuelve a medir en el VPS.
- El tiempo de CPU es casi igual al de pared (la descodificación es de un solo hilo) y con dos hilos es casi el doble.

### Memoria
- Regla de parada: pico propio de 640 MB con una descodificación y de 1300 MB con dos a la vez.
- Los formatos de esta primera tanda la cumplen salvo uno. **WebP la supera con una descodificación: 656 MB frente a 640 MB, por 16 MB (2,5 %).** Con dos a la vez son 1254 MB (`VmHWM` reiniciado: 1253,6), el 96 % de la regla. **El responsable lo acepta (01-12-2026)**, y queda anotado en plan.md.
- **Causa del WebP.** Visto en el código de Pillow: `WebPImagePlugin.py` usa `WebPAnimDecoder` también para los WebP estáticos. Hipótesis, sin verificar: que libwebp guarde dos lienzos. No se ha comprobado con un perfil de memoria.
- **Para la 011**: el pico se multiplica por cada worker. Con gunicorn síncrono, el pico por worker es el de una descodificación (unos 700 MB, el del PNG RGBA, más la base de Django); con hilos, el de dos (1355 MB, también el del PNG RGBA, más la base de Django). El límite de memoria del contenedor debe fijarse con ese dato y volver a medirse en el VPS.
- **TIFF con orientación 6.** La T6 sospechaba que Pillow lo endereza después de descodificar con una copia y que el pico se acercaría al doble. No se confirma con este fichero: 342 MB frente a 343 MB del TIFF sin orientación (341 MB frente a 338 MB en la vista previa).
- Resto de formatos: unos 220 a 350 MB con una descodificación y unos 410 a 640 MB con dos (la estimación del plan era de 320 MB y 650 MB).
- Los ficheros de la medición no se versionan.

### Casos de ataque añadidos (vuelta de correcciones)
Commit `24b242a`. Tres formatos que el tope de 15 MiB deja pasar con 40 000 000 px, con el mismo arnés, el mismo subproceso, las mismas repeticiones y los mismos recortes que arriba (horizontal de 6667 × 5000 y vertical de 3750 × 5000); la vista previa de 2048 solo se mide para el TIFF, porque el PNG y el JPEG no tienen vista previa. Ficheros sintéticos de 8000 × 5000, con la misma textura de bloques aleatorios y ajustados para llenar el tope:
- PNG RGBA con transparencia parcial: 13 849 982 bytes (88 %).
- TIFF gris de 16 bits (`I;16`) con deflate: 10 399 860 bytes (66 %).
- JPEG CMYK de calidad 90 con un perfil ICC de CMYK fabricado a mano (un test comprueba que lcms2 lo convierte, así que la medición recorre el camino de lcms2 y no el de reserva): 14 279 827 bytes (91 %).
Ejecutados el 01-12-2026 con `--run-measurement`, a un fichero: 11 tests pasados en 83 s.

Una descodificación (horizontal / vertical; tiempos en segundos; pico propio en MB):

| Caso | Mediana | Máximo | Pico propio |
|---|---|---|---|
| Subida PNG RGBA | 1,50 / 1,22 | 1,71 / 1,23 | **700** / 393 |
| Subida TIFF gris de 16 bits | 0,88 / 0,76 | 0,90 / 0,78 | 327 / 228 |
| Subida JPEG CMYK con ICC | 2,22 / 1,57 | 2,26 / 1,59 | 314 / 256 |
| Vista previa TIFF gris de 16 bits (2048) | 0,85 | 0,88 | 391 |

Dos descodificaciones a la vez (recorte horizontal):

| Caso | Mediana | Máximo | Pico propio |
|---|---|---|---|
| Subida PNG RGBA | 1,69 | 1,71 | **1355** |
| Subida TIFF gris de 16 bits | 0,96 | 0,98 | 649 |
| Subida JPEG CMYK con ICC | 2,32 | 2,37 | 591 |
| Vista previa TIFF gris de 16 bits | 0,85 | 0,90 | 749 |

- **El PNG RGBA supera la regla de memoria**: 700 MB frente a 640 MB con una descodificación (+60 MB, 9 %) y 1355 MB frente a 1300 MB con dos (+55 MB, 4 %). **El responsable acepta el exceso (01-12-2026)**, como el del WebP. Los otros dos formatos la cumplen, y el tiempo máximo de los tres (2,37 s, JPEG CMYK con dos a la vez) queda por debajo de los 4 s.
- La causa del RGBA se ve en el código (`_flatten_to_srgb` convierte el recorte a RGBA, saca el canal alfa, convierte a RGB y compone sobre un lienzo blanco, con varias copias vivas a la vez); no se ha medido por separado. Componer con una máscara sobre el lienzo blanco bajaría el pico, pero no se aplica.
- Estimaciones hechas antes desde el código: unos 600 a 700 MB para el RGBA (medido: 700), unos 450 MB para el gris de 16 bits (medido: 327 y 391 en la vista previa) y unos 450 MB para el CMYK (medido: 314).
- Los ficheros siguen sin versionarse.

## T10. pip-audit
- Ejecutado el 01-12-2026, al cerrar la T10, en un contenedor desechable (`--rm`), con el sistema de ficheros de solo lectura y un tmpfs para la instalación, y con el lock del repositorio montado en solo lectura. El lock del repositorio y el de la imagen son el mismo fichero (sha256 `022c6907d687ebd7a09a55be4bfea390c448ddf352668f5f598b2d86998aed34`, 441 líneas de hash).
- `pip-audit 2.10.1` con `--require-hashes` y `--disable-pip` sobre ese lock: «No known vulnerabilities found», salida 0, **0 avisos**. La versión de `pip-audit` no está fijada: es una herramienta desechable, no una dependencia del proyecto.
- Versiones de las bibliotecas C de las ruedas, leídas dentro de la imagen:

| Rueda | Biblioteca | Versión |
|---|---|---|
| Pillow 13.0.0 | interfaz libjpeg | 6.2 |
| | libjpeg-turbo | 3.2.0 |
| | zlib | 1.3.1 |
| | libtiff | 4.7.2 |
| | libwebp | 1.6.0 |
| | lcms2 | 2.19 |
| pillow-heif 1.9.0 | libheif | 1.23.7 |
| | libde265 | 1.1.3 |
| | x265 (codificador; no se usa) | 4.3 |

- **Limitación.** `pip-audit` solo compara las versiones de los paquetes de Python (Pillow, pillow-heif, Django…) con una base de avisos. No audita las bibliotecas C que van dentro de las ruedas: un fallo en libjpeg-turbo, libwebp, libtiff, lcms2, libheif o libde265 solo saldría si el aviso se publicara contra el paquete de Python. Las versiones anteriores quedan anotadas, pero su revisión contra los avisos de cada proyecto no está hecha y es de la auditoría de seguridad antes de lanzar.

## T10. Prueba de punta a punta con ficheros reales
Fecha: 01-12-2026. Servidor de desarrollo en `127.0.0.1:8000`, con la migración `photos.0001` aplicada en la BD de desarrollo, y la sesión del propietario de demostración abierta por el responsable. El fichero de cookies y los ficheros reales estaban fuera del repositorio y no se versionan. La contraseña no se usó.

- **Ficheros reales** (fuera del repositorio): un HEIC de un iPhone 12 Pro, de 3024 × 4032 ya orientado (giro del contenedor 6), con GPS y perfil ICC y sin `nclx`; y dos JPEG de un Pixel 10 de 9,02 MP, con GPS e ICC y sin Ultra HDR, de 4000 × 2256 (horizontal) y 2256 × 4000 (vertical), ambos con orientación EXIF 1.
- **Vista previa del HEIC** (`size=1024`): 200, `image/jpeg`, 768 × 1024, 376 472 bytes, baseline y 4:2:0, sin APP1, APP2, APP13 ni COM y sin cadenas Exif ni XMP; con `Cache-Control: no-store` y `X-Content-Type-Options: nosniff`.
- **Subidas** (las tres con 201, `{id, width: 1600, height: 1200}` y `Cache-Control: no-store`):
  - HEIC con recorte vertical 312, 416, 2400, 3200: versión grande de 381 952 bytes, miniatura de 22 672 bytes.
  - JPEG horizontal con recorte 500, 3, 3000, 2250: 151 920 y 10 942 bytes.
  - JPEG vertical con recorte 300, 1000, 1500, 2000: 39 888 y 4 844 bytes.
- **Inspección dentro del contenedor, en el volumen**, de las seis salidas: WebP, RGB, 1600 × 1200 y 400 × 300 (4:3 exacto), un solo chunk «VP8 », sin banderas ni marcas de EXIF, XMP o ICC en los bytes, Pillow sin `exif`, `icc_profile` ni `xmp` y `getexif` vacío, y RIFF con tamaño coherente. Las salidas verticales tienen franjas blancas laterales y la horizontal no.
- **El original no queda en disco**: el volumen estaba vacío tras la vista previa y el directorio temporal del contenedor tenía las mismas 6 entradas antes y después de la vista previa y de cada subida.
- **Revisión visual del responsable** de la vista previa y de las tres versiones grandes: derechas, con el recorte pedido y con franjas en las verticales.
- **Borrado**: 204 las tres veces; el volumen vuelve a estar vacío y los seis ficheros desaparecen; repetirlo da 404 con `{"code":"not_found"}`. Cierre de sesión 204 y sesión anónima después (`{"user": null}`).
- **Efecto residual**: la fila de `photos_photouploadwindow` del propietario de demostración queda con el contador en 4 de 30 (una vista previa y tres subidas), que caduca sola a la hora. Las tres filas de `photos_photo` se crearon y se borraron.
- **Incidencia de procedimiento**: la primera caja de la lista pública (15 × 9 grados) superaba el límite de superficie de la zona (6 grados cuadrados) y no devolvió la lista. Se rehízo con una caja de 0,1 × 0,1 grados alrededor de los bienes de demostración, que devolvió 200 con 24 bienes. No es un fallo del código.
- **Límites de la prueba**:
  - El recorte fue el de rectángulos conservadores dentro de la imagen y proporción exacta; no lo eligió el responsable. En la 021 lo elige el usuario en el editor.
  - La muestra HEIC es pública (nom-exif, iPhone 12 Pro, sha256 `3ed5c84bd8d26970df43209f128cd8eb2ec164901ea1de38d5932de49ce32e6a`), no una foto del responsable. El riesgo de un HEIC con `nclx` y sin perfil ICC sigue sin probarse con un fichero real.
  - La prueba no compara el GPS del original con la salida, porque no se imprimen coordenadas: la ausencia de metadatos se decide por estructura. La prueba de mecanismo de RF-9, con un centinela de GPS, la cubre.
- **Hallazgo de producto**: en una foto vertical el contenido ocupa unos 900 de los 1600 px de ancho y el resto son franjas blancas (decisión de la spec, RF-7). Se revisa en la 021 o la 023, no en la 010.

## T10. Calidad
Salida de cada orden guardada en un fichero antes de leerla.
- `pytest -q` completo en el contenedor al cerrar la T10: 3904 pasados y 42 omitidos (2 de siempre y los 40 casos de la medición), 72 s. Tras la vuelta de correcciones: **4107 pasados y 57 omitidos** (2 de siempre y los 55 casos de la medición), 95 s. Son 203 tests más: limpieza 5, orientación del PNG 15, confirmación de la subida 2, lienzo de grid e iovl 172, nombre del fichero 2, orientaciones del TIFF 6 y vista previa con 10 fotos 1.
- `ruff check .`: «All checks passed!». `ruff format --check .`: 208 ficheros ya formateados. Igual tras la vuelta de correcciones.
- `manage.py check` (con `DJANGO_ENV=test`): «System check identified no issues».
- Desfase del contrato: el esquema regenerado con `spectacular --validate --fail-on-warn` es idéntico a `backend/openapi.json` (`diff` sin salida) y `openapi.json` y `schema.gen.ts` no cambian. Repetido tras la vuelta de correcciones: sin diferencias.
- `vitest run`: 39 ficheros y 1383 tests pasados. `npm run build`: correcto, con el aviso conocido de un chunk de más de 500 kB (maplibre-gl, carga diferida en la 011).
- `eslint src/api/schema.gen.ts`: 0 errores y 1 aviso, porque la configuración del proyecto ignora ese fichero generado («File ignored because of a matching ignore pattern»). El fichero no se analiza.
- El frontend no ha cambiado desde el cierre de la T10: `vitest`, `build` y `eslint` no se han repetido en la vuelta de correcciones.

## T10. Índice de las pruebas de mecanismo
Los RF de mecanismo de la spec (RF-2, RF-4, RF-9, RF-10, RF-11 y RF-12) y el guardián. Cada mutación se hizo sobre el fichero real, con una copia fuera del repositorio, y se restauró con el mismo sha256; las tablas completas, con el sha256 del original y el de cada mutado, están en las secciones citadas. Ninguna mutación sobrevivió.

| RF | Sección | Qué se mutó | Tests que fallan |
|---|---|---|---|
| RF-2 (permiso antes de leer, CSRF) | T7b, pruebas de mutación, 1 y 2 | Quitar la comprobación del propietario (`ef833c69db8959ad9a56eb1bd9e9eeddc3490716bbd896331ed8c01dd516bdab`) y moverla después de leer el formulario (`5aedeaca1ea357c3068302151f02a2b960eb9b45e30ce5751286afaa6cb99595`) | 8 y 4 |
| RF-2 | T8a, P1 · T8b, B1 y B2 | Lo mismo en la vista previa (`8aecf7d34c5f143f12ac9821f40f6bde99b1b4845849b09349aa4cefa337c6c4`) y en el borrado (`5526cb50800bccb985a580fd52a329a50ab680205ab8ebac4152c1eb4d4853f6`); validar el id de la foto después del acceso (`b4fd0675b4a1113ee801e0df0c1dbdb6e6db6e3cea990d7235cf566962f96027`) | 6, 7 y 12 |
| RF-2 | T3, pruebas de mecanismo | El CSRF previo a la autenticación nunca se aplica (`350e69a3fa691f77e2127fd2fa0041dcc48a3b65e5e4daf3a358c3379deccf23`) | 3 |
| RF-4 | T3, pruebas de mecanismo | `RequestBodyLimitMiddleware` fuera de `MIDDLEWARE` (`f25d98a6ba9d3b01a52fc36874c8c473d3a1b99fa27b991594f95de914c1e5f7`) | 10 |
| RF-4 | T6, pruebas de mecanismo | Quitar la comprobación del tamaño declarado antes de descodificar (`6d8b84611a313c293d892d882ffac1b2c110eda38923e69b55dcb6fed80d8d0a`) y no leer las `ispe` del HEIF (`a1d5e91a137f2e28f0b59bf559e679b327c8a89f435e8769fbaf28e81a19f345`) | 1 y 9 |
| RF-4 | T7a, b · T8a, P8 y P9 | Corte en 15 728 641 en vez de 15 728 640 (`d93fd133a6383b00e06715e905193a163de192e51445f98eccdab76242f4e103`); dimensiones antes que el formato (`a01c65889b70794417af830f6ff5fa4a47cbc4ee89d8721c1b96669f1c627146`); quitar la segunda apertura (`75f67677df4b0e24b9a87a6c6d4e94401b3a68105d7414775d11d2008d05cca0`) | 4, 4 y 3 |
| RF-9 | T6, pruebas de mecanismo | Pasar `exif` (`a907ef6a6e0a122d5f5bfa1050138872737e6de10c050cf023f44d02a2e58683`) o `icc_profile` (`7dc9e9ecb3bac1a6c11873907ea213f4d043af55b270784b353249c865b4857c`) del original al guardar; guardar con canal alfa (`e6fadb9a5aa85aac80c4d4d143d76cf971161eeb2090995619cede7ef5016fd2`) | 9, 9 y 5 |
| RF-10 | T7a, a | El lector usa los manejadores por defecto de Django (`1d19c7cd65a18e030b4682385db5b749021cc227275f46f6c4a190e85d784711`) | 19 |
| RF-10 | T7b, 5 | Quitar la línea que vacía `POST` antes de `CSRFCheck` (`b4ed2f3d24fb29b17ab59a1a418522ad15e57e2ee0a26f924e8c73103eaf9c4f`) | 80 |
| RF-11 | T8a, P1 a P7 | Abrir a otro usuario, guardar el fichero (`e582ed209dec537c0fbed8b9ddb393fd9be26259b41f0fc039ecedc1ca345c1a`), conservar metadatos (`0787e82b9434bf6288cc90cee028c2e8ca83c3f0d8d7c5fc268e1fdf4dafa916`), no contar en la ventana, quitar el guardián, comprobar el límite después de leer y quitar `file_preview_unsupported` | 6, 12, 2, 6, 3, 3 y 16 |
| RF-12 | T7b, 3 | Quitar el límite horario (`681d8fe79dc10756755445d573d7147174d7c0f4007e289209bd7d50e3312b16`) | 14 |
| RF-12 | T8a, P4 y P6 · T8b, B5 · T4 | No contar la vista previa (`4fac97df9ae8473550d8559c5245986116479fce35ccb253b3ad0e2747e56683`); comprobar el límite después de leer el formulario (`55b4164e4a32588b1010fbe25c2268fe48a9a0d519b99f99556d2ca1f109f4f7`); contar el borrado (`6ed818f89032581e096dc5b56e5e2e6047c3293651a79078b381e419d1089b78`); quitar `select_for_update` (`51789035799b3689f5e26d86750926e4043dadec76c9f856549ef963780e6219`) o `durable=True` (`5326923c976bc1f688d2ecd563f69a15a4452c3286a946a7aab82eb47d3bae23`) del contador | 6, 3, 4, 3 y 1 |
| Guardián (`DecodeSlots`) | T7b, 4 · T8a, P5 | Quitar el guardián de descodificaciones, en la subida (`254bb45282fdbc551c56b95e5397703d6bfd6b66ca2a45150df8d04ccc91b0fa`) y en la vista previa (`6227416c6726120da95603dbe0f3a94aaddbcdae978e0086d9ecc1591f053261`) | 5 y 3 |

Otras mutaciones, con su sha256 en su sección: RF-13 y RF-14 (T8b, B3, B4 y B6 a B9) y el comando de limpieza (T10, M1 a M8).

## T10. Veredicto de los 14 RF
**Ningún RF incumple.** Doce cumplen y dos cumplen con un límite que se anota abajo (RF-9 y RF-13). Validado con `/sdd-validate` (tres revisores, sin bloqueantes); la 010 no tiene pantalla y no hay verificación en navegador.

| RF | Veredicto | Test | Evidencia |
|---|---|---|---|
| RF-1. Guardar la foto con sus dos versiones | Cumple | `test_upload_api.py`, `test_serializers.py` | T7b; prueba de punta a punta (tres subidas, 201) |
| RF-2. Permiso antes de leer el fichero | Cumple | `test_permissions_api.py`, `test_order.py`, `test_csrf.py`, `test_csrf_guard.py` | T3, T7b, T8a y T8b; índice de mutaciones (RF-2) |
| RF-3. Formatos por contenido | Cumple | `test_imaging.py`, `test_upload_api.py`, `test_heif_platform.py`, `test_pillow_platform.py` | T1, T2 y T6; el HEIC y los dos JPEG reales se aceptaron |
| RF-4. Límites de entrada | Cumple | `test_upload.py`, `test_body_limit.py` (core), `test_rules.py`, `test_imaging.py`, `test_order.py` | T3, T6, T7a y T8a; índice de mutaciones (RF-4). Los móviles de 48 a 50 MP se rechazan por el tope de 40 megapíxeles que fija la spec. El lienzo de cada ítem `grid` e `iovl` se lee de su carga útil (en `mdat` o en `idat`) y pasa por los mismos topes antes de descodificar; el lector rechaza como formato no admitido lo que no puede leer y los ids o cajas `iinf`, `iloc` o `idat` repetidos. Control real con un solo HEIC, de iPhone (grid con la carga en `idat`, `iloc` de versión 1, una extensión), aceptado; sin HEIC de otros fabricantes. Pendiente: el HEIC de 12 000 × 9 000 con `clap` no se ha vuelto a pasar por el código nuevo (lo cubren las `ispe` cambiadas a mano) |
| RF-5. Límite de 10 fotos | Cumple | `test_limits.py`, `test_concurrency.py` | T7b. La carrera (dos subidas con 9 fotos) se verifica con el orden del SQL (`FOR UPDATE` antes del recuento y de la inserción), que es el método que fija la spec, porque el aislamiento de red de los tests impide una segunda conexión |
| RF-6. Orientación | Cumple | `test_rules.py`, `test_imaging.py` | T5 y T6; la foto de iPhone con giro 6 salió derecha en la prueba de punta a punta; un PNG con el `eXIf` tras los datos y un TIFF con las orientaciones 3, 5, 6, 7 y 8 salen derechos. Queda: WebP solo con las orientaciones 6 y 3; MPO con orientación y WebP animado sin probar; `test_heif_platform.py` compara los HEIC con `exif_transpose` de Pillow como referencia |
| RF-7. Recorte y relleno | Cumple | `test_imaging.py` | T6; prueba de punta a punta (franjas blancas en las verticales, revisadas por el responsable) |
| RF-8. Rectángulo de recorte | Cumple | `test_rules.py`, `test_upload_api.py` | T5 y T7b; recorrido de los 33 602 rectángulos válidos |
| RF-9. WebP sin metadatos, 4:3 | Cumple con límite | `test_metadata.py`, `test_imaging.py` | T6; índice de mutaciones (RF-9); prueba de punta a punta (seis salidas sin metadatos). Límite: un HEIC con color `nclx` y sin perfil ICC no se convierte a sRGB y no se ha probado con un fichero real |
| RF-10. El original no queda en disco | Cumple | `test_temp_files.py`, `test_upload.py` | T7a y T7b; índice de mutaciones (RF-10); prueba de punta a punta (directorio temporal sin entradas nuevas) |
| RF-11. Vista previa | Cumple | `test_preview_api.py`, `test_imaging.py` | T8a; índice de mutaciones (RF-11); prueba de punta a punta (HEIC real, 768 × 1024, sin metadatos); la vista previa no lleva el límite de 10 fotos (test) |
| RF-12. Límite horario | Cumple | `test_window.py`, `test_upload_counter.py`, `test_rules.py` | T4, T7b, T8a y T8b; índice de mutaciones (RF-12). La serialización del contador y la carrera de la primera fila se verifican con el orden del SQL, por la misma razón que la carrera de RF-5, y la carrera entre procesos es un riesgo que la spec acepta para la demo. El contador queda en 4 de 30 en la BD de desarrollo |
| RF-13. Borrado | Cumple con límite | `test_delete_api.py` | T8b; prueba de punta a punta (204, ficheros ausentes, 404 al repetir). Límite conocido de la T8b: si la BD aplica la confirmación y la respuesta se pierde, el cliente recibe 500 con la foto ya borrada y sus ficheros huérfanos |
| RF-14. Fallos sin fotos a medias | Cumple | `test_failures.py`, `test_cleanup_command.py` | T7b, T8b y T10. Los huérfanos son un riesgo que la spec acepta, y su borrado no se prueba en este RF. Un fallo de la confirmación de la subida conserva los ficheros (un huérfano antes que un registro sin ficheros). El comando de limpieza trata como omitido un fichero que desaparece entre el listado y su `stat` o antes de borrarlo; no se ha ejecutado con el volumen real |

## Validación (`/sdd-validate`) y vuelta de correcciones
Validación del 01-12-2026 con tres revisores en paralelo (calidad, seguridad y documentación de las librerías) sobre el diff de la rama contra `dev`, con la comprobación de la spec RF por RF. La 010 no tiene pantalla: no hay verificación en navegador y su comprobación de interfaz es la petición real de la T10. Resultado: sin bloqueantes y 15 hallazgos (9 importantes y 6 opcionales agrupados). Vuelta de correcciones cerrada el 01-12-2026.

| Hallazgo | Estado | Commit o decisión |
|---|---|---|
| A. El orden de las comprobaciones de la spec no era el del código | Cerrado | `0e13b6f` (`spec.md` y `architecture.md`); el test que faltaba (la vista previa no lleva el límite de 10), `f32c112` |
| B. Un fallo de la confirmación de la subida borraba los ficheros y podía dejar un registro sin ficheros | Cerrado | `4f08580` (se conservan los ficheros: un huérfano antes que un registro roto) |
| C. La limpieza abortaba si un fichero desaparecía | Cerrado | `617017e` |
| D. La orientación de un PNG con el `eXIf` tras los datos | Cerrado | `6661788` (lector de chunks sin descodificar, con tope de 10 000 chunks) |
| E. Memoria con PNG RGBA, TIFF de 16 bits y CMYK | Medido y aceptado | `24b242a`; exceso del PNG RGBA aceptado por el responsable el 01-12-2026 |
| F. El lienzo de los ítems grid e iovl de un HEIC | Cerrado | `0ae2320`; control real con un HEIC de iPhone |
| G. Cuerpo grande a una URL inexistente | A la 011 | Tope del cuerpo en el proxy para todas las rutas (`docs/security.md`) |
| H. Error fatal de pytest sin explicar | No reproducido y aceptado | 24 pasadas más con `faulthandler`, sin traza; la 011 añade la traza y el reinicio del worker |
| I. Comentarios con ids de la spec y de tareas | Cerrado | `3e99d32` y `36b28a0` |
| Nombre del fichero (O4) y TIFF 5, 7 y 8 | Cerrado | `df727ee` |

Opcionales O1 a O6, aceptados o para la 011, sin cambios de código:
- O1. Constantes repetidas o en la vista (`CROP_FIELDS`, `DECODINGS_AT_ONCE`, el tope de 15 MiB): aceptado.
- O2. Código muerto menor (`PhotoForm.size`, el booleano de `lock_asset_row`): aceptado.
- O3. Copias en memoria del fichero (`getvalue()` y un `BytesIO` más): aceptado; la medición ya incluye su coste.
- O4. Test débil del nombre del fichero: cerrado con `df727ee`.
- O5. Notas de uso de las librerías (aviso de bomba de descompresión entre 89 M y 179 M píxeles, `file_complete` con un tipo propio, `MultiPartParser` interno de Django, un `FileSystemStorage` por petición, `DATA_UPLOAD_*` por defecto): aceptado; el test del lector se queda como alarma al subir de versión de Django.
- O6. Para la 011 o la revisión antes de lanzar: `nclx` sin ICC y móviles de 48 a 50 MP (hallazgos 5 y 3 de abajo), AVIF con marca principal `mif1` y contenido AV1 sin comprobar, tiempos máximos de lectura del cuerpo en el proxy y en gunicorn, bibliotecas C sin auditar y sus licencias, `PhotoInputError` en lugar de `DomainValidationError`, claves de los selectores en memoria sin límite, y repetir `pip-audit` y la búsqueda de versiones nuevas de Pillow y pillow-heif antes del despliegue (011).

## T10. Hallazgos y su estado
Estado tras la vuelta de correcciones (01-12-2026). La numeración es la del cierre de la T10.
1. **Error fatal de pytest.** No reproducido y aceptado: 24 pasadas más sin repetirlo (14 de la T10 y 10 de la vuelta de correcciones con `faulthandler`, 62 pasados cada una, sin traza nativa) y tres suites completas verdes. La 011 añade la traza (`PYTHONFAULTHANDLER=1`) y el reinicio del worker; si vuelve a aparecer, guardar la salida completa y reabrirlo como bloqueante.
2. **`FileNotFoundError` en la limpieza.** Cerrado (`617017e`): un fichero que desaparece entre el listado y su `stat`, o antes de borrarlo, se omite.
3. **Móviles de 48 a 50 MP.** Superan el tope de 40 megapíxeles y se rechazan con `image_too_large`. El tope lo fija la spec; decidir en la 021 si el navegador reduce la imagen antes de enviarla o se cambia la spec.
4. **Franjas de las verticales.** En una foto vertical el contenido ocupa unos 900 de los 1600 px de ancho. Decisión de la spec; se revisa en la 021 o la 023, no en la 010.
5. **`nclx` sin ICC, sin probar con un fichero real.** Un HEIC con color `nclx` (Display P3) y sin perfil ICC no se convierte; la muestra usada en la prueba de punta a punta lleva ICC y no `nclx`.
6. **HEIC de 12 000 × 9 000 sin repasar con el código nuevo.** Parcialmente cerrado: el lienzo de grid e iovl ya se lee (`0ae2320`), con un solo HEIC real de iPhone; el fichero de 12 000 × 9 000 con `clap` sigue sin volver a pasarse (lo fijan tests con ficheros pequeños y un espía).
7. **`test_heif_platform.py` con `exif_transpose` como referencia.** Compara los `orientation-N.heic` con una referencia de Pillow. Es una prueba de plataforma y no se cambia; `test_imaging.py` usa una tabla escrita a mano.
8. **Límite conocido de la T8b.** Confirmación aplicada con la respuesta perdida: 500 `internal_error`, foto borrada y ficheros huérfanos. No hay test, porque no se puede simular. En la subida, el caso equivalente está decidido y probado (`4f08580`): se conservan los ficheros.
9. **Contador residual de 4 de 30** del propietario de demostración en la BD de desarrollo. No se deshace por la API y caduca solo.
10. **G. Cuerpo grande a una URL que no existe.** Anterior a la 010; a la 011: tope del cuerpo en el proxy para todas las rutas y un test de verificación con una petición real.

Aceptados y decididos, para que no se pierdan: el WebP supera por 16 MB la regla de memoria y el PNG RGBA por 60 MB con una descodificación (700 MB frente a 640) y por 55 MB con dos (1355 MB frente a 1300), los dos aceptados por el responsable el 01-12-2026, con el dato para la 011 (con gunicorn síncrono, el pico por worker es el de una descodificación; con hilos, el de dos); los ficheros de la medición son sintéticos y el umbral de 4 s es una alarma de regresión, no una garantía; la muestra HEIC es pública y el recorte de la prueba fue el de rectángulos conservadores y no lo eligió el responsable.
