# Tareas 010 — Fotos de los bienes
Estado: aprobado
Plan: specs/010-asset-photos/plan.md (aprobado)

## Reglas de ejecución
- Una tarea cada vez: al terminarla se para y se espera la aprobación. Antes de cada commit se enseña el diff.
- Los tests se escriben primero y deben fallar por la razón indicada. Nada de commit con pytest, ruff o el contrato en rojo.
- Ningún comando toca la base de datos de desarrollo. Los tests y el SQL de las migraciones usan la base de test.
- Las pruebas de mecanismo (romper el código a propósito y comprobar que un test falla) se hacen sobre copias, con sha256 antes y después, y se anotan en validation.md.
- Los puntos de «Para y pide visto bueno» son obligatorios: sin respuesta expresa en ese momento no se avanza.

## Regla para todas las tareas
Cada tarea termina parando, con los tests en verde, el diff y la propuesta de commit. No hay commit sin orden expresa del responsable. Una tarea cada vez: no se empieza la siguiente sin orden.

## Dependencias entre tareas que hay que confirmar
- El plan crea `rules.py` y `errors.py` en T5, pero el contador de T4 necesita la función pura `window_decision` y los errores de dominio del límite horario. Estas tareas lo resuelven así: T4 crea `rules.py` (solo `window_decision`) y `errors.py` (solo lo del contador), y T5 los amplía. Es un cambio de reparto frente a la tabla de archivos del plan, sin cambiar ningún RF.

## Tareas

- [x] **T1. Dependencias de imagen, directorio y volumen de fotos, app `photos` vacía y tests de plataforma de Pillow.**
  - Objetivo: dejar instalado y comprobado el entorno de imagen, con el almacenamiento fuera de `/app`.
  - RF: RF-3 y RF-9 (preparación).
  - Ficheros: `backend/requirements.in`, `backend/requirements.txt`, `backend/Dockerfile`, `docker-compose.yml`, `backend/config/settings/base.py` (`apps.photos` en `INSTALLED_APPS`), `backend/apps/photos/__init__.py` y `apps.py`, `backend/apps/photos/tests/` y `specs/010-asset-photos/validation.md` (se crea).
  - Tests primero (fallan porque Pillow y la app aún no existen):
    - plataforma de Pillow: abrir con lista blanca de formatos sin descodificar píxeles, límite de bombas de descompresión, un JPEG con varias imágenes cuenta como JPEG, un GIF con un fotograma mayor que la pantalla lógica, WebP y JPEG no escriben metadatos que no se pasan, conversión a sRGB con `ImageCms` y aplanado sobre blanco;
    - la app `photos` está instalada y `manage.py check` pasa.
  - Para y pide visto bueno:
    - las versiones exactas de Pillow y pillow-heif, `--only-binary=:all:` y la nota de licencias y patentes, antes de generar el lock;
    - el diff del Dockerfile y de Compose;
    - antes de `docker compose build backend`, `up -d backend` y `restart` (AGENTS.md: operaciones sobre el stack).
  - Hecho cuando: el lock lleva hashes y se instala solo con ruedas; el contenedor se recrea con el volumen `photos-data` (directorio de propietario 10001, modo 0700); los tests de plataforma, `ruff` y `manage.py check` pasan; validation.md recoge las versiones y las licencias de las bibliotecas que llevan las ruedas.
  - Commit: `build(photos): add image dependencies and photo storage volume`.

- [x] **T2. Ficheros HEIC y AVIF sintéticos con su script y tests de plataforma de pillow-heif.**
  - Objetivo: tener ficheros de prueba versionables y fijar cómo se comporta HEIC antes de usarlo.
  - RF: RF-3 y RF-6 (preparación).
  - Ficheros: `backend/apps/photos/tests/fixtures/` (ficheros y script que los genera), `backend/apps/photos/tests/containers.py`, `backend/apps/photos/apps.py` (`ready()` registra el abridor HEIF con miniaturas, profundidad y auxiliares desactivadas y 2 hilos).
  - Tests primero (fallan porque los ficheros y el abridor no existen):
    - pillow-heif abre la imagen principal y no tiene otra variante registrada;
    - aplica la rotación y el espejo del contenedor y deja la orientación EXIF a 1;
    - informa el tamaño ya orientado o no (esto lo fija el test);
    - un AVIF se distingue de un HEIC por la marca de la caja `ftyp`;
    - el nombre real de la opción de hilos;
    - no escribe ficheros temporales.
  - Para y pide visto bueno: antes de lanzar el contenedor desechable con pillow-heif que genera los ficheros (AGENTS.md: operaciones sobre contenedores). Si no se puede fabricar un HEIC con rotación de contenedor, se para y se pregunta.
  - Hecho cuando: los ficheros pesan pocos KiB, el script que los genera está versionado y los tests de plataforma pasan; validation.md anota lo que cambia en T5 y T6 (tamaño orientado, nombre de la opción de hilos).
  - Commit: `test(photos): add synthetic HEIC and AVIF fixtures`.

- [x] **T3. Core: tope del cuerpo, CSRF antes de autenticar, 401 y códigos nuevos con 5xx en JSON.**
  - Objetivo: dejar en `core` las piezas que las vistas de fotos necesitan, sin cambiar el comportamiento de la 009.
  - RF: RF-2, RF-4 y RF-14.
  - Ficheros: `backend/config/settings/base.py` (`RequestBodyLimitMiddleware` en `MIDDLEWARE[1]`, `PHOTO_REQUEST_MAX_BYTES` y `PHOTO_STORAGE_ROOT`), `backend/apps/core/middleware.py`, `backend/apps/core/request_body.py`, `backend/apps/core/csrf.py`, `backend/apps/core/api.py` y, en `backend/apps/core/tests/`, `test_api.py`, `test_csrf.py`, `csrf_views.py`, `csrf_urls.py`, `test_csrf_guard.py` y `test_body_limit.py`.
  - Tests primero (fallan porque las piezas no existen):
    - tabla de códigos: `not_authenticated` 401, `photo_limit_reached` 409, `service_busy` 503 e `internal_error` 500, y los tres tests de `test_api.py` que cambian;
    - el 401 de DRF lleva `WWW-Authenticate: Session`;
    - una vista sintética con CSRF antes de autenticar: el anónimo sin token recibe `csrf_failed` y con token recibe 401;
    - el middleware: 413 por `Content-Length` mayor que 15 745 024 bytes o por `Transfer-Encoding`, también al anónimo y sin leer la entrada, y solo en las vistas marcadas;
    - las peticiones troceadas de la 009 siguen llegando al límite de tasa;
    - los `ApiError` de 5xx salen en el formato JSON; `test_a_server_error_from_drf_is_left_to_django` no cambia;
    - los tests del orden de `MIDDLEWARE` siguen pasando.
  - Mecanismo: quitar el CSRF anterior a la autenticación, o quitar el middleware, hace fallar un test.
  - Para y pide visto bueno: ninguno (sin migración, contrato ni Docker). Se enseña el diff de `core` antes del commit.
  - Hecho cuando: los tests de `core` y de la 009 pasan, la guarda del URLconf exige el atributo a toda vista con esa autenticación y `ruff` pasa.
  - Commit: `feat(core): add body limit, csrf before auth and new error codes`.

- [x] **T4. Modelos y migración de fotos y del contador, selectores de visibilidad y bloqueo, y servicio del contador horario.**
  - Objetivo: dejar los datos, el permiso por objeto y el límite horario listos y probados.
  - RF: RF-5 y RF-12.
  - Ficheros: `backend/apps/photos/models.py` y `migrations/0001_initial.py`, `backend/apps/assets/selectors.py` (`asset_access` y `lock_asset_row`), `backend/apps/assets/tests/test_selectors.py`, `backend/apps/photos/services.py` (`count_upload`), `backend/apps/photos/selectors.py` (`photo_count`), `backend/apps/photos/rules.py` (solo `window_decision`) y `backend/apps/photos/errors.py` (solo lo del contador).
  - Tests primero (fallan porque los modelos y las funciones no existen):
    - `asset_access` devuelve tres resultados (no visible, visible sin ser propietario, propietario) con una sola consulta, y un bien inexistente y uno ajeno pausado son indistinguibles;
    - `lock_asset_row` emite `SELECT … FOR UPDATE` sobre `assets_asset`;
    - los CHECK de `Photo` y de `PhotoUploadWindow`;
    - `window_decision` con 3599, 3600 y 3601 s, y la espera redondeada hacia arriba con mínimo de 1;
    - `count_upload` con reloj inyectado: la subida 31 se rechaza, otra cuenta no se ve afectada y el contador sobrevive al fallo posterior de la subida;
    - orden del SQL: el `FOR UPDATE` del contador va antes de su `UPDATE`;
    - `test_architecture.py` sigue en verde: la app no importa `Asset`;
    - `config/tests/test_migrations.py`.
  - Mecanismo: quitar el bloqueo del contador, o no confirmar la transacción propia, hace fallar un test.
  - Para y pide visto bueno: con los modelos y sus restricciones, antes de generar la migración; después, con el SQL de `sqlmigrate photos 0001` sobre la base de test. No se ejecuta `migrate` en desarrollo en esta tarea.
  - Hecho cuando: la migración está revisada y formateada, los tests de `assets` y `photos` pasan, `test_migrations.py` pasa y `ruff` pasa.
  - Commit: `feat(photos): add photo models, access selectors and upload window`.

- [x] **T5. Reglas puras: identificadores, rectángulo, tamaños de salida, orientación EXIF y coordenadas del original, parámetro de tamaño.**
  - Objetivo: tener toda la aritmética de la spec en funciones puras y probadas.
  - RF: RF-6, RF-7, RF-8 y RF-11.
  - Ficheros: `backend/apps/photos/rules.py` (se amplía) y `backend/apps/photos/errors.py` (se amplía), con `backend/apps/photos/tests/test_rules.py`.
  - Tests primero (fallan porque las funciones no existen):
    - identificadores en minúsculas con guiones, y mal formados;
    - rectángulo: dentro de la imagen orientada, entero, no negativo, horizontal o vertical con tolerancia de un píxel (1601 × 1200 y 1200 × 1601 sí; 1602 × 1200 y 1200 × 1602 no) y mínimo de 400 × 300 o 300 × 400;
    - tamaños de salida: 1600 × 1200 y 400 × 300 sin agrandar, y el ancho del lienzo de un recorte vertical;
    - `orientation_from_exif` con las ocho orientaciones, con los valores 0 y 9, con la etiqueta repetida y con la estructura truncada;
    - `oriented_size`, `source_box` y la transposición, contra `ImageOps.exif_transpose` como oráculo para las 8 orientaciones;
    - parámetro de tamaño de la vista previa: 1024, 2048, ausente (1024), 1536 y repetido.
  - Para y pide visto bueno: ninguno.
  - Hecho cuando: `test_rules.py` pasa, las funciones no importan Django ni la base de datos y `ruff` pasa.
  - Commit: `feat(photos): add pure photo rules`.

- [x] **T6. Procesado de imagen: identificación, límites declarados, descodificación, orientación, recorte, color, transparencia, relleno y WebP sin metadatos.**
  - Objetivo: convertir una imagen válida en las dos versiones WebP, sin metadatos ni canal alfa.
  - RF: RF-3, RF-4, RF-6, RF-7 y RF-9.
  - Ficheros: `backend/apps/photos/imaging.py`, `backend/apps/photos/rules.py` (se amplía con el lector de cajas de HEIF y `check_declared_size`), y en `backend/apps/photos/tests/`: `images.py` (fabricación de imágenes y de cajas ISOBMFF, lectores de RIFF y de segmentos JPEG), `test_rules.py` (se amplía), `test_imaging.py` y `test_metadata.py`.
  - Tests primero (fallan porque `imaging.py` no existe):
    - se acepta un fichero de cada formato (HEIC y AVIF de `fixtures/`); un GIF de 3 fotogramas da el primero y un TIFF de 2 páginas, la primera; se rechazan un AVIF, un SVG, un PDF, un texto renombrado a `.jpg`, un fichero vacío y un JPEG cortado; un JPEG renombrado a `.png` se acepta;
    - límites declarados: 40 000 000 y 40 000 001 píxeles, 10 000 y 10 001 px de lado largo; un PNG pequeño que declara 20 000 × 20 000 se rechaza sin llamar a la descodificación (espía); un tamaño descodificado distinto del declarado se rechaza;
    - HEIC, tamaño codificado (plan, conflicto h): el lector de cajas puro con secuencias fabricadas (marca de `ftyp`, varias `ispe`, una grid con lienzo y teselas, una caja que se sale de los bytes, una caja de tamaño 0 que llega hasta el final y es válida, una `ispe` de menos de 12 bytes de cuerpo que es ilegible, más de 10 000 cajas, sin ninguna `ispe`); los ficheros de `fixtures/` con la `ispe` cambiada a mano se rechazan con `image_too_large` sin llamar a la descodificación (espía), y sin `ispe` con `file_format_unsupported`; `check_declared_size` en el límite exacto;
    - HEIC y EXIF: el `info["exif"]` de los `orientation-N.heic` trae la orientación 1 y la salida no se gira dos veces;
    - orientación: las ocho en JPEG salen derechas (cuadrantes), y HEIC con rotación del contenedor, con y sin EXIF distinto;
    - recorte horizontal y vertical con cuadrantes de colores, con relleno blanco;
    - salida: dos WebP en RGB, sin canal alfa ni perfil, con chunks RIFF solo `VP8 `, `VP8L` o `VP8X` sin banderas de alfa, ICC, EXIF ni XMP, y los valores centinela de GPS no aparecen en los bytes;
    - un PNG con transparencia parcial (alfa 0, 128 y 255) da un WebP aplanado sobre blanco;
    - un perfil Display P3 se convierte a sRGB, y uno inválido se trata como sRGB;
    - tamaños: 3200 × 2400 sale de 1600 × 1200 y 400 × 300, y 800 × 600 y 400 × 300 no se agrandan.
  - Mecanismo: pasar `exif` o `icc_profile` del original al guardar, guardar con canal alfa, quitar la comprobación previa a la descodificación o no leer las `ispe` del HEIF hace fallar un test.
  - Para y pide visto bueno: ninguno.
  - Hecho cuando: los tests pasan, las mutaciones están anotadas en validation.md con sha256 y `ruff` pasa. Si el orden entre conversión de color y aplanado cambia lo previsto, se anota. validation.md anota también la medición de un HEIC real de 12 000 × 9 000 con una `clap` de 64 × 48 (sin fixture).
  - Commit: `feat(photos): add image processing`.

- [x] **T7a. Lectura del multipart en memoria: manejador de subida, lector del formulario y original fuera del disco.**
  - Objetivo: leer el cuerpo de una subida sin que el fichero original llegue nunca al disco, con un solo fichero y el corte de peso, y devolver los campos ya comprobados. Sin vista, ruta ni servicio.
  - RF: RF-4 (un solo fichero y peso) y RF-10 (a nivel del lector).
  - Ficheros: `backend/apps/photos/upload.py` (`SinglePhotoUploadHandler` y `read_photo_form`) y, en `backend/apps/photos/tests/`: `test_upload.py` y `test_temp_files.py`.
  - Tests primero (fallan porque `upload.py` no existe):
    - el lector exige `multipart/form-data`; un multipart mal formado, más de 1000 campos o más de 2,5 MiB de campos de texto dan `invalid_request`;
    - un campo fuera de la lista, o un fichero en un campo que no es `file`, da `field_unknown`; un campo repetido, `field_repeated`; dos ficheros, `file_too_many`; sin fichero o con un nombre vacío, `file_required`; y se devuelve solo el primer error, en ese orden;
    - 15 728 640 bytes se aceptan y 15 728 641 dan `file_too_large`; al pasar del máximo el manejador deja de guardar bytes;
    - los campos del rectángulo se devuelven en crudo, sin validar;
    - el nombre original del fichero no aparece en el objeto que se devuelve ni en ningún error;
    - el original no queda en el directorio temporal: con `tempfile.tempdir` y `FILE_UPLOAD_TEMP_DIR` dirigidos a una carpeta de prueba y un fichero de más de 2,5 MiB, el lector la deja vacía durante y después de la lectura, y como control el mismo cuerpo con los manejadores por defecto de Django sí deja en ella un fichero con el contenido.
  - Mecanismo: restaurar los manejadores de subida por defecto hace fallar un test. Las otras mutaciones de la antigua T7 van en la T7b.
  - Para y pide visto bueno: ninguno (sin migración, contrato, ruta ni Docker).
  - Hecho cuando: los tests pasan, ninguna vista ni ruta usa aún el lector, `ruff` pasa y la mutación está anotada en validation.md con sha256.
  - Nota: aplicada el 30-11. La lectura del multipart se adelantó como tarea propia y el comando de limpieza (T9) se unió a la T10, con un máximo de 10 tareas.
  - Commit: `feat(photos): add in-memory upload reader`.

- [x] **T7b. Subida de punta a punta: servicio, almacenamiento, serializers, vista, ruta, servicio ocupado y contrato.**
  - Objetivo: que un propietario suba una foto por la API y quede guardada, con todos los límites y permisos, usando el lector de la T7a.
  - RF: RF-1, RF-2, RF-4, RF-5, RF-10, RF-12 y RF-14.
  - Ficheros: `backend/apps/photos/errors.py` (se amplía con los errores de dominio, sin HTTP: bien no visible, no propietario, límite de 10 fotos, servicio ocupado y fallo interno), `services.py` (`upload_photo` y `DecodeSlots`), `storage.py`, `serializers.py`, `views.py` y `urls.py`; `backend/config/urls.py`; `backend/apps/core/tests/` (recorridos de la guarda del URLconf); `backend/openapi.json` y `frontend/src/api/schema.gen.ts`; y en `backend/apps/photos/tests/`: `test_upload_api.py`, `test_serializers.py`, `test_permissions_api.py`, `test_limits.py`, `test_concurrency.py`, `test_window.py`, `test_temp_files.py` (se amplía), `test_failures.py`, `test_busy.py`, `test_order.py` y `test_contract.py`.
  - Tests primero (fallan porque la ruta no existe):
    - un JPEG válido a un bien propio da 201 con exactamente `{id, width, height}` y los dos ficheros se leen del almacenamiento inyectado;
    - permisos, uno por caso, con el bien `paused` y `active`: sin token CSRF, anónimo, ajeno que ve el bien, inexistente y ajeno pausado con el mismo 404 comparado byte a byte, y propietario; el staff y el superusuario, como cualquier usuario;
    - 15 728 640 bytes se aceptan y 15 728 641 dan `file_too_large`; un cuerpo mayor que el tope da 413; dos ficheros dan `file_too_many`;
    - la décima foto se acepta y la undécima da 409; con 10 fotos y un fichero corrupto, 409 sin leer el formulario; el `FOR UPDATE` del bien va antes del `COUNT` y del `INSERT`;
    - la 31 de la ventana da 429 con `retry_after`; una subida con fichero corrupto cuenta;
    - `count_upload` se llama en el nivel superior del servicio, antes de abrir ninguna `atomic`, y la vista no se envuelve en una transacción; con `django_db(transaction=True, serialized_rollback=True)`, si la subida falla después de contar, la fila del contador queda confirmada;
    - `parse_public_id` va antes de `asset_access`: un identificador mal formado da 400 `invalid_fields` con `asset: asset_id_invalid`, sin contar la subida, y a `asset_access` nunca le llega el texto de la ruta;
    - el original no queda en el directorio temporal en cuatro casos de punta a punta (correcta, formato, rectángulo y fallo forzado), con un fichero de más de 2,5 MiB;
    - fallos con almacenamientos sustitutos: sin foto a medias, sin ficheros nuevos y con reintento posible;
    - `identify` se llama antes de reservar un hueco y solo `render_photo` va dentro de `DecodeSlots.reserve()`; `PhotoInputError` da 400 `invalid_fields` con su campo y `MemoryError` da 500 `internal_error`;
    - con dos reservas tomadas, la tercera da 503 `service_busy`, sin descodificar y contando como subida;
    - el orden de las comprobaciones, por pares consecutivos;
    - un nombre de fichero centinela no aparece en respuestas, registros ni nombres guardados;
    - el contrato: rutas, `operationId`, cabecera CSRF y esquema de `Photo`; la vista de subida lleva `limits_request_body = True`, su 413 se comprueba, y un recorrido del URLconf exige esa marca a toda vista de `apps.photos.views`.
  - Mecanismo: quitar la comprobación del propietario o moverla después de leer el formulario, quitar el límite horario o quitar el guardián de descodificaciones hace fallar un test. La de los manejadores por defecto va en la T7a.
  - Para y pide visto bueno: con las rutas, los códigos y el diff de `openapi.json` y `schema.gen.ts`, antes de regenerarlos (AGENTS.md: cambios de contrato).
  - Hecho cuando: pytest, `ruff`, el control de desfase del contrato y `npm run api:check` pasan, y las mutaciones están anotadas en validation.md.
  - Commit: `feat(photos): add photo upload endpoint`.

- [x] **T8a. Vista previa de punta a punta, con su contrato.**
  - Objetivo: previsualizar HEIC, BMP y TIFF sin guardar nada.
  - RF: RF-11, y RF-2, RF-4, RF-12 y RF-14 en lo que toca a la vista previa.
  - Ficheros: `backend/apps/photos/imaging.py` (`render_preview`), `services.py` (`preview_photo`), `serializers.py`, `views.py` y `urls.py`; `backend/apps/core/tests/test_csrf_guard.py` (recorrido); `backend/openapi.json` y `frontend/src/api/schema.gen.ts`; y en `backend/apps/photos/tests/`: `test_preview_api.py`, `test_permissions_api.py`, `test_order.py`, `test_failures.py`, `test_contract.py` y `conftest.py` (se amplía).
  - Tests primero (fallan porque la ruta no existe):
    - con 2048, lado largo 2048; sin parámetro, 1024; con 1536 o repetido, `size_invalid` sin descodificar; una imagen más pequeña que el tamaño pedido no se agranda;
    - permisos, uno por caso y con el bien `paused` y `active`: sin token CSRF, anónimo, no propietario que ve el bien (también staff y superusuario) y no visible (el mismo 404 de la subida, comparado byte a byte); un identificador mal formado da 400 `asset_id_invalid` sin llamar a `asset_access` con el texto;
    - el propietario recibe un JPEG derecho sin APP1, APP2 ni COM y sin centinelas para HEIC, BMP y TIFF, con `Cache-Control: no-store` y `X-Content-Type-Options: nosniff`; JPEG, PNG, WebP y GIF dan `file_preview_unsupported`; un campo de texto en el formulario da `field_unknown`;
    - no queda ningún fichero nuevo en el almacenamiento ni en el temporal;
    - cuenta para el límite horario (la 31 da 429), y `preview_photo` se llama en el nivel superior, antes de abrir ninguna `atomic`;
    - con dos reservas tomadas, la tercera da 503 `service_busy` sin descodificar y cuenta; `identify` va fuera del hueco y solo `render_preview` dentro;
    - fallos forzados: `MemoryError` o cualquier excepción al descodificar dan 500 `internal_error`, sin ficheros nuevos;
    - el orden de las comprobaciones por pares, con `size_invalid` en el lugar del rectángulo;
    - un cuerpo mayor que el tope da 413 también en esta vista;
    - el contrato: ruta, `operationId`, etiqueta, cabecera CSRF, parámetro `size`, cuerpo multipart solo con `file`, y el 200 `image/jpeg`; el recorrido de `test_contract.py` y el de la guarda del URLconf alcanzan la vista nueva (el primero hoy fija la lista exacta de vistas y cambia).
  - Mecanismo: abrir la vista previa a otro usuario, guardar el fichero, conservar los metadatos, quitar su cuenta en la ventana horaria, comprobar el límite horario después de leer el formulario, quitar el guardián de descodificaciones o quitar la comprobación de formato hace fallar un test.
  - Para y pide visto bueno: con el diff del contrato, antes de regenerar `openapi.json` y `schema.gen.ts`.
  - Hecho cuando: pytest, `ruff`, el control de desfase y `npm run api:check` pasan, y las mutaciones están anotadas en validation.md con sha256.
  - Commit: `feat(photos): add photo preview endpoint`.

- [x] **T8b. Borrado de punta a punta, con su contrato.**
  - Objetivo: borrar una foto propia.
  - RF: RF-13, y RF-2, RF-4 y RF-14 en lo que toca al borrado.
  - Ficheros: `backend/apps/photos/errors.py` (foto inexistente), `services.py` (`delete_photo`), `views.py` y `urls.py`; `backend/apps/core/tests/test_csrf_guard.py` (recorrido); `backend/openapi.json` y `frontend/src/api/schema.gen.ts`; y en `backend/apps/photos/tests/`: `test_delete_api.py`, `test_permissions_api.py`, `test_order.py`, `test_failures.py`, `test_contract.py` y `conftest.py` (se amplía).
  - Tests primero (fallan porque la ruta no existe):
    - tras borrar no quedan el registro ni los dos ficheros y se puede subir otra con el bien en 10; el segundo borrado da 404; una foto de otro bien da 404 y no se borra; la foto inexistente y el bien no visible dan el mismo 404, comparado byte a byte;
    - permisos, uno por caso y con el bien `paused` y `active`: sin token CSRF, anónimo, no propietario (403 aunque la foto no exista, también staff y superusuario) y propietario;
    - `parse_public_id` va antes de `asset_access`: un identificador de bien mal formado da 400 `asset: asset_id_invalid` y uno de foto, 400 `photo: photo_id_invalid`, también con un bien que no se ve, y a `asset_access` nunca le llega el texto de la ruta;
    - el `FOR UPDATE` de la foto va antes del `DELETE`, y `delete_photo` se llama en el nivel superior, antes de abrir ninguna `atomic`;
    - el borrado no cuenta en la ventana horaria;
    - si falla el borrado de un fichero con el registro ya borrado, la respuesta es 204, el hueco queda libre y el registro solo contiene la clase de la excepción; si falla el borrado del registro, 500 `internal_error` y no se ha borrado nada;
    - un método distinto de `DELETE` da 405 tras autenticar; un cuerpo mayor que el tope da 413;
    - el contrato de la operación y los recorridos de `test_contract.py` y de la guarda.
  - Mecanismo: quitar la comprobación del propietario, validar el identificador de la foto después de `asset_access`, no filtrar la foto por su bien, quitar el bloqueo de la foto, contar el borrado en la ventana horaria o dejar pasar el fallo del fichero hace fallar un test.
  - Para y pide visto bueno: con el diff del contrato, antes de regenerar `openapi.json` y `schema.gen.ts`.
  - Hecho cuando: pytest, `ruff`, el control de desfase y `npm run api:check` pasan, y las mutaciones están anotadas en validation.md con sha256.
  - Commit: `feat(photos): add photo delete endpoint`.

- **T9. Unida a la T10 el 30-11.** Sin contenido: el comando de limpieza de ficheros huérfanos pasa a la T10, con su commit propio.

- [ ] **T10. Limpieza de ficheros huérfanos, medición del peor caso, documentación, regla de la 005, prueba de punta a punta y validación.**
  - Objetivo: poder encontrar y borrar, con garantías, los ficheros que ningún registro referencia, y cerrar la spec con mediciones, documentación y la comprobación real.
  - RF: todos (la limpieza cubre el riesgo aceptado de los huérfanos de RF-14).
  - Orden y commits: primero la limpieza, con su commit propio y sin marca; después el cierre, con la marca [x] de la T10 en su commit. Entre los dos se para y se espera la aprobación.
  - Limpieza, ficheros: `backend/apps/photos/cleanup.py`, `backend/apps/photos/management/commands/clean_orphan_photos.py`, `backend/apps/photos/selectors.py` (`existing_storage_keys` y `storage_keys_created_before`) y `backend/apps/photos/tests/test_cleanup_command.py`.
  - Limpieza, tests primero (fallan porque el comando no existe), sobre un directorio temporal:
    - el modo de prueba no borra, y `--delete` borra solo los huérfanos antiguos;
    - conserva los referenciados, los recientes, los nombres que no cumplen el patrón y las subcarpetas;
    - un enlace simbólico, también uno con nombre válido, no se sigue ni se borra;
    - se niega con una raíz que es un enlace simbólico, que no es absoluta o que no es un directorio;
    - un registro que aparece entre la lista y la consulta conserva su fichero;
    - los registros sin fichero solo se cuentan.
  - Limpieza, mecanismo: borrar sin repetir la comprobación antes del borrado, o consultar la base de datos antes de listar el directorio, hace fallar un test.
  - Limpieza, visto bueno: ninguno. El comando no se ejecuta fuera de los tests en esta spec.
  - Limpieza, hecho cuando: los tests pasan, `ruff` pasa y las mutaciones están anotadas en validation.md.
  - Cierre, ficheros: `backend/apps/photos/tests/test_measurement.py`, `docs/architecture.md`, `docs/security.md`, `specs/005-assets-and-location-privacy/spec.md` (la regla «fotos sin metadatos EXIF» queda marcada como resuelta) y `specs/010-asset-photos/validation.md` (se completa).
  - Cierre, tests primero: `test_measurement.py` con el umbral como aserción; falla hasta que se fija el valor medido.
  - Cierre, para y pide visto bueno, en este orden:
    - `pip-audit` en un contenedor desechable;
    - `migrate` en la base de datos de desarrollo, con OK expreso en ese momento y desde la sesión principal;
    - la prueba de punta a punta con sesión real en el servidor de desarrollo: vista previa y subida de un HEIC real con GPS, y subida de un JPEG real, con su rectángulo; la salida se inspecciona dentro del contenedor, sin metadatos, en WebP, 4:3 y del tamaño esperado; después se borra. La sesión se obtiene con `changepassword` sobre el propietario de demostración, que ejecuta el responsable, y un login con curl; Claude Code solo usa el fichero de cookies y nunca la contraseña. Los ficheros reales y el de cookies no se versionan: van fuera del repositorio, en una carpeta que nombra el responsable;
    - la edición de la spec 005.
  - Cierre, hecho cuando: el tiempo máximo y la memoria están medidos y anotados (objetivo de 10 s y techo de 20 s), las mutaciones de RF-2, RF-4, RF-9, RF-10, RF-11 y RF-12 y del guardián están registradas con sha256, validation.md recorre los 14 RF con su veredicto, y pytest, `ruff`, el contrato, vitest, el build y `eslint` de `schema.gen.ts` pasan. MEMORY.md se actualiza al cerrar la spec.
  - Commits, en este orden, tres: `feat(photos): add orphan photo cleanup command` (hecho, 6cfb929), `test(photos): add worst-case measurement` y `docs(spec-010): add validation, measurements and docs`.
