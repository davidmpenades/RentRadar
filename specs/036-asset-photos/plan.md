# Plan 036 — Crear bienes con fotos, editor y WebP
Spec: specs/036-asset-photos/spec.md (aprobada)

## Resumen
Vertical completa, de la BD a la pantalla, en cuatro bloques:
- **Errores de imagen (D-5).** La guarda única de `apps/photos/services.py` se parte en dos. Lo que pase dentro de la ruta de imagen (identificar, recortar, renderizar) se convierte en un 400 con código o, si falta memoria, en un 503. La persistencia (escribir ficheros, insertar y borrar registros) sigue dando 500.
- **Alta, publicar y lectura propia (D-4, D-6, D-8).** Tres rutas nuevas: el alta de un bien pausado con un tope de 50 por cuenta, publicar con al menos una foto y leer las fotos propias aunque el bien esté pausado. Además, `GET me/assets/` añade las fotos de cada bien. No hay migraciones.
- **Proxy (D-10).** Como mucho 2 subidas simultáneas por cliente, y dos rutas de página nuevas: `/profile/assets/new` y `/profile/assets/<id>`.
- **Cliente (D-1, D-2, D-3, D-7).** Un formulario de alta con buscador de municipio y un mapa con cruz central. Un editor 4:3 con giro y vistas previas de la tarjeta y de la ficha. La preparación en un Worker reduce la foto a un JPEG 4:3 de 1600 × 1200 como mucho, con calidad 0,92. Hay una cola que sube las fotos de una en una, borrado con confirmación y «Publicar» con confirmación.

La vista previa de la 010 (`photo-preview`) no se usa ni cambia de contrato. Su código de error ante un fallo no clasificado pasa de 500 a 400 por D-5.

## Bloqueos para el responsable
Ninguno abierto. B-1 (alta enviada dos veces) y B-2 (sin mapa) están resueltos por el responsable y recogidos en la spec como D-13 y D-12:
- B-1: el alta responde siempre 201 y el botón se desactiva mientras se envía; no hay gemelo ni clave de idempotencia; el duplicado por respuesta perdida es un riesgo aceptado.
- B-2: el punto empieza en el centro del municipio elegido y el mapa solo lo afina; sin mapa o sin ratón vale el centro; la confirmación de «Publicar» dice si el punto es el centro.

## Archivos y responsabilidades
| Archivo | Crea/Modifica | Responsabilidad | RF |
|---|---|---|---|
| backend/apps/photos/services.py | M | `_image_guarded` (ruta de imagen: entrada → 400 `file_unprocessable`, MemoryError → `ServiceBusy`, warning con el tipo) y `_storage_guarded` (persistencia: `InternalPhotoError`, error con el tipo); `_delete_in_transaction` bloquea el bien antes de la foto | RF-8, RF-10, RF-11 |
| backend/apps/photos/management/commands/add_demo_photos.py, backend/apps/assets/management/commands/load_demo_catalog.py | M | Capturan también `ServiceBusy` con su propio mensaje («Sin memoria para procesar la foto …») | RF-8 |
| backend/apps/photos/selectors.py | M | `owned_photo_key(*, owner_id, asset_public_id, photo_public_id)` y `photos_of_owned_assets(*, owner_id, asset_public_ids) -> dict[uuid, list[dict]]` (una consulta; solo `public_id`, `width` y `height`; orden de subida) | RF-10 |
| backend/apps/photos/views.py, photos/urls.py | M | `OwnAssetPhotoView` (GET/HEAD privado, CSRF antes de la autenticación, `no-store` y `Vary: Cookie`) y `OwnPhotoThrottle` (300/min por cuenta); ruta `me/assets/<str:asset_id>/photos/<str:photo_id>/<str:size>/` | RF-10 |
| backend/apps/assets/rules.py | M | `clean_category_slug(raw)` con `CATEGORY_PATTERN` y `CATEGORY_MAX_LENGTH` de filters.py | RF-2 |
| backend/apps/assets/selectors.py | M | `lock_owner_row(*, owner_id) -> bool` (FOR NO KEY UPDATE) y, para los bienes en pausa, la marca `location_is_municipality_center` de la lista propia (usa un selector de `places`) | RF-1, RF-11 |
| backend/apps/assets/services.py | M | `create_owned_asset(*, now, owner_id, fields) -> asset`, `publish_asset(*, now, asset_id)`, el tope de 50 en `_insert` y códigos nuevos en ERROR_CODES (`field_unknown`, `asset_limit_reached`, `photos_required`) | RF-1, RF-2, RF-11 |
| backend/apps/assets/views.py, assets/urls.py | M | `AssetCreateView` (POST `assets/`), `AssetPublishView` (POST `assets/<id>/publish/`) y `OwnAssetListView` con `photos` | RF-1, RF-2, RF-10, RF-11 |
| backend/apps/assets/serializers.py | M | `AssetCreateRequestSerializer` (solo documenta), `CreatedAssetSerializer` (`public_id`) y `OwnAssetSerializer.photos` (ListField, máximo 10) | RF-1, RF-10 |
| backend/apps/core/api.py | M | `asset_limit_reached` y `photos_required` (409 los dos) | RF-1, RF-11 |
| backend/apps/core/serializers.py | M | `FieldErrorSerializer` (code, params con listas, retry_after) para las vistas nuevas | RF-2 |
| backend/openapi.json, frontend/src/api/schema.gen.ts | M | Se regeneran en cada tarea que cambia el contrato | todos |
| deploy/proxy/nginx.conf, deploy/proxy/templates/rentradar.conf.template | M | `limit_conn_zone $client_bucket zone=uploads_conn:5m` y `limit_conn uploads_conn 2` en la ubicación de subidas; las páginas `/profile/assets/new` (exactas) y `^/profile/assets/[^/]+/?$` | RF-7, RF-9, RF-1, RF-10 |
| backend/config/tests/test_deploy_proxy.py | M | `limit_conn` de subidas y conjunto de páginas | RF-7 |
| tools/audit-probes.sh | M | Sondas de `POST assets/`, `POST assets/$nil/publish/` y `GET me/assets/$nil/photos/$nil/thumb/` | RF-1, RF-10, RF-11 |
| backend/apps/photos/tests/test_measurement.py | M | Dos casos de medición (`--run-measurement`): JPEG de 1600 × 1200 y JPEG de 5152 × 7728 (39,8 MP) | RNF memoria |
| frontend/src/api/writeClient.ts (+ test) | C | Lo común a las tres escrituras nuevas: token CSRF leído en cada envío, un reintento ante `csrf_failed`, plazo, red frente a vencimiento y lectura de JSON con su esquema de error | RF-9 |
| frontend/src/api/createAsset.ts (+ test) | C | Cliente del alta (201 → id) | RF-1, RF-2, RF-9 |
| frontend/src/api/publishAsset.ts (+ test) | C | Cliente de publicar | RF-11 |
| frontend/src/api/assetPhotos.ts (+ test) | C | Subida (`FormData` con nombre fijo `photo.jpg` y recorte `0,0,w,h`) y borrado; clasifica códigos, el 429 del proxy (sin JSON → 10 s) y la respuesta perdida | RF-7, RF-8, RF-9, RF-10 |
| frontend/src/api/ownPhotoPath.ts (+ test) | C | URL de la lectura privada | RF-10 |
| frontend/src/api/ownAssets.ts (+ test) | M | `photos` en el esquema estricto | RF-10 |
| frontend/src/photos/frame.ts (+ test) | C | Geometría pura del marco 4:3, giro, mínimo 400 × 300, rectángulo de origen y tamaño de salida | RF-4, RF-5 |
| frontend/src/photos/renderFrame.ts (+ test) | C | Dibuja el recorte con puertos inyectados: fondo blanco, `drawImage` de 9 argumentos, JPEG 0,92 y comprobación de `blob.type` | RF-5 |
| frontend/src/photos/preparePhoto.worker.ts | C | Worker: `createImageBitmap` (orientación del fichero), conserva el original, devuelve la imagen de trabajo y el JPEG | RF-5 |
| frontend/src/photos/photoPreparer.ts (+ test) | C | Elige Worker o hilo principal, valida el protocolo y limpia (`terminate`, `close`) | RF-5 |
| frontend/src/photos/objectUrls.ts (+ test) | C | URL de objeto con revocación al cancelar, sustituir, desmontar y tras subir | RF-4 |
| frontend/src/photos/uploadQueue.ts (+ test) | C | Reductor de la cola: de una en una, en orden, estados y respuesta perdida | RF-7 |
| frontend/src/photos/photoMessages.ts (+ test) | C | Código → mensaje y acción | RF-8, RF-9 |
| frontend/src/photos/PhotoEditor.tsx, photos/PhotoPreviews.tsx | C | Editor y vistas previas de tarjeta (96 × 76, `object-cover`) y ficha (4:3) | RF-4 |
| frontend/src/ui/ConfirmDialog.tsx | C | `<dialog>` modal con confirmar y cancelar; el foco vuelve a quien lo abrió | RF-10, RF-11 |
| frontend/src/ownAsset/ownAssetState.ts (+ test), OwnAssetView.tsx, PhotoList.tsx, PublishSection.tsx | C | Página del bien propio | RF-7, RF-10, RF-11 |
| frontend/src/newAsset/assetFormState.ts (+ test), fieldMessages.ts (+ test), AssetForm.tsx | C | Formulario de alta | RF-1, RF-2, RF-9 |
| frontend/src/newAsset/locationState.ts (+ test), LocationPicker.tsx, PickerMap.tsx | C | Municipio, cruz, «Fijar el punto aquí», círculo ilustrativo y salida sin mapa | RF-3 |
| frontend/src/map/MapView.tsx | M | Exporta `createMap` y `addCircleLayers` | RF-3 |
| frontend/src/pages/NewAssetPage.tsx, pages/OwnAssetPage.tsx | C | Acceso (comprobando → nada; sin sesión → /login) y peticiones | RF-1, RF-10 |
| frontend/src/app/route.ts (+ route.test, proxyRoutes.test), app/AppShell.tsx | M | Rutas `newAsset` y `ownAsset` con sus redirecciones de barra final | RF-1, RF-10 |
| frontend/src/profile/OwnAssetCard.tsx, profile/ProfileView.tsx | M | Tarjeta enlazada a la página del bien con la miniatura privada; «Añadir un bien» | RF-10, RF-1 |
| frontend/src/i18n/es.ts | M | Textos, avisos de privacidad y mensajes por código | todos |
| docs/architecture.md, docs/security.md | M | Documentación | — |

## Modelo de datos y migraciones
**Ninguna migración:**
- El tope de 50 es un recuento bajo el bloqueo de la fila de la cuenta: un `UniqueConstraint` no puede expresar «como mucho 50».
- No hay detección de duplicados del alta: ninguna columna ni restricción nuevas.
- Publicar cambia `status`, que ya existe con su CHECK.
- La lectura privada y las fotos de `me/assets` leen tablas existentes.
- `pytest -q config/tests/test_migrations.py` en T2, T3 y T4 confirma que no queda ninguna pendiente.

## Contrato de API
Todas las respuestas llevan `Cache-Control: no-store`. Los errores siguen el formato `{code, params?, retry_after?}`.

**POST /api/v1/assets/** (nueva, `createAsset`)
- Permisos:
  - anónimo sin token: 403 `csrf_failed`;
  - anónimo con token: 401 con `WWW-Authenticate: Session`;
  - cuenta desactivada: 401;
  - cualquier cuenta activa (también personal y superusuario): crea un bien suyo. El propietario sale siempre de la sesión.
- Cuerpo `application/json` de 32 KiB como mucho: `{category: slug, title: str, description: str, price: str ("12.50"), price_unit: "hour"|"day"|"week"|"month", privacy_radius: 500|1000|2000, latitude: number, longitude: number}`.
  - Cualquier otra clave (`owner`, `status`, `currency`, `public_location`…) da 400 `invalid_fields {"non_field": ["field_unknown"]}` y no crea nada.
- Respuestas:
  - 201 `{public_id}`: bien nuevo, en pausa.
  - 400 `invalid_fields`: `params` por campo (`category`, `title`, `description`, `price`, `price_unit`, `privacy_radius`, `location`, `non_field`) con los códigos de ERROR_CODES de assets, nunca con el valor recibido.
  - 400 `invalid_request`: no es JSON, no es un objeto o el tipo no es el admitido.
  - 405 tras autenticar.
  - 409 `asset_limit_reached`.
  - 413 `payload_too_large`.
- Si la fila de la cuenta desaparece entre la autenticación y el bloqueo (`owner_not_found`), responde 401, nunca 500.
- Sin límite de tasa propio: D-6 deja fuera las altas por hora, y el tope de 50 y la zona `api` del proxy acotan.

**POST /api/v1/assets/<asset_id>/publish/** (nueva, `publishAsset`)
- Permisos:
  - anónimo sin token: 403 `csrf_failed`;
  - con token: 401;
  - cuenta desactivada: 401;
  - id mal formado: 400 `invalid_fields {"asset": ["asset_id_invalid"]}`, antes de consultar el acceso;
  - bien ajeno activo: 403;
  - bien ajeno pausado o inexistente: 404 idéntico byte a byte;
  - personal: como cualquiera.
- Sin cuerpo. `limits_request_body = True`, y el cuerpo nunca se lee: solo activa, nunca acepta otro estado.
- Respuestas:
  - 204: publicado, o ya estaba activo (idempotente);
  - 409 `photos_required`;
  - 405;
  - 413.

**GET /api/v1/me/assets/** (cambia)
- Cada resultado añade `photos: [{public_id, width, height}]`, con entre 0 y 10 fotos en orden de subida. Nunca lleva `storage_key`.
- Cada resultado añade `location_is_municipality_center: bool`: verdadero solo si el bien está en pausa y su punto exacto coincide con el centro de un municipio (tolerancia de 1e-6°); en los activos es falso. Es una marca calculada en el servidor: el punto exacto no sale.
- Siguen `no-store` y `Vary: Cookie`, igual que los permisos (401 al anónimo) y el límite de 60/min.

**GET|HEAD /api/v1/me/assets/<asset_id>/photos/<photo_id>/<large|thumb>/** (nueva, `getOwnAssetPhoto`)
- Permisos:
  - anónimo, con o sin token: 401, porque un GET no exige token;
  - cuenta desactivada: 401;
  - ids o tamaño mal formados: 400 `invalid_parameters`, antes de consultar el acceso;
  - bien ajeno activo: 403;
  - bien ajeno pausado o inexistente: 404 uniforme;
  - foto de otro bien del mismo propietario: 404;
  - foto inexistente: 404.
- Respuestas: 200 `image/webp` con `Cache-Control: no-store` y `Vary: Cookie` (nunca la caché pública de 300 s); 405 tras autenticar; 429 (300/min por cuenta); 503 `service_busy` si el almacén no puede leerla.

**POST /api/v1/assets/<id>/photos/** y **DELETE …/photos/<photo_id>/** (sin cambio de forma)
- Un fallo no clasificado de la ruta de imagen pasa de 500 a 400 `invalid_fields {"file": ["file_unprocessable"]}`.
- Un MemoryError pasa de 500 a 503 `service_busy`; los dos estados ya están publicados.
- El borrado no cambia de estados: su fallo de persistencia sigue siendo 500.
- `test_contract.py` (líneas 13, 190 y 273) no cambia.

## Lógica
- **Guardas (photos/services.py):**
  - `_image_guarded(call, …)` envuelve `identify`, `check_crop` (en la consola), `render_photo` y `render_preview`:
    - `PhotoInputError` y `ServiceBusy` pasan tal cual;
    - `MemoryError` registra un warning con «MemoryError» y lanza `ServiceBusy`;
    - cualquier otra excepción registra un warning con `type(error).__name__` y lanza `PhotoInputError("file", "file_unprocessable")`, fuera del except.
  - `_storage_guarded` es la guarda actual (error y `InternalPhotoError`), solo para `_write_and_insert` y `_delete_in_transaction`.
- **Alta (assets/services.py):**
  - `create_owned_asset(*, now, owner_id, fields)` con `@sensitive_variables()`.
  - Lee solo la lista blanca; cualquier otra clave da `field_unknown`.
  - Limpia con las reglas de la 005 más `clean_category_slug`.
  - Dentro de `run_guarded`:
    - `lock_owner_row` (si no hay fila: `owner_not_found`);
    - `_insert`.
  - `_insert` empieza con `lock_owner_row`, que es un no-op si ya está bloqueada en la misma transacción. Después hace `owned_asset_count >= 50` → `asset_limit_reached`, y luego la aproximación pública de la 005 y el guardado.
  - `create_asset`, que usan los comandos, comparte `_insert` y por tanto el tope. Los comandos crean 25 y 30 bienes: caben.
- **Publicar:** `publish_asset(*, now, asset_id)`.
  - Toma la fila del bien con `select_for_update()`, como `_apply_update`.
  - Si ya está activo, devuelve sin escribir.
  - Si `photo_count == 0` → `photos_required`.
  - Si no, `status = active` y actualiza `updated_at`.
  - El acceso (OWNER/VISIBLE/NOT_VISIBLE) lo decide la vista con `asset_access`.
- **Borrado de foto:** el orden de bloqueo es fijo, primero el bien (`lock_asset_row`) y después la foto.
- **Cliente (puro y probado con dobles):**
  - `frame.ts`:
    - `initialFrame(size)`: el mayor 4:3 centrado;
    - `moveFrame`, `resizeFrame` (proporción fija, dentro de la imagen y como mínimo 400 × 300 en píxeles del original orientado);
    - `rotateQuarter`: reinicia el marco en la imagen girada;
    - `sourceRect(frame, turns, size)`;
    - `outputSize(frame)`: ancho = min(1600, múltiplo de 4 ≤ ancho del marco), alto = ancho × 3/4;
    - `canEdit(size)`: falso si la imagen no admite 400 × 300.
  - `renderFrame(ports, source, frame, turns)`:
    - pinta un fondo blanco, porque el servidor compone sobre blanco y el JPEG del navegador sobre negro;
    - aplica la transformación de giro y un `drawImage` de 9 argumentos;
    - pide `toJpeg(0.92)`;
    - un blob nulo o con `type` distinto de `image/jpeg` da `cannotPrepare`.
  - `photoPreparer`:
    - comprueba en un try `typeof createImageBitmap` y `new OffscreenCanvas(1,1).getContext("2d")`;
    - si los dos funcionan usa el Worker; si falla el lienzo, el hilo principal; si falta `createImageBitmap`, `cannotPrepare`;
    - los eventos `error` y `messageerror`, y el rechazo de `createImageBitmap`, dan `unreadable` (RF-5);
    - `bitmap.close()` en finally y `terminate()` al terminar, cancelar o sustituir.
  - `uploadQueue` (reductor):
    - estados: en cola, subiendo, subida, fallida (motivo) y desconocida (respuesta perdida);
    - una sola subida a la vez y en orden;
    - un id no entra dos veces;
    - un fallo no toca a las demás;
    - la desconocida nunca se reintenta sola;
    - cupo = 10 − fotos del servidor − fotos en cola.
  - `locationState` (reductor): municipio, punto fijado, radio, mapa caído. Al elegir el municipio el punto es su centro; fijar el punto en el mapa solo lo afina; sin municipio no hay punto y el alta no se envía. El punto vive solo en el estado del componente.
  - `assetFormState`:
    - conserva los valores;
    - aplica los errores por campo;
    - deja un único envío en vuelo;
    - normaliza el precio: coma → punto, y se envía como cadena.
- Lo externo entra como parámetro: `now` en los servicios, y `fetch`, temporizadores, `readCookies`, `createObjectURL` y `revokeObjectURL`, y las fábricas de Worker y lienzo en el cliente.

## Interfaz
Móvil primero (375 px). Controles de 44 px como mínimo, foco visible, todo usable con teclado y textos en castellano.

- **Rutas de página:**
  - `/profile/assets/new` (`newAsset`, con `/new/` que redirige);
  - `/profile/assets/<id>` (`ownAsset`, con la barra final que redirige).
  - En el proxy: dos `location =` y la regex `^/profile/assets/[^/]+/?$`. Nada bajo `/assets/` ni `/api/`.
  - Antes de existir `newAsset`, `/profile/assets/new` resuelve a `ownAsset`, que dice «no encontrado».
- **Mis bienes:**
  - cada tarjeta enlaza a su página y muestra la miniatura de la portada (URL privada) sobre la inicial, con `hideOnError`;
  - el botón «Añadir un bien» va encima de la lista.
- **Alta:**
  - Campos:
    - categoría (select con las 12 categorías);
    - título y descripción, con un aviso de no poner teléfonos ni direcciones;
    - precio con `inputmode="decimal"` y unidad;
    - radio como grupo de opciones de 500, 1000 y 2000 m (1000 por defecto);
    - ubicación: PlaceField con `placement="belowField"`; al elegir el municipio el punto es su centro y el mapa se abre allí con la cruz central (`aria-hidden`); «Fijar el punto aquí» mueve el punto al centro del mapa para afinarlo. Un clic en el mapa también fija el punto, con `createSingleClick`. El punto y el círculo ilustrativo del radio son capas GeoJSON. Con el foco en el mapa, las flechas lo mueven y +/− cambian el zoom.
  - Estados:
    - Inactivo.
    - Enviando: botón deshabilitado y «Creando…».
    - Errores por campo: cada campo lleva `aria-invalid` y `aria-describedby`. Un resumen con `role="alert"` recibe el foco.
    - Transitorio:
      - sin red, plazo vencido, servicio ocupado o espera de N s: mensaje y «Reintentar», sin perder nada;
      - sesión caducada: enlace «Entrar» que abre /login en una pestaña nueva, sin navegar, para conservar lo escrito.
    - 409: tope de 50, sin reintento.
    - Éxito: navega a `/profile/assets/<id>`, con el foco en el h1 y el anuncio «Bien creado. Añade sus fotos.».
  - Sin resultados del buscador: mensaje.
  - Sin mapa: mensaje y se continúa con el centro del municipio elegido, sin perder nada.
  - Anuncio «Punto fijado» con `aria-live="polite"`.
- **Bien propio:**
  - Título, estado en texto y aviso de privacidad de las fotos, que se ve antes de elegirlas.
  - Lista de fotos con «Portada» en la primera y «Borrar» (con confirmación; tras borrar, el foco va a la siguiente o a «Añadir foto»).
  - «Añadir foto»: un `input type=file accept="image/*"` con etiqueta de botón de 44 px, deshabilitado cuando no queda cupo.
  - Cola con el estado de cada foto en una región `aria-live`:
    - una fallida ofrece «Reintentar»;
    - una desconocida avisa de que pudo guardarse y ofrece «Comprobar» (recarga la lista).
  - Publicar: con el bien en pausa, «Publicar».
    - Con 0 fotos explica que hace falta una y no llama a la API.
    - La confirmación avisa de que la ubicación y el radio quedan fijos y dice si el punto es el centro del municipio (marca `location_is_municipality_center`) o uno afinado en el mapa.
    - Al publicar: «Activo» y enlace a la ficha.
  - Lista vacía o error de carga: mensaje y «Reintentar».
  - Un id ajeno o mal formado da «No encontramos este bien entre los tuyos», con un enlace al perfil.
- **Editor:** `<dialog>` modal a pantalla completa.
  - Izquierda: la imagen de trabajo con el marco.
    - Se arrastra para moverlo y la esquina para cambiar el tamaño.
    - Con teclado, las flechas lo mueven (Mayús para pasos largos) y +/− cambian el tamaño, también con botones visibles.
  - Derecha: vista previa de tarjeta y de ficha dibujadas con `sourceRect`, «Girar 90°», «Elegir otra», «Cancelar» y «Usar esta foto».
  - A 1280 × 800, «Usar esta foto» se ve sin desplazar. A 667 × 375 va en dos columnas sin desplazar la página.
  - Un fichero ilegible muestra un mensaje sin el nombre del fichero y no se sube.
  - Las URL de objeto se revocan al cancelar, sustituir, desmontar y tras subir.
- **Contraste:** punto y zona en el acento `#9a4505` con halo blanco. Se miden sobre el mapa en la validación; no se introduce ningún color nuevo.

## Decisiones
| Decisión | Opciones | Elegida | Qué evita | Coste |
|---|---|---|---|---|
| Guarda de fotos (D-5) | a) dos guardas: imagen → 400/503, persistencia → 500 · b) una sola guarda que distinga por tipo de excepción · c) reclasificar dentro de imaging.py | a | b mezcla fallos del almacén con los de la entrada; c deja sin guarda lo que falle fuera de imaging | Reescribir 7 tests que esperaban 500 |
| Código del fallo no clasificado | a) `file_unprocessable` nuevo · b) `file_corrupt` · c) `file_format_unsupported` | a | b y c dan un motivo falso: el fichero puede ser válido y no estar corrupto ni en un formato rechazado | Un mensaje más en es.ts; es un código dentro de `params`, sin cambio de forma del contrato. Cubre el «modo de color no admitido» de RF-8 (la batería medida convierte todos los modos) |
| MemoryError | a) 503 `service_busy` existente · b) código nuevo | a | b cambia el contrato y crea otro estado en el cliente | El mensaje «ocupado» no distingue memoria de huecos ocupados |
| Bloqueo del tope | a) `select_for_update(no_key=True)` sobre la cuenta · b) bloqueo consultivo con espacio de nombres nuevo · c) SERIALIZABLE | a | b añade otra clave de bloqueo que ordenar con el borrado de cuenta; c reintentos | Compite con `delete_account` (FOR UPDATE de la misma fila), que va después del bloqueo consultivo: no hay ciclo |
| Doble envío (D-13) | a) clave de idempotencia · b) gemelo en 10 min · c) botón desactivado | c | a exige migración y contrato; b es una heurística que funde bienes iguales a propósito | Un duplicado por respuesta perdida (riesgo aceptado) |
| Punto sin mapa (D-12) | a) el punto empieza en el centro del municipio y el mapa lo afina · b) botón «Usar el centro» solo si falla el mapa · c) no crear sin mapa | a | c impide crear bienes con un mapa caído; b añade un estado extra | El punto exacto puede ser el centro del municipio; la confirmación de publicar lo dice |
| Marca «el punto es el centro» (D-12) | a) booleano calculado en el servidor para los bienes en pausa · b) devolver el punto exacto · c) recordarlo en el cliente | a | b saca el punto exacto del servidor; c se pierde al cambiar de página | Una consulta con `Exists` sobre los municipios; solo la ve el propietario (no-store) |
| URL del alta | a) `POST assets/` · b) `POST me/assets/` | a | b añade POST a una vista GET con su tope de 60/min y rompe su test de 405 | Una vista más |
| URL de la lectura privada | a) `me/assets/<id>/photos/<pid>/<size>/` · b) GET bajo `assets/<id>/photos/` · c) URL firmadas | a | b cae en la ubicación de subidas del proxy (15 MiB y su límite); c es infraestructura nueva | Otra ruta en el contrato |
| Fotos de la lista propia | a) `photos` en `me/assets` · b) `GET me/assets/<id>/` nueva | a | b es otra ruta con su matriz de permisos | Una consulta más (≤ 4 en total) y respuestas algo mayores |
| Publicar un bien activo | a) 204 idempotente · b) 409 | a | b muestra un error ante un doble clic o dos pestañas | Ninguno |
| Campos desconocidos en el alta | a) rechazar con `field_unknown` · b) ignorar | a | b oculta errores del cliente y deja dudas sobre qué se aplicó | Ninguno; el nombre de la clave no se refleja |
| Categoría | a) slug validado en el servicio · b) id interno | a | b expone ids internos al cliente | `clean_category_slug` |
| Tope del cuerpo del alta | a) 32 KiB con `read_json_object` · b) 16 KiB · c) `limits_request_body` | a | b corta una descripción legítima de 2000 caracteres escapados (hasta 24 KiB); c aplica los 15 MiB de fotos | Ninguno; el proxy da 64 KiB |
| Teclado del mapa (RF-3) | a) cruz central + «Fijar el punto aquí» · b) Marker arrastrable · c) campos numéricos | a | b mueve 1 px por pulsación; c expone coordenadas y no es usable | Un botón más |
| Dibujo del punto | a) capas GeoJSON · b) Marker de MapLibre | a | b es un elemento enfocable con etiqueta propia («Marker.Title» no está en es.ts) | El punto no se puede arrastrar |
| Mapa compartido | a) exportar `createMap` y `addCircleLayers` de MapView · b) módulo nuevo · c) duplicar | a | b es una abstracción con dos usos; c es código repetido | MapView exporta dos funciones más |
| Preparación | a) un Worker por foto que descodifica una vez y guarda el original · b) descodificar para la vista previa y otra vez al preparar | a | b son dos descodificaciones de 40 MP | El original vive en el Worker hasta preparar o cancelar |
| Escrituras del cliente | a) `writeClient.ts` común para las tres nuevas · b) copiar el patrón de profile.ts | a | b sería la cuarta copia (session, profile y messaging ya lo repiten) | Las tres existentes no se tocan (deuda anotada) |
| 429 del proxy (sin JSON) | a) espera fija de 10 s · b) leer Retry-After | a | b: nginx no lo manda | Una espera que puede sobrar |
| Sesión caducada al enviar | a) aviso con «Entrar» en una pestaña nueva · b) llevar a /login | a | b pierde lo escrito, y el punto no puede ir al historial ni al almacenamiento | Una pestaña más |
| Teselas de OpenFreeMap | a) riesgo aceptado · b) aviso en PrivacyPage | a | Cambiar un texto legal pendiente del responsable | El proveedor ve la zona consultada, como ya pasa en /map |
| Errores de campo en la API | a) `FieldErrorSerializer` en core para las vistas nuevas · b) un serializador más por app | a | Una cuarta copia | Las copias existentes se quedan (deuda anotada) |

## Blast radius
- photos/services.py:114, 118, 162, 168, 175-179 (`_guarded` en la ruta de imagen) y :144 y :222 (persistencia); :293-303 se parte en dos; :147-158 bloquea el bien antes que la foto.
- Tests que se reescriben:
  - photos/tests/test_failures.py:182-230 (MemoryError → 503; RuntimeError y OSError → 400 `file_unprocessable`; warning con el tipo);
  - test_failures.py:251-268 y 352-366 (500 → 400 tras el fallo);
  - test_failures.py:274-315 (vista previa);
  - test_busy.py:240-259 (503 y el hueco liberado).
- Siguen en 500 y no se tocan, porque son la red contra el exceso de reclasificación: test_failures.py:32-177 y 381-498, test_temp_files.py:336-352, test_window.py:220-230 y test_delete_api.py:227-256 (`InternalPhotoError`).
- add_demo_photos.py:71 y load_demo_catalog.py:103 capturan `ServiceBusy`; caso nuevo en test_demo_photos_command.py y test_load_demo_catalog_command.py.
- core/api.py:9-38 y core/tests/test_api.py:55-73 y 81-89 (dos códigos de 409).
- assets/services.py:32-71 y assets/tests/test_create.py:20 y 136 (EXPECTED_ERROR_CODES).
- assets/tests/test_architecture.py:25 (WRITE_FUNCTIONS añade `create_owned_asset` y `publish_asset`) y :353-354; SERVICE_FORMS gana un caso con las escrituras nuevas. Las vistas nuevas no importan `Asset`. La marca del centro hace que `assets.selectors` importe un selector de `places` (nunca su modelo): hay que permitirlo en los tests de arquitectura de assets y de places.
- assets/tests/test_own_assets_api.py:283-292 (como mucho 3 consultas → como mucho 4); test_own_assets_selector.py no cambia (el selector de bienes no cambia).
- photos/tests/test_concurrency.py: test nuevo del orden de bloqueo en el borrado.
- frontend/src/api/ownAssets.ts:36-45 (esquema estricto) y ownAssets.test.ts: sin el campo `photos`, el perfil se rompe en cuanto cambia la API, así que van en la misma tarea.
- deploy/proxy/templates/rentradar.conf.template:85-89 y 98-114, y nginx.conf:51.
- config/tests/test_deploy_proxy.py: :205-221 sigue con exactamente dos ubicaciones de cuerpo grande; :434-463 el conjunto de páginas (17 exactas y 3 regex); :553-561 añade `limit_conn`.
- frontend/src/app/proxyRoutes.test.ts:15-55 (recuentos y rutas) y route.test.ts.
- tools/audit-probes.sh:130-151.
- map/MapView.tsx:67 y 83 (exportar).
- core/tests/test_csrf_guard.py: las vistas nuevas deben pasar la guarda del URLconf (CSRF antes de la autenticación y `SessionAfterCsrfAuthentication`).
- openapi.json y schema.gen.ts en T2, T3 y T4.

## Riesgos
| Riesgo | Mitigación |
|---|---|
| Un original de 40-50 MP agota la memoria de un móvil | El rechazo de `createImageBitmap` se trata como «no puede leerla», con el consejo de exportar o hacer una captura; probarlo en un móvil real, anotado como límite |
| Safari y Firefox: `OffscreenCanvas` en el Worker, `imageOrientation` y `convertToBlob` | Vuelta al hilo principal y comprobación de `blob.type`; sin probar (riesgo aceptado en la spec) |
| El 503 por memoria se repite con la misma foto | El cliente manda ≤ 1600 × 1200 y la medición de T5 lo cuantifica; el mensaje propone reintentar |
| Un duplicado del alta por respuesta perdida | Riesgo aceptado (D-13); el botón se desactiva mientras se envía y el bien duplicado se gestiona como cualquier otro |
| La marca del centro cuesta una consulta sobre ~8 000 municipios sin índice | Solo se calcula para bienes en pausa; se mide en T4 y, si pasa de unas decenas de ms, se limita al bien abierto |
| `security.md:107` prevé servir las fotos desde R2: las de bienes pausados no pueden ir a un bucket público | Nota en security.md: la lectura privada siempre pasa por la API |
| libtiff escribe en stderr sin pasar por el registro | Aceptado; el registro solo lleva el tipo de la excepción |
| Las teselas revelan la zona consultada a OpenFreeMap | Riesgo aceptado (decisión) |
| No hay CSP desplegada | Riesgo aceptado; anotado en security.md (`blob:` para las vistas previas, cuando se fije la política) |
| Una foto borrada se ve hasta 300 s en la caché pública | Aceptado en la spec |
| El 429 del proxy sin cuerpo JSON | Espera fija de 10 s en el cliente |
| Desplegar proxy, API y cliente por separado rompe la lista propia (esquema estricto) o las rutas | Se despliegan juntos (criterio de la spec) |

## Estrategia de tests
| RF | Cómo se verifica (pytest / vitest / Chrome DevTools) |
|---|---|
| RF-1 | pytest: 201 en pausa con el propietario de la sesión; `owner`, `status` o `public_location` en el cuerpo → 400 y nada creado; aparece en `me/assets` y no en la lista ni en la ficha públicas; matriz de permisos (sin token, con token, desactivada, personal); tope (49 → 201, 50 → 409); orden del SQL (FOR NO KEY UPDATE de la cuenta antes del recuento y del INSERT, en la misma transacción); fuga del punto exacto (cuerpo, caplog, excepción forzada y reporter de Django con el centinela). vitest: createAsset (cuerpo exacto, coordenadas solo en el cuerpo, 201 → id) y un solo envío en vuelo. DevTools: crear a los tres anchos y llegar a la página del bien |
| RF-2 | pytest: cada campo con su código, errores simultáneos, códigos ⊂ ERROR_CODES, el valor recibido nunca vuelve. vitest: fieldMessages total sobre los códigos del contrato (el desconocido → genérico), los valores se conservan. DevTools: mensaje junto a cada campo, resumen con foco, lector |
| RF-3 | vitest: locationState (elegir municipio → el punto es su centro; afinar con el mapa; cambiar el radio; sin municipio no hay punto; sin resultados; mapa caído) y assetFormState: **el alta se completa sin tocar el mapa** (con el mapa caído y sin ratón, el cuerpo lleva las coordenadas del centro del municipio y el formulario se envía). pytest: la fuga de RF-1. DevTools: afinar el punto solo con teclado, municipio sin resultados, teselas bloqueadas con el alta completada, contraste del punto y la zona, red (las coordenadas solo en el cuerpo del POST) |
| RF-4 | vitest: frame.ts (siempre 4:3, mínimo 400 × 300, dentro de la imagen, giro, `sourceRect` con orientación) y objectUrls. DevTools: «Usar esta foto» sin desplazar a 1280 × 800, dos columnas sin desplazar a 667 × 375, botón de elegir ≥ 44 px, teclado, cancelar y sustituir, una foto con orientación 6 se ve derecha, la vista previa coincide con la miniatura subida |
| RF-5 | vitest: renderFrame (blanco, 9 argumentos, JPEG 0,92, `type` incorrecto o nulo → cannotPrepare), outputSize (≤ 1600 × 1200, 4:3, ≥ 400) y photoPreparer (Worker o hilo principal, error y messageerror, rechazo → unreadable). DevTools: con la foto de 39,8 MP la petición lleva un JPEG de ≤ 1600 × 1200 sin «Exif»; sin tareas largas en Performance; un HEIC en Chrome muestra su mensaje sin hacer ninguna petición |
| RF-6 | pytest: test_metadata.py (010) más una prueba de API con un JPEG con GPS y orientación 6 que sale derecho y sin EXIF, XMP ni ICC; un WebP de entrada sale recodificado y sin metadatos |
| RF-7 | vitest: uploadQueue (orden, una a una, sin doble envío, aislamiento de fallos, desconocida sin reintento, portada = la primera que se sube) y assetPhotos (red o plazo durante la subida → desconocida). DevTools: tres fotos con la red cortada a mitad |
| RF-8 | pytest: batería hostil (HEIC, AVIF, TIFF Lab, TIFF de coma flotante, PNG de 16 bits, CMYK, GIF animado, truncado) sin ningún 500; fallo no clasificado → 400 `file_unprocessable`; MemoryError → 503; persistencia → 500; warning solo con el tipo. vitest: photoMessages, un mensaje por código. DevTools y curl: la undécima foto (dos pestañas) → 409 con su mensaje |
| RF-9 | vitest: writeClient y assetPhotos (red, 401, 429 con JSON y sin JSON → 10 s, 503, plazo) y los estados conservan lo escrito y la selección. DevTools: sin red; cookie de sesión borrada; 429 y 503 simulados con un `initScript` sobre `fetch` (anotados como simulados) |
| RF-10 | pytest: `photos` en `me/assets` (solo los propios, orden, ≤ 10, sin `storage_key`, ≤ 4 consultas con 5 y con 50 bienes); `photos_of_owned_assets` con un id ajeno pasado a propósito; matriz de la lectura privada (cada caso, 404 idéntico byte a byte, cabeceras); orden de bloqueo del borrado. vitest: ownAssets y ownAssetState. DevTools: desde Mis bienes, bien pausado, borrar la portada → la siguiente pasa a serlo, confirmación con teclado, cuenta de demostración |
| RF-11 | pytest: matriz de permisos; sin fotos → 409; activo → 204; un cuerpo con `status` se ignora; orden del SQL (bien FOR UPDATE, recuento y UPDATE); aparece en la lista pública. pytest de la marca `location_is_municipality_center` (centro → verdadero en pausa, otro punto → falso, activo → falso, bien ajeno ausente) en T4. vitest: publishAsset y el texto de la confirmación según la marca. DevTools: confirmación con el aviso y la frase del centro, publicar y verlo en el mapa |

Solo en el navegador, a 375 × 667, 1280 × 800 y 667 × 375: disposición, tamaños, foco, contraste, ausencia de desplazamiento y consola sin errores. No hay tests de clases CSS ni de tamaños.

## Mutaciones previstas
Cada una se hace sobre una copia, con el procedimiento de MEMORY.md.

| Id | Tarea | Cambio | Test que debe fallar |
|---|---|---|---|
| M1 | T1 | `_write_and_insert` pasa por la guarda de imagen | test_failures.py:32-177 (esperan 500) |
| M2 | T1 | Se quita la rama de MemoryError de la guarda de imagen | test nuevo de 503 |
| M3 | T1 | Se registra `str(error)` en vez del tipo | test del warning con el centinela |
| M4 | T1 | `_webp` conserva `exif` | test_metadata.py |
| M5 | T1 | (obligatoria a) `_owned_asset_id` deja de exigir OWNER al añadir fotos | test_permissions_api.py, casos de otro usuario |
| M6 | T2 | El propietario sale de `fields["owner"]` | test con `owner` en el cuerpo |
| M7 | T2 | Se quita `lock_owner_row` de `_insert` | test del orden del SQL |
| M8 | T2 | `>=` pasa a `>` en el tope | test 50 → 409 |
| M9 | T2 | Se acepta `fields["status"]` | test con `status: "active"` |
| M10 | T2 | `exact_location` en la respuesta o sin `@sensitive_variables()` | test de fuga y del reporter |
| M11 | T4 | La marca `location_is_municipality_center` se calcula sin filtrar por propietario o sin comparar el punto | test de la marca (centro → verdadero, otro punto → falso, bien ajeno ausente) |
| M12 | T3 | La vista no exige OWNER para publicar | tests de otro usuario (403 y 404) |
| M13 | T3 | Sin el recuento de fotos | test sin fotos → 409 |
| M14 | T3 | Sin `select_for_update` en publicar | test del orden del SQL |
| M15 | T3 | El borrado sin `lock_asset_row` | test del orden de bloqueo del borrado |
| M16 | T3 | El cuerpo de publicar se lee y aplica `status` | test del cuerpo ignorado |
| M17 | T4 | Se quita `Q(owner_id=user_id)` en assets/selectors.py:122 | tests del propietario con un bien pausado |
| M18 | T4 | Se quita la comparación de assets/selectors.py:129 | test del propietario → 200 |
| M19 | T4 | Sin el filtro `asset__owner_id` en `photos_of_owned_assets` | test del selector con un id ajeno |
| M20 | T4 | Sin `no-store` o sin `Vary: Cookie` en la lectura privada | test de cabeceras |
| M21 | T4 | Sin el filtro por bien en `owned_photo_key` | test de la foto de otro bien del mismo propietario |
| M22 | T4 | (obligatoria b) La lectura privada no exige OWNER | tests de otro usuario |
| M23 | T5 | Sin `limit_conn uploads_conn 2` | test_deploy_proxy |
| M24 | T6 | Sin la comprobación de `blob.type` | renderFrame.test |
| M25 | T6 | Sin el mínimo de 400 × 300 | frame.test |
| M26 | T6 | `FormData` con el nombre original | assetPhotos.test |
| M27 | T8 | Sin `revokeObjectURL` al sustituir o desmontar | objectUrls.test |
| M28 | T9 | El punto viaja en el estado de la navegación tras crear | test de la navegación del formulario |

## Medición de memoria
En T5 se añaden dos casos a `test_measurement.py`, que solo corren con `--run-measurement` y usan el mismo método del pico de RSS en un subproceso, con 3 rondas y la mediana:
- un JPEG de 1600 × 1200 con calidad 92 y recorte (0, 0, 1600, 1200);
- un JPEG de 5152 × 7728 (39,8 MP) con recorte (0, 0, 5152, 3864).

Se ejecutan en local y se anotan en validation.md: los dos picos, su cociente y la comparación con la regla de la 010 (640 MB por descodificación). No llevan umbral nuevo. La estimación es de decenas de MB frente a unos 400 MB, y no está verificada.

## Afirmaciones no verificadas
- MapLibre 6.14.0: con el foco en el lienzo, cada flecha desplaza el mapa (unos 100 px) y +/− cambian el zoom; el contenedor es enfocable con la etiqueta de `es.map.locale`.
- `createImageBitmap` con las opciones de redimensionado para la imagen de trabajo, y `OffscreenCanvas` 2D en un Worker, se comportan igual fuera de Chromium.
- Un JPEG codificado desde un lienzo no lleva EXIF (se comprueba en el navegador).
- PostGIS devuelve las coordenadas de geography con un error menor de 1e-9° (tolerancia de la marca del centro).
- nginx 1.30.9 cuenta cada flujo de HTTP/2 como una conexión en `limit_conn`.
- Vite 8.4.4 emite el Worker en dist/assets y nginx lo sirve como `text/javascript` (se comprueba con `npm run build` y en el navegador).
- El fixture de red bloquea una segunda conexión a la BD (MEMORY.md): por eso la carrera del tope se prueba por el orden del SQL y no con dos conexiones.
- El reporter de errores de Django no incluye el cuerpo JSON crudo (lo fija un test).
- `<dialog>.showModal()` atrapa el foco y lo devuelve en Chrome; se comprueba en el navegador.

## Skills que aplican
django-drf, sdd, frontend-design, web-design-guidelines.
