# Validación — 023-asset-detail
Rama: `feature/023-asset-detail` (último commit al empezar la validación, `7afc41a`) · Entorno: backend y base de datos en Docker Compose (arriba, sin tocarlos), frontend en el host (Vite de desarrollo, puerto 5173) y Chrome DevTools MCP con `emulate` de viewport.

Fecha: 2026-12-10 (vuelta 3 de correcciones: 2026-12-11) · T1 a T11 hechas. Esta validación cierra la spec: cada RF contra su criterio y su «Prueba», a 375 × 667, 667 × 375 y 1280 × 800, con la consola abierta.

Veredictos: **cumple**, **con límite** (parte del criterio que no se pudo probar como dice el RF, descrita en «Límites registrados») y **sin probar**.

## Entorno
| Elemento | Estado |
|---|---|
| Vite de desarrollo | Puerto 5173, ya levantado. |
| Stack de Docker Compose | `backend` y `db` arriba. No se ejecutó `up`, `build` ni `restart`. `exec` solo para pytest (la suite y las mutaciones) y para el comando de fotos de demostración; el contrato y ruff, con `run --rm --no-deps`. |
| Base de datos de desarrollo | Ninguna orden la consultó. Escribió en ella una sola vez el comando de fotos de demostración, con orden expresa del responsable, para dar fotos a la piscina y a la barbacoa. No hay migración nueva. |
| Pruebas automáticas | Backend: `pytest` 4 861 pasadas y 58 omitidas (antes de la spec eran 4 655 y 58; al empezar la vuelta 3, 4 858), ejecutado entero antes de escribir esta validación; `ruff check` y `ruff format --check` limpios. Frontend: `vitest` 2 426 pruebas (antes, 2 113; al empezar la vuelta 3, 2 427); `eslint .` limpio; `npm run build`, `npm run api:gen` y `npm run api:check` correctos. Regenerar `backend/openapi.json` con `spectacular --validate --fail-on-warn` no cambia nada tras la vuelta 3, que solo añadió el 503 de la foto pública: no hay desfase con el contrato versionado ni con `schema.gen.ts`. |
| `git diff dev...HEAD` | Toca `backend/apps/assets`, `backend/apps/photos`, `backend/apps/core` (solo `throttling.py` y su test), `backend/openapi.json`, `frontend/src`, `docs/architecture.md`, `specs/005-assets-and-location-privacy/spec.md` (el pausado, D-4) y `specs/023-asset-detail/`. No toca `specs/006-*`, `apps/users` ni `config`. |
| Dependencias y variables | Ninguna dependencia nueva ni variable de entorno nueva. |

## Cómo se midió
- **Teclado:** pulsaciones reales (`Tab`, `Escape`) con un `focusin` registrando el orden.
- **Pulsaciones reales:** `click` de la herramienta sobre la tarjeta del panel, sobre «Foto siguiente», sobre «Reintentar» y sobre el centro del mapa (también doble). Las pulsaciones sobre círculos concretos del mapa se hicieron colocando el mapa con `jumpTo` y pulsando su centro con ratón real.
- **Cabeceras y cookies:** `get_network_request` (cabeceras de respuesta reales, `Set-Cookie` incluido) en el perfil normal del navegador, con la sesión de la cuenta de demostración, y `curl` contra el proxy de Vite para los bytes de la foto.
- **Contraste:** `getComputedStyle` y relación de luminancias WCAG entre texto y fondo.
- **Medidas:** `getBoundingClientRect` y `scrollWidth > clientWidth` del documento y de la ficha.
- **Fotos:** tamaños decodificados con `createImageBitmap`; bloques del contenedor WebP leídos a mano.
- **Contexto aislado** (`sin-sesion-023`) para todo lo que debe verse sin sesión; el perfil normal solo para la sesión y las cookies.
- **Capturas:** guardadas fuera del repositorio, en la carpeta de capturas de la 023 del responsable: `t6-*` (ficha), `t7-*` (carrusel), `t8-*` (selección), `t9-*` (créditos), `t10-*` (esta validación), `t11-*` (miniatura de la tarjeta), `v3-7-*` (la vuelta 3) y `023-*` (mapa y lista de partida).

## Resumen por RF
| RF | Veredicto | Verificación |
|---|---|---|
| RF-1 abrir desde la lista | cumple | `AssetCard.test.ts`, `ResultsPanel.test.ts`, `navigation.test.ts`, `route.test.ts` y navegador: la tarjeta es un enlace de 44 px con nombre accesible, se abre con clic real y con enlace directo. La miniatura va aparte (ver «Miniatura de la tarjeta»). Mutaciones 17 y 17b. |
| RF-2 pulsar en el mapa | **con límite** | `hitTest.test.ts`, `viewState.test.ts`, `foldState.test.ts`, `header.test.ts`, `ResultsPanel.test.ts`, `singleClick.test.ts` y navegador (círculo único, par compartido, solapes, mover y filtrar con selección, «Ver todos», fuera de todo círculo, doble clic). Mutación 18. Límite 3. |
| RF-3 contenido de la ficha | cumple | `AssetDetailView.test.ts`, `detailState.test.ts` y navegador: título, categoría con su imagen, descripción, precio con unidad y aviso de zona; 2 000 caracteres con saltos de línea, título de 100 y palabra de 100 sin espacios sin desbordar; HTML hostil como texto. Mutaciones 12 y 12b. |
| RF-4 carrusel | **con límite** | `carousel.test.ts`, `PhotoCarousel.test.ts`, `photoSources.test.ts` y navegador (4 fotos, una vertical, botones de 44 × 44, indicador, extremos, Tab, solo se piden la visible y su vecina). Límites 1, 2 y 4. |
| RF-5 sin foto o foto que falla | cumple | `PhotoCarousel.test.ts`, `AssetDetailView.test.ts` y navegador: un bien real sin fotos, una sola foto y una foto rota entre dos buenas (respuesta sustituida y foto con identificador inexistente). |
| RF-6 la ficha de la API | cumple | `test_detail_selector.py`, `test_public_detail_api.py`, `test_public_detail_contract.py` y `assetDetail.test.ts`. Mutaciones 3, 3b, 4 y 10. |
| RF-7 la foto de la API | cumple | `test_public_selectors.py`, `test_public_photo_api.py`, `test_contract.py` y petición real: `image/webp`, un solo bloque `VP8 `, sin `Set-Cookie`. Mutaciones 6b, 7, 8 y 10b. |
| RF-8 «no encontrado» | cumple | Los mismos tests con bien pausado, de propietario desactivado, inexistente y foto de otro bien, para anónimo, usuario y propietario; navegador con el bien pausado real de la cuenta de demostración, visto sin sesión y con la sesión de su propietario. Mutaciones 1, 2, 3 y 3b. |
| RF-9 entrada inválida | cumple | `test_public_photo_api.py`, `test_public_detail_api.py` y navegador: identificador que no es un UUID o tamaño `huge` dan 400 sin consultar la BD; en el cliente, la ficha dice «no disponible» sin hacer ninguna petición. |
| RF-10 límite de peticiones | **con límite** | `test_throttling.py`, `test_public_photo_api.py` y `test_public_detail_api.py` (la petición 61 de la ficha y la 601 de las fotos, sin consultar). No se saturó el límite real en el navegador (límite 5). Mutación 9. |
| RF-11 la ficha en pantalla | cumple | `AssetDetailView.test.ts`, `detailState.test.ts` y navegador a los tres anchos: encima del mapa y bajo la barra, mapa y panel montados y con su estado, lo de debajo inerte, foco a la ficha, enlace directo. |
| RF-12 cerrar la ficha | cumple | `detailState.test.ts`, `navigation.test.ts` y navegador: botón de 44 px, `Escape` y atrás; el foco vuelve a la tarjeta (o a la cabecera del panel si no hay) y la entrada por enlace cierra a `/map`. |
| RF-13 fallo de la carga | cumple | `detailState.test.ts`, `assetDetail.test.ts` y navegador: sin red (real, con «Offline»), mensaje en castellano anunciado con «Reintentar» de 44 px que recarga y deja el foco en la región de estado, sin perder el mapa ni la lista; «no disponible» con salida al mapa. |
| RF-14 comando de fotos | cumple | `test_demo_photos_command.py` (entorno, carpeta, formato, idempotencia, ventana horaria y escritura previa) y ejecución real ya hecha: la piscina con 4 fotos y la barbacoa con 2. Mutaciones 11, 13, 13b, 14, 15 y 16. |
| RF-15 créditos en `/legal` | cumple | `demoPhotoCredits.test.ts` (seis entradas y los mismos ficheros que `DEMO_PHOTOS`, leyendo `demo.py`), `LegalPages.test.ts` (14 enlaces, `noreferrer`, `min-h-11`, presentación propia; `/privacy` sin cambios) y navegador a los tres anchos con Tab. Mutación 19. |

## La ficha a los tres anchos (RF-3, RF-11, RF-12)
- **375 × 667:** una columna; el carrusel mide 328 × 246, el botón de cierre y los de foto, 44 × 44; el foco está en la región «Ficha del bien». Capturas `t6-375x667-*`, `t10-375x667-piscina-3`.
- **667 × 375:** dos columnas (desde 640 px). La ficha mide 319 px de alto bajo la barra; **el título se ve sin desplazar**: `scrollTop` 0 y título de 116 a 146 px de 375. El carrusel mide 298 × 280 y sus botones quedan por debajo del borde (se alcanzan desplazando la ficha; límite 2). Captura `t10-667x375-ficha`.
- **1280 × 800:** dos columnas, la ficha ocupa 1280 × 744 bajo la barra, sin desplazamiento; el carrusel mide 484 × 419 y pide la versión grande de la foto. Captura `t10-1280x800-ficha`.
- Sin desbordamiento horizontal en ninguno de los tres anchos, ni con el texto largo.
- Enlace directo a `/map/assets/<id>` a 667 × 375: la ficha sale sobre el mapa de la vista inicial, con el foco en ella. Tras abrir desde la tarjeta (1280 × 800), `Escape` lleva a `/map` y el foco vuelve a esa tarjeta.
- Con la ficha abierta el mapa sigue montado, `main` es inerte y la barra superior sigue activa.
- **Recorrido con Tab** (375 × 667, teclas reales): cierre → «Foto anterior» (inactivo, pero enfocable) → «Foto siguiente» → fuera de la página. El desplazamiento del carrusel no entra en el orden.
- **Contraste** (la ficha no trae colores nuevos): título, descripción, categoría, unidad e indicador `rgb(20, 24, 31)` sobre `rgb(232, 238, 255)`, 15,34:1; aviso de zona `rgb(66, 75, 90)`, 7,59:1; precio `rgb(22, 71, 184)` en negrita de 18 px, 6,89:1; botones `rgb(20, 24, 31)` sobre `rgb(223, 232, 255)`, 14,51:1; contorno del foco sobre la ficha, 6,89:1, y sobre el botón, 6,52:1. «Anterior» inactivo va con opacidad 0,6, y un control inactivo está exento.

## Carrusel (RF-4, RF-5)
- La piscina tiene 4 fotos. A 375 × 667, «Foto 1 de 4» con «anterior» inactivo y «siguiente» activo; el indicador es una zona educada y atómica; cada diapositiva es un grupo con descripción de función «diapositiva» y nombre «n de m», y cada foto lleva el título y su posición.
- Con dos clics reales en «Foto siguiente» se llega a «Foto 3 de 4». **Foto vertical** (la tercera, 2 000 × 3 000 en origen): la foto guardada es un recorte 3:4 centrado sobre un lienzo blanco 4:3 de 1 600 × 1 200. Se ve entera, con una franja blanca a cada lado y sin deformar (la parte con foto mide 184 × 246 dentro de una caja de 328 × 246: 0,75). Pierde por el recorte unos 334 px de alto, repartidos arriba y abajo, que es lo aceptado. Captura `t10-375x667-piscina-3`.
- En los extremos, «anterior» y «siguiente» quedan con `aria-disabled="true"` y siguen en el orden de tabulación.
- Las fotos nuevas piden la miniatura de 400 px a 375 px de ancho con densidad 1; las que Chrome ya tiene cargadas en grande se reutilizan.
- Una sola foto (respuesta sustituida): sin botones ni indicador, una diapositiva. Sin fotos: la caja de la categoría, sin carrusel, con la respuesta sustituida y con un bien real sin fotos (el kayak). Una foto rota entre dos buenas (identificador que no existe): en su lugar sale la imagen de la categoría con el texto para lectores «Foto 2 de 3 no disponible» y las otras dos siguen. Todas, sin icono de imagen rota y sin hueco.
- **Movimiento reducido:** en el navegador de pruebas no se puede observar: con `prefers-reduced-motion: no-preference` emulado, `scrollTo` suave salta a la posición final en menos de 40 ms. Dos clics en «Foto siguiente» con 0, 60, 150 y 300 ms entre ellos dan «Foto 3 de 4» con la foto 3 visible (es el caso instantáneo). El responsable lo probó en su navegador con la animación activa (piscina, foto 1, dos clics rápidos): la foto se desliza rápido y lo da por bueno; no anotó la foto ni el texto que vio. La decisión (instantáneo con movimiento reducido, suave si no) está en `scrollBehaviorFor`, con test. Pendiente de una prueba con gesto táctil en un móvil real (límite 1).
- **Deslizar con el dedo:** comprobado con `scrollTo` sobre el desplazamiento, no con un gesto táctil real (límite 1).

## Estados de la carga (RF-9, RF-13)
- **Sin red:** con la red en «Offline» y un bien sin respuesta en la caché, «No hay conexión. Comprueba tu red y vuelve a intentarlo.» con «Reintentar» de 44 px, dentro de la zona anunciada; el mapa y los 24 bienes de la lista siguen. Con la red de vuelta, un clic real en «Reintentar» carga la ficha del kayak y el foco queda en la región de estado.
- **Bien que no existe:** «Este bien no está disponible.» con «Volver al mapa» y sin «Reintentar»; una petición.
- **Identificador que no es un UUID:** el mismo mensaje y **ninguna petición**.
- **Bien pausado real** (la «Piscina infantil con toldo» de la cuenta de demostración): sin sesión y con la sesión de su propietario, el mismo «no disponible». No se pausó ni se creó ningún bien: el que sale ya existía.
- **Respuesta que no se puede leer, servidor lento o error 5xx y 429:** cubiertos por `assetDetail.test.ts` y `detailState.test.ts`; no se provocaron en el navegador.

## Miniatura de la tarjeta (RF-1)
Se lista aparte porque cambia el contrato de la lista, aunque vaya dentro de RF-1.
- **Con foto:** solo la piscina y la barbacoa piden `…/photos/<id>/thumb/` (400 × 300) en una caja de 72 × 72; el resto no pide ninguna foto.
- **Sin foto:** las otras 22 tarjetas usan la imagen de su categoría.
- **Si falla:** cambiar el origen de la miniatura de la piscina a una foto inexistente (404) la sustituye por la imagen de la categoría, sin icono roto y sin cambiar el tamaño (72 × 72).
- Las 24 imágenes llevan `alt=""` y `loading="lazy"`, y la lista no salta ni se desborda. Capturas `t11-375x667-lista` y `t11-1280x800-lista`.
- Es la misma respuesta para cualquier persona: la lista nombra solo fotos de bienes que ya devuelve (`test_public_selectors.py`, `test_selectors.py`, y sin consulta por bien). Mutaciones 17 y 17b.

## Pulsar en el mapa (RF-2)
- **Pulsación real** (1280 × 800, centro del mapa): «6 bienes en este punto», con «Ver todos» de 44 px.
- **Resto de pulsaciones:** eventos de ratón sobre el lienzo, que omiten lo que tapa el panel (límite 3). Cubren el círculo único (abre la ficha), el punto en varios círculos (selección en el panel) y el punto fuera de todo círculo (no cambia nada). Capturas `t8-375x667-seleccion`, `t8-1280x800-seleccion` y `t8-667x375-seleccion`.
- **Filtros:** son de elección única; cambiar de categoría deshace una selección sin bienes de la nueva (`pruneSelection`, con pruebas).
- **Doble clic real** (1280 × 800, sobre un círculo único): al principio abría la ficha con el primer clic y no acercaba. Se corrigió en un commit aparte: el clic sencillo espera 250 ms y un segundo clic lo anula. Ahora el lienzo recibe dos `click` y un `dblclick`, el mapa acerca y no se abre la ficha; un clic sencillo real abre la ficha 250,6 ms después. En la vuelta 3, el responsable vio que un doble clic normal sobre un círculo suelto seguía abriendo la ficha, y la espera pasó a 350 ms (mutación 18b). Con 350 ms no se volvió a medir con clic real. Coste: un retraso fijo de 350 ms al abrir una ficha o fijar una selección desde el mapa; un doble clic más lento que 350 ms abre la ficha y no acerca; un triple clic acerca y abre la ficha 350 ms después del tercer clic.
- **Caso de las tres bicicletas** (la ficha de 28 € que se vio en lugar de la de 8 €): no es un fallo. La urbana (8 €) y la plegable (6,50 €) comparten centro y radio (1 000 m) y se dibujan como un solo círculo; la de montaña (28 €) tiene 500 m y su centro está a 1 276 m, así que solo el 14 % de su círculo cae dentro del de la urbana. Con el filtro «Bicicleta eléctrica», el 86 % restante del círculo de la montaña abre su ficha. Clics reales: centro de la urbana, panel con 2; zona común, panel con 3; centro de la montaña, su ficha, que es la de su tarjeta. El cálculo coincide con lo dibujado: comparado con los píxeles reales del lienzo (32 000 puntos a zoom 11, 12, 14 y 15), las diferencias están a menos de 1,5 px del borde.

## Servidor: petición real de una foto (RF-7)
`curl` contra `/api/v1/public/assets/<bien>/photos/<foto>/large/` y `/thumb/`, sin cookies:
- `200`, `Content-Type: image/webp`, `Cache-Control: public, max-age=300` (sin `immutable`), `X-Content-Type-Options: nosniff`, `Allow: GET, HEAD`, `Referrer-Policy: same-origin`, `X-Frame-Options: DENY`, sin `Set-Cookie`, sin `Content-Disposition` y sin la clave de almacenamiento en ninguna cabecera.
- Los bytes: contenedor RIFF/WEBP con el tamaño correcto y **un único bloque `VP8 `** (420 430 bytes la grande y 26 672 la miniatura); ningún `EXIF`, `XMP` ni `ICCP`. La grande mide 1 600 × 1 200 y la miniatura, 400 × 300.
- Con una cookie de sesión mal formada en la petición: ninguna cabecera `Set-Cookie`.
- La ficha: `200`, `application/json`, `Cache-Control: public, max-age=60`, `Vary: Accept-Encoding` y sin `Set-Cookie`.

## Sesión y cookies (perfil normal del navegador)
Con la sesión de la cuenta de demostración abierta: se abrió una ficha y sus fotos (la petición de la foto llevaba la cookie de sesión), una foto con el identificador de otro bien (404), un tamaño inexistente (400), un identificador que no es un UUID (400) y un bien inexistente (404). Ninguna de esas respuestas, éxitos ni errores, trae `Set-Cookie` (tampoco uno que caduque una cookie); la ficha no trae `Vary: Cookie`. Después se abrió `/profile` y **la sesión seguía abierta** (título «Mi perfil», el email de la cuenta y el menú de la cuenta).

## Consola
- Sin errores de la aplicación. Las líneas de error que salen son las que provoca la prueba: 404 de la foto inexistente, de la ficha inexistente y de la pausada, 400 de las entradas inválidas y `ERR_INTERNET_DISCONNECTED` con la red en «Offline».
- Dos avisos del estilo del mapa de MapLibre (`highway-shield-non-us` y `highway-shield-us-interstate`), de un tercero, iguales que en las especificaciones anteriores.
- `/legal` a los tres anchos: sin mensajes.

## Créditos (RF-15)
`/legal` acaba con la sección «Créditos de las fotos»: primero las ocho de la portada con su presentación de siempre, después las seis de demostración con la suya («Las fotos de los bienes de demostración son de estos autores. Se citan por cortesía.»). 14 enlaces de 44 px con `rel="noreferrer"` y la licencia entre paréntesis. Capturas `t9-1280x800` y `t9-375x667`.

## Mutaciones
Cada una se aplicó sobre un fichero ya commiteado, con `sha256` antes, tras mutar y tras restaurar (siempre igual al de antes), y una restauración por edición inversa. Todas fallaron donde debían, salvo la 6b, que sobrevivió la primera vez.

| # | Mutación | Tests que fallan |
|---|---|---|
| 1 | `_VISIBLE = Q()` (las fotos sin filtro de visibilidad) | Selector: 4 (T1). API: 4 (T2). **Repetida al validar** sobre `photos` y `assets`: 10 fallos (4 en la API y 6 en los selectores), 2 789 pasadas |
| 2 | Foto de otro bien (sin `asset__public_id`) | Selector: 1. API: 6 |
| 3 y 3b | La ficha sin `status` / sin `owner__is_active` | Selector: 1 y 1. API: 3 |
| 4 | `exact_location` en `DETAIL_FIELDS` y el serializador | Selector: 3. API, contrato y selector: 6 |
| 5 y 5b | La ficha y la foto autentican con sesión | 5 y 3 |
| 6a y 6b | Sin `mark_response_cookieless` en la ficha y en la foto | 5 y 0. **6b sobrevivió**: ninguna prueba miraba el `Set-Cookie` de la foto con una cookie mal formada; se añadió y la repetición da 5 fallos |
| 7 | `FileResponse` en lugar de bytes | 12 |
| 8 y 8b | La foto `immutable` / sin `Cache-Control` | 1 y 2 |
| 9 | Límite de las fotos a 60 por minuto | 2 |
| 10 y 10b | `z.object` en lugar de `z.strictObject` (ficha y foto) | 1 y 1 |
| 11 | El comando cuenta una subida en la ventana horaria | 1 |
| 12 y 12b | La descripción y el título con `dangerouslySetInnerHTML` | 4 y 2 |
| 13 y 13b | El entorno se comprueba después de buscar los bienes / el comando admite cualquier entorno | 10 y 8 |
| 14 | Sin tope de 15 MiB en el comando | 1 |
| 15 | El servicio no comprueba que el bien ya tenga fotos | 1 |
| 16 | Escribir antes de procesarlo todo | 8 |
| 17 y 17b | Subconsulta de la lista sin `_VISIBLE` / con el orden invertido | 2 y 3 |
| 18 | `singleClick`: el segundo clic no corta y el primero se atiende | 2 |
| 18b | La misma, con la espera de 350 ms (vuelta 3) | 2 |
| 19 | Un fichero acreditado que no está en `DEMO_PHOTOS` | 1 |
| 20 | `visible_asset_condition` sin el propietario activo | 19: lista 11 (`test_public_list_api.py` 7 y `test_selectors.py` 4), ficha 4 (`test_detail_selector.py` 1 y `test_public_detail_api.py` 3) y fotos 4 (`test_public_selectors.py` 3 y `test_public_photo_api.py` 1) |
| 21 | `THUMB_WIDTH` de 400 a 500 en el cliente | 3: el nuevo test que lee `THUMB_SIZE` del backend y los dos de `photoSources` que fijan «400w» |
| 22 | El registro del 503 de la foto lleva la excepción entera y no solo su clase | 3 (una por clase de error) |

## Vuelta 3 de correcciones (2026-12-11)
- **Doble clic:** un doble clic normal sobre un círculo suelto abría la ficha; la espera del clic sencillo pasa de 250 a 350 ms (mutación 18b).
- **Tests de solo clases:** se quitaron 2 de `AssetDetailView.test.ts` (cabecera fija y columnas); en `PhotoCarousel.test.ts` ninguno era solo de clases, porque todos comprueban también roles, `aria-*` o `tabindex`.
- **Ancho de la miniatura:** `THUMB_WIDTH` se exporta y un test lo compara con `THUMB_SIZE` leído de `rules.py` (mutación 21).
- **Foto que existe pero no se puede leer:** `FileNotFoundError` sigue dando 404; cualquier otro `OSError` da 503 `service_busy`, `no-store`, sin cookies, y el registro lleva solo la clase de la excepción (mutación 22). Probado con una excepción simulada (`PermissionError`, `IsADirectoryError` y `OSError`), no en el navegador. Solo cambia el contrato en ese 503 de la foto pública (`openapi.json` regenerado con el comando del proyecto y `schema.gen.ts`).
- **Visibilidad en un solo sitio:** `visible_asset_condition` (módulo `assets/visibility.py`, que solo importa de `assets.models` y Django) la usan la lista, la ficha, el acceso del propietario y las fotos con el prefijo `asset__` (mutación 20).
- **Imágenes:** `CategoryImage` pasa a `ui/` y la usan la ficha, el carrusel y la tarjeta del perfil; `hideOnError` y `showOnLoad` se comparten con la tarjeta de la lista. Navegador a 375 × 667 y 1280 × 800, sin errores de consola salvo los 404 que se provocan: tarjeta con foto (piscina y barbacoa), sin foto (22 con la imagen de su categoría), con la foto de la piscina sustituida por un UUID v4 que no existe (la petición de la imagen devuelve un 404 real, y la tarjeta enseña la imagen de la categoría a 72 × 72), tarjeta del perfil (25, todas visibles, 72 × 72, `loading="lazy"`), ficha con la foto 1 rota (404 real de `large`, texto «Foto 1 de 4 no disponible» y la foto 2 carga) y ficha sin fotos (caja 4:3 y miniatura de 48 px). Capturas `v3-7-*`.

## Lo simulado
- **Una sola foto, foto rota y texto largo:** respuesta de la ficha sustituida en el navegador. En la foto rota solo se sustituyó el JSON (un UUID v4 que no existe): la petición de la imagen y su 404 son reales. El bien sin fotos, el pausado, el inexistente, el que no es un UUID y la falta de red **no** son simulados.
- **Pulsaciones sobre círculos del mapa:** eventos de ratón sobre el lienzo (omiten lo que tapa el panel) o `jumpTo` y pulsación real del centro. Son reales la pulsación del centro, el doble clic y el clic sencillo de la medida de los 250 ms (la espera actual es de 350 ms y no se remidió).
- **Colocar el mapa:** arrastres simulados y `jumpTo`, para poner un círculo concreto en el centro donde pulsa la herramienta.
- **Deslizar con el dedo:** `scrollTo` sobre el desplazamiento.
- **Movimiento reducido:** no observable en el navegador de pruebas; el responsable vio deslizar la foto en el suyo.
- **Foto de la tarjeta que falla:** en la vuelta 3 se sustituyó el JSON de la lista (`photo_id` por un UUID v4 que no existe) y el 404 de la imagen es real.

## Límites registrados
1. **Gesto táctil (RF-4).** El gesto se probó con `scrollTo`, no con un dedo; el movimiento reducido está probado como función y la animación la vio el responsable en su navegador. Revisar en un móvil real.
2. **Botones del carrusel fuera de la vista a 667 × 375 (RF-4).** Bajo la barra quedan 319 px y el carrusel mide 280, así que «anterior» y «siguiente» quedan por debajo del borde y se alcanzan desplazando la ficha. No se cambió el diseño.
3. **Pulsaciones sobre el mapa (RF-2).** La mayoría con eventos sobre el lienzo y no con un ratón real; el doble clic más lento que 350 ms abre la ficha; el triple clic acerca y abre la ficha.
4. **Foto vertical recortada (RF-4).** La foto de 2 000 × 3 000 pierde unos 334 px arriba y abajo en el recorte 3:4 que hace la subida de la 010; es lo aceptado.
5. **Límite de peticiones y errores del servidor no provocados en el navegador (RF-10, RF-13).** Los cubren los tests; saturar el límite real habría exigido más de 60 peticiones por minuto.
6. **Fotos de demostración (nota menor).** Las dos fotos de barbacoa pueden no ser de una barbacoa de obra (también existen); no se corrige. Las de piscina y barbacoa son de Pexels, con los autores y enlaces de `/legal`.
7. **Dos tandas de imágenes al abrir `/map`.** Al abrir el mapa salen dos tandas de peticiones de imágenes (también las de categoría): es probable que sea `StrictMode` en desarrollo. No se investigó; se comprueba en la 011 con la compilación de producción.
8. **La demostración desplegada no tendrá fotos.** `add_demo_photos` solo corre en `development` y `test`; la 011 debe incluir las filas de `photos` y el volumen `photos-data` en el volcado, o decidir otra vía. Y debe añadir `/map/assets/` a las rutas del proxy.
