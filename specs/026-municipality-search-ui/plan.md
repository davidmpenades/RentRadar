# Plan 026 — Buscador de municipios en la barra de filtros
Spec: specs/026-municipality-search-ui/spec.md (aprobada)

## Resumen
Solo frontend. Una fila «Dónde» al final de la barra de filtros: un cuadro combinado que pide sugerencias a la API pública de la 012 y, al elegir una, centra el mapa con un zoom que abarca el círculo de igual área del municipio. Incluye el recálculo de las medidas de la 020: barra de 160 px por debajo de 900 px y de 120 px desde 900 px, `--fold-bar-gap` de 4 px y umbral del panel en 574 px (cálculos que la implementación confirma en el navegador).

El plan se apoya en seis ideas:
- **Lógica pura primero.** La limpieza del texto, el esquema y la petición, la transición del estado de la búsqueda, la colocación de la lista, el centrado y la reutilización del cuadro pedido son funciones puras, con vitest. Lo externo entra como parámetro: red, temporizadores, «mapa cargado» y rectángulos medidos.
- **El estado vive fuera de la barra.** Un controlador sin React (`createPlaceSearch`) lo guarda, `MapPage` lo crea y el campo solo lo pinta. Así, plegar la barra (que la desmonta) conserva el texto y el municipio elegido.
- **Se reutiliza el planificador de la 006** (`createRequestScheduler`) para la espera de 300 ms, la cancelación y el descarte de respuestas viejas. No se toca.
- **El centrado es Mercator propio**, probado con vitest. `MapView` solo traduce el resultado a `easeTo` de 200 ms.
- **La lista se coloca con rectángulos medidos** (zona del mapa, atribución, zoom y círculo «Resultados»), no con números copiados de MapLibre.
- **Sin dependencias nuevas y sin salirse de la lista de ficheros** acordada: cada responsabilidad nueva vive en uno de los módulos nuevos previstos (sección «Archivos»).

## Archivos y responsabilidades
| Archivo | Crea/Modifica | Responsabilidad | RF |
|---|---|---|---|
| `frontend/src/search/placeSearch.ts` | Crea | `stripInvisible(raw)`: quita las categorías Unicode Cc, Cf, Zl, Zp, Cs y Co (`/[\p{Cc}\p{Cf}\p{Zl}\p{Zp}\p{Cs}\p{Co}]/gu`, la definición de `backend/apps/core/text.py`). `placeQuery(text)`: recorta y devuelve el texto si tiene de 2 a 64 puntos de código (`[...q].length`), o `null`. Tipos, `placeTransition(state, event) → { state, effects }` y `placeStatusText(state)` | RF-2, RF-3, RF-5, RF-6, RF-7, RF-9, RF-11 |
| `frontend/src/search/placeSearch.test.ts` | Crea | Una prueba por categoría (los caracteres se construyen con `String.fromCodePoint`, nunca literales), un sustituto suelto, recorte, 1, 2, 64 y 65 puntos de código, una letra astral que cuenta como 1; cada evento, cada guarda y cada texto de estado | RF-2, RF-3, RF-5, RF-6, RF-7, RF-9, RF-11 |
| `frontend/src/api/municipalities.ts` | Crea | `createMunicipalitiesFetcher({ fetch, setTimer, clearTimer, timeoutMs })` con el patrón de `publicAssets.ts`; `suggestionListSchema`; `ThrottledError(retryAfterSeconds)`; clasificación del fallo; `fetchMunicipalitySuggestions` (instancia real, 10 s) | RF-2, RF-5, RF-13 |
| `frontend/src/api/municipalities.test.ts` | Crea | Dirección relativa, texto codificado, `credentials: "omit"`, esquema (válida, tipos erróneos, fuera de rango, de más y de menos), 200 que no es JSON, 400, 405, 429 con y sin `retry_after` válido, sin red, tiempo máximo y aborto | RF-2, RF-5, RF-13 |
| `frontend/src/search/usePlaceSuggestions.ts` | Crea | `createPlaceSearch({ fetchSuggestions, setTimer, clearTimer, isMapReady, onCenter, logError })`: junta la transición, el planificador de la 006 (300 ms) y la petición, y expone `getState`, `subscribe`, `dispatch` y `cancel`; y el hook `usePlaceSearch` (crea el controlador una vez, se suscribe con `useSyncExternalStore` y cancela al desmontar) | RF-2, RF-5, RF-7, RF-9, RF-11 |
| `frontend/src/search/usePlaceSuggestions.test.ts` | Crea | Flujo con reloj y `fetch` falsos (definidos en el propio test) que respeta `AbortSignal`: espera, una sola petición viva, respuesta tardía, Intro pendiente, borrar, ocultar, 429 sin reintento y «Reintentar» | RF-2, RF-5, RF-6, RF-7, RF-11 |
| `frontend/src/search/PlaceField.tsx` | Crea | Cuadro combinado, «Borrar lugar», lista con estado, opciones y cita; el hook `useListBox` (interno, no exportado) lee los rectángulos al abrir y cuando cambian de tamaño la zona del mapa o la ventana, y aplica `listBox`. Solo traduce eventos de teclado y ratón a `dispatch` | RF-1, RF-3, RF-4, RF-5, RF-6 |
| `frontend/src/search/PlaceField.test.ts` | Crea | Marcado con `renderToStaticMarkup`: roles, atributos, nombres, opciones, estado, cita y texto sin interpretar | RF-1, RF-3, RF-5, RF-6 |
| `frontend/src/map/centering.ts` | Crea | `equalAreaRadiusMeters`, `freeZoneFrom(rects)`, `minRequestableZoom`, `centering(input)` → `{ center, zoom }`; `listBox(measures)` → `{ top, left, width, maxHeight, optionsMaxHeight }`; `assetsRequestKey(bounds, filters)` y `canReuseLoaded(request, lastKey, nextKey)` | RF-4, RF-8, RF-10 |
| `frontend/src/map/centering.test.ts` | Crea | Radio, zoom por condición, prioridad, centro en la zona libre, valores no válidos y zona libre sin sitio; `listBox` en los cinco anchos con el panel plegado y desplegado; reutilización del cuadro | RF-4, RF-8, RF-10 |
| `frontend/src/search/FilterBar.tsx` | Modifica | Raíz `data-filter-bar` con `h-40` y `min-[900px]:h-30`; un bloque con el formulario y los chips (las clases de fila de hoy); la fila «Dónde» al final (`data-place-row`, `h-13 shrink-0`, `min-[900px]:w-[400px]`), que recibe el campo como `children` | RF-1, RF-12 |
| `frontend/src/search/FilterBar.test.ts` | Modifica | La fila «Dónde» es la última hija de la barra y contiene a sus hijos; el recuento de botones no cambia sin hijos | RF-1 |
| `frontend/src/styles/fold.css` | Modifica | `--fold-bar-gap: 4px` solo en la regla base; el bloque ancho solo cambia `--fold-bar-left`; comentarios al día | RF-12 |
| `frontend/src/styles/fold.test.ts` | Modifica | Lee las clases nuevas (`data-filter-bar`, `data-place-row`): el hueco es el relleno inferior de la barra, en píxeles de Tailwind. Quita `FILTER_BAR`, `expect(16 * 4)` y los tests de los chips como última fila | RF-12 |
| `frontend/src/state/foldState.test.ts` | Modifica | `FILTER_BAR_NARROW_PX` y `FILTER_BAR_WIDE_PX` salen de `FilterBar.tsx?raw`; el umbral sale de la fórmula; se recalculan el 211 y el caso de 375 × 540 | RF-12 |
| `frontend/src/i18n/es.ts` | Modifica | Bloque `place`: etiqueta, marcador, «Borrar lugar», nombre de la lista, «Buscando…», sin resultados, número de resultados, 429 en singular y plural, error genérico, «Reintentar» y mapa no disponible | RF-1, RF-3, RF-5, RF-6, RF-9 |
| `frontend/src/pages/MapPage.tsx` | Modifica | `usePlaceSearch`; `PlaceField` como hijo de `FilterBar`; ocultar al plegar la barra y al fallar el estilo; foco al círculo «Filtros» al plegar; `mapReadyRef`; `onCenter` con `freeZoneFrom` y `centering`; `centerRequest`; reutilización en el `moveend` que sigue a un centrado | RF-7 a RF-11 |
| `frontend/src/map/MapView.tsx` | Modifica | Prop `centerRequest: { center, zoom, id } \| null` → `easeTo({ center, zoom, duration: 200 })` sin `essential`; marca la petición como atendida aunque no haya mapa | RF-8 |
| `specs/026-municipality-search-ui/validation.md` | Crea | Evidencia de navegador y veredicto | RF-1 a RF-13 |
| `MEMORY.md` | Modifica | Al cerrar la spec | — |

No se tocan: `foldState.ts`, `foldView.ts`, `notice.css`, `index.css`, `freeZoneTop.ts`, `useFreeZoneTop.ts`, `scheduler.ts`, `loadAssets.ts`, `publicAssets.ts`, `validate.ts`, `backend/`, `backend/openapi.json`, `schema.gen.ts`, `package.json` ni su fichero de bloqueo. Si una tarea necesitara un fichero que no está en esta tabla, se para y se avisa.

## Modelo de datos y migraciones
Ninguno.

## Contrato de API
Se usa el de la 012 sin cambios.
- **Petición:** `GET /api/v1/public/municipalities/?q=<texto>`. Dirección relativa (el proxy de Vite la lleva al backend). El texto va codificado con `URLSearchParams` (el espacio pasa a `+` y `&` a `%26`). `credentials: "omit"`, sin cabeceras propias.
- **Permisos:** el anónimo y el usuario ven lo mismo; no hay recurso ajeno.
- **200:** se valida con `suggestionListSchema`, un `z.strictObject` con:
  - `results`: lista de 8 elementos como máximo;
  - en cada elemento, `ine_code`, `name` y `province` como texto no vacío;
  - `latitude` entre −90 y 90 y `longitude` entre −180 y 180, como `z.number()` (que en zod 4 no admite infinitos; un test con `1e999` lo comprueba);
  - `area_hectares`: número positivo y obligatorio, sin admitir `null`, como el contrato; sin él la respuesta es inválida (D-6);
  - `attribution` como texto no vacío.
  Sin rectángulos de España. Si no encaja, se lanza `InvalidResponseError` y se muestra el error genérico; nunca se usa a medias.
- **429:** el cuerpo se valida con `{ code, params?, retry_after: entero ≥ 1 }` y se lanza `ThrottledError(retry_after)`. Sin JSON o sin un `retry_after` válido es error genérico.
- **400, 405, otro estado, sin red, tiempo máximo (10 s, `runWithTimeout`) o cuerpo que no es JSON:** error genérico. El cuerpo de un error que no sea 429 no se lee, y ningún texto del servidor llega a la pantalla.
- **Aborto:** el `AbortError` sale tal cual y el controlador lo descarta.
- **Tipo:** el del esquema (`z.infer`); coincide con el generado, que marca los seis campos como obligatorios.

## Lógica

### Texto (`placeSearch.ts`)
- `stripInvisible` se aplica en la transición a todo lo que llega del campo, sea tecleado o pegado.
- El campo muestra el texto limpio sin recortar, para poder teclear «La Z».
- `placeQuery` recorta y cuenta puntos de código. El `maxLength={64}` del campo cuenta unidades UTF-16, así que nunca deja pasar más de 64 puntos de código.

### Estado (`placeSearch.ts`)
`PlaceSearchState`: `text`; `query` (texto válido o `null`); `phase` (`idle`, `pending`, `results`, `empty`, `throttled`, `failed` o `mapUnavailable`); `open`; `results`; `attribution`; `activeIndex` (`null` o un índice); `pickWhenReady` (Intro con la petición pendiente); `chosen` (tras elegir, nada reabre la lista hasta editar); `retryAfterSeconds`.

Efectos: `schedule`, `runNow`, `cancel` y `center(suggestion)`.

| Evento | Resultado |
|---|---|
| `edited(raw)` | Limpia el texto; `chosen` y `pickWhenReady` a falso; `activeIndex` a `null`. Si `query` es `null`: `idle`, lista cerrada, sin resultados, efecto `cancel`. Si no: `pending`, lista abierta, conserva los resultados que hubiera, efecto `schedule` |
| `responded(query, list, mapReady)` | Se ignora si `query` no es la actual o si `phase` no es `pending` (cubre elegir, Escape, borrar y ocultar). Si no: `results` o `empty`, con la cita. Con `pickWhenReady` y resultados, sigue como `choose(0)` |
| `failed(query, failure)` | Misma guarda. `throttled` con los segundos o `failed`; sin resultados; `pickWhenReady` a falso; nunca reintenta solo |
| `arrowDown` / `arrowUp` | Solo con la lista abierta y resultados. Abajo: de `null` a 0, y después hasta n−1 sin dar la vuelta. Arriba: de `null` a n−1, y después hasta 0 sin dar la vuelta |
| `enter(mapReady)` | Con la lista cerrada, nada. Con opción activa, `choose(activa)`. Si `pending`, `pickWhenReady` a verdadero (la petición pendiente gana a los resultados viejos que se ven). Si hay resultados, `choose(0)` |
| `choose(index, mapReady)` | Si el mapa no está cargado: `mapUnavailable`, lista abierta con las opciones y el texto igual, sin efectos. Si lo está: el texto pasa a ser el nombre, lista cerrada, `chosen`, `idle`, sin resultados; efectos `cancel` y `center` |
| `escape` y `dismissed` (el foco sale del conjunto campo, «Borrar lugar» y lista, D-16) | Lista cerrada, `idle`, `pickWhenReady` a falso; efecto `cancel` si estaba `pending`; el texto se conserva |
| `clear` | Texto vacío, `query` a `null`, `idle`, lista cerrada, `chosen` a falso; efecto `cancel`. El foco al campo lo pone `PlaceField` |
| `hidden` (barra plegada) | Igual que `escape`, pero conserva el texto y `chosen` |
| `retry` | Solo en `failed` con `query`: `pending`, lista abierta; efecto `runNow` |

`placeStatusText(state)` devuelve:
- `pending`: «Buscando…»;
- `results`: el número de resultados («1 municipio», «N municipios»), solo para la región oculta (D-17);
- `empty`: «No hay municipios con ese nombre»;
- `throttled`: el texto de los segundos, en singular o plural;
- `failed`: el genérico;
- `mapUnavailable`: el aviso del mapa;
- `idle`: la cadena vacía.

### Controlador (`usePlaceSuggestions.ts`)
- El planificador se crea con `delayMs: 300`, una constante propia y no `REQUEST_DELAY_MS`, aunque valga lo mismo.
- `run` lee la `query` del estado en ese momento, llama a `fetchSuggestions(query, signal)` y, si la petición sigue siendo la actual, despacha `responded` (con `isMapReady()`) o `failed`. Los abortos y las peticiones viejas se descartan.
- Un error desconocido se registra con `logError` y se trata como genérico.
- `enter` y `choose` del campo reciben `isMapReady()` dentro del controlador.

### Colocación de la lista (`centering.ts`, `listBox`)
Entrada, en píxeles de la ventana: `layout`; los rectángulos de la zona del mapa, la atribución (si existe), el zoom (si existe), el campo «Dónde» y la zona pulsable del círculo «Resultados» (si existe); y el alto de la cabecera y el pie de la lista (estado y cita), medido.
- **Por debajo de 900 px:** `top = max(zona.top + 24, atribución.bottom + 4)`; `left = zona.left + 48` (a la derecha de la zona del círculo «Filtros», 44 px, con 4 de margen); `right = zoom.left − 8`; sin zoom, `zona.right − 8`.
- **Desde 900 px:** `top = campo.bottom + 4`; `left` y `right` como el campo, dentro de la columna de 400 px.
- **Abajo:** `zona.bottom − 8`. Si la lista se solapa en horizontal con la zona pulsable del círculo «Resultados» (desplegado o plegado, en los dos diseños), el límite pasa a `círculo.top − 8`.
- `maxHeight = límite − top`. `optionsMaxHeight = min(5 × 44, maxHeight − cabecera y pie)`, sin bajar de 0. Las opciones a la vista son `floor(optionsMaxHeight / 44)`; la zona de opciones se desplaza dentro de su altura.
- Cálculo con las medidas nuevas, a comprobar en el navegador (medir): 375 × 667 con el panel desplegado, unos 130 px libres (unas 2 opciones); 667 × 375, unos 83 px; 899 × 574, unos 64 px; 1280 × 800, 5 opciones. Si no cabe ni una opción entera, se para.

### Centrado (`centering.ts`)
- **Radio:** `r = √(A_ha × 10 000 ÷ π)` en metros.
- **Zona libre**, con `freeZoneFrom(rects)` en píxeles del contenedor del mapa: `left`, el borde derecho del panel desde 900 px con el panel desplegado, y 0 si no; `top`, el borde inferior de la atribución, y 0 sin ella; `right`, el borde izquierdo del zoom, y el ancho sin él; `bottom`, el borde superior del panel por debajo de 900 px con el panel desplegado, y el alto si no. El panel plegado no cuenta.
- **Mercator de MapLibre:** tamaño del mundo `S(z) = 512 × 2^z` px; metros por píxel `2πR·cos φ ÷ S(z)`, con `R = EARTH_RADIUS_METERS` de `geodesy.ts`.
- **Condición 1:** `D = min(anchoLibre, altoLibre) − 2 × 8` y `z_fit = log2(D · 2πR·cos φ ÷ (2r · 512))`. Si `D ≤ 0`, la condición no se cumple con ningún zoom.
- **Centro:** el punto P del municipio va al centro `(fx, fy)` de la zona libre. El centro del mapa en píxeles del mundo es `P + (W/2 − fx, H/2 − fy)`, con W × H el tamaño del contenedor entero. De ahí salen el `center` devuelto y los límites visibles (`boundsAt(z)`).
- **Condición 3 (cota):** `minRequestableZoom` busca por bisección en [0, 22], con tolerancia de 0,01, el menor zoom con `requestBox(boundsAt(z)).kind === "ok"`, y devuelve el extremo superior. `requestBox` ya amplía los límites 2 km y los redondea hacia fuera, así que la cota se calcula sobre el cuadro pedido, sin copiar 2 200 ni el margen.
- **Zoom final:** `min(14, z_fit)`, o la cota si `D ≤ 0`; después, `max(z, z_cota)`: la cota gana (D-10), aunque pase de 14. El área llega ya validada por el esquema, así que la función no tiene rama para un área ausente o no válida (D-6).
- **Salida:** `{ center: [lng, lat], zoom }`.

### Reutilización del cuadro (`centering.ts`)
- `assetsRequestKey(bounds, filters)`: `boxToQuery(box)` más `filtersQuery`, o `null` si `requestBox` no da `ok`.
- `canReuseLoaded(request, lastKey, nextKey)`: verdadero solo si `request.kind === "loaded"`, `nextKey` no es `null` y `nextKey === lastKey`.

### `MapPage`
- Guarda `lastKeyRef` al lanzar cada petición de bienes. Al centrar, pone `centeringRef` a verdadero. En el siguiente `moveend`, si se puede reutilizar, no planifica: reescribe el `visibleBounds` de la respuesta cargada (las tarjetas son las de la zona nueva); si no, planifica como siempre. La bandera se limpia en cada `moveend`.
- **Mapa cargado:** `mapReadyRef` pasa a verdadero en `handleReady` (evento `load`, estilo incluido) y a falso en `handleStyleFailed` y `handleStyleRetry`; tras «Reintentar» con éxito, `onReady` lo pone a verdadero.
- **Plegado:** al pulsar el círculo «Filtros» con la barra desplegada, `MapPage` despacha `hidden` (cancela y cierra) y enfoca `.fold-button[data-piece="bar"]` antes de desmontar la barra. `handleStyleFailed` también despacha `hidden`. Sin efectos que llamen a `setState`.

## Interfaz
- **Fila «Dónde»:** etiqueta `sr-only` «Dónde» asociada al campo, distinta de «Buscar por título»; marcador visible; `type="text"`, `role="combobox"`, `aria-autocomplete="list"`, `aria-expanded`, `aria-controls="place-listbox"` y `aria-activedescendant="place-option-N"` con una opción activa; `maxLength={64}`, `autoComplete="off"`, `spellCheck={false}`, `enterKeyHint="search"` y sin `name`; campo de 48 px (`.field`) y «Borrar lugar» con la clase `.eye`, de 44 × 44 px, `type="button"`, solo con texto.
- **Teclado:** flechas e Intro con `preventDefault`; Intro se ignora durante la composición de un IME; Escape solo actúa con la lista abierta; la lista se cierra cuando el foco sale del conjunto campo, «Borrar lugar» y lista (`onBlur` del contenedor con `relatedTarget` fuera de él, D-16); con la lista abierta, Tab pasa del campo a «Borrar lugar» y a «Reintentar» si está.
- **Ratón y tacto:** las opciones llevan `onMouseDown` con `preventDefault`, para que el campo no pierda el foco, y `onClick` → `choose`. Tras elegir o borrar, el campo recibe el foco.
- **Lista:** `position: fixed` con el estilo de `useListBox` y `z-[15]` (encima del panel y de los círculos, por debajo del aviso, que tiene 20); superficie blanca; fila de estado visible arriba (sin texto con resultados); el anuncio lo hace una región `role="status"` `sr-only`, siempre montada junto al campo; zona de opciones `role="listbox"` con su nombre accesible y desplazamiento propio; cada opción `role="option"` de 44 px como mínimo, con `aria-selected` en la activa, el nombre con `truncate min-w-0` y la provincia con `shrink-0`, pintados como nodos de texto; la cita al pie, fuera de la zona que se desplaza, solo con resultados; «Reintentar» solo en `failed`; la opción activa se mantiene a la vista con `scrollIntoView({ block: "nearest" })`.
- **Estados:** carga («Buscando…» desde la pulsación hasta la respuesta, incluida la espera), vacío, 429, error genérico con «Reintentar» y mapa no disponible. Con menos de 2 caracteres, nada.
- **Movimiento:** `easeTo` de 200 ms. Con movimiento reducido, MapLibre pone la duración a cero sin `essential`, como el reinicio de la vista de la 006. La lista aparece sin animación.
- **Móvil primero:** se diseña a 375 px. La lista no tapa el zoom, la atribución ni la zona de ningún círculo.

## Recálculo de la 020
- **`FilterBar`:** raíz `flex h-40 shrink-0 flex-col py-1 min-[900px]:h-30 min-[900px]:pt-0`, con `data-filter-bar`; primer bloque `flex min-h-0 flex-1 flex-col min-[900px]:flex-row min-[900px]:items-center min-[900px]:gap-3`, con el formulario y los chips sin cambios; fila «Dónde» `flex h-13 shrink-0 items-end px-3 min-[900px]:w-[400px]`, con `data-place-row`. Cuentas: por debajo de 900 px, 4 + 100 + 52 + 4 = 160; desde 900 px, 0 + 64 + 52 + 4 = 120.
- **`fold.css`:** `--fold-bar-gap: 4px` (el relleno inferior de la raíz, bajo la fila «Dónde», en los dos diseños) y `--fold-bar-left` sin cambios (0 y 400 px). La zona del círculo «Filtros» queda en y 212–256 a 375 × 667 y en y 172–216 (x = 400) a 1280 × 800 (medir).
- **`fold.test.ts`:** convierte las clases de espaciado de Tailwind a píxeles (`N × 4`); comprueba que el hueco es el relleno inferior de la raíz y que la fila «Dónde» es el último bloque; que el bloque ancho no vuelve a declarar el hueco y que el formulario y la fila miden 400 px desde 900 px; quita `FILTER_BAR`, `expect(16 * 4).toBe(FILTER_BAR.wide)` y los dos tests de los chips como última fila.
- **`foldState.test.ts`:** alturas de la barra leídas de `FilterBar.tsx?raw` (`h-40` → 160, `min-[900px]:h-30` → 120); umbral `56 + barra + CONTROLS_EXTENT_PX + 15 × REM_PX` (= 574 hoy, sin escribirlo): plegado en el umbral − 1 y desplegado en el umbral; la zona de 211 pasa a calcularse; el caso de la `rem` de 20 px pasa de 375 × 540 a 375 × 600, porque con la barra nueva 540 ya tapa; los nombres de los tests, sin cifras viejas.
- **`foldState.ts`:** no cambia; la regla recibe la altura de la zona leída de la página.
- **El aviso:** `useFreeZoneTop` ya observa el contenedor del mapa y vuelve a publicar `--free-top`. Se comprueba en el navegador; `freeZoneTop.ts` no cambia.

## Decisiones
| Decisión | Opciones | Elegida | Qué evita | Coste |
|---|---|---|---|---|
| D1. Dónde vive el estado de la búsqueda | A) `useReducer` en `PlaceField`. B) Controlador sin React creado en `MapPage`, con red y temporizadores inyectados | B | Con A, plegar la barra la desmonta y se pierde el texto, y el flujo no se prueba sin DOM | Un hook más con `useSyncExternalStore` |
| D2. Espera y cancelación | A) Temporizador propio. B) `createRequestScheduler` de la 006 | B | Duplicar la espera, el aborto y el descarte por secuencia | Constante de 300 ms propia, separada de la de los bienes |
| D3. Qué se ve mientras se espera la respuesta | A) Vaciar la lista en cada pulsación. B) Conservar las opciones anteriores con «Buscando…»; la opción activa se reinicia e Intro espera | B | Que la lista parpadee sobre el mapa en cada tecla | Con el ratón se puede elegir una opción del texto anterior |
| D4. Cómo se coloca la lista | A) CSS con desplazamientos fijos (copiaría el margen de 10 px de MapLibre). B) Función pura sobre rectángulos medidos, aplicada con `position: fixed` | B | Números copiados de MapLibre y una lista que no sigue al panel ni al giro | Un observador más; sin test de layout |
| D5. Choque con el círculo «Resultados» | A) Estrechar la lista. B) Acortarla hasta 8 px sobre la zona del círculo cuando se solapan en horizontal | B | Con A, a 375 px no cabría a ningún lado (el círculo va centrado) | En móvil con el panel desplegado caben pocas opciones |
| D6. Anuncio del estado | A) Región visible dentro de la lista, que se monta al abrirla. B) Región `sr-only` siempre montada | B | Perder el primer anuncio, que llega cuando la región se monta | El texto puede estar dos veces en el DOM |
| D7. Cómo se centra | A) `cameraForBounds` y `fitBounds` de MapLibre con relleno. B) Mercator propio y `easeTo({ center, zoom })` | B | Lógica sin test (necesita el mapa) y el relleno persistente de MapLibre, que movería el reinicio de la vista | Supone teselas de 512 px y el radio de MapLibre (navegador, ±2 px) |
| D8. Rectángulo de la zona libre | A) Bajo los 118 px de los controles, a todo el ancho. B) Bajo la atribución y a la izquierda del zoom | B | Con A, a 667 × 375 quedan unos 41 px de alto | El círculo puede pasar bajo el círculo «Filtros» |
| D9. Cota de la zona máxima | A) Fórmula cerrada con 2 200 celdas y el margen copiados. B) Bisección sobre `requestBox` | B | Copiar números y redondeos de la 006 | Unas 20 llamadas a `requestBox` por elección |
| D10. Una petición de bienes solo si cambia el cuadro | A) Comparar en todos los `moveend`. B) Solo en el que sigue a un centrado, reutilizando la respuesta cargada con la zona visible nueva | B | Cambiar la 006 y el «una por pulsación» de la 020 | Si MapLibre no emite `moveend`, la bandera alcanza al siguiente movimiento, y solo si su cuadro es el mismo |
| D11. 429 sin `retry_after` válido | A) Aviso sin segundos. B) Error genérico | B | Un aviso sin el dato que pide la spec | Se pierde el matiz del límite |
| D12. Credenciales | A) `same-origin`. B) `omit`, como la lista de la 006 | B | Enviar cookies a una lectura sin sesión (012) | Ninguno |
| D13. Mapa cargado | A) Prop de estado de `MapView`. B) `mapReadyRef` en `MapPage` desde `onReady`, el fallo y el reintento | B | Cambiar el contrato de `MapView` y repintar | Depende de que `onReady` se llame en cada carga |
| D14. Cómo entra la fila en la barra | A) `FilterBar` conoce las props del buscador. B) `children` en la fila «Dónde» | B | Acoplar la barra al buscador (la 024 lo reutiliza) | Entre la T6 y la T7, la fila está vacía |
| D15. Ficheros nuevos | A) Un módulo por responsabilidad (texto, controlador, hook, lista, reutilización). B) Los módulos de la lista acordada: texto y estado en `placeSearch.ts`; controlador y hook en `usePlaceSuggestions.ts`; geometría de la lista y reutilización del cuadro en `centering.ts`; hook de la lista dentro de `PlaceField.tsx` | B | Salirse de la lista de ficheros acordada | Módulos más largos; `centering.ts` mezcla geometría del mapa y de la lista; si el corte es limpio, `centering.ts` se divide en módulos hermanos de `map/` y se anota en la validación |
| D16. Reloj de los tests | A) Un `fakeClock` común en `testing/`. B) Un reloj mínimo en cada test nuevo | B | Un fichero fuera de la lista | Cuarta copia del reloj (deuda anotada en la validación) |

## Blast radius
- `FilterBar.tsx` cambia de estructura. `FilterBar.test.ts` toma el primer `input` (sigue siendo el de la 008) y cuenta los botones sin hijos, así que no cambia. Los patrones de `fold.test.ts` que leen la raíz se reescriben.
- `foldState.test.ts`: 211, 521/522 y 375 × 540 cambian; las transiciones no.
- `MapPage.tsx` no tiene test. `handleMoveEnd` cambia solo tras un centrado, y la regresión de la 006 y la 020 se ve en el navegador.
- `MapView.tsx`: prop nueva opcional; el reinicio de la vista y el reintento no cambian.
- Las medidas de `specs/020/` quedan desfasadas. No se editan: esta spec las sustituye.

## Riesgos
| Riesgo | Mitigación |
|---|---|
| Con la barra de 160 px, la zona del mapa a 667 × 375 mide 159 px, con 118 de controles, y la lista tiene sitio para una o dos opciones, menos de las «2 o 3» de D-1 | La T5 y la T7 lo miden; con una o dos opciones enteras se sigue y se documenta con la medida; se para solo si no cabe una entera |
| `easeTo` sin movimiento puede no emitir `moveend` | D10; el navegador cuenta las peticiones eligiendo dos veces el mismo municipio |
| Los límites que da MapLibre tras `easeTo` difieren de los calculados y la cota cae justo en el borde | Se toma el extremo superior de la bisección (+0,01); se comprueba en vitest, porque Cáceres (175 022,91 ha) no llega a la cota en ninguno de los tres anchos |
| El aviso queda por debajo de la lista si `position: fixed` crea otro orden de apilamiento | Se mide con el aviso provocado y la lista abierta |
| React mueve el cursor al final cuando la limpieza cambia el valor | Solo ocurre al pegar o teclear un invisible; aceptado |
| Tercera copia de `readJson` y del envoltorio de `TypeError` en `municipalities.ts` (ya están en `publicAssets.ts` y en `session.ts`) | Extraer exige tocar ficheros fuera de la lista: queda como deuda anotada en la validación y en `MEMORY.md`, con la extracción como tarea posterior |

## Estrategia de tests
| RF | Cómo se verifica |
|---|---|
| RF-1 | vitest: marcado de `PlaceField` (nombre «Dónde» distinto del de la 008, `maxlength`, `autocomplete`, `spellcheck`, sin `name`) y fila última en `FilterBar.test.ts`; navegador: barra de 160 y 120 px (±1), fila dentro de la barra sin cortar el círculo, el campo ni los chips, campo ≥ 44 px, en los cinco anchos |
| RF-2 | vitest: limpieza y recorte de `placeSearch`, transición (`schedule` y `cancel`), controlador (nada antes de 300 ms y una petición a los 300; tecleo rápido con una sola viva; respuesta tardía descartada) y `municipalities` (dirección codificada); navegador: lista de red |
| RF-3 | vitest: transición (flechas, límites, Intro, Escape, salida del foco) y marcado (roles, `aria-activedescendant`, 8 opciones, cita fuera de la zona que se desplaza, texto sin interpretar); navegador: árbol de accesibilidad, 5 de 8 a la vista y recorrido con teclado |
| RF-4 | vitest: `listBox` en los cinco anchos, con el panel plegado y desplegado; navegador: rectángulos de la lista frente a la atribución, el zoom, el aviso y los círculos, con 1, 3, 5 y 8 resultados |
| RF-5 | vitest: transición y `placeStatusText` por resultado; controlador (429 sin reintento, «Reintentar» → `runNow`); `municipalities` (clasificación); navegador: petición real, sin resultados, 429 real y red cortada |
| RF-6 | vitest: `clear` (vacía, cancela y cierra) y botón solo con texto, con su nombre; navegador: 44 × 44, foco al campo y ninguna petición |
| RF-7 | vitest: `choose` (cierra, bloquea hasta editar), `enter` pendiente (elige la primera si el texto no cambió, y nada si se edita); navegador |
| RF-8 | vitest: `centering` y `freeZoneFrom`; navegador: municipio pequeño, mediano y Cáceres a 375 × 667 (panel desplegado y plegado), 667 × 375 y 1280 × 800, centro ±2 px y nunca «Acerca el mapa» |
| RF-9 | vitest: `choose` con el mapa sin cargar → `mapUnavailable`, sin `center`; navegador: estilo retrasado |
| RF-10 | vitest: reutilización del cuadro; navegador: lista de red (una petición fuera de la zona, ninguna con el mismo cuadro) |
| RF-11 | vitest: `hidden` (cierra, cancela y conserva el texto y `chosen`); controlador (petición abortada); navegador: árbol, Tab y foco al círculo |
| RF-12 | vitest: `fold.test.ts` y `foldState.test.ts` con las medidas leídas de `FilterBar.tsx`; navegador: los cinco anchos, los dos estados de la barra, 899 × 573 y 899 × 574, el círculo «Filtros» y el aviso |
| RF-13 | vitest con prueba de mecanismo: esquema y petición; navegador: red solo al origen y almacenamiento local, de sesión y cookies sin cambios |

## Afirmaciones no verificadas
- Que `z.number()` de zod 4.6.7 rechaza `Infinity` y `NaN`: el test con `1e999` lo comprueba; si no, se añade `refine(Number.isFinite)`.
- Que MapLibre 6.14.0 usa un mundo de `512 × 2^z` px y un radio de 6 371 008,8 m: se comprueba con Context7 o en el contenedor en la T4 y con el navegador (±2 px); nunca con código de librerías fuera del repositorio.
- Que `easeTo` sin `essential` tiene duración cero con movimiento reducido (lo dice un comentario de `MapView.tsx`), y si emite o no `moveend` cuando no hay movimiento.
- Que `\p{Cs}` con la bandera `u` reconoce un sustituto suelto en V8.
- Que `maxLength` cuenta unidades UTF-16 en Chrome.
- La altura de la fila de estado y de la cita, el margen de 10 px del zoom y las posiciones de la atribución con la barra nueva (medir).
- Que el aviso (`z-index` 20 dentro de `notice-host`) pinta encima de una lista `fixed` con `z-index` 15.

## Skills que aplican
- sdd (fases, tareas y validación).
- frontend-design (no se necesitó: sin estética nueva).
