# Plan 023 — Ficha de un bien
Spec: specs/023-asset-detail/spec.md (aprobada)

## Resumen
Spec vertical, con backend y frontend, en once tareas:
- sin migraciones;
- sin dependencias nuevas, ni de Python ni de npm (sin librería de carrusel ni de gestos);
- sin cambios en `docker-compose.yml`, `.env.example`, `package.json`, los ajustes de Django ni la CI;
- ninguna respuesta existente cambia de forma.

El plan se apoya en nueve ideas:
- **Dos rutas públicas nuevas, de solo lectura y anónimas**, bajo el prefijo `public/` que ya usan la lista y los municipios:
  - `GET|HEAD /api/v1/public/assets/{asset_id}/`: la ficha;
  - `GET|HEAD /api/v1/public/assets/{asset_id}/photos/{photo_id}/{size}/`: el fichero WebP de una foto, con `size` igual a `large` o `thumb`.

  Las dos llevan `authentication_classes = []`, marcan la respuesta sin cookies (`mark_response_cookieless`, también en los errores) y no leen la sesión. El inexistente, el pausado, el de propietario desactivado, la foto inexistente y la foto de otro bien dan el mismo 404 a todos.
- **Visibilidad en un solo sitio por consulta.** La ficha sale de un selector de bienes con lista blanca de ocho campos. La visibilidad de las fotos es una sola condición en el selector de fotos (`_VISIBLE`). Sobre esa condición va la mutación obligatoria.
- **La foto se sirve desde el almacén con una `HttpResponse` de bytes**, no con `FileResponse`. `FileResponse` pondría `Content-Disposition: inline; filename="<storage_key>-large.webp"` (leído en `django/http/response.py`, `set_headers`) y filtraría la clave interna del fichero.
- **Caché y límites (D-6):**
  - la ficha lleva `public, max-age=60` y 60 peticiones por minuto y dirección;
  - las fotos llevan `public, max-age=300`, sin `immutable`, y 600 peticiones por minuto y dirección;
  - los dos límites usan un ámbito distinto y agrupan IPv6 por /64;
  - los errores llevan `no-store`, que ya pone `api_exception_handler`.
- **Contrato publicado en una sola tarea (T2)**, con las dos vistas. `openapi.json` y `schema.gen.ts` solo añaden dos rutas y dos componentes (`PublicAssetDetail` y `PublicAssetPhoto`). La foto anidada no puede llamarse `Photo`, que ya existe.
- **Comando de fotos de demostración.** Vive en `apps/photos` y es solo para development y test. Procesa las seis fotos en memoria antes de escribir nada, con el mismo procesado que una subida (identificar, recorte centrado 4:3 o 3:4 y `render_photo`). Guarda con un servicio público nuevo que no toca el contador horario. Es idempotente por bien.
- **La ficha es una ruta hija del mapa (D-1):**
  - la ruta es `/map/assets/<uuid>`;
  - `MapPage` sigue montada, pinta la ficha como hermana de su `<main>` y marca el `<main>` con `inert`;
  - la barra superior queda fuera y sigue activa;
  - para saber si se llegó desde el mapa, la entrada del historial lleva un estado `{ fromMap: true }`. Al cerrar se hace `back()` si lo lleva y `replace("/map")` si no;
  - el efecto de `AppShell` que lleva el foco a la zona al cambiar de dirección deja de actuar entre `/map` y `/map/assets/*`.
- **La tarjeta pasa a ser un enlace** (`AppLink` a `/map/assets/<id>`), con el contenido visible sin cambios. **Pulsar en el mapa** calcula la distancia geodésica a los bienes de la última respuesta: con un bien abre su ficha; con varios, el panel queda con esos bienes y muestra «Ver todos».
- **Carrusel sin librería (D-8):**
  - desplazamiento horizontal con `scroll-snap`;
  - la foto visible se lee de `scrollLeft / clientWidth`;
  - botones nativos con `aria-disabled` en los extremos, flechas con el foco dentro y `scrollTo` sin animación con movimiento reducido;
  - solo la foto visible y sus vecinas tienen `<img>`;
  - una foto que falla se sustituye por la imagen de la categoría.

## Archivos y responsabilidades
| Archivo | Crea/Modifica | Responsabilidad | RF |
|---|---|---|---|
| `backend/apps/assets/selectors.py` | Modifica (T1, T3) | `DETAIL_FIELDS` (ocho valores, sin `public_id`, ubicaciones, propietario, estado ni `id`) y `visible_asset_detail(*, public_id) -> dict \| None` (T1). `asset_ids_by_title(*, owner_email, titles) -> dict[str, int]` para el comando (T3) | RF-3, RF-6, RF-8, RF-14 |
| `backend/apps/assets/tests/test_detail_selector.py` | Crea (T1) | Visible, pausado, propietario desactivado, inexistente, claves exactas, una consulta y la cláusula `SELECT` sin columnas prohibidas | RF-3, RF-6, RF-8 |
| `backend/apps/photos/selectors.py` | Modifica (T1) | `_VISIBLE = Q(asset__status=AssetStatus.ACTIVE, asset__owner__is_active=True)`; `photos_of_visible_asset(*, asset_public_id) -> list[dict]` (`public_id`, `width`, `height`, en orden `created_at`, `id`); `visible_photo_key(*, asset_public_id, photo_public_id) -> str \| None` | RF-4, RF-7, RF-8 |
| `backend/apps/photos/tests/test_public_selectors.py` | Crea (T1) | Orden de subida, visibilidad, foto de otro bien y una consulta por llamada | RF-4, RF-7, RF-8 |
| `backend/apps/photos/rules.py` | Modifica (T2, T3) | `PHOTO_SIZES = ("large", "thumb")` y `parse_photo_size(value) -> str \| None` (T2); `whole_image_crop(oriented_size) -> CropBox`, el recorte centrado máximo 4:3 u horizontal o 3:4 vertical (T3) | RF-9, RF-14 |
| `backend/apps/photos/storage.py` | Modifica (T2) | `read_photo(storage, storage_key, size) -> bytes \| None`: `None` y un log sin ruta si el fichero no está | RF-7, RF-8 |
| `backend/apps/core/throttling.py` | Crea (T2) | `IpRateThrottle(SimpleRateThrottle)` con `get_cache_key` por `ip_bucket` (IPv6 por /64), el patrón de `MunicipalitySuggestionThrottle` | RF-10 |
| `backend/apps/core/tests/test_throttling.py` | Crea (T2) | La clave agrupa una /64 y no lleva la dirección cruda | RF-10 |
| `backend/apps/assets/serializers.py` | Modifica (T2) | `PublicAssetPhotoSerializer` (3 campos `read_only`) y `PublicAssetDetailSerializer` (8 campos `read_only` y `photos` con `max_length=10`) | RF-3, RF-6 |
| `backend/apps/assets/views.py` | Modifica (T2) | `PUBLIC_DETAIL_MAX_AGE = 60`, `PublicAssetDetailThrottle(IpRateThrottle)` (`60/min`, `public_asset_detail`) y `PublicAssetDetailView` | RF-6, RF-8, RF-9, RF-10 |
| `backend/apps/assets/urls.py` | Modifica (T2) | `path("public/assets/<str:asset_id>/", …, name="public-asset-detail")` | RF-6 |
| `backend/apps/photos/views.py` | Modifica (T2) | `PUBLIC_PHOTO_MAX_AGE = 300`, `PublicPhotoThrottle(IpRateThrottle)` (`600/min`, `public_photos`) y `PublicAssetPhotoView` (`limits_request_body = True`) | RF-7 a RF-10 |
| `backend/apps/photos/urls.py` | Modifica (T2) | `path("public/assets/<str:asset_id>/photos/<str:photo_id>/<str:size>/", …, name="public-asset-photo")` | RF-7 |
| `backend/apps/assets/tests/test_public_detail_api.py` | Crea (T2) | Tabla de permisos, lista blanca, orden de las fotos, 400, 404, 405, 429, caché, HEAD y número de consultas | RF-3, RF-4, RF-6, RF-8 a RF-10 |
| `backend/apps/assets/tests/test_public_detail_session.py` | Crea (T2) | Con sesión válida, caducada o mal formada, la misma respuesta; sin `Set-Cookie` y sin consultar `django_session` (copia del patrón de `test_public_list_session.py`) | RF-6 |
| `backend/apps/assets/tests/test_public_detail_contract.py` | Crea (T2) | Operación, parámetros, componente con exactamente 9 propiedades obligatorias, foto con 3 y `maxItems` igual a `MAX_PHOTOS_PER_ASSET` | RF-6 |
| `backend/apps/photos/tests/test_public_photo_api.py` | Crea (T2) | 200 de las dos versiones (bytes, tipo y caché), cabeceras sin la clave, 404 iguales (también para el propietario y con el fichero ausente), 400, 429, sesión y cookies | RF-7 a RF-10 |
| `backend/apps/photos/tests/test_contract.py` | Modifica (T2) | `test_the_walk_finds_the_photo_views` con cuatro vistas; contrato de la ruta pública (solo `get`, `image/webp` binario, `size` con `enum`) | RF-7 |
| `backend/openapi.json` | Modifica (T2) | Regenerado: solo añade | RF-6, RF-7 |
| `frontend/src/api/schema.gen.ts` | Modifica (T2) | Regenerado con `npm run api:gen` | RF-6, RF-7 |
| `backend/apps/assets/demo.py` | Modifica (T3) | `DEMO_PHOTOS`: título del bien y nombres exactos de sus ficheros, ordenados | RF-14 |
| `backend/apps/photos/services.py` | Modifica (T3) | `render_whole_photo(data) -> RenderedPhoto` (identifica, recorta con `whole_image_crop`, `check_crop` y `render_photo`, con `_guarded`); `add_photos_if_none(*, asset_id, rendered, now, storage) -> bool` (ficheros primero y después `atomic(durable=True)` con bloqueo, recuento e inserción; sin `count_upload`) | RF-14 |
| `backend/apps/photos/management/commands/add_demo_photos.py` | Crea (T3) | El comando: entorno, carpeta, ficheros, procesado de las seis fotos, búsqueda de los dos bienes y escritura | RF-14 |
| `backend/apps/photos/tests/test_demo_photos_command.py` | Crea (T3) | Entornos rechazados sin consultas, carpeta, ficheros que faltan o no son imágenes, éxito, orden, idempotencia, contador horario intacto y salida | RF-14 |
| `backend/apps/photos/tests/test_rules.py` y `backend/apps/assets/tests/test_selectors.py` | Modifica (T2, T3) | `parse_photo_size` y `whole_image_crop`; `asset_ids_by_title` | RF-9, RF-14 |
| `frontend/src/api/http.ts` y `http.test.ts` | Modifica (T4) | `readJsonOrUndefined(response)`: `undefined` sin JSON o con `SyntaxError`; el resto de errores se propaga | RF-13 |
| `frontend/src/api/assetDetail.ts` | Crea (T4) | `MAX_PHOTOS`, `assetDetailSchema` (Zod estricto), `fetchAssetDetail(assetId, signal) -> AssetDetailOutcome` (`loaded`, `notFound` o `failed` con su motivo), `credentials: "omit"` y plazo de 10 s | RF-3, RF-6, RF-13 |
| `frontend/src/api/assetDetail.test.ts` | Crea (T4) | Petición, validación estricta, clasificación y claves y `maxItems` frente a `openapi.json` | RF-3, RF-6, RF-13 |
| `frontend/src/app/route.ts` y `route.test.ts` | Modifica (T5) | Rutas `assetDetail` y `redirectToAssetDetail`, `assetIdOf(pathname)`, `assetPath(id)`, `redirectTarget(pathname)` (sustituye al mapa `REDIRECTS` de `main.tsx`) y `movesFocusToZone(previous, next)` | RF-11, RF-12 |
| `frontend/src/app/navigation.ts` y `navigation.test.ts` | Modifica (T5) | `navigate(path, state = null)`, `back()`, `getState()`, `MAP_ENTRY_STATE` y `closeDetailAction(state): "back" \| "toMap"` | RF-12 |
| `frontend/src/main.tsx` | Modifica (T5) | Usa `redirectTarget` | RF-11 |
| `frontend/src/app/AppShell.tsx` | Modifica (T5, T6) | Foco a la zona solo si `movesFocusToZone` (T5); `detailId`, `openAsset` y `closeAsset` hacia `MapPage` (T6) | RF-11, RF-12 |
| `frontend/src/detail/detailState.ts` y `detailState.test.ts` | Crea (T6) | `detailView(outcome)`, `detailStatusText(view)` y `closeFocusTarget(openerId, cardExists)` | RF-12, RF-13 |
| `frontend/src/detail/AssetDetailView.tsx` y `AssetDetailView.test.ts` | Crea (T6, T7) | Solo marcado de la ficha en sus estados (`react-dom/server` en el test) | RF-3, RF-5, RF-11, RF-13 |
| `frontend/src/detail/AssetDetail.tsx` | Crea (T6) | Petición por id e intento con cancelación, foco al abrir, Escape y «Reintentar» | RF-11 a RF-13 |
| `frontend/src/pages/MapPage.tsx` | Modifica (T6, T8) | Ficha hermana del `<main inert>`, control que la abrió y foco al cerrar (T6); selección, pulsación en el mapa y despliegue del panel (T8) | RF-1, RF-2, RF-11, RF-12 |
| `frontend/src/panel/AssetCard.tsx` y `AssetCard.test.ts` | Modifica (T6) | La tarjeta es un `AppLink` a `/map/assets/<id>` con `onOpen(id)`; el contenido no cambia | RF-1 |
| `frontend/src/panel/ResultsPanel.tsx` y `ResultsPanel.test.ts` | Modifica (T6, T8) | `onOpenAsset` y `data-panel-header` en la cabecera (T6); estado `selection` y «Ver todos» (T8) | RF-1, RF-2, RF-12 |
| `frontend/src/detail/carousel.ts` y `carousel.test.ts` | Crea (T7) | `visibleSlide`, `stepSlide`, `slidesToLoad`, `positionText` y `photoAlt` | RF-4 |
| `frontend/src/detail/photoSources.ts` y `photoSources.test.ts` | Crea (T7) | `photoUrl(assetId, photoId, size)` y `photoSources(assetId, photo) -> { src, srcSet }` | RF-4, RNF de rendimiento |
| `frontend/src/detail/PhotoCarousel.tsx` y `PhotoCarousel.test.ts` | Crea (T7) | Carrusel según el patrón de las prácticas de autoría de ARIA y la sustitución de una foto que falla | RF-4, RF-5 |
| `frontend/src/map/hitTest.ts` y `hitTest.test.ts` | Crea (T8) | `assetsAtPoint(point, assets) -> string[]` por distancia geodésica | RF-2 |
| `frontend/src/state/viewState.ts` y `viewState.test.ts` (y `zone.test.ts`) | Modifica (T8) | Entrada `selection`, estado `{ kind: "selection"; cards }`, `pruneSelection(selection, list)` y `loadedAssets(request)` | RF-2 |
| `frontend/src/panel/header.ts` y `header.test.ts` | Modifica (T8) | Texto del estado `selection` | RF-2 |
| `frontend/src/state/foldState.ts` y `foldState.test.ts` | Modifica (T8) | Acción `openPanel`, que despliega sin alternar | RF-2 |
| `frontend/src/map/MapView.tsx` | Modifica (T8) | Prop `onMapClick(point)`, leída con una *ref* para no recrear el mapa | RF-2 |
| `frontend/src/legal/demoPhotoCredits.json` | Crea (T9) | Seis entradas: `file`, `author`, `page` y `license: "Pexels License"` | RF-15 |
| `frontend/src/legal/demoPhotoCredits.test.ts` | Crea (T9) | Forma, unicidad y los mismos nombres de fichero que `DEMO_PHOTOS` (lee `backend/apps/assets/demo.py?raw`) | RF-15 |
| `frontend/src/legal/PhotoCredits.tsx`, `frontend/src/pages/LegalPage.tsx` y `LegalPages.test.ts` | Modifica (T9) | Créditos en grupos (presentación y lista); la portada y después la demostración | RF-15 |
| `frontend/src/i18n/es.ts` | Modifica (T6 a T9) | `detail.*` (T6, T7), `panel.selectionOne`, `panel.selectionMany` y `panel.showAll` (T8), `legal.credits.demoIntro` (T9) | RF-1 a RF-15 |
| `docs/architecture.md` y `specs/023-asset-detail/validation.md` | Modifica y crea (T10) | Árboles, rutas públicas, ficha y validación | Todos |

Fuera de la tabla y quizá necesarios (si una tarea necesita otro fichero, se para y se avisa):
- `frontend/src/testing/webp.ts` (?): solo si hace falta leer los bloques de un WebP en el test de punta a punta.

No se tocan:
- `apps/users/*`, `apps/places/*` ni `config/*`;
- `PrivacyPage.tsx` ni `es.privacy` (D-9);
- `src/assets/landing/*` ni `photos.test.ts`;
- `create_demo_assets.py`, `docker-compose.yml` ni la CI.

## Modelo de datos y migraciones
- **Sin migración.** Comprobado en `apps/assets/models.py` y `apps/photos/models.py`:
  - el bien ya tiene título, descripción, categoría, precio, moneda, unidad, radio, estado y propietario;
  - la foto ya tiene `public_id`, `asset`, `storage_key`, `width`, `height` y `created_at`;
  - el orden de subida sale de `created_at` y, a igualdad, de `id`.
- No hay `makemigrations` ni `migrate`. `config/tests/test_migrations.py` debe seguir sin cambios pendientes.
- Módulos nuevos que importa código ya cargado: `apps/core/throttling.py`, que importan `assets/views.py` y `photos/views.py`. `runserver` se reinicia solo al editar esas vistas. El comando nuevo se descubre al ejecutarlo.

## Contrato de API
**`GET|HEAD /api/v1/public/assets/{asset_id}/`** (nueva; `operationId` `getPublicAssetDetail`, etiqueta `public`, `security` `[{}]`).

- Permisos:

  | Quién | Bien activo de propietario activo | Pausado, inexistente o de propietario desactivado |
  |---|---|---|
  | Anónimo | 200 | 404 |
  | Usuario con sesión | 200, la misma respuesta (la sesión no se lee) | 404 |
  | Propietario con sesión | 200, la misma | 404, el mismo (D-4) |

- Cuerpo de la petición: ninguno. Los parámetros de la consulta se ignoran.
- Orden de las comprobaciones:
  1. límite (429; la petición mal formada también cuenta, porque el límite va en `initial`);
  2. método (405, `Allow: GET, HEAD`);
  3. forma de `asset_id` (400, sin consultas);
  4. selector (404 o 200).
- **200**, con este cuerpo:

  ```json
  {"title", "category_slug", "category_name", "description", "price", "currency", "price_unit", "privacy_radius",
   "photos": [{"public_id", "width", "height"}]}
  ```

  - `price` es texto con dos decimales.
  - `photos` va en orden de subida, con 10 como máximo (`maxItems: 10`).
  - No lleva el id del bien, ubicaciones, propietario, estado ni fechas.
  - Cabeceras: `Cache-Control: public, max-age=60` y `Vary: Accept-Encoding`. Ninguna `Set-Cookie` ni `Vary: Cookie`.
- **400** `{"code": "invalid_parameters", "params": {"asset_id": "asset_id_invalid"}}`, con `no-store`. Solo se admite la forma canónica (UUID en minúsculas con guiones, `parse_public_id`).
- **404** `{"code": "not_found"}`, con `no-store`. Es idéntico en cuerpo y cabeceras para los cuatro casos de RF-8 y para todas las personas.
- **405** `{"code": "method_not_allowed"}` y **429** `{"code": "throttled", "retry_after": n}` con `Retry-After`, los dos con `no-store`.

**`GET|HEAD /api/v1/public/assets/{asset_id}/photos/{photo_id}/{size}/`** (nueva; `operationId` `getPublicAssetPhoto`, etiqueta `public`, `security` `[{}]`).

- Permisos: los mismos que la ficha. Además, la foto de otro bien pedida con este `asset_id` da 404.
- `size`: `large` (hasta 1600 × 1200) o `thumb` (400 × 300), publicado con `enum`. El tamaño llega como texto y lo valida la vista. Un conversor con expresión regular daría 404 y no el 400 de RF-9.
- Orden de las comprobaciones:
  1. límite (429);
  2. método (405);
  3. `asset_id`, `photo_id` y `size`, en ese orden (400, sin consultas);
  4. selector (404);
  5. fichero (404 si falta en el disco, con un log sin ruta);
  6. 200.
- **200**: los bytes guardados, tal cual. Cabeceras:
  - `Content-Type: image/webp`, `Content-Length` y `Cache-Control: public, max-age=300`, sin `immutable`;
  - `X-Content-Type-Options: nosniff`, que ya pone `SecurityMiddleware`;
  - sin `Content-Disposition`, `ETag`, `Last-Modified` ni `Set-Cookie`;
  - ninguna cabecera contiene `storage_key`.
- **400** `{"code": "invalid_parameters", "params": {"<asset_id|photo_id|size>": "<campo>_invalid"}}`, con `no-store`.
- **404**, **405** y **429**: como en la ficha.
- Qué pide la pantalla: el carrusel pinta `src` con la versión grande y `srcset="…/thumb/ 400w, …/large/ {width}w"`. Si `width` es 400 o menos, solo lleva la grande, para no repetir descriptor. Lleva `sizes="(min-width: 640px) min(50vw, 32rem), calc(100vw - 2rem)"`.
  - El navegador pide la más pequeña que cubre el ancho por la densidad.
  - A 375 px con densidad 1 pide la miniatura; con densidad 2 o 3, la grande.
  - Cada foto pide una sola versión, salvo que cambie el ancho.
- Ninguna otra ruta ni componente cambia. El diff de `openapi.json` solo añade las dos rutas, `PublicAssetDetail` y `PublicAssetPhoto`.

Regeneración del contrato (el generador no abre la base de datos; el responsable aprobó `docker compose exec backend` para esto):
```
docker compose exec -u "$(id -u)" backend python manage.py spectacular --format openapi-json --file openapi.json --validate --fail-on-warn --lang en
```
Desfase, como la CI:
```
docker compose exec backend sh -c "python manage.py spectacular --format openapi-json --file /tmp/openapi.json --validate --fail-on-warn --lang en && diff /tmp/openapi.json openapi.json"
```
Después, en `frontend/`: `npm run api:gen` y `npm run api:check`.

**Comando** (no es API, pero es una entrada): `python manage.py add_demo_photos <carpeta>`. Termina con `CommandError` y estos mensajes fijos, sin escribir nada:

| Caso | Mensaje |
|---|---|
| Entorno no permitido (primera sentencia, sin BD) | «El comando de fotos de demostración solo se ejecuta en development o test.» |
| La carpeta no existe | «La carpeta de fotos no existe.» |
| Falta un fichero | «Falta la foto {nombre}.» |
| Un fichero no es una foto válida o pesa más de 15 MiB | «La foto {nombre} no es válida.» |
| No están los bienes de demostración | «No existen los bienes de demostración; ejecuta antes create_demo_assets.» |

`{nombre}` sale de `DEMO_PHOTOS`, nunca del disco. Con éxito escribe una línea por bien:
- «Piscina con zona de césped: tenía 0 fotos; se han añadido 4.»;
- «Barbacoa de obra con mesa: tenía 2 fotos; no se ha tocado.».

Ejecución en desarrollo: el servicio solo monta `./backend` y `photos-data`, así que la carpeta de fotos (fuera del repositorio) se copia al directorio temporal del contenedor y se ejecuta con `exec`; el responsable aprobó las dos órdenes el 10-12-2026:
```
docker compose cp <carpeta de fotos> backend:/tmp/fotos-demo
docker compose exec backend python manage.py add_demo_photos /tmp/fotos-demo
```
Escribe en la BD de desarrollo y en el volumen de fotos. Solo lo ejecuta la sesión principal, nunca un implementer (ver «Riesgos»).

## Lógica
**Backend.**
- `visible_asset_detail(*, public_id)`:
  - consulta `Asset.objects.filter(public_id=public_id, status=AssetStatus.ACTIVE, owner__is_active=True).values(*DETAIL_FIELDS).first()`;
  - es una consulta;
  - `DETAIL_FIELDS = ("title", "category__slug", "category__name", "description", "price", "currency", "price_unit", "privacy_radius")`.
- `photos_of_visible_asset(*, asset_public_id)`: `Photo.objects.filter(_VISIBLE, asset__public_id=asset_public_id).order_by("created_at", "id").values("public_id", "width", "height")`. Repite la visibilidad aunque la vista ya la comprobó, como defensa en profundidad.
- `visible_photo_key(*, asset_public_id, photo_public_id)`: `Photo.objects.filter(_VISIBLE, public_id=photo_public_id, asset__public_id=asset_public_id).values_list("storage_key", flat=True).first()`.
- `_VISIBLE` es la única definición de la visibilidad en `photos`. Usa `AssetStatus` (importarlo está permitido por `test_architecture.py`) y no importa `Asset`.
- `PublicAssetDetailView` (`APIView`):
  - atributos: `authentication_classes = []`, `permission_classes = [AllowAny]`, `throttle_classes = [PublicAssetDetailThrottle]` y `http_method_names = ["get", "head"]`;
  - `get` sigue estos pasos:
    1. `parse_public_id(asset_id)`; si es `None`, `ApiError("invalid_parameters", {"asset_id": "asset_id_invalid"})`;
    2. `visible_asset_detail`; si devuelve `None`, `NotFound()`;
    3. `photos_of_visible_asset`;
    4. `Response(PublicAssetDetailSerializer({**row, "photos": photos}).data)`;
    5. `patch_cache_control(public=True, max_age=60)` y `patch_vary_headers(("Accept-Encoding",))`;
  - `finalize_response` llama a `mark_response_cookieless`, como la lista.
- `PublicAssetPhotoView` (`APIView`):
  - los mismos atributos de autenticación y método, `throttle_classes = [PublicPhotoThrottle]` y `limits_request_body = True`. Lo exige `test_every_photo_view_limits_the_request_body`, y en un GET solo rechaza un cuerpo excesivo o troceado;
  - `get` sigue estos pasos:
    1. valida los dos ids y el tamaño, que dan 400 sin consultas;
    2. `visible_photo_key`; si es `None`, 404;
    3. `read_photo(photo_storage(), key, size)`; si es `None`, 404;
    4. `HttpResponse(data, content_type="image/webp")` con `patch_cache_control(public=True, max_age=300)`;
  - `finalize_response` llama a `mark_response_cookieless`.
- `read_photo` abre el nombre de `file_names(key)` según el tamaño. Ante `FileNotFoundError` registra solo el tipo del error y devuelve `None`.
- `IpRateThrottle.get_cache_key` devuelve `cache_format % {"scope": self.scope, "ident": ip_bucket(self.get_ident(request))}`. La tasa va en la clase, como en las demás, porque `THROTTLE_RATES` se lee al importar.
- `whole_image_crop((w, h))`:
  - si `w >= h`, busca el mayor 4:3 centrado: `ch = min(h, w * 3 // 4)` y `cw = ch * 4 // 3`;
  - si no, el mayor 3:4 centrado: `cw = min(w, h * 3 // 4)` y `ch = cw * 4 // 3`;
  - el resultado pasa `check_crop` (tolerancia de un píxel).
- `render_whole_photo(data)`: `identify` → `whole_image_crop(oriented_size)` → `check_crop` → `render_photo`, cada paso dentro de `_guarded`. No usa `DecodeSlots`, porque es un proceso de consola.
- `add_photos_if_none(*, asset_id, rendered, now, storage)`:
  1. escribe los dos ficheros de cada foto con claves nuevas;
  2. en `atomic(durable=True)` bloquea el bien (`lock_asset_row`);
  3. si ya tiene fotos, devuelve `False` y descarta los ficheros;
  4. si no, inserta las filas con `created_at = now + i` microsegundos, en el orden recibido;
  5. si falla la confirmación, los ficheros se conservan, como en la 010.

  No llama a `count_upload`.
- Comando `add_demo_photos`:
  1. comprueba el entorno, como primera sentencia;
  2. comprueba la carpeta;
  3. lee los seis ficheros, con su tamaño comprobado antes de leer;
  4. pasa `render_whole_photo` a las seis, todo en memoria;
  5. busca los bienes con `asset_ids_by_title(owner_email=DEMO_EMAIL, titles=…)`;
  6. para cada bien, cuenta sus fotos (`photo_count`), las escribe si no tiene y escribe la línea de salida.

  La hora entra por un método `current_time`, como en `create_demo_assets`.
- `DEMO_PHOTOS = (("Piscina con zona de césped", ("piscina-1.jpg", "piscina-2.jpg", "piscina-3.jpg", "piscina-4.jpg")), ("Barbacoa de obra con mesa", ("barbacoa-2.jpg", "barbacoa-3.jpg")))`. Las extensiones están por confirmar (ver «Afirmaciones no verificadas»).

**Frontend.**
- `assetDetailSchema = z.strictObject({...})`:
  - reutiliza `publicAssetSchema.shape` para `title`, `category_slug`, `category_name`, `price`, `currency`, `price_unit` y `privacy_radius`;
  - `description: z.string().max(4000).refine(trim no vacío)`;
  - `photos: z.array(z.strictObject({ public_id: z.uuidv4(), width: z.number().int().min(1).max(10000), height: … })).max(MAX_PHOTOS).refine(ids únicos)`;
  - `parseAssetDetail` comprueba en compilación (`satisfies`) que cabe en el tipo generado.
- `fetchAssetDetail(assetId, signal)` pide `/api/v1/public/assets/${encodeURIComponent(assetId)}/` con `credentials: "omit"`, sin cabeceras ni cuerpo y con `runWithTimeout` de 10 s. Resultado:

  | Respuesta | Resultado |
  |---|---|
  | 200 válido | `loaded` |
  | 404 | `notFound`, sin leer el cuerpo |
  | 429 | `failed throttled` |
  | Otro estado (también 400) | `failed server` |
  | Sin JSON, JSON roto o forma distinta | `failed invalid` |
  | `TypeError` de `fetch` o del cuerpo | `failed network` |
  | Plazo vencido | `failed timeout` |

  El `AbortError` de quien llama sale tal cual.
- `route.ts`:
  - `/map/assets/<segmento>` → `assetDetail` para cualquier segmento no vacío, sea UUID o no; con barra final → `redirectToAssetDetail`; cualquier otra cosa bajo `/map/` (también `/map/assets/` y más de un segmento) → `notFound`;
  - `isAssetId(id)` es cierto solo para un UUID v4 canónico (minúsculas con guiones); la ficha de un id que no lo es dice «no disponible» sin hacer la petición y sin «Reintentar»;
  - `movesFocusToZone(prev, next)` es falso si las dos direcciones son del mapa (`map` o `assetDetail`).
- `navigation.ts`:
  - `navigate(path, state = null)` pasa el estado a `pushState`;
  - `getState()` lee `history.state`;
  - `closeDetailAction(state)` devuelve `"back"` si `state` es `{ fromMap: true }` y `"toMap"` en cualquier otro caso. Al cerrar, `back()` o `replace("/map")`.
- `detailState.ts`:
  - `detailView`: `loading` | `loaded` | `notFound` | `error(failure)`;
  - `detailStatusText` da el texto de la región de estado;
  - `closeFocusTarget(openerId, cardExists)` devuelve `card` si hay control que la abrió y sigue en el panel; si no, `header`.
- `carousel.ts`:
  - `visibleSlide(scrollLeft, width, count)` redondea y limita a [0, count − 1];
  - `stepSlide(index, count, key)`: `ArrowLeft` y `ArrowRight` dentro de los límites, sin dar la vuelta;
  - `slidesToLoad(loaded, visible, count)` es la unión con la visible, la anterior y la siguiente;
  - `positionText(n, m)` devuelve «Foto n de m»;
  - `photoAlt(n, m, title)` devuelve «Foto n de m: título».
- `hitTest.ts`: `assetsAtPoint(point, assets)` devuelve los `public_id`, en el orden de la respuesta, de los bienes con `haversineMeters(point, asset) <= privacy_radius`.
- `viewState.ts`:
  - `selection: readonly string[] | null` en la entrada;
  - con selección y respuesta cargada (o la anterior durante la carga), `{ kind: "selection", cards }` con los bienes de la respuesta cuyo id está en la selección, en el orden de la respuesta;
  - `pruneSelection(selection, list)` deja solo los ids presentes; con ninguno, `null`. Se aplica cada vez que llega una respuesta `loaded`.
- `foldReducer`: la acción `openPanel` devuelve `{ ...state, panelFolded: false }`.
- `MapPage`:
  - `openerRef` guarda el `public_id` de la tarjeta pulsada, o `null` si se abrió desde un círculo;
  - al pasar `detailId` de un valor a `null`, `closeFocusTarget` lleva el foco a `[data-results-panel] a[href="/map/assets/<id>"]` o a `[data-panel-header]`; si el panel no existe (estilo fallido), a la zona;
  - `handleMapClick`: `assetsAtPoint` sobre los bienes cargados; con 0 no hace nada; con 1 abre la ficha; con 2 o más fija la selección y despliega el panel si estaba plegado.

## Interfaz
**Ficha (`/map/assets/<id>`).**
- `MapPage` devuelve `<><main inert={detailOpen} …>…</main>{detailOpen && <AssetDetail …/>}</>`. El `<main>` incluye la barra de filtros, el mapa, los círculos de plegado y el panel. La barra superior y el aviso de salida quedan fuera.
- Contenedor de la ficha:
  - `<section aria-label="Ficha del bien" tabIndex={-1} className="absolute inset-0 z-[18] overflow-y-auto bg-sky outline-none!">`;
  - apilamiento: por encima del panel (`z-10`), los círculos (`11`) y la lista de municipios (`z-[15]`), y por debajo del aviso (`20`) y del menú de la cuenta (`z-30`);
  - es opaca: no pinta nada sobre el mapa sin fondo.
- Cabecera fija: `div.sticky.top-0.z-10.flex.justify-end.bg-sky p-2` con `<button type="button" aria-label="Cerrar la ficha" className="btn btn-secondary size-11 px-0">` y un aspa SVG con `aria-hidden`.
- Cuerpo: `div.mx-auto.max-w-5xl.px-4.pb-6`, que contiene:
  - una región `role="status" aria-live="polite"`, siempre montada;
  - `h2` con el título (`<bdi>`, `wrap-anywhere`);
  - `div.grid.gap-6.min-[640px]:grid-cols-2`. A la izquierda, el carrusel o la imagen de la categoría. A la derecha, este orden:
    1. categoría (imagen de 48 px con `alt=""` y nombre);
    2. precio con `formatPrice` (importe, espacio duro, barra y unidad, como la tarjeta);
    3. aviso «Zona aproximada de unos {radius}. La ubicación exacta no se publica.»;
    4. descripción en `<p className="whitespace-pre-wrap wrap-anywhere">`.
- Estados:

  | Estado | Región de estado | Contenido |
  |---|---|---|
  | Cargando | «Cargando el bien…» | Sin título ni columnas |
  | No disponible (404) | «Este bien no está disponible.» | `<button className="btn btn-primary">Volver al mapa</button>`, que cierra |
  | Error | El mensaje de su causa | `<button className="btn btn-primary">Reintentar</button>`, que vuelve a pedir y lleva el foco a la región |
  | Cargada | Vacía | Título y columnas |

  Mensajes de error (`es.detail.errors`):
  - `network`: «No hay conexión. Comprueba tu red y vuelve a intentarlo.»;
  - `timeout`: «El servidor tarda demasiado en responder.»;
  - `server`: «Ha habido un problema en el servidor.»;
  - `throttled`: «Demasiadas peticiones seguidas. Espera un momento y vuelve a intentarlo.»;
  - `invalid`: «No se ha podido leer el bien.»;
  - `unexpected`: «Ha ocurrido un error inesperado. Vuelve a intentarlo.».

  Ninguno lleva datos técnicos, y el mapa y la lista siguen montados debajo.
- Foco:
  - al abrir, a la `section` (efecto por `assetId`);
  - Escape en la `section` cierra;
  - Atrás del navegador cierra por `popstate`;
  - al cerrar, al enlace de la tarjeta o a la cabecera del panel.
- Sin fotos (RF-5): la caja 4:3 (`aspect-[4/3] bg-white rounded-surface`) con la imagen de la categoría centrada a su tamaño (`object-scale-down`, `alt=""` y el `onError` y `onLoad` de `AssetCard`). No queda hueco ni icono roto.
- Medidas que se comprueban en el navegador:
  - a 375 × 667, una columna sin desplazamiento horizontal, con título de 100 caracteres y una palabra de 100 caracteres;
  - a 667 × 375 (319 px bajo la barra), dos columnas con desplazamiento vertical y el cierre siempre visible;
  - a 1280 × 800, dos columnas de unos 480 px.

**Carrusel (RF-4).**
- Contenedor: `<div role="region" aria-roledescription="carrusel" aria-label="Fotos del bien" onKeyDown>`. El nombre no repite la palabra.
- Desplazamiento: `<div id="asset-photos" tabIndex={-1} className="flex snap-x snap-mandatory overflow-x-auto overscroll-x-contain [scrollbar-width:none] motion-reduce:scroll-auto">`.
- Cada foto: `<div role="group" aria-roledescription="diapositiva" aria-label="{n} de {m}" className="aspect-[4/3] w-full shrink-0 snap-center bg-white">`.
- `<img src srcSet sizes width height alt="Foto n de m: título" className="size-full object-contain">`, solo si está en `slidesToLoad`. El resto queda como caja vacía.
- Con dos fotos o más, una fila bajo la foto: `[anterior] <p aria-live="polite" aria-atomic="true">Foto n de m</p> [siguiente]`.
  - Los botones son nativos: `<button type="button" aria-label="Foto anterior|Foto siguiente" aria-controls="asset-photos" aria-disabled={extremo || undefined} className="btn btn-secondary size-11 px-0">`. En el extremo el clic no hace nada, y el botón no pierde el foco ni sale del orden de tabulación.
  - El indicador visible es la región de anuncio, para no leerlo dos veces.
- Con una foto: la misma región y la diapositiva «1 de 1», sin botones ni indicador.
- Flechas izquierda y derecha con el foco dentro (en un botón o en el desplazamiento): `stepSlide` y `preventDefault`. Es una extensión nuestra del patrón y lo dice un comentario.
- Deslizar: nativo, por el ajuste de desplazamiento.
- Cambio de foto: `scrollTo({ left: i * clientWidth, behavior })`. `behavior` es `"instant"` si `matchMedia("(prefers-reduced-motion: reduce)")` y `"smooth"` si no. La foto visible se lee en el evento `scroll`, con `requestAnimationFrame`.
- Una foto que falla (`onError`) pasa a un conjunto de fallidas y se pinta la imagen de la categoría en su diapositiva, con `alt=""` y un `<span className="sr-only">Foto n de m no disponible</span>`. El resto sigue.
- Sin colores nuevos: `btn-secondary`, `ink`, `muted`, `sky` y blanco ya existen.

**Panel y mapa.**
- Tarjeta (RF-1):
  - `<li><AppLink to="/map/assets/<id>" onNavigate={() => onOpen(id)} className="flex min-h-11 gap-3 py-3 rounded-2xl focus-visible:outline-offset-[-2px] hover:bg-ink/4">…</AppLink></li>`;
  - el contenido visible es el de hoy;
  - el nombre accesible es su texto (título, categoría, zona y precio);
  - el anillo va hacia dentro, porque la lista recorta por arriba.
- Selección (RF-2):
  - la cabecera dice «1 bien en este punto» o «{count} bienes en este punto»;
  - debajo, `<button className="btn btn-primary mt-3">Ver todos</button>`, que deshace la selección y lleva el foco a la cabecera;
  - la lista pinta las tarjetas de la selección.
- Los círculos siguen sin foco ni cambio de cursor. Pulsar fuera de todo círculo no hace nada.
- El clic sencillo sobre el mapa se atiende 350 ms después y un segundo clic dentro de ese plazo lo anula: el doble clic solo acerca, porque MapLibre emite un `click` por cada pulsación antes del `dblclick`.

## Decisiones
| Decisión | Opciones | Elegida | Qué evita | Coste |
|---|---|---|---|---|
| D-P1 Rutas públicas de la API | a) `public/assets/<id>/` y `public/assets/<id>/photos/<photo_id>/<size>/`; b) GET en `assets/<id>/photos/<photo_id>/`, la ruta del borrado del propietario; c) `public/photos/<photo_id>/` sin el bien | a | b: una vista con dos regímenes, uno que lee la sesión y lleva CSRF y otro anónimo. Además rompe la guarda CSRF y la tabla de permisos de la 010. c: RF-7 exige el bien en la petición. `me/assets/` no choca con ninguna | Un nivel más en la ruta de la foto |
| D-P2 Tamaño de la foto | a) segmento `<str:size>` validado en la vista; b) conversor `large\|thumb`; c) `?size=` | a | b: un tamaño desconocido daría 404 y no el 400 de RF-9. c: algunas cachés tratan peor la consulta y abre parámetros repetidos | El enum se declara a mano en `OpenApiParameter` |
| D-P3 Dónde viven las vistas | a) ficha en `assets` (importa selectores de `photos`) y foto en `photos`; b) las dos en `photos`; c) app nueva | a | b: la ficha es del bien. c: una app para dos vistas | `assets.views` depende de `photos.selectors` y `photos.rules` (`parse_public_id`). No hay ciclo de módulos |
| D-P4 Respuesta del fichero | a) `HttpResponse` con los bytes leídos; b) `FileResponse` con `filename` neutro; c) `FileResponse` por defecto | a | c: filtra `storage_key` en `Content-Disposition`. b: añade una cabecera que no hace falta | La foto entera en memoria (cientos de KB) y sin `sendfile`. En la 011 se sirve desde el proxy o R2 |
| D-P5 Validación condicional | a) sin `ETag`; b) `ETag` derivado del id público y 304 | a | b: más código y un test por algo que la caché de 300 s ya cubre | Tras 5 min se vuelve a descargar |
| D-P6 Límites (D-6) | a) ficha 60/min y fotos 600/min por dirección, ámbitos separados; b) fotos 300/min; c) `AnonRateThrottle`, como la lista | a | La ficha va a la tasa de la lista: una persona abre como mucho una ficha cada pocos segundos, y 60 deja margen a varias tras la misma IP. Las fotos son 10 por ficha (una versión por foto gracias a `srcset`), así que 60 × 10 = 600 y el límite de las fotos nunca salta antes que el de la ficha. Volver a una ficha no cuenta (caché de 300 s). b: con un cambio de ancho que pida la otra versión (20 por ficha) saltaría tras 15 fichas. c: no agrupa IPv6 por /64 | Una IP puede bajar unas 600 fotos por minuto. El ancho de banda se frena en el proxy o la CDN de la 011. `LocMemCache` por proceso (skill django-drf). Una petición mal formada también cuenta |
| D-P7 Clave del límite por dirección | a) base `IpRateThrottle` en `apps/core/throttling.py` para las dos clases nuevas; b) copiar `get_cache_key` (tercera y cuarta copia) | a | b: cuatro copias de la misma clave | `MunicipalitySuggestionThrottle` y `RegistrationThrottle` siguen con su copia (deuda anotada, fuera de alcance) |
| D-P8 Tope del cuerpo en la vista pública de fotos | a) `limits_request_body = True`; b) `False` y cambiar el test | a | b: rompe la regla de la 010 «toda vista de fotos limita el cuerpo» | Un GET con cuerpo excesivo o troceado da 413 |
| D-P9 Ficheros del comando | a) nombres exactos en `DEMO_PHOTOS`; b) `piscina-*` y `barbacoa-*` por prefijo | a | b: cogería la séptima foto descartada (`barbacoa-1`) si sigue en la carpeta | Cambiar de foto exige tocar `demo.py` y los créditos |
| D-P10 Procesado del comando | a) recorte centrado máximo 4:3 o 3:4, `render_photo` y servicio público sin ventana horaria, todo procesado antes de escribir; b) `upload_photo` con un formulario falso; c) guardar el JPEG redimensionado | a | b: cuenta en la ventana del propietario (30 por hora) y exige sesión. c: no es «el mismo procesado» | Se pierden los bordes que no caben en 4:3. Si falla el disco a mitad, puede quedar un bien con fotos y otro sin ellas, y se completa al repetir |
| D-P11 Saber si se llegó desde el mapa | a) `history.state = { fromMap: true }` al abrir desde el mapa; b) bandera en memoria; c) `document.referrer` o `history.length` | a | b: se pierde al recargar y con Adelante, y cerrar duplicaría `/map`. c: no es fiable | `HistoryLike` y su doble de test ganan `state` y `back()` |
| D-P12 Cerrar tras entrar por enlace | a) `replace("/map")`; b) `navigate("/map")` | a | b: Atrás volvería a la ficha cerrada | La entrada del enlace desaparece del historial |
| D-P13 Tarjeta como control | a) enlace (`AppLink`); b) `<button>` con `span` | a | b: un botón no puede llevar `<p>`, y sin dirección no se abre en otra pestaña ni se comparte (HU-5) | `AssetCard` y `ResultsPanel` reciben `onOpen` y `onOpenAsset`. El test «no es interactiva» cambia de sentido |
| D-P14 Pulsar en el mapa | a) distancia geodésica sobre los bienes de la respuesta; b) `queryRenderedFeatures` sobre `circles-fill` | a | b: depende del pintado, los círculos no llevan ids (están deduplicados) y no se prueba sin navegador | El polígono de 64 lados se aparta del círculo unos 2 m en 2 km |
| D-P15 Alcance de la selección | a) bienes de la última respuesta (literal de RF-2), en un estado nuevo `selection`; b) solo las tarjetas visibles | a | b: un círculo pulsado que queda fuera de la zona visible tras mover desharía la selección sin que se pidiera | Con la selección puede salir un bien cuyo círculo ya no se ve |
| D-P16 Mecanismo del carrusel | a) `scroll-snap` y `scrollLeft / clientWidth`; b) `IntersectionObserver`; c) `transform` y gestos en JS | a | c: reimplementar el deslizamiento y la inercia. b: más piezas para lo mismo | Si se arrastra más de la mitad y se vuelve, el indicador puede cambiar dos veces |
| D-P17 Carga diferida | a) `<img>` solo en la visible y sus vecinas; b) `loading="lazy"` | a | b: Chrome adelanta la carga con un margen de más de 1000 px y en un desplazamiento horizontal pediría casi todas | Se adelanta la vecina, que se interpreta como «hace falta» (ver «Riesgos») |
| D-P18 Una sola foto | a) la misma región, sin botones ni indicador; b) sin semántica de carrusel | a | b: dos caminos de marcado | El lector anuncia «carrusel» con una diapositiva |
| D-P19 Créditos nuevos | a) `src/legal/demoPhotoCredits.json` y `PhotoCredits` por grupos; b) añadirlos a `assets/landing/credits.json` | a | b: rompe `photos.test.ts` (8 entradas, `${category}.webp` y carpeta exacta) | Cambian las props de `PhotoCredits` y el recuento de enlaces de `LegalPages.test.ts` |
| D-P20 Lectura del JSON en el cliente | a) `readJsonOrUndefined` nuevo en `http.ts`, usado por el cliente nuevo; b) quinta copia de `readJson` | a | b: cinco copias | Las cuatro copias existentes siguen (deuda de MEMORY.md, cada una con su semántica) |
| D-P21 Dónde se pinta la ficha | a) en `MapPage`, hermana de `<main inert>`; b) en `AppShell`; c) `<dialog>` modal | a | b: `AppShell` tendría que saber del panel para el foco. c: `showModal` vuelve inerte también la barra superior, que debe seguir activa | `MapPage` crece (ver `Blast radius`) |
| D-P22 Ficheros de test | Uno por capa y endpoint, con la sesión aparte (como la lista) | — | Ficheros enormes | Siete ficheros de test nuevos en el backend |
| D-P23 Ruta mal formada en el cliente | a) la ruta resuelve a la ficha y esta dice «no disponible» sin pedir nada; b) la página «no encontrada» general; c) pedirla y mostrar el error | a | c: una petición segura de dar 400 y un «Reintentar» inútil | b: el visitante pierde el mapa de debajo |

## Blast radius
**Backend.**
- `photos/tests/test_contract.py::test_the_walk_finds_the_photo_views` pasa de tres a cuatro vistas. `test_every_photo_view_limits_the_request_body` sigue verde por D-P8. `test_no_media_route_is_mounted` sigue verde.
- Deben seguir verdes sin cambios:
  - `test_csrf_guard.py`: las vistas nuevas solo atienden GET y HEAD y no usan `SessionAfterCsrfAuthentication`;
  - `test_architecture.py`: los selectores no escriben, y `Asset` solo aparece en módulos de `assets`;
  - `test_api_import.py`, `test_public_list_api.py`, `test_public_list_session.py`, `test_selectors.py`, `test_demo_command.py` (`demo.py` solo gana una constante), `test_upload_api.py`, `test_delete_api.py` y `test_migrations.py`.
- `openapi.json` y `schema.gen.ts` solo añaden.
- Comportamiento global: ninguno. Las rutas del propietario no cambian.

**Frontend, tests que cambian.**
- `route.test.ts`: casos nuevos. `/map/x` sigue en `notFound`.
- `navigation.test.ts`: el doble del historial gana `state` y `back`; `navigate` sigue llamando a `pushState(null, "", path)`.
- `AssetCard.test.ts` y `ResultsPanel.test.ts`:
  - nuevas props;
  - «no es interactiva: sin enlaces, botones ni tabindex» pasa a «es un solo enlace a su ficha, sin botones ni tabindex»;
  - el resto de lo que prueban se queda.
- `viewState.test.ts` y `zone.test.ts` añaden `selection: null`.
- `foldState.test.ts` y `header.test.ts` ganan casos.
- `LegalPages.test.ts`: los enlaces pasan de 8 a 14, y `credited` usa grupos. Los tres `h2` y el texto literal de la presentación se quedan.
- `http.test.ts` gana casos.

**Frontend, se tocan sin test propio:** `AppShell.tsx`, `MapPage.tsx`, `MapView.tsx` y `main.tsx`.

**Comportamiento global:**
- el foco ya no va a la zona entre `/map` y `/map/assets/*`;
- el menú de la cuenta (`key={path}`) se monta de nuevo al abrir y al cerrar la ficha;
- la tarjeta se puede pulsar.

## Riesgos
| Riesgo | Mitigación |
|---|---|
| T2 es la tarea más grande (dos vistas, límites, contrato y tipos) | Va junta para que el desfase de la CI nunca quede en rojo. Si pasa de 30 min, se para y se avisa antes de partirla |
| El comando escribe en la BD de desarrollo y no está en la excepción de AGENTS.md («el comando de demostración», `migrate` y `load_municipalities`) | Solo la sesión principal, con la aprobación expresa del responsable del 10-12-2026 para esta ejecución; no amplía la excepción para otras. Un implementer no lo lanza nunca |
| La carpeta de fotos está fuera del repositorio y el contenedor corre con UID 10001 | `docker compose cp` la deja en el directorio temporal del contenedor; si el UID del proceso no puede leerla, se avisa y se para (nada de otro camino) |
| El navegador no puede pausar un bien ni dejar uno sin fotos sin escribir en la BD | El pausado, el de propietario desactivado y la foto de otro bien los cubre pytest. En el navegador, un UUID válido inexistente da el mismo 404 (RF-8). Una sola foto y una foto rota se simulan sustituyendo `fetch` o bloqueando la URL de una foto con DevTools; se anota como simulado |
| Un doble clic para acercar dentro de un círculo abre la ficha con el primer clic | El clic sencillo se atiende a los 350 ms y un segundo clic lo anula (`singleClick`); se comprueba con un doble clic real en el navegador y se anota el coste del retraso |
| El indicador puede cambiar dos veces al arrastrar y volver | Se acepta (D-P16); se mira con el lector en la validación |
| Precargar la vecina se puede leer contra «no se descargan hasta que hacen falta» | Interpretación anotada en D-P17. Si el responsable la rechaza, `slidesToLoad` deja solo la visible y se cambia su test |
| Chrome vuelve enfocable un desplazamiento sin hijos enfocables | `tabIndex={-1}` en el desplazamiento; el recorrido con Tab se comprueba de verdad |
| Ruta nueva sin respuesta en el navegador por un módulo nuevo no cargado | `runserver` se recarga al editar las vistas. Si no basta, se pide el reinicio (pregunta antes) |
| `--fail-on-warn` por un componente con nombre repetido | Nombres `PublicAssetDetail` y `PublicAssetPhoto`; el «Hecho cuando» de T2 exige que el diff solo añada |
| La salida de la 011 por un proxy cambia `REMOTE_ADDR` | `NUM_PROXIES = 0` como hoy; está en la lista de la 011 |

## Estrategia de tests
| RF | Cómo se verifica |
|---|---|
| RF-1 | **vitest**:<br>- `AssetCard.test.ts`: un solo `<a>` con `href="/map/assets/<id>"`, `min-h-11`, el título dentro de `bdi` en su texto y sin `button` ni `tabindex`; un clic simple llama a `onOpen(id)` (con `followAppLink` sobre un evento falso) y uno con Ctrl no;<br>- `ResultsPanel.test.ts`: cada tarjeta es un enlace; el texto hostil sigue escapado.<br>**Navegador** (375 × 667, 667 × 375 y 1280 × 800):<br>- abrir con ratón, toque emulado, Intro y Tab real;<br>- 44 px de alto como mínimo;<br>- anillo de foco visible y no recortado;<br>- contenido de la tarjeta igual que antes (captura) |
| RF-2 | **vitest**:<br>- `hitTest.test.ts`: dentro, en el borde (igual al radio), justo fuera, dos bienes que comparten círculo, dos círculos solapados de bienes distintos, ninguno y orden de la respuesta;<br>- `viewState.test.ts`: selección → `selection` con sus tarjetas; `pruneSelection` deja los que siguen y da `null` sin ninguno; durante la carga usa la respuesta anterior;<br>- `foldState.test.ts`: `openPanel` despliega y no alterna;<br>- `header.test.ts` y `ResultsPanel.test.ts`: textos «en este punto» y «Ver todos» (`btn-primary`) solo en `selection`.<br>**Navegador**: círculo de un solo bien → ficha; zona del par compartido de la demostración (bicicletas 1 y 12) y solapes → panel con ellos y «Ver todos»; panel plegado → se despliega; mover el mapa o cambiar un filtro con la selección; pulsar fuera no hace nada; los círculos no reciben Tab |
| RF-3 | **pytest**:<br>- selector: claves exactas (`DETAIL_FIELDS`), y la cláusula `SELECT` sin `exact_location`, `public_location`, `owner_id`, `"assets_asset"."id"`, `public_id`, `status`, `created_at` ni `users_user`;<br>- API: raíz con exactamente nueve claves y foto con tres; ninguna forma de las coordenadas exacta y pública (`coordinate_forms`), ni el email del propietario, ni el id del bien, ni `active`, en el cuerpo.<br>**vitest**:<br>- `assetDetail.test.ts`: una clave de más (`latitude`, `public_id`, `owner`, `status`) o de menos → `invalid`;<br>- `AssetDetailView.test.ts`: título y descripción hostiles salen escapados; la descripción conserva `\n` y `\t` en un `p` con `whitespace-pre-wrap` y `wrap-anywhere`; el título en `bdi`; precio con `formatPrice`; aviso de zona con `formatRadius`; imagen y nombre de categoría.<br>**Navegador**: título de 100 caracteres y descripción de 2000 con una palabra de 100 sin espacios, a 375 px, sin desplazamiento horizontal (texto editado con DevTools). **Mutaciones** M4 y M12 |
| RF-4 | **pytest**: orden de subida (`created_at` y, a igualdad, `id`) en el selector y en la API.<br>**vitest**:<br>- `carousel.test.ts`: `visibleSlide`, `stepSlide` en los extremos, `slidesToLoad`, `positionText` y `photoAlt`;<br>- `photoSources.test.ts`: URL, `srcSet` con `400w` y `{width}w`, y sin repetir con `width ≤ 400`;<br>- `PhotoCarousel.test.ts`: región con `aria-roledescription="carrusel"` y nombre sin la palabra; grupos «n de m»; `aria-live="polite"` en «Foto n de m»; botones `type="button"`, `size-11` y `aria-controls`; `aria-disabled` y nunca `disabled` en los extremos; con una foto sin botones ni indicador; solo las imágenes de `slidesToLoad`; `object-contain` sobre blanco.<br>**Navegador** (piscina, 4 fotos con una vertical):<br>- ratón, flechas con el foco en un botón y deslizar con toque emulado;<br>- extremos con el foco conservado;<br>- la vertical entera con franjas;<br>- en la red, solo la visible y su vecina;<br>- `srcset` a 375 con densidad 1 y 2;<br>- movimiento reducido emulado sin animación;<br>- anuncio en el árbol de accesibilidad |
| RF-5 | **vitest**:<br>- `AssetDetailView.test.ts`: sin fotos, la imagen de la categoría en la caja 4:3 y sin carrusel;<br>- `PhotoCarousel.test.ts`: una foto marcada como fallida pinta la imagen de la categoría y el texto «no disponible», y las demás siguen.<br>**Navegador**: bien sin fotos; URL de una foto bloqueada con DevTools → sin icono roto y el resto sigue; red sin conexión a mitad del carrusel |
| RF-6 | **pytest**:<br>- API: 200 con los valores de cada campo y `price` con dos decimales;<br>- anónimo, usuario y propietario reciben bytes y cabeceras idénticos;<br>- `test_public_detail_session.py`: sesión válida, caducada, mal formada o desconocida → la misma respuesta, sin `Set-Cookie`, sin `Vary: Cookie`, sin consultas a `django_session` y sin cambiar su caducidad;<br>- caché `public, max-age=60`;<br>- `django_assert_max_num_queries(2)` con 10 fotos;<br>- contrato.<br>**vitest**: `assetDetail.test.ts`: petición sin cookies (`credentials: "omit"`), claves frente a `openapi.json` y `MAX_PHOTOS` igual a su `maxItems`. **Mutaciones** M5 y M6 |
| RF-7 | **pytest** (`test_public_photo_api.py`):<br>- `large` y `thumb` devuelven los bytes guardados, con `image/webp`, `public, max-age=300` sin `immutable`, `nosniff` y sin `Content-Disposition`;<br>- ninguna cabecera contiene la clave;<br>- sin `Set-Cookie`; con sesión válida o mal formada, la misma respuesta;<br>- contrato `image/webp` binario.<br>**Navegador** (punta a punta): petición real de una foto de la piscina con las cabeceras decididas y sus bloques WebP solo de imagen (sin EXIF, XMP ni ICCP). **Mutaciones** M1, M2 y M7 |
| RF-8 | **pytest**: para anónimo, otro usuario y propietario con sesión, el mismo 404 (cuerpo y cabeceras) con:<br>- un bien pausado;<br>- un bien de propietario desactivado;<br>- un bien inexistente;<br>- una foto inexistente;<br>- la foto de otro bien visible pedida con este id;<br>- una fila cuyo fichero falta (además, un log sin ruta).<br>También el selector de cada caso, y `no-store` en los errores.<br>**vitest**: 404 → `notFound` sin leer el cuerpo; marcado «no disponible» con «Volver al mapa».<br>**Navegador**: UUID inexistente → mensaje y salida al mapa. **Mutaciones** M1, M2 y M3 (obligatoria M1) |
| RF-9 | **pytest** con `django_assert_num_queries(0)`:<br>- `asset_id` en mayúsculas, con llaves, sin guiones, `mine` o de 37 caracteres → 400 `asset_id_invalid`;<br>- lo mismo con `photo_id`;<br>- `size` igual a `LARGE`, `medium`, `large.webp` o `original` → 400 `size_invalid`;<br>- `parse_photo_size` en `test_rules.py`.<br>**vitest**: `route.test.ts`: un id no canónico bajo `/map/assets/` → `notFound` (no se pide) |
| RF-10 | **pytest** con reloj falso:<br>- la ficha: 60 pasan y la 61 da 429 con `retry_after`, `Retry-After` y `no-store`, sin consultas;<br>- las fotos: 600 y 601, igual;<br>- dos direcciones de la misma /64 comparten cupo y otra IPv4 no;<br>- agotar la ficha no afecta a las fotos;<br>- `PublicPhotoThrottle` tiene más peticiones por minuto que `PublicAssetDetailThrottle` (lee las clases).<br>**vitest**: 429 → `throttled` y su mensaje. **Mutación** M9 |
| RF-11 | **vitest**:<br>- `route.test.ts`: `/map/assets/<uuid>` → `assetDetail`, `assetIdOf`, `redirectTarget` con barra final y `movesFocusToZone` (falso entre mapa y ficha, verdadero con otras páginas);<br>- `AssetDetailView.test.ts`: `section` con `aria-label` y `tabindex="-1"`, y clases `min-[640px]:grid-cols-2`, `overflow-y-auto` y `sticky`.<br>**Navegador**:<br>- tres anchos;<br>- zona, zoom, filtros y texto conservados tras cerrar (captura antes y después);<br>- `elementFromPoint` y Tab: nada debajo recibe foco ni pulsación, y el árbol de accesibilidad no lo muestra;<br>- la barra superior sigue activa;<br>- carga directa por enlace con el mapa en su vista inicial |
| RF-12 | **vitest**:<br>- `navigation.test.ts`: `navigate` con estado, `back`, `getState` y `closeDetailAction` (`fromMap` → `back`; `null`, otro objeto o un texto → `toMap`);<br>- `detailState.test.ts`: `closeFocusTarget` con tarjeta presente, ausente y sin control que la abrió.<br>**Navegador**: botón de 44 px, Escape y Atrás; desde el mapa, `history.length` no crece al cerrar; por enlace lleva a `/map` y Atrás no vuelve a la ficha; foco en la tarjeta o en la cabecera del panel (desde un círculo); el foco no cae en `body` |
| RF-13 | **vitest**:<br>- `assetDetail.test.ts`: red, plazo de 10 s con la petición abortada, cuerpo cortado, 500, 400, 403, 429, HTML con 200, JSON roto y forma distinta; `AbortError` tal cual; un error inesperado se propaga;<br>- `detailState.test.ts`: el texto de cada motivo;<br>- `AssetDetailView.test.ts`: error con «Reintentar» (`btn-primary`) dentro o junto a la región `role="status"`, sin datos técnicos.<br>**Navegador**: sin red emulada → mensaje anunciado, «Reintentar» funciona con red, y mapa y lista siguen; dos aperturas seguidas (Atrás y Adelante rápidos) → solo la última pinta. **Mutación** M10 |
| RF-14 | **pytest** (`test_demo_photos_command.py`):<br>- cada entorno rechazado de `test_demo_command.py` → error fijo y 0 consultas;<br>- carpeta inexistente; falta un fichero; uno que no es imagen; uno de más de 15 MiB → error fijo, sin filas `Photo` ni ficheros en el almacén de prueba;<br>- sin bienes de demostración → error fijo y sin ficheros;<br>- éxito: 4 fotos al bien de piscina en orden de nombre (colores distintos por fichero, comprobados en la miniatura), la vertical con franjas blancas, 2 a la barbacoa y ninguna a otro bien; WebP sin metadatos;<br>- la salida dice cuántas tenía cada uno;<br>- segunda ejecución → sin filas nuevas y «tenía 4»; un bien con fotos y otro sin ellas → solo el segundo;<br>- `PhotoUploadWindow` del propietario de demostración no existe ni cambia;<br>- `DEMO_PHOTOS` ordenado y sus títulos en `DEMO_ASSETS`, activos;<br>- `whole_image_crop` pasa `check_crop` en horizontales, verticales y casi 4:3.<br>**Punta a punta**: con la orden del responsable, el comando sobre la carpeta real, y la piscina y la barbacoa con fotos en el navegador. **Mutaciones** M11 y M13 |
| RF-15 | **vitest**:<br>- `demoPhotoCredits.test.ts`: 6 entradas, `Pexels License`, página `https://www.pexels.com/photo/<número>/`, autor no vacío, ficheros y páginas únicos, y los mismos ficheros que `DEMO_PHOTOS` en `demo.py`;<br>- `LegalPages.test.ts`: 14 enlaces, cada crédito una vez con su autor, `rel="noreferrer"`, `min-h-11` y su licencia; los tres `h2` y la presentación de la portada intactos; la presentación de la demostración; `/privacy` sin cambios.<br>**Navegador**: `/legal` a tres anchos y Tab |

**Navegador, la validación completa (T10):**
- Chrome DevTools a 375 × 667, 667 × 375 y 1280 × 800, sin sesión y con capturas;
- consola sin errores y sin desplazamiento horizontal;
- recorrido solo con Tab pulsado de verdad;
- contraste del texto `muted` sobre `sky` y blanco, y del anillo de foco en la ficha (la ficha va sobre el mapa);
- petición real de punta a punta de una foto (cabeceras y bloques).

## Pruebas de mecanismo
Procedimiento de MEMORY.md (sección «Pruebas de mecanismo»), adaptado a la orden del responsable de usar `docker compose exec backend` solo para la suite, el contrato y el comando (no hay un contenedor aparte con una copia):
- cada mutación se aplica sobre un fichero de esta misma tarea, ya commiteado, con `sha256sum` antes, después de mutar y tras restaurar; la restauración es una edición inversa y se comprueba que el hash y `git diff` vuelven a ser los del commit;
- una mutación cada vez, con los tests del módulo y después la suite completa;
- en el frontend, `npx vitest run --fsModuleCache=false`;
- si una sobrevive, se explica o se añade el test.

Solo en las tareas de privacidad o seguridad (T1 a T4, T6), además de las de tests que pasen sin implementar.

| # | Test | Mutación | Debe fallar | Tarea |
|---|---|---|---|---|
| M1 (obligatoria) | Visibilidad de las fotos | `photos/selectors.py`: `_VISIBLE = Q()` | Selector: «a paused asset's photo is not visible» y «an inactive owner's photo is not visible». API: «a paused asset's photo is 404 for everyone, the owner too» | T1 y T2 |
| M2 | Foto de otro bien | `visible_photo_key` sin `asset__public_id=` | «a photo asked with another asset's id is 404» (selector y API) | T1 y T2 |
| M3 | Ficha pausada | `visible_asset_detail` sin `status=` | «a paused asset has no detail» (selector y API) | T1 y T2 |
| M4 | Lista blanca | `"exact_location"` en `DETAIL_FIELDS` y un campo `exact_location` en el serializer (las dos capas, porque DRF salta un `read_only` ausente) | «the row has exactly the eight whitelisted keys» y «the body has exactly nine keys and no coordinate form» | T1 y T2 |
| M5 | Sin sesión | `PublicAssetDetailView.authentication_classes = [SessionAuthentication]` | «a valid session is never read and the answer is the same» | T2 |
| M6 | Sin cookies | Quitar `finalize_response` de la ficha y de la foto | «a malformed cookie changes nothing» (ficha y foto). Si sobrevive, se explica en validation.md | T2 |
| M7 | Clave interna | `FileResponse(storage.open(name))` en lugar de `HttpResponse` | «no header carries the storage key» | T2 |
| M8 | Caché | `immutable=True`, o quitar el `patch_cache_control` de la foto | «the photo is public for 300 seconds and not immutable» | T2 |
| M9 | Límites | `PublicPhotoThrottle.rate = "60/min"` | «the photo limit is greater than the detail limit» y «the 601st photo request is throttled» | T2 |
| M10 | Cliente estricto | `z.object` en lugar de `z.strictObject` en la ficha | «una ficha con latitude de más es inválida» | T4 |
| M11 | Ventana horaria | El comando llama a `count_upload(user_id=…, now=…)` | «the demo owner's upload window is untouched» | T3 |
| M12 | Texto, no marcado | La descripción con `dangerouslySetInnerHTML` | «una descripción con marcado sale escapada» | T6 |
| M13 | Entorno primero | La comprobación del entorno después de buscar los bienes | «a refused environment makes no query» | T3 |

## Afirmaciones no verificadas
Se comprueban en el contenedor, en el navegador o con Context7 antes de la tarea que las usa.
- **DRF:**
  - con `authentication_classes = []`, `request.user` es `AnonymousUser` y nunca se lee la sesión;
  - `initial` aplica los límites antes del 405;
  - devolver una `HttpResponse` de Django desde una `APIView` solo añade `Allow`, sin `Vary: Accept`, porque hay un único renderizador.
- **Django 5.2:**
  - el `set_headers` de `FileResponse` leído en la venv del host (5.2.17) es el mismo en el contenedor (5.2.18);
  - con una cookie de sesión mal formada, `SessionMiddleware` añade un `Set-Cookie` de borrado si nadie lo impide;
  - en HEAD, el servidor de desarrollo y el cliente de test quitan el cuerpo.
- **drf-spectacular:**
  - `ListSerializer` con `max_length=10` publica `maxItems: 10`;
  - un `OpenApiParameter` de ruta con `enum` publica `enum`;
  - `(200, "image/webp"): OpenApiTypes.BINARY` da `{"type": "string", "format": "binary"}`;
  - HEAD no se documenta.
- **MapLibre 6.14:**
  - `map.on("click")` entrega `lngLat`, se emite con un toque y no tras arrastrar;
  - el doble clic emite dos `click`.
- **React 19:** `inert` como prop booleana pinta `inert=""`.
- **Navegador:**
  - un foco dentro de un subárbol que pasa a ser inerte se pierde y el efecto de la ficha lo recoge;
  - `scrollTo` con `behavior: "instant"`;
  - Chrome no vuelve tabulable un desplazamiento con `tabIndex={-1}`.
- **Vite y Vitest:** `import … from "../../../backend/apps/assets/demo.py?raw"` funciona como la importación de `openapi.json`.
- **Carpeta de fotos (fuera del repositorio), comprobada el 10-12-2026:** las seis son JPEG `.jpg` (`piscina-1` a `piscina-4`, `barbacoa-2` y `barbacoa-3`), de 2000 px de lado largo y menos de 1,4 MB, bien por debajo de 15 MiB y de 40 MP; `piscina-3` es vertical (2000 × 3000). Los seis autores e identificadores de Pexels son: 9056658 Matheus Bertelli; 18559627 Stephen Leonardi; 5306735 Wendy Wei; 1692795 Mwabonje Ringa; 8704464 Rasa Kasparaviciene; 6950717 Kampus Production. Se descartó una séptima por mostrar una marca.
- **Datos de demostración:** el par compartido (bicicletas eléctricas 1 y 12) sirve para probar en el navegador un círculo con dos bienes.

## Skills que aplican
- `sdd`: flujo, plantillas, una tarea cada vez y validación.
- `django-drf`:
  - capas (selectores con lo visible, vistas que traducen y un servicio que escribe);
  - 404 sin revelar la existencia;
  - N+1 con `django_assert_max_num_queries`;
  - límites en `LocMemCache`;
  - pruebas de mecanismo y fugas (`coordinate_forms`, marca en los logs);
  - reinicio solo si un módulo nuevo no se carga.
- Frontend: no hay skill `react-ts` (pendiente en MEMORY.md). Se siguen AGENTS.md («Tests solo donde un fallo no se ve en el navegador») y la constitución (principios 3, 6 y 7).
- Context7 para:
  - DRF (`initial` y límites);
  - drf-spectacular (`maxItems`, `enum` de ruta y binario);
  - MapLibre (`click` y `lngLat`);
  - React 19 (`inert`);
  - Zod 4 (`shape` y `strictObject`);
  - Tailwind v4 (`snap-*`, `motion-reduce:` y `wrap-anywhere`).

Comandos:
- pytest: `docker compose exec backend pytest -q`.
- ruff: `docker compose run --rm --no-deps --entrypoint "" backend sh -c "ruff check . && ruff format --check ."`; para formatear, `docker compose run --rm --no-deps --entrypoint "" -u "$(id -u)" backend ruff format <ficheros>` (contenedor suelto, sin `exec`).
- Frontend (en `frontend/`): `npx vitest run`, `npm run build`, `npx eslint <ficheros>`, `npm run api:gen` y `npm run api:check`.
- El stack no se levanta, para ni reinicia sin preguntar.

## Cambio del 10-12-2026: miniatura en la tarjeta de la lista (tarea T11)
Ampliación aprobada de RF-1 (decisión D-10). Cambia el contrato de la lista pública y la tarjeta; el perfil no cambia.

**Qué.**
- `backend/apps/photos/selectors.py`: `first_photo_public_id(asset_ref)` devuelve la subconsulta de la primera foto (`created_at`, `id`, solo `public_id`) de un bien, con la misma condición `_VISIBLE` que el resto de selectores de fotos, que sigue siendo la única definición de visibilidad.
- `backend/apps/assets/selectors.py`: `visible_assets_in_zone` anota `photo_id` con esa subconsulta, en la misma consulta de la lista (sin consulta por bien).
- `backend/apps/assets/serializers.py`: `PublicAssetSerializer` añade `photo_id` (UUID o nulo, solo lectura).
- `backend/openapi.json` y `frontend/src/api/schema.gen.ts`: regenerados; el diff solo añade el campo.
- `frontend/src/api/validate.ts`: `publicAssetSchema` añade `photo_id: z.uuidv4().nullable()`; sigue siendo estricto.
- `frontend/src/panel/AssetCard.tsx`: la imagen es la miniatura (`/api/v1/public/assets/<id>/photos/<foto>/thumb/`) si hay `photo_id` y la de la categoría si no hay o si falla; `alt=""`, tamaño fijo de 72 × 72 px, `loading="lazy"` y `decoding="async"`.

**Por qué.** Una subconsulta en la misma consulta evita una consulta por bien (24 bienes por zona). Reutilizar `_VISIBLE` evita una segunda definición de visibilidad que pudiera divergir. Descartado: pedir las fotos de cada bien con otra petición (N+1 en red y en base de datos) y devolver todas las fotos en la lista (respuesta mayor y contrato más ancho).

**Pruebas.**
- pytest: el campo con la primera foto en orden de subida y nulo sin fotos; un bien con fotos de otro bien no se mezcla; el número de consultas de la lista es el mismo con 0 y con 24 bienes con fotos; la lista no nombra la foto de un bien que no devuelve; contrato (campo obligatorio, nulable, formato UUID).
- vitest: esquema estricto con y sin `photo_id`, y rechazo de un `photo_id` que no es UUID; la tarjeta con foto (ruta de la miniatura, `alt` vacío, tamaño fijo, `loading="lazy"`), sin foto y con foto que falla.
- Navegador: lista a 375 × 667 y 1280 × 800 con la piscina y la barbacoa con su foto y las demás con la imagen de su categoría.
- Mutación: quitar `_VISIBLE` de la subconsulta (que salga la foto de un bien que no se ve).

**Riesgo.** La lista cambia de forma entre el backend y el cliente: el esquema del cliente y el contrato van en el mismo commit que el campo.

