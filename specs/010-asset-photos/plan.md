# Plan 010 — Fotos de los bienes
Estado: aprobado
Spec: specs/010-asset-photos/spec.md (aprobada, commit ecf11df)

## CONFLICTOS CON LA SPEC
Resueltos el 27-11: (a), (f) y (g) con la interpretación del plan, aceptada por el responsable; (b) y (d) con un cambio de la spec (/sdd-change, commit ecf11df). (c) y (e) no piden cambio de spec. El 30-11 se añade (h), con la interpretación del plan. Ningún RF se reescribe.

**(a) Restricción «Tope del cuerpo: se fija en la configuración del servidor … y no solo en la lógica de la vista».**
- Por qué no se cumple literalmente:
  - Compose arranca `runserver`, y en el repo no hay proxy.
  - Gunicorn, previsto para la 011, no tiene ningún ajuste que limite el cuerpo (informe de docs; no verificado).
  - En Django, `DATA_UPLOAD_MAX_MEMORY_SIZE` excluye los ficheros y `FILE_UPLOAD_MAX_MEMORY_SIZE` solo es el umbral para pasar a disco (verificado en el código de Django 5.2.17).
- Opciones:
  1. Un middleware propio, situado justo después del limpiador de cookies, que lee la constante `PHOTO_REQUEST_MAX_BYTES` de settings. Rechaza por `Content-Length` y `Transfer-Encoding` antes de cualquier otra comprobación, solo en las vistas de fotos. El mismo valor se anota como requisito del proxy de la 011.
  2. Añadir ya un proxy (Caddy o nginx) al Compose: un servicio y una dependencia nuevos, cambia el puerto que usa Vite y adelanta la 011.
  3. `/sdd-change` de la restricción.
- ¿La opción 1 respeta la frase?
  - Cumple «no solo en la lógica de la vista» y «15 MiB más una cabecera pequeña».
  - Cumple «configuración del servidor» solo si «servidor» se lee como el servidor de aplicación Django (settings más middleware), no como el servidor HTTP.
- Recomendación: la opción 1, con la interpretación registrada en validation.md y una línea en docs/security.md (Despliegue) para repetir el tope en el proxy.
- Aceptado por el responsable el 27-11 (opción 1). Se aplica en T3.

**(b) RF-14 en el borrado: «error genérico» frente a «la foto ya no existe para el sistema».**
- Resuelto el 27-11 con un `/sdd-change` de la spec (commit ecf11df): si el borrado del registro ya está confirmado y falla el borrado de un fichero, la respuesta es la de un borrado correcto (204), se registra solo la clase de la excepción y el fichero queda huérfano.
- El plan lo recoge en D13, en «Lógica» (`delete_photo`), en el contrato del DELETE y en la fila de RF-14 de la estrategia de tests.

**(c) CSRF antes de autenticar frente al mixin actual.**
- No choca con la spec, sino con el código:
  - `CsrfEnforcedMixin.initial()` comprueba el CSRF después de `super().initial()` (`apps/core/csrf.py:21-30`, «un 429 gana al 403»);
  - `SessionAuthentication` de DRF solo exige el token a quien ya está autenticado.
- Se resuelve con D4 sin tocar el comportamiento de la 009. Sin cambio de spec.

**(d) Transparencia, con salida WebP.**
- Resuelto el 27-11 con un `/sdd-change` de la spec (commit ecf11df), por la opción de aplanar: toda la imagen se aplana sobre blanco y la salida no tiene canal alfa.
- Qué se observa:
  - los fondos transparentes salen blancos y los bordes suavizados se mezclan con blanco, sin halos sobre fondos oscuros;
  - el relleno de los recortes verticales es blanco opaco;
  - las dos versiones se guardan siempre en RGB.
- La vista previa es JPEG, sin alfa: también se aplana entera sobre blanco.
- El plan lo recoge en D15, en «Color, transparencia, relleno y tamaños», en «Codificación y metadatos» y en la fila de RF-9 de la estrategia de tests.

**(e) Carrera entre procesos del contador horario (riesgo aceptado, decisión 7).**
- El plan bloquea una fila por cuenta (`select_for_update`) en una transacción propia (D8), así que dos procesos se serializan en la BD y la carrera deja de existir.
- El riesgo aceptado se queda sin objeto; la spec no se toca.
- Sigue en pie el otro riesgo aceptado: cruzar el borde de la ventana permite hasta 60 subidas en pocos minutos.

**(f) Orden «formato, peso y dimensiones declaradas».**
- El peso, y también que haya más de un fichero, se conocen mientras se lee el cuerpo, antes de poder mirar el contenido.
- El manejador de subida deja de guardar bytes al pasar de 15 MiB (RF-4: «sin reservar memoria»). Por eso un fichero de 16 MiB que no es imagen recibe `file_too_large` y no `file_format_unsupported`.
- Opciones:
  1. Peso antes que formato.
  2. Conservar los primeros KiB para identificar el formato aunque el fichero se pase de peso. No sirve para TIFF, cuyo directorio de imagen puede ir al final del fichero.
- En los dos casos es un error de entrada del campo `file`; solo cambia el código.
- Recomendación: 1. Aceptado por el responsable el 27-11 (opción 1). Se aplica en T7a y T7b.

**(g) RF-4, criterio «un fichero cuya cabecera declara menos de lo que contiene se rechaza».**
- Qué hace el plan: rechaza (`file_corrupt`) si el tamaño tras descodificar difiere del declarado o si el descodificador falla.
- Por qué la letra no se puede garantizar en todos los formatos: hay descodificadores que ignoran los datos sobrantes (bytes tras el final de un JPEG, filas de más en un BMP). En esos casos el resultado tiene el tamaño declarado, no se reserva memoria de más y la subida se acepta.
- Cómo se prueba: con un caso real en que el descodificador entrega otro tamaño (un GIF con un fotograma mayor que la pantalla lógica; no verificado, lo fija T1). Si ningún formato real lo produce, con un descodificador sustituto.
- Recomendación: aceptar esta lectura, porque lo que el requisito protege es la memoria. Aceptado por el responsable el 27-11. Se aplica en T6.

**(h) RF-4, «sin reservar memoria para los píxeles cuando el límite se conoce antes de descodificarlos», en HEIC.**
- Qué se observó (T6, en contenedores desechables con Pillow 13.0.0 y pillow-heif 1.9.0):
  - en un HEIC, el tamaño que informa Pillow es el de después de la caja `clap` (el recorte) y de la rotación; libheif descodifica la imagen codificada entera (caja `ispe`) y recorta después;
  - un HEIC real de 12 000 × 9 000 (108 MP) con una `clap` de 64 × 48 se abre como 64 × 48, pasaría el tope de 40 MP y 10 000 px aplicado a ese tamaño y se descodificaría entero (370 MB de pico);
  - cambiar solo la `ispe` de un fichero pequeño no lo demuestra: libheif lo rechaza al comparar el tamaño descodificado con el declarado.
- Opciones:
  1. Leer las cajas `ispe` del fichero antes de descodificar y aplicar el tope a cada una: cubre la `clap`, el lienzo de una grid y sus teselas, sin depender de pillow-heif.
  2. Leer la transformación `clap` de un atributo privado de pillow-heif: menos código, pero es una API que no se garantiza y no cubre una grid sin `clap`.
  3. No cubrirlo y anotarlo como riesgo.
- Qué hace el plan (opción 1):
  - el lector de cajas y `check_declared_size` son funciones puras de `rules.py`; `imaging.py` solo las llama;
  - si la estructura de cajas no se puede leer o no hay ninguna `ispe`, se rechaza con `file_format_unsupported`.
- Recomendación: 1. Aceptado por el responsable el 30-11 (opción 1). Se aplica en T6. RF-4 y el número de RF no cambian.

## Resumen
- **App nueva `apps/photos` (D1)**: modelos `Photo` y `PhotoUploadWindow`, reglas puras, procesado de imagen, lectura del multipart en memoria, servicios, vistas y comando de limpieza de huérfanos.
  - Llega a los bienes solo por dos selectores nuevos de `assets` y nunca importa `Asset`, así que `test_architecture.py` no cambia.
- **Dependencias**: Pillow y pillow-heif (D2), ya aprobadas. Sus versiones, `Pillow==13.0.0` y `pillow-heif==1.9.0`, se fijan con hash en T1.
- **Tres endpoints** bajo `/api/v1/assets/{asset_id}/`:
  - subir: `POST photos/`;
  - previsualizar: `POST photo-preview/?size=`;
  - borrar: `DELETE photos/{photo_id}/`.
  - Autenticación por sesión, con el CSRF comprobado antes de autenticar (D4) y 401 `not_authenticated` para el anónimo (D5).
- **Orden de la spec**: se aplica en el servicio, que recibe la lectura del cuerpo como función. El cuerpo no se lee hasta pasar los permisos, el límite horario y el límite de 10.
  - Es el de la línea «Orden de las comprobaciones» de spec.md: tope del cuerpo, CSRF, autenticación, identificador del bien, permiso, límite horario, límite de 10, lectura del formulario, formato y dimensiones declaradas, campos y rectángulo del recorte, servicio ocupado y descodificación. El peso y el número de ficheros se conocen al leer el cuerpo, por eso el peso gana al formato (conflicto f). La vista previa no lleva el límite de 10 ni campos de recorte, y comprueba el parámetro de tamaño después del formato y de las dimensiones declaradas y antes del servicio ocupado.
- **Piezas de core**:
  - middleware del tope del cuerpo (D3);
  - atributo del mixin CSRF;
  - autenticación de sesión con 401;
  - cuatro códigos nuevos y `ApiError` de 5xx en el formato JSON (D6).
- **El original nunca toca el disco**: un manejador de subida propio lo guarda en memoria (D7), y Pillow lee un `BytesIO` sin nombre.
- **Almacenamiento**: `FileSystemStorage` en `/var/lib/rentradar/photos`, en un volumen con nombre (D11). Nada va a `/app` y no hay variables de entorno nuevas.
- **Contrato de la API**: `openapi.json` y `schema.gen.ts` se regeneran en T7b y T8. Sin pantalla.

## Archivos y responsabilidades
| Archivo | Crea/Modifica | Responsabilidad | RF |
|---|---|---|---|
| backend/requirements.in, requirements.txt | Modifica (T1) | `Pillow==13.0.0` y `pillow-heif==1.9.0` exactos y con hash (pip-compile) | RF-3, RF-9 |
| backend/Dockerfile | Modifica (T1) | Crea `/var/lib/rentradar/photos` (propietario 10001, 0700); `pip install --require-hashes --only-binary=:all:` | RF-1, RF-10 |
| docker-compose.yml | Modifica (T1) | Volumen `photos-data` montado en `/var/lib/rentradar/photos` | RF-1 |
| backend/config/settings/base.py | Modifica (T1, T3) | `apps.photos` en `INSTALLED_APPS` (T1); `RequestBodyLimitMiddleware` en `MIDDLEWARE[1]`, `PHOTO_REQUEST_MAX_BYTES` y `PHOTO_STORAGE_ROOT` (T3) | RF-1, RF-4 |
| backend/config/urls.py | Modifica (T7b) | Incluye `apps.photos.urls` bajo `api/v1/` | RF-1, RF-11, RF-13 |
| backend/apps/core/middleware.py | Modifica (T3) | `RequestBodyLimitMiddleware`: `process_view` en vistas con `limits_request_body = True` | RF-4 |
| backend/apps/core/request_body.py | Modifica (T3) | `_declared_length` pasa a ser pública (`declared_length`) para el middleware | RF-4 |
| backend/apps/core/csrf.py | Modifica (T3) | Atributo `csrf_before_authentication` en `CsrfEnforcedMixin`; `SessionAfterCsrfAuthentication` | RF-2, RF-11 |
| backend/apps/core/api.py | Modifica (T3) | Códigos `not_authenticated` (401), `photo_limit_reached` (409), `service_busy` (503) e `internal_error` (500); el 401 de DRF pasa a `not_authenticated`; `ApiError` de 5xx con formato | RF-2, RF-5, RF-14 |
| backend/apps/core/tests/ (test_api.py, test_csrf.py, csrf_views.py, csrf_urls.py, test_csrf_guard.py, test_body_limit.py) | Modifica y crea (T3, T7b, T8a, T8b) | Tabla de códigos, atributo CSRF, guarda del URLconf, middleware | RF-2, RF-4, RF-14 |
| backend/apps/assets/selectors.py | Modifica (T4) | `asset_access` (una consulta y tres resultados) y `lock_asset_row` | RF-2, RF-5, RF-11, RF-13 |
| backend/apps/assets/tests/test_selectors.py | Modifica (T4) | Tests de los dos selectores | RF-2, RF-5 |
| backend/apps/photos/__init__.py, apps.py | Crea (T1), modifica (T2) | `PhotosConfig` vacía (T1); `ready()` registra el abridor de `pillow_heif` con miniaturas, profundidad y auxiliares desactivadas y 2 hilos (T2) | RF-3, RF-6 |
| backend/apps/photos/models.py, migrations/0001_initial.py | Crea (T4) | `Photo` y `PhotoUploadWindow`, con sus CHECK | RF-1, RF-5, RF-12, RF-13 |
| backend/apps/photos/rules.py | Crea (T5), amplía (T6) | Funciones puras: constantes de la spec, identificadores, rectángulo, proporción, tamaños de salida, orientación EXIF, paso a coordenadas del original, parámetro de tamaño, tabla de modos, decisión de la ventana, lector de cajas de HEIF y `check_declared_size` | RF-4, RF-6, RF-7, RF-8, RF-11, RF-12 |
| backend/apps/photos/imaging.py | Crea (T6), amplía (T8a) | Pillow: identificar con lista blanca, descodificar, normalizar y codificar WebP o JPEG sin metadatos | RF-3, RF-4, RF-6, RF-7, RF-9, RF-11 |
| backend/apps/photos/upload.py | Crea (T7a) | `SinglePhotoUploadHandler` (memoria, un fichero, corte a 15 MiB) y `read_photo_form` | RF-4, RF-10 |
| backend/apps/photos/errors.py | Crea (T5), amplía (T7b, T8b) | Errores de dominio de las fotos, sin valores | todos |
| backend/apps/photos/services.py | Crea (T4, T7b, T8a, T8b) | `count_upload` (T4); `upload_photo` y `DecodeSlots` (T7b); `preview_photo` (T8a) y `delete_photo` (T8b) | RF-1, RF-2, RF-5, RF-11 a RF-14 |
| backend/apps/photos/selectors.py | Crea (T4, T10) | `photo_count`; `existing_storage_keys`; `storage_keys_created_before` | RF-5, limpieza |
| backend/apps/photos/storage.py | Crea (T7b) | `photo_storage()` y `file_names(key)` | RF-1, RF-13 |
| backend/apps/photos/serializers.py | Crea (T7b, T8a) | `PhotoSerializer` (`id`, `width`, `height`), `PhotoErrorSerializer` y los esquemas de petición | RF-1, RF-11 |
| backend/apps/photos/views.py, urls.py | Crea (T7b, T8a, T8b) | `AssetPhotoListView` (POST), `AssetPhotoPreviewView` (POST) y `AssetPhotoView` (DELETE); traducen errores de dominio a HTTP | RF-1, RF-2, RF-11, RF-13, RF-14 |
| backend/apps/photos/cleanup.py, management/commands/clean_orphan_photos.py | Crea (T10) | `find_orphans` (pura) y el comando | RF-14 (riesgo de huérfanos) |
| backend/apps/photos/tests/ (fixtures/, images.py, containers.py y un módulo por capa o endpoint) | Crea (T1 a T10) | Fabricación de imágenes, lectores de RIFF y de segmentos JPEG (`images.py` se crea en la T1 y la T6 lo amplía), ficheros HEIC y AVIF sintéticos con su script | RF-1 a RF-14 |
| backend/openapi.json, frontend/src/api/schema.gen.ts | Modifica (T7b, T8a, T8b) | Contrato regenerado | RF-1, RF-11, RF-13 |
| docs/architecture.md, docs/security.md | Modifica (T10) | App nueva, orden, almacenamiento y pendientes de la 011 | — |
| specs/005-assets-and-location-privacy/spec.md | Modifica (T10) | La regla «fotos sin metadatos EXIF» queda marcada como resuelta por la 010 | Criterio de finalización |
| specs/010-asset-photos/validation.md | Crea (T1), completa (hasta T10) | Plataforma, mutaciones, medición y validación RF por RF | todos |

No se tocan `env.py`, `.env.example`, `LOGGING`, `REST_FRAMEWORK`, `FILE_UPLOAD_*` ni `DATA_UPLOAD_*`.

## Modelo de datos y migraciones
### `photos.Photo` (tabla `photos_photo`)
- Campos:
  - `id`: `BigAutoField`, nunca sale de la API.
  - `public_id`: `UUIDField(default=uuid4, unique=True, editable=False)`, el identificador de la API (D12).
  - `asset`: `ForeignKey("assets.Asset", on_delete=PROTECT, related_name="+")`. Va por cadena y no importa `Asset`. Borrar un bien con fotos se rechaza, porque borrar las fotos con el bien está fuera de alcance.
  - `storage_key`: `TextField(unique=True)`, igual a `secrets.token_hex(16)`; nombra los dos ficheros.
  - `width` y `height`: `IntegerField`, el tamaño de la versión grande.
  - `created_at`: `DateTimeField` con la hora inyectada, sin `auto_now`.
- Restricciones CHECK con nombre:
  - `photos_photo_storage_key_format`: `storage_key ~ '^[0-9a-f]{32}$'`;
  - `photos_photo_width_range`: entre 400 y 1600;
  - `photos_photo_height_range`: entre 300 y 1200.
  - Ningún recorte válido sale de esos rangos: un recorte de 300 × 400 se rellena a 533 × 400.
- Nombres de los ficheros: `<storage_key>-large.webp` y `<storage_key>-thumb.webp`, en una carpeta plana.

### `photos.PhotoUploadWindow` (tabla `photos_photouploadwindow`)
- `user`: `OneToOneField(settings.AUTH_USER_MODEL, on_delete=CASCADE, related_name="+")`. Es un contador sin ficheros, así que no debe bloquear el futuro borrado de la cuenta.
- `window_start`: `DateTimeField`.
- `count`: `IntegerField`, con CHECK `photos_window_count_non_negative` (`count >= 0`).

### Migración
- `photos/0001_initial` depende de `assets.0005` y del modelo de usuario (`swappable_dependency`).
- Se genera con la orden de AGENTS.md (`docker compose run --rm --no-deps -e DB_HOST=db-inexistente.invalid -u "$(id -u)" --entrypoint "" backend python manage.py makemigrations`), pasa `ruff format` y se revisa con `sqlmigrate photos 0001` sobre la BD de test.
- **Requiere visto bueno del usuario (T4).**
- `migrate` en la BD de desarrollo solo en T10, con OK expreso en ese momento y desde la sesión principal.

## Contrato de API
Requiere visto bueno del usuario (T7b y T8): rutas nuevas, códigos nuevos, `openapi.json` y `schema.gen.ts`.

### Común a las tres operaciones
- **Rutas**: `asset_id` y `photo_id` se declaran con `<str:>` y se validan dentro de la vista: deben ser un UUID canónico en minúsculas con guiones. Así un identificador mal formado no acaba en el 404 HTML de Django.
- **Permisos**:
  - anónimo: 401;
  - usuario que ve el bien (activo y con propietario activo) sin ser su propietario: 403;
  - usuario que no ve el bien (inexistente, o ajeno y pausado): 404;
  - propietario, con el bien activo o pausado: permitido;
  - staff y superusuario: como cualquier usuario.
- **Cabeceras de la petición**: cookie `sessionid` y cabecera `X-CSRFToken` igual a la cookie `csrftoken`.
- **Cabeceras de la respuesta**: todas llevan `Cache-Control: no-store`, también las de éxito.
- **Formato de error** (el de la 009): `{"code": <código>, "params"?: {<campo>: [<código>]}, "retry_after"?: <entero ≥ 1>}`.
  - Cada respuesta lleva un solo error: el primero según el orden de la spec.
  - `params` tiene un solo campo con un solo código.
  - Ningún error repite valores recibidos.
- **Códigos nuevos**:
  - `not_authenticated` (401, con `WWW-Authenticate: Session`);
  - `photo_limit_reached` (409);
  - `service_busy` (503);
  - `internal_error` (500).
- **Códigos que se reutilizan**: `payload_too_large` (413), `csrf_failed` (403), `forbidden` (403), `not_found` (404), `throttled` (429, con `retry_after` y la cabecera `Retry-After`), `invalid_request` (400), `invalid_fields` (400) y `method_not_allowed` (405).
- **Tests existentes que cambian**: en `test_api.py`, `test_the_set_of_codes_is_the_documented_table`, `test_each_code_has_its_status` (cuatro filas más) y `test_other_api_exceptions_get_a_general_code` (la fila de `NotAuthenticated` pasa de `forbidden` a `not_authenticated`).
- **Tope del cuerpo**: `PHOTO_REQUEST_MAX_BYTES = 15 745 024` (15 728 640 + 16 384).
  - Sobre multipart en el peor caso: Django admite límites de hasta 201 caracteres. Cinco delimitadores de 205 bytes, el de cierre de 207, las cabeceras de las partes (unos 430 bytes), el `Content-Type` y un nombre de fichero de 255 caracteres UTF-8 (hasta 1020 bytes) suman unos 2,7 KiB.
  - 16 KiB es unas seis veces ese peor caso y supone el 0,1 % del límite del fichero.
  - Un cuerpo por encima del tope recibe 413. Uno por debajo cuyo fichero pase de 15 MiB recibe 400 `file_too_large`.

### POST /api/v1/assets/{asset_id}/photos/ (`uploadAssetPhoto`, etiqueta `photos`)
- **Cuerpo**: `multipart/form-data` con:
  - `file`: binario, uno y obligatorio;
  - `crop_left`, `crop_top`, `crop_width` y `crop_height`: enteros decimales en texto, obligatorios.
  - Ningún otro campo. La consulta (query) se ignora.
- **201**: `Photo` = `{"id": "<uuid>", "width": <400-1600>, "height": <300-1200>}`, solo esas claves.

| Estado | code | Cuándo (en este orden) |
|---|---|---|
| 413 | payload_too_large | `Content-Length` mayor que el tope o `Transfer-Encoding`; también al anónimo |
| 403 | csrf_failed | Token ausente o no válido |
| 401 | not_authenticated | Sin sesión válida (también caducada o de cuenta desactivada) |
| 400 | invalid_fields `asset: asset_id_invalid` | `asset_id` mal formado |
| 404 | not_found | Bien inexistente, o ajeno y pausado; cuerpo y cabeceras idénticos |
| 403 | forbidden | Ve el bien pero no es su propietario |
| 429 | throttled | 30 subidas contadas en la ventana; `retry_after` = segundos hasta el fin de la ventana (redondeo hacia arriba, mínimo 1) |
| 409 | photo_limit_reached | El bien ya tiene 10 fotos |
| 400 | invalid_request | No es `multipart/form-data`, multipart mal formado, más de 1000 campos o más de 2,5 MiB de campos de texto |
| 400 | invalid_fields | Uno de los códigos de campo de la tabla siguiente |
| 503 | service_busy | Hay 2 descodificaciones en curso en el proceso |
| 500 | internal_error | Fallo interno o del almacenamiento |
| 405 | method_not_allowed | Método no admitido (después de autenticar, como en DRF) |

**Códigos de campo** (`invalid_fields`), en el orden en que se comprueban:

| Campo | Código | Cuándo |
|---|---|---|
| non_field | field_unknown | Un campo fuera de la lista; no se nombra |
| crop_left, crop_top, crop_width, crop_height | field_repeated | Campo repetido |
| file | file_too_many | Más de un fichero |
| file | file_too_large | Más de 15 728 640 bytes |
| file | file_required | Sin fichero, o con un nombre de fichero vacío |
| file | file_format_unsupported | El contenido no es JPEG, PNG, WebP, GIF, HEIC, BMP ni TIFF; también AVIF, SVG, PDF, un fichero vacío o una cabecera ilegible |
| file | image_too_large | Más de 40 000 000 píxeles o lado largo de más de 10 000 px declarados, o más de 40 MP tras descodificar |
| crop_left, crop_top, crop_width, crop_height | crop_required, crop_not_integer, crop_negative | Falta; no es `-?[0-9]{1,6}` en ASCII; negativo |
| crop | crop_outside_image | No cabe entero en la imagen orientada |
| crop | crop_aspect_invalid | Ni horizontal (\|3w − 4h\| ≤ 3) ni vertical (\|3h − 4w\| ≤ 3), es decir, 4:3 o 3:4 con tolerancia de un píxel |
| crop | crop_too_small | Menor que 400 × 300 (horizontal) o que 300 × 400 (vertical) |
| file | file_corrupt | Falla al descodificar (truncado o corrupto) o el tamaño tras descodificar difiere del declarado |

### POST /api/v1/assets/{asset_id}/photo-preview/ (`previewAssetPhoto`)
- **Petición**:
  - consulta: `size`, que vale `1024` o `2048`; sin ella se usa 1024;
  - cuerpo: `multipart/form-data` con `file` y nada más.
- **200**: `image/jpeg` binario, con `Cache-Control: no-store` y `X-Content-Type-Options: nosniff` (Django lo pone por defecto). No se guarda nada.
- **Errores**: los mismos de la subida, salvo `photo_limit_reached` y los del rectángulo, más:
  - `file: file_preview_unsupported` cuando el fichero es JPEG, PNG, WebP o GIF (se comprueba después de `file_format_unsupported`);
  - `size: size_invalid` cuando el valor no es exacto o el parámetro va repetido. Ocupa el lugar del rectángulo: después de las dimensiones y antes de comprobar si el servicio está ocupado.
- Cuenta para el límite horario.

### DELETE /api/v1/assets/{asset_id}/photos/{photo_id}/ (`deleteAssetPhoto`)
- **204** sin cuerpo, también cuando el registro ya está borrado y falla el borrado de un fichero: se registra solo la clase de la excepción y el fichero queda huérfano.
- **Errores**:
  - 413 por el tope;
  - 403 `csrf_failed`;
  - 401;
  - 400 `invalid_fields` con `asset: asset_id_invalid` o `photo: photo_id_invalid` (con los dos mal formados, `asset_id_invalid` primero);
  - 404 si el bien no es visible, o si la foto no existe o es de otro bien;
  - 403 si ve el bien y no es su propietario (el permiso se decide antes de buscar la foto);
  - 500 `internal_error`, solo si falla el borrado del registro y no se ha borrado nada;
  - 405.
- No cuenta para el límite horario.

## Lógica
### Orden y forma del servicio
- La vista solo autentica (DRF), construye los parámetros, llama al servicio y traduce sus errores de dominio (`errors.py`):
  - bien no visible o foto inexistente → `NotFound`;
  - no es el propietario → `PermissionDenied`;
  - límite horario → `Throttled(wait)`;
  - resto → `ApiError` con su código.
- `upload_photo(*, user_id, asset_ref, read_form, now, storage, decode_slots) -> Photo`. Lo externo entra como parámetro: la hora, el almacenamiento, el guardián de concurrencia y la lectura del cuerpo. Pasos, en el orden de la spec:
  0. Antes de llegar aquí: el tope del cuerpo (middleware), el CSRF (mixin) y la autenticación (DRF, con `IsAuthenticated`).
  1. `parse_public_id(asset_ref)`; si es `None`, `asset_id_invalid`.
  2. `asset_access(public_id=…, user_id=…)` → no visible (404) o visible sin ser propietario (403).
  3. `count_upload(user_id=…, now=…)` → límite horario (429). Esta transacción ya está confirmada antes del paso siguiente.
  4. `photo_count(asset_id=…) >= 10` → `photo_limit_reached`. Es un atajo sin bloqueo.
  5. `form = read_form()`: lectura del multipart en memoria. Se devuelve el primer error de esta lista: cuerpo ilegible, campo desconocido, campo repetido, más de un fichero, fichero de más de 15 MiB y fichero ausente.
  6. `identify(form.file)`: formato, AVIF, dimensiones declaradas y orientación.
  7. `parse_crop_fields` (los campos del recorte) y después `check_crop(...)` con el tamaño orientado (el rectángulo).
  8. `with decode_slots.reserve():` descodificar, normalizar y codificar las dos versiones. Si no hay hueco, `service_busy`.
  9. Guardar los dos ficheros y después, en `transaction.atomic(durable=True)`: `lock_asset_row`, recontar (si ya hay 10, se borran los ficheros y se responde `photo_limit_reached`) e insertar `Photo`.
- `preview_photo(*, user_id, asset_ref, size_values, read_form, now, decode_slots) -> bytes`: pasos 1, 2, 3 y 5; después `identify` con los formatos HEIF, BMP y TIFF, que da `file_format_unsupported`, `file_preview_unsupported` e `image_too_large`, en ese orden (formato antes que dimensiones declaradas): lanza `file_preview_unsupported` en cuanto detecta otro formato y antes de comprobar el tamaño declarado, y si `Image.open` lanza `DecompressionBombError` lo abre otra vez solo con esos formatos (si salta de nuevo, `image_too_large`; si Pillow no lo reconoce, `file_preview_unsupported`), sin descodificar ni tocar `MAX_IMAGE_PIXELS`; después `parse_preview_size`, el servicio ocupado y el paso 8 con `render_preview`. La subida llama a `identify` sin restringir los formatos y no cambia. No usa el almacenamiento.
- `delete_photo(*, user_id, asset_ref, photo_ref, storage) -> None`:
  - valida los dos identificadores y después `asset_access`;
  - en `transaction.atomic(durable=True)`: `Photo.objects.select_for_update().filter(public_id=…, asset_id=…).first()`; si no hay ninguna, 404; si la hay, `delete()`;
  - después del bloque, ya confirmado, borra los dos ficheros, uno a uno. Si alguno falla, registra la clase de la excepción (nunca el mensaje ni la ruta), sigue con el otro y responde 204: la foto ya no existe, el hueco queda libre y el fichero que quede es huérfano para el comando de limpieza.
  - Si falla el borrado del registro, también al confirmar, no se ha borrado nada y responde `internal_error`.
- Los errores se lanzan fuera de cualquier `except` y no llevan valores.
- La sesión se evalúa una vez, al empezar, antes de leer el cuerpo. Si caduca a mitad del envío, la petición tiene ya su resultado de autenticación.
- Una petición rechazada por el propio límite horario no incrementa el recuento: es inobservable, porque la ventana es fija.

### Lectura del cuerpo (`upload.py`)
- `read_photo_form(http_request, *, field_names)`:
  - exige `multipart/form-data`;
  - crea `SinglePhotoUploadHandler(max_bytes=15 728 640)` y llama a `django.http.multipartparser.MultiPartParser(META, http_request, [handler], encoding).parse()` directamente. No usa `request.data`; la vista declara `parser_classes = []`.
  - captura `MultiPartParserError` y `SuspiciousOperation` (la clase base de `RequestDataTooBig`, `TooManyFieldsSent` y `TooManyFilesSent`, que este lector no llega a provocar) y lanza `invalid_request` fuera del `except`.
  - `UnicodeDecodeError` no se captura: Django sustituye o ignora los bytes inválidos, y lo fijan los tests con `\xff`.
- El manejador:
  - `new_file` ignora el nombre original y anota el nombre del campo de cada fichero que llega. Con el primero crea un `BytesIO` como `self.file`; si ya había un fichero, marca `too_many` y lanza `SkipFile()`, que salta solo esa parte.
  - `receive_data_chunk` marca `too_large` y lanza `SkipFile()` en cuanto el total pasa del máximo, y suelta el búfer.
  - `file_complete` devuelve un objeto propio con el búfer y el tamaño, sin nombre.
  - Django descarta el resto de esa parte, cuyo cuerpo el tope deja en 15 745 024 bytes como mucho, y sigue leyendo las siguientes: los campos que vienen después del fichero se leen y el orden de los errores no depende de dónde esté el fichero.
- Después de leer:
  - `field_unknown` si hay campos fuera de `field_names` o un fichero en un campo que no es `file`;
  - `field_repeated`;
  - `file_too_many` y `file_too_large`, según las marcas;
  - `file_required`.
- Los valores de los campos del rectángulo se guardan en crudo y se validan en el paso 7.
- Nada se escribe en el directorio temporal. El `BytesIO` se cierra en el `finally` del servicio.

### Identificación y límites (`imaging.identify`)
- `Image.open(buffer, formats=["JPEG", "PNG", "WEBP", "GIF", "HEIF", "BMP", "TIFF"])` sobre el `BytesIO`, nunca sobre un objeto con nombre.
- `MPO` (JPEG con varias imágenes, habitual en móviles) cuenta como JPEG.
- Si el formato es HEIF, un lector de cajas puro de `rules.py` (conflicto h) lee los bytes ya en memoria:
  - la marca principal de `ftyp`: `avif` o `avis` da `file_format_unsupported`;
  - todas las cajas `ispe`. Antes de descodificar, `check_declared_size` se aplica a cada una, además de al tamaño que informa Pillow; así se cubren la `clap`, el lienzo de una grid y sus teselas, y el rechazo es `image_too_large`.
  - Si la estructura no se puede leer o no hay ninguna `ispe`, se rechaza con `file_format_unsupported`.
  - El lector solo desciende por `meta`, `iprp` e `ipco`, admite tamaños de 32 y de 64 bits, rechaza una caja cuyo tamaño sale de los bytes y no lee más de 10 000 cajas.
  - Una caja con tamaño 0 llega hasta el final de los bytes y es válida (suele ser `mdat`).
  - Una `ispe` con menos de 12 bytes de cuerpo (versión y banderas, ancho y alto) es una estructura ilegible: `file_format_unsupported`.
- Cualquier excepción al abrir da `file_format_unsupported`, salvo `DecompressionBombError`, que da `image_too_large`.
- No se accede a `n_frames` (en un GIF obliga a recorrer todos los fotogramas): Pillow abre el fotograma 0, la primera página o la imagen por defecto de un APNG.
- `check_declared_size((w, h))` (pura, en `rules.py` con las constantes de la spec): primero los megapíxeles y después el lado largo.
- Se conserva el perfil ICC (`info.get("icc_profile")`) y se calcula la orientación sin descodificar.
- No se toca `Image.MAX_IMAGE_PIXELS` ni `LOAD_TRUNCATED_IMAGES`.

### Orientación y recorte (`rules.py` e `imaging.py`)
- `orientation_from_exif(raw: bytes) -> int` es un lector propio y puro del primer directorio TIFF:
  - entrada: los bytes EXIF de `info["exif"]` sin el prefijo `Exif\0\0` en JPEG, WebP y PNG; en TIFF la orientación es 1, como en HEIF, porque Pillow 13 informa el tamaño ya orientado al abrir y endereza los píxeles al descodificar (`TiffImagePlugin`, `_setup` y `load_end`); lo fija un test de imaging;
  - devuelve 1 si no hay orientación, si el valor no está entre 1 y 8, si la etiqueta 0x0112 aparece más de una vez o si la estructura está mal formada;
  - HEIF: 1, porque manda el contenedor y libheif lo aplica al descodificar (lo fija T2); GIF y BMP: 1;
  - no se usa `getexif()`: en PNG puede descodificar la imagen y además lee la orientación del XMP.
- `oriented_size(size, orientation)` intercambia los ejes con las orientaciones 5 a 8.
- `source_box(box, orientation, source_size)` convierte el rectángulo de la imagen orientada a coordenadas del original.
- El procesado recorta en el original y después aplica a ese recorte la transposición de la orientación (tabla 2 a 8, la misma que `ImageOps.exif_transpose`). Luego cierra la imagen completa (D16).

### Color, transparencia, relleno y tamaños
- **Color**: si hay perfil ICC, `ImageCms.profileToProfile(…, createProfile("sRGB"), outputMode="RGB")` sobre los canales de color. Si el perfil no se puede leer o aplicar, se trata como sRGB (D14). Si no hay perfil, se convierte el modo con la tabla pura `target_mode`.
- **Transparencia**: toda la imagen se aplana sobre blanco con su canal alfa y la imagen guardada es siempre RGB, sin canal alfa (conflicto d). El orden entre conversión de color y aplanado, y el comportamiento de `ImageCms` con alfa, se fijan en T6 con cuadrantes de alfa 0, 128 y 255.
- **Relleno**: un recorte vertical se centra en un lienzo blanco de `canvas_width = (8h + 3) // 6` (4h/3 redondeado) por h.
- **Versión grande**: el lienzo tal cual si su lado largo es de 1600 o menos; si no, `resize((1600, 1200), LANCZOS, reducing_gap=3.0)`. Nunca se agranda.
- **Miniatura**: `resize((400, 300), LANCZOS)` a partir de la versión grande; nunca es una ampliación.

### Codificación y metadatos
- Imagen limpia: `Image.frombytes(mode, size, img.tobytes())`, sin `info`.
- WebP con pérdida:
  - versión grande: `quality=80, method=4`;
  - miniatura: `quality=75, method=4`;
  - imagen siempre en RGB, así que no hay `alpha_quality`;
  - `exif=b""`, `xmp=b""` e `icc_profile=None` explícitos.
- Vista previa:
  - descodifica, reduce al lado largo pedido sin agrandar, pasa a sRGB y aplana sobre blanco; no orienta: los formatos con vista previa llegan con orientación 1 (HEIF y TIFF los endereza la biblioteca; BMP no tiene EXIF), y lo fijan tests con los `orientation-N.heic` y un TIFF con orientación 6;
  - JPEG `quality=85`, 4:2:0, sin progresivo ni optimizado, sin `exif` ni `icc_profile`.

### Contador horario
- `count_upload(*, user_id, now)`, dentro de `transaction.atomic(durable=True)`:
  - `get_or_create(user_id, defaults={window_start: now, count: 0})`; la carrera de la primera fila la resuelve la unicidad;
  - `select_for_update().get(user_id=…)`;
  - `window_decision(window_start, count, now)` (pura): si `now >= window_start + 1 h`, la ventana se reinicia; si `count >= 30`, devuelve la espera (`ceil`, mínimo 1); si no, incrementa.
- `now` se valida como `datetime` con zona horaria.
- El contador y el bien se bloquean en transacciones separadas, nunca anidadas.

### Servicio ocupado
- `DecodeSlots(2)` envuelve un `threading.BoundedSemaphore`.
- `reserve()` es un gestor de contexto con `acquire(blocking=False)` y `release` en el `finally`. Si no hay hueco, `service_busy`.
- Cubre descodificar, orientar, recortar, convertir, redimensionar y codificar; no el guardado.
- La vista usa la instancia del módulo; los tests inyectan otra.
- Vale por proceso: hilos de runserver y gunicorn gthread. Con gunicorn síncrono cada worker procesa una petición, así que nunca se satura. Solo WSGI (docs/security.md).

### Errores internos y registros
- El paso 8 captura cualquier excepción de descodificación y la convierte en `file_corrupt` (entrada), salvo `MemoryError`, que da `internal_error`.
- Los pasos 8 (codificar) y 9 (almacenamiento y BD) capturan `Exception`, borran a mejor esfuerzo lo escrito y responden `internal_error`.
- El borrado de ficheros, con el registro ya borrado, captura `Exception`, registra la clase y responde 204.
- Registro: `logging.getLogger("apps.photos")`, nivel ERROR, solo la clase de la excepción. No se añade a `LOGGING`, porque `test_logging.py` fija esa lista.
- Nunca se registran rutas, nombres, tamaños ni metadatos.

### Comando de limpieza (`clean_orphan_photos`)
- **Modo de prueba por defecto**: lista y cuenta; solo borra con `--delete`.
- **Raíz**: `PHOTO_STORAGE_ROOT`. Se niega si no es absoluta, si no es un directorio o si es un enlace simbólico.
- **Recorrido**: `os.scandir` sin bajar a subcarpetas. Solo cuentan las entradas con `is_file(follow_symlinks=False)` cuyo nombre cumple `^[0-9a-f]{32}-(large|thumb)\.webp$`. Las demás, y los enlaces simbólicos, se ignoran y solo se cuentan.
- **Antigüedad mínima**: `--min-age-hours`, por defecto 24, comparada con el `mtime` de `lstat` y con la hora inyectada en `find_orphans`. Debe ser mayor que el tiempo máximo de respuesta.
  - Un valor menor que 1 se rechaza con `CommandError` y no toca nada.
  - El corte es la hora menos la antigüedad. Solo se borra lo estrictamente más antiguo que el corte (`mtime` < corte); con la edad exacta se conserva.
- **Orden frente a la BD**:
  1. se lista el directorio;
  2. una sola consulta `existing_storage_keys(claves)`;
  3. huérfanos = candidatos con antigüedad suficiente y sin registro;
  4. una consulta más, `storage_keys_created_before(corte)`, con las claves de las fotos creadas estrictamente antes del mismo corte, para contar los registros sin ficheros.
  - Al revés, un fichero confirmado entre las dos lecturas parecería huérfano.
- **Borrado**: justo antes de borrar se repite `lstat` (debe seguir siendo un fichero regular y antiguo), y se borra con `os.unlink(nombre, dir_fd=…)` sobre el descriptor de la raíz.
- **Registros sin fichero**: solo se informa de cuántos hay. Un registro está sin ficheros si le falta alguno de sus dos en el listado. Solo cuentan los creados antes del corte, para no contar una subida en curso.
- **Salida** (stdout, en castellano como los demás comandos):
  - una línea por fichero huérfano, con su nombre (clave y sufijo) y sin ruta;
  - un resumen con etiquetas fijas: huérfanos, borrados, fallidos, ignorados y registros sin ficheros; «huérfanos» cuenta ficheros.
  - Un error en un fichero se cuenta y no detiene el resto.
- **Código de salida**: 0 si todo va bien. Si falla algún borrado, sigue con el resto, imprime el resumen y termina con `CommandError`.
- **Errores del comando**: `CommandError` con un texto corto y fijo, sin ruta.
- **Registro**: cada borrado fallido registra solo la clase de la excepción, sin nombres ni rutas; el stdout lleva nombres de fichero y nunca rutas.
- **Aplicación**: no se ejecuta en desarrollo ni en producción en esta spec.

## Interfaz
Esta spec no tiene pantalla: el editor de recorte y la subida son de la 021. Aquí solo se fija lo que validará el frontend de la 021 y la 022 (constitución, punto 6):
- **`Photo`**: objeto estricto con exactamente `id` (UUID canónico en minúsculas), `width` (entero de 400 a 1600) y `height` (entero de 300 a 1200). Cualquier otra clave es un error de forma.
- **Error**: objeto con `code` (texto), `params` opcional (objeto de listas de texto) y `retry_after` opcional (entero de 1 o más).
- **Vista previa**: la respuesta solo se usa si es un 200 con `Content-Type: image/jpeg`. El tope de tamaño que acepte el cliente lo fija la 021.
- **Borrado**: un 204 sin cuerpo.
- Los tipos salen de `schema.gen.ts`, regenerado en T7b y T8. Los esquemas Zod son de la 021.

## Decisiones
| Decisión | Opciones | Elegida | Qué evita | Coste |
|---|---|---|---|---|
| D1. Estructura | (a) App nueva `photos`, FK por cadena y dos selectores nuevos en `assets`. (b) Módulo nuevo en `assets`, ampliando `ASSET_MODULES` en `test_architecture.py`. (c) Funciones en `assets/services.py` | (a) | (b) debilita la regla de que solo tres módulos obtienen `Asset`; (c) cambia `WRITE_FUNCTIONS` y la garantía de RF-32 de la 005 | App nueva (`INSTALLED_APPS`, reinicio); un selector que bloquea una fila en `assets` |
| D2. Dependencias | (a) Pillow 13.0.0 + pillow-heif 1.9.0. (b) Pillow + pi-heif. (c) pyvips con libvips por apt | (a), cambio del 27-11 | (b): pi-heif está discontinuado (la 1.4.0 es su última versión) y lleva libheif 1.23.0 con 62 avisos conocidos; (c): otra pila nativa y paquetes apt; pyheif: sin mantenimiento y con libheif de sistema antigua | Ruedas GPLv2 por x265 (un codificador que no se usa), con libheif y libde265 LGPLv3; patentes HEVC; ambas cuestiones, a la revisión legal antes de lanzar; actualizaciones frecuentes de libheif, que hacen necesario el Dependabot de la 019 |
| D3. Tope del cuerpo | (a) Middleware en las vistas marcadas, con la constante en settings. (b) Middleware global. (c) En la vista, como `read_json_object` | (a) | (b) rompe el orden de la 009: una petición troceada debe llegar al límite de tasa (`test_login_throttling.py:199,258`, `test_throttling.py:201,260`); (c) va después del CSRF y contradice «no solo en la vista» | Un middleware y una marca en tres vistas; el proxy repite el valor en la 011 |
| D4. CSRF antes de autenticar | (a) Atributo `csrf_before_authentication` en el mixin + `SessionAfterCsrfAuthentication` (sin CSRF propio). (b) Subclase con `initial()` propio. (c) CSRF en middleware | (a) | Duplicar la lógica de métodos; salirse de la guarda del URLconf; (c) afectaría a todas las vistas | Test nuevo en la guarda: toda vista con esa autenticación lleva el atributo |
| D5. Falta de autenticación | (a) 401 `not_authenticated` con `WWW-Authenticate: Session`, vía `IsAuthenticated` y `_general_code`. (b) 403 `not_authenticated`. (c) `ApiError` a mano en cada vista | (a) | Tres 403 distintos (`csrf_failed`, `forbidden`, anónimo); repetir código en cada vista | Una fila de `test_other_api_exceptions_get_a_general_code`; hoy ningún endpoint devuelve 401 (todas las vistas son `AllowAny`) |
| D6. 5xx en JSON | (a) El manejador da formato a `ApiError` ≥ 500; el resto sigue yendo a Django. (b) La vista arma su JSON. (c) HTML de Django | (a) | Formato y cabeceras duplicados; un 500 HTML con traceback en el log | Una condición más; `test_a_server_error_from_drf_is_left_to_django` no cambia |
| D7. Lectura del multipart | (a) Manejador propio en memoria, de un fichero y con corte a 15 MiB, más el `MultiPartParser` de Django invocado por una función inyectada; `parser_classes = []`. (b) `request.data` de DRF con `upload_handlers` cambiados. (c) `FILE_UPLOAD_HANDLERS` global solo en memoria | (a) | El temporal en disco con la extensión original (por defecto, a partir de 2,5 MiB); el `ParseError` de DRF con texto; `SuspiciousOperation` sin capturar; (c) descarta en silencio lo que pase del umbral y afecta a todo multipart | Unas 40 líneas y mapear sus marcas |
| D8. Contador | (a) Una fila por cuenta, con `select_for_update` en una transacción propia y duradera. (b) Una fila por subida con `COUNT`. (c) Caché LocMem | (a) | (b) crece sin límite y no es la ventana fija de la spec; (c) va por proceso y la spec pide BD | Migración; un bloqueo por subida |
| D9. Límite de 10 | (a) Recuento sin bloqueo antes de leer y, tras procesar, bloqueo del bien + recuento + inserción. (b) Ranuras 0-9 con UNIQUE. (c) Bloqueo consultivo | (a) | Bloquear durante la descodificación; (b) un orden implícito, fuera de alcance; (c) SQL a mano | La subida que pierde la carrera procesa en balde y borra sus ficheros |
| D10. Visibilidad | (a) `asset_access`: una consulta y tres resultados. (b) Dos consultas | (a) | Distinguir 404 de 403, o inexistente de ajeno pausado, por las consultas o las ramas | — |
| D11. Almacenamiento | (a) `/var/lib/rentradar/photos`, constante `PHOTO_STORAGE_ROOT`, directorio 0700 del UID 10001, volumen con nombre y ficheros 0600. (b) Igual con variable de entorno. (c) `backend/media` | (a) | (c): el UID 10001 no puede escribir en el bind mount y quedaría junto al código; (b): `test_env_template.py` no admite «/» y no hace falta hoy | Rebuild y recreación del contenedor; la 011 decide R2 |
| D12. Identificadores | (a) `public_id` UUID4 en la API y `storage_key` aparte, de 128 bits. (b) Ficheros con el `public_id`. (c) Clave primaria | (a) | Que el id público dé la ruta si un día se sirve el directorio por error; (c) es enumerable | Una columna con índice único |
| D13. Borrado con fallo del fichero | (a) 500 `internal_error` con el registro ya borrado. (b) 204 y registro de la clase de la excepción | (b), por el `/sdd-change` del 27-11 (conflicto b) | Que el cliente vea un error de algo ya hecho | El fichero queda huérfano hasta el comando de limpieza |
| D14. Perfil de color inválido | (a) Tratarlo como sRGB, como los navegadores. (b) Rechazo con `file_corrupt`. (c) `internal_error` | (a) | Rechazar fotos que el navegador sí muestra; un 500 por la entrada del usuario | Colores quizá desviados en ese fichero |
| D15. Transparencia | (1) Alfa 0 a blanco opaco y alfa parcial conservado. (2) Blanco con alfa 0. (3) Aplanar toda la imagen sobre blanco y guardar en RGB | (3), por el `/sdd-change` del 27-11 (conflicto d) | Un blanco invisible (2); halos sobre fondo oscuro (1) | Se pierde la transparencia de PNG, WebP, GIF y TIFF |
| D16. Memoria al orientar | (a) Recortar en el original y orientar solo el recorte. (b) `exif_transpose` de la imagen entera | (a) | Una copia completa (120-160 MB con 40 MP) | Función pura de mapeo, con test contra `exif_transpose` |
| D17. Error del límite de fotos | (a) 409 `photo_limit_reached`. (b) 400 `invalid_fields`. (c) 429 | (a) | Confundirlo con un fallo del fichero o con el límite horario | Un código nuevo |
| D18. Compresión | (a) WebP q80 (grande) y q75 (miniatura), `method=4`; JPEG q85 en la vista previa. (b) `method=6`. (c) Sin pérdida | (a) | CPU en una petición síncrona (6 es más lento, no verificado); (c) ficheros varias veces mayores | Se revisa con la medición de T10 |
| D19. Ficheros HEIC y AVIF de prueba | (a) Sintéticos y versionados, generados una vez con un script versionado, con la imagen del backend, que ya lleva pillow-heif. (b) Generarlos en cada ejecución de los tests con el codificador de pillow-heif. (c) Sin HEIC en los tests | (a) | Tests más lentos y dependientes del codificador x265 en cada ejecución (b); RF-3, RF-6 y RF-11 sin test (c) | Binarios de pocos KiB en git; puede que haya que escribir la rotación del contenedor a mano en las cajas |
| D20. Instalación solo con ruedas | (a) `--only-binary=:all:` en el Dockerfile. (b) No | (a) | Que pip compile desde fuente o instale otra cosa si falta una rueda | Si falta alguna rueda, el build falla (se ve en T1) |

**Librerías (D2)**:
- **Pillow**:
  - Motivo: descodifica JPEG, PNG, WebP, GIF, BMP y TIFF, convierte el color con lcms2 y codifica WebP y JPEG; Django lo espera para imágenes.
  - Versión: según el informe de docs (Context7), la 13.0.0 es del 16-10-2026 y corrige varios fallos críticos. No verificado. En T1 se consulta la última de PyPI con el contenedor de pip-tools, se fija `Pillow==<X>` con X ≥ 13.0.0 y pip-compile añade los hashes.
  - Licencia: MIT-CMU (informe; no verificado). Las bibliotecas que lleva la rueda se listan en T1 desde su dist-info.
  - Descartadas: pyvips y Wand (ImageMagick, con mucha más superficie).
- **pillow-heif**:
  - Motivo: HEIC. Sustituye a pi-heif, discontinuado (la 1.4.0 es su última versión) y con libheif 1.23.0 y 62 avisos conocidos. Sus ruedas llevan libheif 1.23.7 y libde265 1.1.3, las últimas publicadas.
  - Versión: `pillow-heif==1.9.0` (PyPI, 2026-11-24), con ruedas cp313 manylinux para x86_64 y aarch64; se fija con hash en T1.
  - Licencia: código BSD-3-Clause; ruedas GPLv2 por x265 (un codificador que no se usa), con libheif y libde265 LGPLv3 (`LICENSES_bundled.txt` de la 1.9.0). Aceptada el 27-11; a la revisión legal antes de lanzar.
  - Descartadas: pi-heif (discontinuado y con libheif 1.23.0) y pyheif (sin mantenimiento).
- Requieren visto bueno del usuario (T1): las versiones exactas del lock, `--only-binary` y la nota legal.

## Blast radius
- **`apps/core/api.py`**: cambia la tabla de códigos y la regla de 5xx. Afecta a `test_api.py:55-69, 77-97, 205-221`. `test_a_server_error_from_drf_is_left_to_django` y los tests de excepciones ajenas a DRF no cambian.
- **`apps/core/csrf.py`**: atributo con valor por defecto falso. `test_csrf.py` no cambia; se añaden tests de vista sintética en `csrf_views.py` y `csrf_urls.py`. `test_csrf_guard.py` gana los recorridos de las tres vistas y la regla de la autenticación.
- **`MIDDLEWARE`**: entra en el índice 1. Siguen valiendo `test_the_cookie_cleaner_stays_first`, `test_authentication_middleware_comes_right_after_csrf` y `test_session_and_csrf_stay_before_authentication`.
- **`request_body.py`**: `declared_length` pasa a ser pública; su único llamador se actualiza.
- **`assets/selectors.py`**: dos funciones más. `test_architecture.py` sigue en verde (`select_for_update` no es una escritura) y `assets/services.py` no se toca.
- **`INSTALLED_APPS` y `ready()`**: hace falta `docker compose restart backend`.
- **Dependencias, Dockerfile y Compose**: `docker compose build backend` y `docker compose up -d backend`, que recrea el contenedor y crea el volumen. **Requiere visto bueno del usuario (T1).**
  - La CI construye y crea el volumen; `down -v` lo borra.
  - La instalación de la imagen tarda más.
- **Contrato**: `openapi.json` (paso «OpenAPI drift» de la CI, con `--fail-on-warn`) y `schema.gen.ts` (`npm run api:check`). `test_auth_contract.py` solo recorre sus cuatro rutas, así que no cambia.
- **Desarrollo**: la BD de desarrollo tiene migraciones sin aplicar desde T4 hasta T10; runserver avisa, no falla.
- **Docs y specs**: docs/architecture.md, docs/security.md y la regla de la 005 (T10).

## Riesgos
| Riesgo | Mitigación |
|---|---|
| Fallos de seguridad en el código C (libjpeg-turbo, libwebp, libtiff, lcms2, libheif, libde265) | Lista blanca de formatos, límites antes de descodificar, versiones fijadas con hash; `pip-audit` a mano al cerrar (visto bueno, T10), y la 019 lo lleva a la CI |
| Memoria: unos 320 MB de pico por descodificación de 40 MP (decodificada + recorte), unos 650 MB con dos | Recorte antes de orientar (D16), soltar cada etapa; se mide la memoria residente en T10; límites del contenedor en la 011 |
| El peor caso supera el tiempo máximo | Medición de T10 y política de umbral (Estrategia de tests) |
| pillow-heif no aplica la rotación del contenedor como se supone, o informa el tamaño antes de rotar | T2 lo fija con ficheros sintéticos; las reglas de orientación de HEIF se ajustan en T5 |
| No se puede fabricar un HEIC con rotación de contenedor | El script escribe las cajas a mano; si no se consigue, se para y se pregunta |
| HEIC con color nclx (Display P3) sin ICC: no se convierte | Se anota en validation.md; la prueba de punta a punta con un HEIC real lo revela |
| Un nombre de fichero enorme (más de 16 KiB) en el multipart da 413 | Ningún navegador lo envía; aceptado |
| `DEBUG=true` en desarrollo: la página técnica de un error inesperado podría intentar leer `request.FILES` | Solo desarrollo; los errores previstos responden JSON |
| Licencias: GPLv2 de las ruedas de pillow-heif por x265, y LGPLv3 de libheif y libde265; patentes HEVC | A la revisión legal antes de lanzar (MEMORY.md) |
| Actualizaciones frecuentes de pillow-heif y libheif, con avisos de seguridad | Versiones fijadas con hash; `pip-audit` a mano al cerrar la spec; el Dependabot de la 019 propone las nuevas |
| Ficheros huérfanos (aceptados) | Comando de limpieza (T10); su aplicación es posterior |
| La T7 pasaba de 30 minutos | Aplicado el 30-11: la lectura del multipart es la T7a, la subida de punta a punta es la T7b y el comando de limpieza se une a T10 |

## Estrategia de tests
| RF | Cómo se verifica (pytest) |
|---|---|
| RF-1 | `test_upload_api.py`: un JPEG válido a un bien propio sin fotos da 201 con exactamente `{id, width, height}`, el bien pasa a tener una foto y los dos ficheros se leen del almacenamiento inyectado (`tmp_path`) nada más responder. `test_serializers.py`: lista blanca; no es un `ModelSerializer`. |
| RF-2 | `test_permissions_api.py`, uno por caso y operación (subir y borrar), con el bien `paused` y `active`: sin token CSRF, `csrf_failed` (también el anónimo); anónimo con token, 401 `not_authenticated` y `WWW-Authenticate`; visible y no propietario, 403 (también staff y superusuario); inexistente y ajeno pausado, el mismo 404, con cuerpo y cabeceras comparados byte a byte (también `Vary`); propietario, permitido. Un campo `owner` en el formulario da `field_unknown`. En los rechazos, un espía en `read_photo_form` no se llama y no cambia nada. Mecanismo: quitar la comprobación del propietario, o moverla después de leer el formulario, hace fallar un test. |
| RF-3 | `test_imaging.py` y `test_upload_api.py`: se acepta un fichero de cada formato (HEIC y AVIF de `fixtures/`); un GIF de 3 fotogramas da el primero y un TIFF de 2 páginas, la primera (cuadrantes de colores); se rechazan un AVIF, un SVG, un PDF, un texto renombrado a `.jpg`, un fichero vacío y un JPEG cortado a la mitad; un JPEG renombrado a `.png` se acepta. |
| RF-4 | 15 728 640 bytes se aceptan (PNG relleno tras su final) y 15 728 641 dan `file_too_large`. Un cuerpo mayor que el tope da 413 sin leer la entrada (espía en `wsgi.input`), también al anónimo. 8000 × 5000 se acepta y 8001 × 5000 se rechaza; el límite exacto de 40 000 000 y 40 000 001, en la función pura. 10 000 y 10 001 px de lado largo. Un PNG pequeño que declara 20 000 × 20 000 se rechaza sin que se llame a la descodificación (espía). El tamaño descodificado distinto del declarado se rechaza (conflicto g). Dos ficheros, `file_too_many`. HEIC (conflicto h): los ficheros pequeños de `fixtures/` con la `ispe` cambiada a mano se rechazan con `image_too_large` sin que se llame a la descodificación (espía), el lector de cajas se prueba con secuencias fabricadas (una grid con lienzo y teselas incluida) y la medición de un HEIC real de 12 000 × 9 000 con `clap` se anota en validation.md. Mecanismo: sin la comprobación previa, sin leer las `ispe` o sin el middleware, falla un test. |
| RF-5 | `test_limits.py`: la décima se acepta y la undécima da 409; tras borrar una, se acepta otra; con 10 fotos y un fichero corrupto da 409 sin leer el formulario. `test_concurrency.py` (`CaptureQueriesContext`, como en assets): `SELECT … FROM "assets_asset" … FOR UPDATE` va antes del `COUNT` de `photos_photo` y del `INSERT`, dentro del mismo punto de guardado. |
| RF-6 | `test_rules.py`: `orientation_from_exif` con las ocho orientaciones, con valores 0 y 9, con la etiqueta repetida y con la estructura truncada; `source_box` y la transposición frente a `exif_transpose` como oráculo, para las 8 orientaciones. `test_imaging.py`: JPEG con las ocho orientaciones sale derecho (cuadrantes); HEIC con rotación de contenedor sale derecho; HEIC con rotación de contenedor y EXIF distinto sigue al contenedor; con una orientación que cambia los ejes, un rectángulo en la esquina superior izquierda de la imagen orientada recorta esa esquina. |
| RF-7 | `test_imaging.py`: 3200 × 2400 con un recorte de 1600 × 1200 en una esquina contiene solo esa zona; un recorte vertical de 900 × 1200 sale en 4:3, con la zona centrada y franjas blancas; la salida es 4:3 salvo el redondeo. |
| RF-8 | `test_rules.py` y `test_upload_api.py`: se rechazan uno que se sale un píxel, uno de anchura 0, uno con un decimal, uno ausente, 399 × 299 y 299 × 399; se aceptan 400 × 300, 300 × 400 y uno que ocupa toda una imagen 4:3; 1601 × 1200 se acepta y 1602 × 1200 no; 1200 × 1601 sí y 1200 × 1602 no; el rechazo no llama a la descodificación (espía). Una imagen menor que el mínimo se rechaza. |
| RF-9 | `test_metadata.py`: un JPEG con GPS centinela, fabricante, modelo, fecha, comentario, miniatura incrustada, XMP y perfil Display P3 da dos WebP. Sus chunks RIFF solo son `VP8 `, `VP8L` o `VP8X` sin las banderas de alfa, ICC, EXIF ni XMP; los centinelas no aparecen en los bytes; Pillow no lee `exif`, `icc_profile` ni `xmp`, y los colores se comparan con la conversión a sRGB. PNG de 3200 × 2400 entero da 1600 × 1200 y 400 × 300; 800 × 600 da 800 × 600 y 400 × 300; 400 × 300 da 400 × 300; los siete formatos dan WebP. Un PNG con transparencia parcial (cuadrantes con alfa 0, 128 y 255) da un WebP sin canal alfa (Pillow lo lee en RGB) con las zonas transparentes aplanadas sobre blanco. Mecanismo: pasar `exif` o `icc_profile` del original al guardar hace fallar un test; guardar con canal alfa hace fallar un test. |
| RF-10 | `test_temp_files.py`, con un fichero de más de 2,5 MiB y `tempfile.tempdir` y `FILE_UPLOAD_TEMP_DIR` dirigidos a `tmp_path`. El directorio se lista durante el procesado (espía en la descodificación) y al terminar, en cuatro casos: correcta, rechazo por formato, rechazo por rectángulo y fallo forzado. Ningún fichero contiene 64 bytes del original, y en el almacenamiento solo están las dos versiones de la aceptada. Mecanismo: con los manejadores por defecto de Django, el original aparece en el temporal y el test falla. |
| RF-11 | `test_preview_api.py`: con 2048, lado largo 2048; sin parámetro, 1024; con 1536 o repetido, `size_invalid` sin descodificar; anónimo 401, no propietario visible 403, no visible 404; el propietario recibe un JPEG derecho sin APP1, APP2 ni COM y sin centinelas para HEIC, BMP y TIFF, con `no-store`; JPEG y PNG dan `file_preview_unsupported`; no queda ningún fichero nuevo en el almacenamiento ni en el temporal; cuenta para el límite horario. Mecanismo: abrirla a otro usuario, guardar el fichero o conservar los metadatos hace fallar un test. |
| RF-12 | `test_window.py` con reloj inyectado: la 31 da 429 con `retry_after` exacto; a los 3599 s sigue rechazada y a los 3600 s se acepta y abre ventana; otra cuenta no se ve afectada; el rechazo no llama a `read_form`; una subida con fichero corrupto cuenta (el contador sobrevive al fallo); las rechazadas por permisos y los borrados no cuentan. Orden del SQL: el `FOR UPDATE` del contador va antes de su `UPDATE`. Mecanismo: contar el borrado o comprobar el límite después de leer el formulario hace fallar un test. |
| RF-13 | `test_delete_api.py`: tras borrar no queda ni el registro ni los dos ficheros, y con el bien en 10 se puede subir otra; el segundo borrado da 404; una foto de otro bien indicada con el identificador de este da 404 y no se borra; un no propietario recibe 403 aunque la foto no exista; el `FOR UPDATE` de `photos_photo` va antes del `DELETE`. |
| RF-14 | `test_failures.py`, con almacenamientos sustitutos: si falla el guardado de la miniatura, 500 `internal_error`, las mismas fotos que antes, ningún fichero nuevo y el reintento funciona; si falla la inserción, se borran los ficheros; si falla el borrado de un fichero con el registro ya borrado, la respuesta es 204, la foto ya no existe, el hueco queda libre, el fichero que queda es huérfano y el registro (`caplog`) solo contiene la clase de la excepción. Ningún cuerpo ni log (`caplog` a DEBUG) contiene la ruta ni el nombre centinela del fichero. |
| Orden de las comprobaciones | `test_order.py`: para cada par de pasos consecutivos del orden de la spec (con la vista previa sin los campos de recorte ni el límite de 10, y con `size` después del formato y de las dimensiones declaradas), una petición que falla en los dos recibe el error del primero. `test_upload.py::test_with_several_errors_the_first_in_the_list_wins` fija el orden interior de la lectura del formulario, `test_busy.py` el servicio ocupado frente al resto y `test_preview_api.py::test_a_preview_works_with_the_asset_at_ten_photos` que la vista previa no lleva el límite de 10. |
| Privacidad y seguridad | Un nombre de fichero centinela no aparece en la respuesta, en los logs (DEBUG y `force_debug_cursor`), en ninguna columna de texto ni en los nombres guardados. Los nombres guardados cumplen el patrón y no derivan del id. No se monta ninguna ruta `/media/`. |
| Servicio ocupado (criterio) | `test_busy.py`: con dos reservas tomadas en `DecodeSlots`, la tercera da 503 `service_busy`, no llama a la descodificación, no guarda nada y cuenta como subida. Mecanismo: sin el guardián, el test falla. |
| Limpieza de huérfanos | `test_cleanup_command.py` sobre un directorio temporal: el modo de prueba no borra; `--delete` borra solo los huérfanos antiguos, y cada prueba de «se conserva» lleva un huérfano antiguo de control que sí desaparece; conserva los referenciados, los recientes, los nombres que no cumplen el patrón y las subcarpetas; la frontera de la antigüedad, con la hora inyectada en `find_orphans`, conserva la edad exacta; un enlace simbólico (también uno con nombre válido) no se sigue ni se borra; se niega, con su texto exacto, con una raíz que es un enlace simbólico, relativa o que no es un directorio, y con `--min-age-hours` menor que 1; un registro que aparece entre la lista y la consulta conserva su fichero; los registros sin ficheros (les falta alguno de los dos, creados antes del corte) solo se cuentan; el resumen y el código de salida, también con un borrado fallido. |
| Contrato | `test_contract.py` (como `test_auth_contract.py`): rutas, `operationId`, cabecera CSRF, cuerpo multipart con sus cinco campos, `Photo` con tres claves, el 200 `image/jpeg` de la vista previa y los códigos de respuesta de cada operación. Paso «OpenAPI drift» de la CI y `npm run api:check`. |
| Criterios de finalización | Mutaciones de RF-2, RF-4, RF-9, RF-10, RF-11, RF-12 y del guardián, registradas en validation.md con sha256. Prueba de punta a punta (T10): sesión real en el servidor de desarrollo (la sesión se obtiene con `changepassword` sobre el propietario de demostración, que ejecuta el responsable, y un login con curl; solo se usa el fichero de cookies y nunca la contraseña), vista previa de un HEIC real con GPS, subida de ese HEIC y de un JPEG real con su rectángulo; la salida se inspecciona dentro del contenedor, en el volumen (no hay ruta pública), con el lector RIFF: sin metadatos, WebP, 4:3 y con el tamaño esperado; después se borra y se comprueba que ya no existe. Los ficheros reales y el de cookies no se versionan: van fuera del repositorio, en una carpeta que nombra el responsable. La regla de la 005 queda marcada. Calidad: pytest, ruff, drift del contrato, vitest, build y eslint de `schema.gen.ts`, en verde. |

### Medición del tiempo máximo (T10)
- **Dónde**: en el contenedor del backend y con la BD de test: `docker compose exec backend pytest -q --run-measurement apps/photos/tests/test_measurement.py -s`, con un formato por invocación (`-k`), para que la memoria de partida no dependa de los casos anteriores.
- **Ficheros**: 8000 × 5000 (40 000 000 px), de 15 MiB o menos, generados al vuelo en un subproceso dentro del contenedor del backend y en `tmp_path`:
  - JPEG q95 con textura;
  - PNG RGB comprimible;
  - TIFF con deflate;
  - WebP;
  - GIF;
  - BMP de 1 bit;
  - HEIC de 40 MP, generado como los demás con el codificador x265 que ya lleva pillow-heif; si no cabe en 15 728 640 bytes con 40 000 000 px, se para;
  - TIFF con deflate y orientación 6: Pillow lo endereza después de descodificar y hace una copia, así que es el caso de mayor pico de memoria esperado.
  - Añadidos en la vuelta de correcciones, por los modos que el peso no limita: PNG RGBA con transparencia parcial, TIFF gris de 16 bits y JPEG CMYK con un perfil ICC de CMYK (la vista previa solo con el TIFF, que es el único con vista previa).
- **Textura**: fija, con semilla, lo más cerca del tope de 15 728 640 bytes que quepa. Antes de medir, el test comprueba que el fichero pesa 15 728 640 bytes o menos y que tiene 40 000 000 píxeles, y anota el tamaño.
- **Recortes**: horizontal de 6667 × 5000 y vertical de 3750 × 5000, también con el TIFF de orientación 6; vista previa de 2048 con TIFF, TIFF de orientación 6, BMP de 1 bit y HEIC.
- **Lecturas**:
  - cinco peticiones seguidas por caso, a través del cliente de test y de la vista real, con almacenamiento en `tmp_path`; se apuntan la mediana y el máximo;
  - una ronda de dos descodificaciones a la vez: dos hilos llaman a `render_photo` y a `render_preview` con el peor formato. La petición completa solo se mide de una en una: en los tests cada hilo abriría su propia conexión a la BD y el aislamiento de red de los tests lo impide.
- **Memoria**: un muestreador de `VmRSS` (`/proc/self/status`, cada 10 ms) durante la descodificación da el pico propio (el máximo menos el valor justo antes) y `VmHWM` al terminar da el pico absoluto del proceso. Se anotan por caso y por ronda. No hay umbral de aprobado: se mide y se anota.
  - Además se lee `VmHWM` reiniciado antes de cada petición (escribiendo 5 en `/proc/self/clear_refs`), que da el pico exacto de cada una. Si no se puede escribir, esa lectura se omite y el test no falla.
- **Umbral**:
  - objetivo de 10 s para el peor caso en el contenedor de desarrollo;
  - el valor que se fija es el máximo medido × 1,5, redondeado al segundo y con techo de 20 s (por debajo del timeout de 30 s de gunicorn).
  - Queda como aserción del test de medición, y su valor se escribe en validation.md y en este plan.
  - Fijado: 4 s. El máximo medido es 2,26 s (HEIC, subida, primera petición), en el equipo de desarrollo y con ficheros sintéticos; 2,26 × 1,5 = 3,39 s, redondeado hacia arriba (hacia abajo dejaría menos margen que el 1,5 del plan).
- **Si se supera**:
  - entre 10 y 20 s: se acepta y se anota para la 011 (timeouts del proxy y de gunicorn, CPU del VPS);
  - por encima de 20 s: se para y se decide entre descodificar los JPEG grandes a escala reducida (`draft`), bajar el `method` de WebP, bajar los límites (`/sdd-change`) o el procesado asíncrono (otra spec).
  - memoria: si el pico propio de una descodificación supera 640 MB, o el de dos a la vez supera 1300 MB (el doble de la estimación de la tabla de Riesgos), se para y se decide.
    - El WebP superó la regla de memoria por 16 MB (656 MB frente a 640 MB con una descodificación; con dos a la vez, 1254 MB, dentro de los 1300 MB) y el responsable lo acepta (01-12).
    - El PNG RGBA, medido en la vuelta de correcciones, también la superó: 700 MB frente a 640 MB con una descodificación (+60 MB) y 1355 MB frente a 1300 MB con dos (+55 MB). El TIFF gris de 16 bits (327 MB y 649 MB; 391 MB y 749 MB en la vista previa) y el JPEG CMYK con ICC (314 MB y 591 MB) la cumplen, y el tiempo máximo de los tres (2,37 s) queda por debajo de los 4 s. El responsable acepta el exceso del RGBA (01-12-2026), como el del WebP.
    - Para la 011: el pico se multiplica por cada worker. Con gunicorn síncrono, el pico por worker es el de una descodificación (unos 700 MB más la base de Django); con hilos, el de dos (1355 MB).
  - En la 011 se vuelve a medir en el VPS.

## Afirmaciones no verificadas
**Verificadas en el código** (repo, y Django 5.2.17 del `.venv`; el contenedor usa 5.2.18):
- `CsrfEnforcedMixin` comprueba después de `super().initial()`, y `enforce_csrf` vacía `POST` (`csrf.py:8-30`).
- El manejador devuelve `None` para ≥ 500 y para excepciones ajenas a DRF, `_general_code` lleva 401 y 403 a `forbidden`, y se copia `auth_header` (`api.py:49-84`).
- `ERROR_CODES` y sus tests.
- `ASSET_MODULES`, `WRITE_FUNCTIONS` y la regla de escrituras de `test_architecture.py`.
- Los tests del orden de `MIDDLEWARE`.
- `READABLE_VALUE` no admite «/».
- El componente `ApiError` de `openapi.json` no enumera códigos.
- Las peticiones troceadas de la 009 deben llegar al límite de tasa.
- Django:
  - `MemoryFileUploadHandler` solo se activa si `content_length <= FILE_UPLOAD_MAX_MEMORY_SIZE`;
  - `MultiPartParser`: con `StopUpload` cierra los ficheros y vacía el resto si no es `connection_reset`; salta un fichero con nombre vacío; lanza `RequestDataTooBig`, `TooManyFieldsSent` y `TooManyFilesSent`; el límite del multipart tiene hasta 201 caracteres;
  - `FileSystemStorage` crea con `O_EXCL`, deja el fichero parcial si falla la escritura, aplica `chmod` con `file_permissions_mode` y su `delete` ignora `FileNotFoundError`;
  - `SECURE_CONTENT_TYPE_NOSNIFF` vale `True` por defecto.

**No verificadas**:
- Instalación de las ruedas de Pillow 13.0.0 y pillow-heif 1.9.0 en la imagen del backend (T1). Los textos completos de licencia de las bibliotecas de Pillow no se han revisado.
- Gunicorn sin tope de cuerpo (informe de docs).
- Pillow:
  - el parámetro `formats=`;
  - que WebP y JPEG no escriben metadatos que no se pasan;
  - que el abridor JPEG devuelve `MPO`;
  - `DecompressionBombError` al abrir por encima de 2 × `MAX_IMAGE_PIXELS`;
  - que un fotograma GIF mayor que la pantalla cambia el tamaño;
  - el `eXIf` de PNG tras los datos de imagen, y la imagen por defecto de APNG;
  - las conversiones de `I;16`, CMYK y `LA`;
  - `ImageCms` con RGBA y CMYK;
  - la tabla de transposiciones (la fija el test oráculo);
  - el coste de `method=6`.
- pillow-heif:
  - el formato se llama `HEIF`;
  - abre la imagen principal;
  - aplica `irot`/`imir` al descodificar y cómo informa el tamaño;
  - pone la orientación EXIF a 1;
  - nombres de las opciones (miniaturas, profundidad, auxiliares, hilos);
  - no acepta AVIF;
  - nclx;
  - no escribe temporales.
- DRF:
  - `authenticate_header` hace que se responda 401 con la cabecera;
  - `finalize_response` negocia el contenido si el error salta antes;
  - `request.data` solo se analiza si se usa;
  - `parser_classes = []`.
- drf-spectacular:
  - cuerpo multipart declarado por diccionario;
  - respuesta `(200, "image/jpeg")` binaria;
  - una subclase de `SessionAuthentication` se publica como `cookieAuth`;
  - sin avisos con `parser_classes = []`.
- Django: `atomic(durable=True)` se admite dentro de `django_db` de pytest-django.
- La factorización de 40 000 001 (53 × 754 717) no deja un par de lados de 10 000 o menos; si lo deja, el test usa la imagen.
- Tiempos y memoria (T10).

## Skills que aplican
- sdd.
- django-drf: capas, autorización 404/403, migraciones con visto bueno y `sqlmigrate` sobre la BD de test, `restart` al añadir la app y `ready()`, guardado y tests de fugas, pruebas de mecanismo con sha256, dependencias con hashes.

## Propuesta de división en tareas (solo títulos)
1. T1. Dependencias de imagen, directorio y volumen de fotos, app `photos` vacía y tests de plataforma de Pillow. RF-3, RF-9 (preparación). Visto bueno: lock, Dockerfile, Compose, rebuild y recreación.
2. T2. Ficheros HEIC y AVIF sintéticos con su script y tests de plataforma de pillow-heif. RF-3, RF-6 (preparación). Visto bueno: contenedor desechable con la imagen reconstruida, que ya lleva pillow-heif.
3. T3. Core: tope del cuerpo, CSRF antes de autenticar, 401 y códigos nuevos con 5xx en JSON. RF-2, RF-4, RF-14.
4. T4. Modelos y migración de fotos y del contador, selectores de visibilidad y bloqueo, y servicio del contador horario. RF-5, RF-12. Visto bueno: migración.
5. T5. Reglas puras: identificadores, rectángulo, tamaños de salida, orientación EXIF y coordenadas del original, parámetro de tamaño. RF-6, RF-7, RF-8, RF-11.
6. T6. Procesado de imagen: identificación, límites declarados, descodificación, orientación, recorte, color, transparencia, relleno y WebP sin metadatos. RF-3, RF-4, RF-6, RF-7, RF-9.
7. T7a. Lectura del multipart en memoria. RF-4, RF-10.
   T7b. Subida de punta a punta: servicio, almacenamiento, vista, ruta, servicio ocupado y contrato. RF-1, RF-2, RF-4, RF-5, RF-10, RF-12, RF-14. Visto bueno: contrato.
8. T8a. Vista previa de punta a punta, con su contrato. RF-11, y RF-2, RF-4, RF-12 y RF-14 en lo que toca a la vista previa. Visto bueno: contrato.
   T8b. Borrado de punta a punta, con su contrato. RF-13, y RF-2, RF-4 y RF-14 en lo que toca al borrado. Visto bueno: contrato.
9. T9. Unida a la T10 el 30-11 (el comando de limpieza de ficheros huérfanos, RF-14, riesgo aceptado, pasa a la T10).
10. T10. Limpieza de ficheros huérfanos, medición del peor caso, documentación, regla de la 005, prueba de punta a punta y validación. Todos. Visto bueno: `pip-audit`, `migrate` en la BD de desarrollo, prueba de punta a punta y edición de la 005.

## Hallazgos de los revisores que el plan no resuelve
- **Seguridad, 16 (límite por IP antes del CSRF)**: no se añade, porque cambiaría el orden de la spec. Un anónimo puede enviar cuerpos de hasta el tope que no se leen. Queda para la 011 (proxy y WAF).
- **Seguridad, 17 (pip-audit en la CI)**: sigue en la 019. El plan solo propone ejecutarlo a mano en T10.
- **Seguridad, 11 (ASGI)**: el plan se limita a dejar escrito «solo WSGI». Borrar `config/asgi.py` queda para la 011.
- **Seguridad, 13 (`Retry-After` en el 503)**: no se añade, porque la spec no lo pide.
- **Seguridad, 15 (el `mtime` revela la hora de subida)**: se acepta como riesgo menor.
- **Seguridad, 12 (carpetas por prefijo y escritura temporal con `os.replace`)**: no se adoptan. La carpeta es plana, se escribe con `O_EXCL` y los restos los recoge el comando de limpieza.
- **Seguridad, 3 (página técnica con `DEBUG=true`)**: queda un riesgo residual solo en desarrollo.
- **Docs, 1 (`MAX_IMAGE_PIXELS = 20 000 000`)**: no se adopta, porque es un ajuste global y la comprobación propia ya cubre el límite.
- **Docs, 2 y 3 (patentes HEVC, fallos de libheif y libde265)**: no están verificados y quedan para la revisión legal y `pip-audit`.
- **Docs, 4 y 5 (límite de memoria en Compose, `client_max_body_size` de nginx o Caddy)**: pasan a la 011. El plan solo mide la memoria y anota el valor del tope.
- **Docs, 2 (`DECODE_THREADS`)**: se propone fijarlo a 2, pero el nombre de la opción no está verificado (T2).

## Decisiones aprobadas el 27-11
El lock de dependencias, Docker, la migración, `migrate`, el contrato y `pip-audit` se confirman en su tarea (T1, T2, T4, T7b, T8 y T10), con el visto bueno que AGENTS.md exige en cada una.

1. Interpretación del tope del cuerpo como middleware con una constante en settings (conflicto a), con 15 745 024 bytes.
2. Transparencia: toda la imagen se aplana sobre blanco y la salida no tiene canal alfa (conflicto d, D15; cambio de la spec).
3. Peso antes que formato (conflicto f) y alcance del rechazo por tamaño descodificado (conflicto g).
4. El borrado con fallo del fichero, con el registro ya borrado, responde 204 y registra la clase de la excepción (conflicto b, D13; cambio de la spec).
5. App nueva `photos` con dos selectores nuevos en `assets` (D1).
6. Códigos nuevos y sus estados: `not_authenticated` 401 con `WWW-Authenticate: Session`, `photo_limit_reached` 409, `service_busy` 503 e `internal_error` 500, y los tres tests de `test_api.py` que cambian.
7. `Pillow==13.0.0` y `pillow-heif==1.9.0` en el lock (T1), con `--only-binary=:all:`. Nota de licencias: ruedas GPLv2 de pillow-heif por x265 (un codificador que no se usa), con libheif y libde265 LGPLv3; y de patentes HEVC. Todo a la revisión legal antes de lanzar.
8. Docker:
   - rebuild y recreación del backend con el volumen nuevo (T1);
   - contenedor desechable con la imagen reconstruida (lleva pillow-heif) para generar los ficheros de prueba (T2);
   - `pip-audit` en un contenedor desechable (T10).
9. Migración `photos/0001` (T4) y `migrate` en la BD de desarrollo (T10).
10. Cambios de contrato: `openapi.json` y `schema.gen.ts` (T7b y T8).
11. Ruta de almacenamiento como constante, sin variable de entorno (D11), y antigüedad mínima de 24 h en el comando de limpieza.
12. Calidad de compresión (D18) y la política de umbral del tiempo máximo (10 s de objetivo, techo de 20 s).
13. Marcar como resuelta la regla de la 005 en `specs/005-assets-and-location-privacy/spec.md` (T10).
