# Plan 024 — Página de inicio
Spec: specs/024-home/spec.md (aprobada)

## Resumen
Solo frontend. Sin dependencias nuevas, sin cambios en `backend/`, `backend/openapi.json`, `frontend/src/api/schema.gen.ts` ni `package.json` y su fichero de bloqueo. Los únicos binarios nuevos son las 8 fotos del collage.

El plan se apoya en siete ideas:
- **Rutas.** `/` deja de redirigir y muestra la página de inicio; `/map/` sigue sustituyéndose por `/map`. El logo lleva a `/`. `/legal` y `/privacy` llegan con sus páginas en la última tarea.
- **Una sola copia de cada pieza.** El campo «Buscar por título» y los chips de categoría pasan a componentes compartidos que usan la barra del mapa y la página de inicio. El buscador de municipios es el mismo `PlaceField` con el mismo controlador de la 026. Solo se le añade una colocación de la lista bajo el campo, sin mapa.
- **Elegir sin mapa sin tocar la máquina.** La página de inicio crea el controlador de la 026 con un puente propio: el mapa «siempre está listo» y «centrar» solo guarda el lugar elegido. Así no existe la fase «mapUnavailable» en la página de inicio, y los casos de la 026 no cambian.
- **Entrega de un solo uso en memoria.** Un almacén creado en `main.tsx` e inyectado en `AppShell` (como el navegador) guarda lo puesto entre «Buscar» y el montaje del mapa. El mapa lo lee sin borrarlo al pintarse y lo da por usado en un efecto que no hace nada si se repite. Así aguanta StrictMode, recargar lo vacía y Atrás o Adelante no lo encuentran.
- **Arranque del mapa ordenado (D-18).** El texto y la categoría válidos son el estado inicial de los filtros. Si hay lugar, al cargar no se piden bienes de la vista inicial: se centra al momento y la única petición sale del `moveend` que sigue.
- **Fotos como fondos CSS.** Fondos de `div` decorativos con tamaño fijado por CSS: sin icono de imagen rota, sin salto de maquetación y sin descargar en móvil las 4 que no se ven (sus fondos solo se declaran dentro de la media query ancha).
- **Lógica pura primero.** La validación de la llegada, la regla de «Buscar», la regla de Intro, la colocación de la lista sin mapa, la entrega y el arranque son funciones o pequeños controladores sin React, con vitest. La interfaz se comprueba en el navegador.

### Lo que hoy apunta a `/` o depende de ello (D-1)
| Sitio | Hoy | Con esta spec |
|---|---|---|
| `app/route.ts` | `/` y `/map/` → `redirectToMap` | `/` → `home`; `/map/` → `redirectToMap` |
| `main.tsx` | `replaceState` a `/map` para `redirectToMap` | Solo para `/map/`; en T10, también `/legal/` y `/privacy/` |
| `app/TopBar.tsx` | Logo a `/map` | Logo a `/` |
| `app/AppShell.tsx` (`leaveToMap`) | Entrar, registrarse o abrirlas con sesión → `replace("/map")` | Sin cambios |
| `app/NotFoundPage.tsx` | «Ir al mapa» a `/map` | Sin cambios |
| Salir (009) | No cambia de página | Sin cambios |
| `app/route.test.ts` | Caso «normaliza la raíz»: `/` → `redirectToMap` | `/` → `home` |
| `app/TopBar.test.ts` | Caso «la marca es un enlace a /map» | Enlace a `/` |

## Archivos y responsabilidades
| Archivo | Crea/Modifica | Responsabilidad | RF |
|---|---|---|---|
| `frontend/index.html` | Modifica | Descripción, `og:title`, `og:description`, `og:type`, `og:locale`, `og:site_name`; se quita la preconexión; se conservan icono, color de tema y esquema (T1) | RF-9 |
| `frontend/src/app/indexHtml.test.ts` | Modifica | El caso de la preconexión pasa a prohibir preconexiones y cualquier `href`/`src` de terceros; casos nuevos de descripción (70–160 puntos de código) y Open Graph (T1) | RF-9 |
| `frontend/src/app/route.ts` | Modifica | Rutas `home` (T2), `legal`, `privacy`, `redirectToLegal`, `redirectToPrivacy` (T10) | RF-1 |
| `frontend/src/app/route.test.ts` | Modifica | `/` → `home`; rutas nuevas y sus variantes 404 (`/home`, `/legal/x`, `/LEGAL`, `/legal//`, `//legal`, `/legal.html` y lo mismo con `privacy`) | RF-1 |
| `frontend/src/main.tsx` | Modifica | Crea la entrega (`createSearchHandoff`) y la pasa a `AppShell` (T5); redirecciones de `/legal/` y `/privacy/` (T10) | RF-1, RF-6 |
| `frontend/src/app/AppShell.tsx` | Modifica | Página `home` (T2); entrega y `launchSearch` (T5, T7); páginas legales (T10) | RF-1, RF-5, RF-11 |
| `frontend/src/app/TopBar.tsx` | Modifica | Logo a `/` (T2); usa `AppLink` (T10) | RF-1 |
| `frontend/src/app/TopBar.test.ts` | Modifica | La marca enlaza a `/` | RF-1 |
| `frontend/src/app/AppLink.tsx` | Crea (T10) | Enlace que navega sin recargar salvo con modificador (tercer uso de `followLink`: barra, página de inicio y pie) | RF-1, RF-2, RF-10 |
| `frontend/src/pages/HomePage.tsx` | Crea | Contenedor con desplazamiento; `main` con cabecera (collage y tarjeta), formulario, explicación; `footer` hermano de `main` | RF-2, RF-3, RF-4, RF-8, RF-10, RF-11, RF-12 |
| `frontend/src/pages/HomePage.test.ts` | Crea | Marcado: un h1, h2 de las secciones, nombres accesibles, un solo `form role="search"` sin anidar, sin «Quitar filtros», «Buscar» `type="submit"` con `btn`, «Ver el mapa» a `/map`, aviso, explicación y enlace de contacto | RF-2, RF-8, RF-11 |
| `frontend/src/search/TextSearchField.tsx` | Crea (T3) | Etiqueta, icono, campo `filter-text` (64, sin autocompletar ni corrector, sin `name`) y «Borrar texto»; recibe la referencia del campo | RF-2 |
| `frontend/src/search/CategoryChips.tsx` | Crea (T3) | Los 12 chips con `aria-pressed`, marca y `scrollIntoView` al enfocar; sin el envoltorio del grupo (D-P6) | RF-2 |
| `frontend/src/search/FilterBar.tsx` | Modifica (T3) | Usa los dos componentes; conserva `data-filter-bar`, el `form role="search"`, el `div role="group"` y `data-place-row` con sus clases. Marcado idéntico | RF-2 |
| `frontend/src/map/listBox.ts` | Modifica (T4) | Añade `listBelowField(input)`; `listBox` no cambia | RF-3 |
| `frontend/src/map/listBelowField.test.ts` | Crea (T4) | Fórmulas, tope de 5, cabecera y pie restados, nunca negativo, con la página desplazada | RF-3 |
| `frontend/src/search/PlaceField.tsx` | Modifica | Prop opcional `placement` (`"mapZone"` por defecto, `"belowField"`) (T4); Intro solo se intercepta con la lista abierta; prop opcional `warning` con `aria-invalid`, `aria-describedby` y `role="alert"` (T7). Sin esas props, marcado idéntico | RF-3, RF-4, RF-11 |
| `frontend/src/search/placeSearch.ts` | Modifica (T7) | Añade `placeEnterTarget(state)` | RF-11 |
| `frontend/src/search/usePlaceSuggestions.ts` | Modifica (T6) | Estado inicial opcional en `createPlaceSearch` y en el hook | RF-5 |
| `frontend/src/landing/homeSearch.ts` | Crea | `homePlaceBridge`, `chosenPlace` (T4); `searchSubmission`, `placeWarningAfter` (T7) | RF-4, RF-11 |
| `frontend/src/landing/homeSearch.test.ts` | Crea | Elegir con el puente de la página de inicio (clic, Intro, Intro pendiente) y descarte; reglas de «Buscar», aviso e Intro | RF-4, RF-11 |
| `frontend/src/app/searchHandoff.ts` | Crea (T5) | `createSearchHandoff()` y `launchSearch` | RF-6, RF-11 |
| `frontend/src/app/searchHandoff.test.ts` | Crea (T5) | Idempotencia (StrictMode), consumo por id, doble envío | RF-6, RF-11 |
| `frontend/src/search/arrival.ts` | Crea (T5) | `parseArrival`, `arrivalFilters` (T5); `arrivalPlaceState` (T6) | RF-5, RF-7 |
| `frontend/src/search/arrival.test.ts` | Crea | Cada pieza: válida, ausente, de tipo erróneo, fuera de rango o de lista; independencia de piezas | RF-5, RF-7 |
| `frontend/src/api/municipalities.ts` | Modifica (T5) | Exporta `suggestionSchema` (misma regla que la 026, RF-13) | RF-7 |
| `frontend/src/state/arrivalStart.ts` | Crea (T6) | `arrivalOnReady`, `arrivalOnPlaceEvent` | RF-5, RF-6 |
| `frontend/src/state/arrivalStart.test.ts` | Crea (T6) | Secuencias de arranque y peticiones (prueba de mecanismo) | RF-5, RF-6 |
| `frontend/src/pages/MapPage.tsx` | Modifica | Lee y consume la entrega; filtros iniciales (T5); estado inicial del campo, lugar pendiente, centrado inmediato, descartes (T6) | RF-5, RF-6, RF-7 |
| `frontend/src/map/MapView.tsx` | Modifica (T6) | `CenterRequest.instant` → `easeTo` con duración 0 | RF-5 |
| `frontend/src/styles/home.css` | Crea (T8) | Collage: franja de 4 tiras y rejilla de 4 × 2 a 900 px, fondos `cover`, color sólido de respaldo | RF-12 |
| `frontend/src/styles/index.css` | Modifica (T8) | `@import "./home.css";` | RF-12 |
| `frontend/src/assets/landing/*.webp` | Crea (T8) | 8 fotos de 640 × 640 px, sin metadatos | RF-12 |
| `frontend/src/assets/landing/credits.json` | Crea (T8) | Por foto: fichero, categoría, autor, página, licencia; en T10 también es la fuente de la sección de créditos de `/legal`, sin cambios | RF-12, RF-10 |
| `frontend/src/landing/photos.test.ts` | Crea (T8) | La carpeta: 8 WebP, anotación completa, categoría válida, sin ficheros de más | RF-12 |
| `frontend/src/testing/webp.ts` | Modifica ? (T8) | Exportar la lectura de bloques para comprobar que las fotos no traen EXIF ni XMP | RF-12 |
| `frontend/src/landing/contact.ts` | Crea (T9) | `CONTACT_URL`, el destino que fija el responsable | RF-8 |
| `frontend/src/app/SiteFooter.tsx` | Crea (T10) | Pie: «Aviso legal», «Privacidad» y línea de créditos | RF-10 |
| `frontend/src/pages/LegalPage.tsx` | Crea (T10) | Página legal por clave (`legal` o `privacy`): h1, texto, «Volver al inicio» y pie; solo en `legal`, entre el texto y «Volver al inicio», `PhotoCredits` con `credits.json` importado | RF-10 |
| `frontend/src/landing/PhotoCredits.tsx` | Crea (T10) | Sección de nivel 2 «Créditos de las fotos»: presentación y una entrada por foto (autor como enlace a su página, licencia); recibe la anotación por parámetro | RF-10 |
| `frontend/src/pages/LegalPage.test.ts` | Crea (T10) | Marcado de las dos páginas y del pie; la sección de créditos: cada entrada del fichero aparece, sin entradas de más, ausente en `privacy`, texto escapado, «por cortesía» sin lenguaje de obligación | RF-10 |
| `frontend/src/i18n/es.ts` | Modifica | `home` (T2, T3, T4, T7, T9), `footer` y `legal` (T10; incluye el título y la presentación de los créditos de las fotos) | RF-2, RF-8, RF-10, RF-11 |
| `specs/024-home/validation.md` | Crea | Evidencia de navegador y veredicto | Todos |
| `MEMORY.md` | Modifica | Al cerrar la spec | — |

No se tocan: `FilterBar.test.ts`, `PlaceField.test.ts`, `placeSearch.test.ts`, `usePlaceSuggestions.test.ts`, `listBox.test.ts`, `fold.test.ts`, `foldState.test.ts`, `centering.ts`, `scheduler.ts`, `loadAssets.ts`, `NotFoundPage.tsx`, `LoginPage.tsx`, `RegisterPage.tsx`, `vite.config.ts`. Si una tarea necesita un fichero que no está en esta tabla ni marcado con «?», se para y se avisa.

## Modelo de datos y migraciones
Ninguno.

## Contrato de API
Sin cambios. Se usan la lista pública de bienes (006 y 008) y `GET /api/v1/public/municipalities/?q=` (012), igual que hoy. Permisos: el anónimo y el usuario con sesión ven lo mismo; no hay recurso ajeno.

## Lógica
- **`resolveRoute(pathname)`**: añade `home` (`/`), `legal`, `privacy`, `redirectToLegal` (`/legal/`) y `redirectToPrivacy` (`/privacy/`). Comparación exacta, como hoy.
- **`createSearchHandoff()`** → `{ offer(search: unknown), peek(): { id, search } | null, consume(id) }`. `offer` sustituye lo pendiente con un id nuevo. `peek` no modifica nada. `consume(id)` borra solo si el id coincide; repetirlo no hace nada.
- **`launchSearch({ handoff, navigator }, search)`**: si `navigator.getPath() !== "/"` no hace nada. Si no, `offer` y luego `navigate("/map")`. Una segunda pulsación ya ocurre en `/map` y no ofrece nada.
- **`parseArrival(raw: unknown)`** → `{ text, category, place }`, pieza a pieza (D-17), sin lanzar ni registrar:
  - texto: `string` de hasta 64 puntos de código (`[...text].length`, como `placeQuery`); si no, `""`;
  - categoría: una de `CATEGORY_CHIPS`; si no, `null`;
  - lugar: `suggestionSchema.safeParse` de la 026 (objeto estricto, texto no vacío, coordenadas en rango, superficie positiva; zod 4 rechaza infinitos, como ya prueba la 026); si no, `null`.

  `raw` que no es objeto: todo vacío.
- **`arrivalFilters(arrival)`** → `FilterState` (`{ category, text }`).
- **`arrivalPlaceState(arrival)`** → con lugar, `{ ...INITIAL_PLACE_STATE, text: place.name, chosen: true }`; sin él, `INITIAL_PLACE_STATE`. Lista cerrada, que no se reabre al enfocar (026, RF-7).
- **`arrivalOnReady(pending)`** → `{ pending: null, action: { kind: "center", place } | { kind: "requestNow" } }`. Con lugar: centrar al momento, sin pedir. Sin lugar: pedir ya. Se aplica una vez: la siguiente carga, tras «Reintentar», ya no tiene lugar.
- **`arrivalOnPlaceEvent(pending, event)`**: `edited` o `clear` descartan el lugar pendiente; lo demás lo conserva.
- **En `MapPage`**:
  - `useState(() => parseArrival(handoff.peek()?.search))` y `useEffect(() => consume(id), [])`;
  - filtros iniciales con `arrivalFilters` y `filtersRef` con `appliedFilters` de ellos;
  - `usePlaceSuggestions(bridge, arrivalPlaceState(...))`;
  - `handleCenter` pasa a `centerOn(place, { instant })`, con la misma medida de la zona libre;
  - el `dispatch` que recibe `PlaceField` pasa antes por `arrivalOnPlaceEvent`.
- **`PhotoCredits({ credits })`** (RF-10): una entrada por elemento de `credits`, en su orden, sin filtrar ni ordenar; el autor es el texto del enlace a `page` y la licencia va detrás, entre paréntesis. React escapa los datos. `LegalPage` solo la pinta con la clave `legal` y le pasa el `credits.json` importado (la anotación entra como parámetro, no se lee dentro del componente).
- **`homePlaceBridge(remember)`** → `{ isMapReady: () => true, onCenter: remember }`.
- **`chosenPlace(state, remembered)`** → `remembered` solo si `state.chosen`.
- **`searchSubmission({ filters, placeState, remembered })`** → `{ kind: "go", search }` o `{ kind: "chooseFromList" }`:
  - `search.text`: el texto recortado, si no queda vacío;
  - `search.category`: la categoría activa;
  - `search.place`: `chosenPlace(...)`;
  - bloquea si `placeState.text.trim() !== ""` y no hay lugar elegido.
- **`placeWarningAfter(warned, event)`**: `edited` y `clear` la quitan. Se ve si `warned && !placeState.chosen`, así que elegir también la quita.
- **`placeEnterTarget(state)`** → `"list"` si `state.open` (lista abierta o petición pendiente); si no, `"form"`. Con `"form"`, `PlaceField` no llama a `preventDefault` y el formulario se envía. En el mapa el campo no está en ningún formulario y nada cambia.
- **`listBelowField({ field, viewportBottom, chromeHeight })`** → mismo tipo que `listBox`:
  - `top = field.bottom + 4`, `left` y `right` los del campo;
  - `maxHeight = max(0, viewportBottom − 8 − top)`;
  - `optionsMaxHeight = max(0, min(5 × 44, maxHeight − chromeHeight))`.

  `viewportBottom` es `visualViewport.offsetTop + visualViewport.height` si existe y, si no, `innerHeight`. Se recalcula al abrir, al cambiar el tamaño de la ventana o del visor, y con cualquier desplazamiento (escucha en captura).

## Interfaz
**Disposición (móvil primero; cambio a 900 px, D-P7).**
- **Por debajo de 900 px:**
  - franja de 120 px de alto con las fotos 1 a 4 en 4 columnas iguales (a 375 px, unos 94 × 120: más altas que anchas);
  - debajo, la tarjeta del formulario a todo el ancho, sobre blanco;
  - después, la explicación y el pie.
- **Desde 900 px:**
  - cabecera `relative` con la rejilla 4 × 2 en `absolute inset-0`, sin huecos;
  - tarjeta blanca centrada de 40 rem como máximo, con 48 px de margen vertical, `rounded-surface` y sombra de la 016; la altura de la cabecera la da la tarjeta;
  - sin `.glass` ni `backdrop-filter` en los antepasados de la lista, que es `position: fixed`.
- Las categorías van en una sola fila con desplazamiento horizontal en las dos disposiciones, como en el mapa.

**Presupuesto de altura a 375 × 667 (RF-3; se mide en T4 y en T8).**

| Pieza | Alto (px) | Borde inferior (px) |
|---|---|---|
| Barra superior | 56 | 56 |
| Franja de fotos | 120 | 176 |
| Relleno superior de la tarjeta | 16 | 192 |
| h1 (24/32, una línea) + 12 | 44 | 236 |
| h2 «¿Qué buscas?» (16/24) + 8 | 32 | 268 |
| Campo de texto + 8 | 56 | 324 |
| Fila de categorías (44 + 8) + 16 | 68 | 392 |
| h2 «¿Dónde?» + 8 | 32 | 424 |
| Campo «Dónde» | 48 | 472 |

- La lista empieza en 476 y acaba en 659 (667 − 8): 183 px.
- Menos la cita (unos 25), quedan unos 158 px: 3 opciones enteras (132), con 22 px de margen.
- Condiciones:
  - el h1 cabe en una línea a 24 px;
  - las categorías no se reparten en varias filas;
  - no hay texto visible entre las piezas.
- Si el h1 pasara a dos líneas, quedarían 2 opciones. El umbral que se mide es que el borde inferior del campo «Dónde» quede en 494 px o menos.
- Límites:
  - el teclado del móvil no se emula;
  - a 667 × 375, el campo «Dónde» queda bajo el pliegue, la lista se acorta y se registra cuántas opciones deja.

**A 1280 × 800 (estimación).**
- Campo «Dónde» hacia y = 430; lista hasta unos 680 (5 opciones y cita, por debajo de 792).
- Cabecera hasta unos 560 y título de la explicación hacia 600: visibles sin desplazar (RF-3, RF-8).

**Estructura y accesibilidad.**
- Contenedor `h-full overflow-y-auto` con dos hermanos: `main` y `footer`. Fuera de `main`, el `footer` es la región de información.
- Las secciones del formulario son `div` con h2, no `section` con nombre, para no crear regiones de más. Hay una sola región de búsqueda, el `form role="search"`, sin formularios anidados.
- El collage lleva `aria-hidden="true"` y son `div` sin foco ni texto.
- Orden de Tab: barra → campo de texto (y «Borrar texto») → chips → «Dónde» (y «Borrar lugar») → «Buscar» → «Ver el mapa» → enlace de contacto → pie.
- Créditos de las fotos (solo `/legal`): `section` con h2 «Créditos de las fotos» (sin nombre accesible propio, para no crear otra región), un párrafo de presentación y una lista `ul` de 8 entradas. Cada enlace es `inline-flex min-h-11` con `rel="noreferrer"`; sin `preload`, sin `prefetch` y sin texto sobre las fotos.
- Tamaños:
  - «Buscar»: `btn btn-primary btn-form` (48 px);
  - «Ver el mapa» y el enlace de contacto: `btn btn-secondary` (44 px);
  - enlaces del pie y «Volver al inicio»: `inline-flex min-h-11`.

**Estados.**
- Buscador: los de la 026, tal cual.
- Aviso «Elige un municipio de la lista»:
  - va bajo el campo «Dónde», en `text-danger` (color de la 016), con `role="alert"` y una `key` que cambia en cada intento bloqueado para volver a anunciarse;
  - el campo lleva `aria-invalid` y `aria-describedby`, y recibe el foco.
- Foto que no carga: queda el color sólido de la tesela (`--color-sky-button`) y no hay icono de imagen rota.
- Tras navegar, el foco va a la zona de contenido, como hoy.

**Fotos.**
- Los fondos de las fotos 1 a 4 se declaran en la regla base; los de la 5 a la 8, solo dentro de `@media (min-width: 900px)`, con sus teselas `display: none` por debajo. El navegador no pide un fondo de una regla que no se aplica.
- Las 8 fotos son de 640 × 640 px:
  - cubren una tesela de 320 × 280 a densidad 2 y una tira de 94 × 120 a densidad 3;
  - pesan de 45 a 65 KiB, unos 450 KiB en total, para un objetivo de 600 (D-20);
  - el peso se mide en la red.

**Textos.** Todos en `es.ts`. La descripción solo en `index.html`. Los textos legales, como secciones de texto plano (título opcional y párrafos), pintados por React sin interpretar marcado.

## Decisiones
| Decisión | Opciones | Elegida | Qué evita | Coste |
|---|---|---|---|---|
| D-P1 Cómo viaja lo puesto (D-3, D-13) | a) Almacén en memoria inyectado desde `main.tsx`; b) estado de `AppShell` pasado por props; c) `history.state`; d) `sessionStorage` | a | c sobrevive a recargar y se guarda en el historial; d escribe en el navegador; b depende de que React pinte en el mismo lote la ruta y el estado | Un objeto más que pasar a `AppShell` |
| D-P2 Lectura idempotente (StrictMode) | a) `peek` en el inicializador y `consume(id)` en un efecto; b) `take()` en el inicializador; c) `take()` en un efecto | a | b pierde la entrega en el segundo inicializador de StrictMode; c pinta la barra vacía un instante (RF-5 «desde que se muestra») | Dos métodos en vez de uno |
| D-P3 Doble envío (RF-11) | a) `launchSearch` solo actúa desde `/`; b) referencia «enviado» en la página; c) desactivar «Buscar» | a | b y c no cubren un envío que llegue ya en `/map` y deje una entrega pendiente para la próxima visita (RF-6) | Ninguno |
| D-P4 Elegir sin mapa (RF-4) | a) Puente de la página de inicio con «mapa listo» siempre y «centrar» que guarda; b) opción nueva en la máquina; c) máquina propia | a | b cambia los casos de la 026; c es una segunda copia | El nombre `onCenter` no describe lo que hace en la página de inicio (lo explica un comentario) |
| D-P5 Colocación sin mapa (RF-3) | a) `placement="belowField"` y `listBelowField` pura, con la lista `fixed`; b) lista `absolute` dentro del campo; c) `listBox` con una zona falsa | a | b deja la altura máxima sin medir y la recortan los contenedores con desplazamiento; c mezcla reglas del mapa | Escuchar el desplazamiento en captura |
| D-P6 Separar las categorías (RF-2) | a) El componente compartido pinta solo los chips y cada uso conserva su `div role="group"`; b) el grupo entero en el componente y cambiar `fold.test.ts` | a | b cambia un caso de la 026 (`fold.test.ts` busca `role="group"` en el código de `FilterBar.tsx`) | El envoltorio del grupo (etiqueta de `es.ts` y clases) está en dos sitios |
| D-P7 Cambio de disposición | a) 900 px, el único punto de corte de la aplicación; b) 640 px | a | b añade un segundo punto de corte y a 667 × 375 pondría la tarjeta sobre la rejilla con más alto que la pantalla | Medir también a 899 y 900 px; entre unos 470 y 899 px las tiras son más anchas que altas (la spec solo fija 375) |
| D-P8 Cómo se pintan las fotos (RF-12) | a) Fondos CSS con media query; b) `img` con `loading="lazy"`; c) `img` según `useWideLayout` | a | b no garantiza que no se descarguen las ocultas, y con `alt=""` Chrome pinta el icono roto; c necesita `onError` y otro pintado al cruzar 900 px | Los nombres de las fotos están en `home.css` y en `credits.json` |
| D-P9 Tamaño de las fotos | a) Una de 640 × 640 por foto; b) dos tamaños por foto (16 ficheros) | a | b rompe «8 fotos» y duplica la anotación | Algo de reescalado a más de 1440 px de ancho con densidad 2 |
| D-P10 Centrado de la llegada (RF-5) | a) `CenterRequest.instant` → duración 0 al cargar; b) crear el mapa ya centrado | a | b mide la zona libre antes de que existan la atribución y el zoom, y la spec pide centrar al cargar | Un campo más en `CenterRequest` |
| D-P11 Una sola petición (RF-5) | a) Al cargar con lugar no se pide: pide el `moveend` del centrado (camino de la 026); b) calcular el cuadro con `viewBounds` y pedir al cargar | a | b duplica la lectura del cuadro visible | Los 300 ms de espera del planificador antes de la petición |
| D-P12 Intro en «Dónde» (RF-11, D-16) | a) `placeEnterTarget` y dejar pasar Intro al formulario con la lista cerrada; b) prop `onSubmit` en `PlaceField` | a | b añade un camino de envío distinto del de «¿Qué buscas?» | El Intro que confirma un IME se fía del navegador (afirmación no verificada) |
| D-P13 Anotación de las fotos | a) `credits.json`; b) `CREDITS.md` | a | b obliga al test a interpretar Markdown | Menos cómodo de leer |
| D-P14 Enlaces sin recarga | a) Extraer `AppLink` en T10 (tercer uso); b) extraerlo en T2 | a | b extrae en el segundo uso (AGENTS.md) | Tocar `TopBar.tsx` en T10 |
| D-P15 Cómo se genera la sección de créditos (RF-10, D-22) | a) Componente que recibe la anotación por parámetro y `LegalPage` le pasa el JSON importado; b) componente que importa el JSON; c) script que genera el texto en la construcción | a | b impide probar el componente con una entrada con marcado; c es un paso de construcción nuevo y un fichero generado que se desfasa | `LegalPage` conoce el JSON; el JSON entra en el código del cliente (unos 2 KiB) |

## Blast radius
- **Cambia a propósito:**
  - `route.ts`, `route.test.ts` (el caso de `/`), `main.tsx`, `AppShell.tsx`;
  - `TopBar.tsx` y `TopBar.test.ts` (destino del logo);
  - `index.html` e `indexHtml.test.ts` (el caso de la preconexión pasa a prohibirla).
- **Se toca y debe quedar idéntico:**
  - `FilterBar.tsx`: lo vigilan `FilterBar.test.ts` (008), `fold.test.ts` y `foldState.test.ts`, que leen su código: raíz `<div data-filter-bar className=`, `form role="search"`, `role="group"` y `data-place-row`;
  - `PlaceField.tsx` (`PlaceField.test.ts`);
  - `usePlaceSuggestions.ts` (`usePlaceSuggestions.test.ts`);
  - `placeSearch.ts` (`placeSearch.test.ts`);
  - `listBox.ts` (`listBox.test.ts`);
  - `municipalities.ts` (`municipalities.test.ts`).
- **Comportamiento del mapa:**
  - `MapPage.tsx` (arranque y centrado) y `MapView.tsx` (duración del centrado);
  - sin entrega, el arranque es el de hoy: una petición de la vista inicial al cargar.
- **Global:** `index.css` (un `@import`), `es.ts` (claves nuevas, ninguna cambiada).
- **Créditos de las fotos (T10):** `credits.json` no cambia y sigue vigilado por `photos.test.ts` (8 entradas, anotación completa, página con el prefijo de su servicio); ese test no se modifica. Un cambio de forma en el JSON rompería `PhotoCredits` en el build (tipos de `resolveJsonModule`).

## Riesgos
| Riesgo | Mitigación |
|---|---|
| La extracción cambia el marcado o las medidas de la barra del mapa | Comparar el marcado de `FilterBar` antes y después con un script temporal fuera del repositorio; medir la barra (160 y 120 px) y la lista de la 026 a 375 × 667, 667 × 375, 899, 900 y 1280 × 800 |
| A 375 × 667 no caben 3 opciones | Presupuesto de altura en «Interfaz»; medir en T4 y en T8; si falla, reducir los márgenes o el h1 antes de seguir |
| La lista `fixed` queda mal colocada si un antepasado tiene `transform`, `filter` o `backdrop-filter` | La tarjeta usa fondo sólido sin `.glass`; comprobar los rectángulos al desplazar |
| El centrado inmediato se pierde si `loadedMap` aún no está puesto cuando llega la petición | `onReady` se llama después de `setLoadedMap` en el mismo evento; comprobar en el navegador con un municipio pequeño, uno mediano y Cáceres |
| Con la vista final igual a la inicial no hay `moveend` y no se piden bienes | Comprobar con Valencia; si ocurre, pedir ya al cargar cuando el centrado no cambia la vista |
| Una entrega queda pendiente y se aplica en otra visita | `launchSearch` solo desde `/`; consumo por id al montar; test de doble envío; recarga, Atrás y Adelante en el navegador |
| Con el foco en la zona, Av Pág no desplaza el contenedor interno de las páginas largas | Comprobar en T10 en `/legal`; si no desplaza, proponer el cambio antes de cerrar la tarea |
| El aviso de salida de la 016 se ancla a `--panel-height` y en la página de inicio queda mal colocado | Comprobar el fallo de salida en la página de inicio y en las legales |
| El peso de las fotos pasa de 600 KiB | Medir en la red y recomprimir (D-20) |
| La sección de créditos se desfasa de la anotación | Se genera de ella; el test lee el mismo fichero y compara entrada por entrada |
| El texto de cortesía se lee como una afirmación legal | Texto aprobado por el responsable (D-9, borrador de D-22); el test prohíbe «obligatori», «obliga» y «exig» |
| El código de MapLibre pide algo a un tercero en una ruta sin mapa | Pestaña de red con la caché vacía en la página de inicio y en las legales |

## Estrategia de tests
| RF | Cómo se verifica |
|---|---|
| RF-1 | vitest de `resolveRoute` (rutas nuevas, formas con barra final y variantes 404) y de la marca (`TopBar.test.ts`). Navegador: `/` se queda en `/`; `/map/`, `/legal/` y `/privacy/` se normalizan sin entrada nueva en el historial; el logo lleva a `/` sin recargar; entrar lleva a `/map` |
| RF-2 | vitest de `HomePage.test.ts` (h1, h2, nombres accesibles, grupo, un solo formulario sin anidar, sin «Quitar filtros», «Buscar» y «Ver el mapa») y `FilterBar.test.ts`, `fold.test.ts` y `foldState.test.ts` sin cambios. Navegador: árbol de accesibilidad, recorrido con teclado, barra del mapa (160/120 px) y búsqueda de copias en el código (las etiquetas `es.search.*` y `es.place.*` solo se usan en el componente compartido) |
| RF-3 | vitest de `listBelowField` y `listBox.test.ts` sin cambios. Navegador: rectángulos con 1, 5 y 8 resultados a 375 × 667, 667 × 375, 899, 900 y 1280 × 800; desplazamiento con la lista abierta; la 026 (RF-4) medida de nuevo |
| RF-4 | vitest de `homeSearch.test.ts` (elegir con el puente por clic, Intro e Intro pendiente da el lugar elegido y nunca «mapUnavailable»; editar o borrar lo descarta). Navegador: dirección en `/`, foco en el campo, sin peticiones de bienes |
| RF-5 | vitest de `arrival.test.ts` (filtros y estado inicial del campo) y de `arrivalStart.test.ts` (con lugar: al cargar se centra y no se pide; sin lugar: se pide; una sola vez), con prueba de mecanismo. Navegador: centro ±2 px con tres municipios a tres anchos, exactamente una petición con el texto y la categoría puestos, estilo retrasado |
| RF-6 | vitest de `searchHandoff.test.ts` (dos lecturas dan lo mismo, consumo idempotente y por id) y de `arrivalStart.test.ts` (editar o borrar antes de cargar descarta). Navegador: recargar, Atrás, Adelante y estilo retrasado; dirección sin consulta; almacenamiento y cookies sin cambios |
| RF-7 | vitest de `parseArrival`: cada pieza válida, ausente, de tipo erróneo y fuera de rango o de lista (65 puntos de código, categoría desconocida, `Infinity`, superficie 0, clave de más); independencia de piezas. Navegador: consola sin errores |
| RF-8 | vitest de `HomePage.test.ts`: texto de `es.ts`, destino `CONTACT_URL` (https y LinkedIn), `rel` con `noreferrer`, sin `@` ni «contraseña». Navegador: visible a 1280 × 800 sin desplazar, 44 px, Tab; búsqueda del correo de demostración en el código servido |
| RF-9 | vitest de `indexHtml.test.ts`. Petición real a la página estática del servidor de desarrollo; las teselas del mapa siguen cargando |
| RF-10 | vitest de `LegalPage.test.ts` (pie: enlaces, destinos, cita literal sin «Continua», `footer` fuera de `main`; páginas: h1, texto aportado literal y escapado, «Volver al inicio»; créditos: cada entrada de `credits.json` aparece en la sección de `legal` con autor, licencia y destino, sin entradas de más, ausente en `privacy`, autor con marcado escapado, presentación con «cortesía» y sin lenguaje de obligación). Navegador: tres anchos, 44 px, Tab, sin recargar, desplazamiento con la barra fija; los 8 enlaces de crédito miden 44 px y se alcanzan con Tab; la red de `/legal` con la caché vacía solo contiene el propio origen |
| RF-11 | vitest de `searchSubmission` (texto recortado, vacío que no viaja, categoría, lugar elegido, bloqueo y aviso que se quita), de `placeEnterTarget` y de `launchSearch` (doble envío). Navegador: red, historial, doble pulsación, Intro con la lista abierta y cerrada, foco tras navegar |
| RF-12 | vitest de `photos.test.ts` (8 WebP, sin EXIF ni XMP, anotación completa, categoría válida, sin ficheros de más). Navegador: disposición a 375 × 667 y 1280 × 800, collage que cubre su zona a los tres anchos, red de la página de inicio solo con el propio origen (y 4 fotos a 375 px), peso medido, foto bloqueada sin icono roto, formulario quieto al cargar |

**Tests que podrían pasar sin implementar y la mutación que lo demuestra.** Se ejecutan todas, cada una en la tarea de su test: sobre una copia fuera del repositorio, con huella del test igual en el repo y en la copia, huella del fichero mutado igual antes y después, una cada vez y la suite completa tras cada una.

| # | Test | Mutación (fichero y cambio) | Debe fallar |
|---|---|---|---|
| 1 | `indexHtml.test.ts`: ningún recurso de terceros | `index.html`: añadir `<link rel="dns-prefetch" href="https://tiles.openfreemap.org">` | «sin recursos de terceros» |
| 2 | `searchHandoff.test.ts`: dos lecturas antes de consumir dan lo mismo (StrictMode) | `searchHandoff.ts`: que `peek` borre lo pendiente | «dos lecturas» |
| 3 | `searchHandoff.test.ts`: un consumo con id viejo no borra una entrega nueva | `searchHandoff.ts`: `consume` sin comparar el id | «consumo por id» |
| 4 | `searchHandoff.test.ts`: doble envío, una entrega y una navegación | `searchHandoff.ts`: quitar la guarda de `/` en `launchSearch` | «doble envío» |
| 5 | `arrival.test.ts`: una pieza inválida no anula las demás | `arrival.ts`: devolver todo vacío si alguna pieza falla | «categoría desconocida conserva el texto» |
| 6 | `arrivalStart.test.ts` (mecanismo de RF-5) | `arrivalStart.ts`: a) pedir también al cargar con lugar; b) no vaciar el lugar tras aplicarlo; c) ignorar `edited` | a) «una sola petición»; b) «se aplica una vez»; c) «editar descarta» |
| 7 | `homeSearch.test.ts`: nunca «mapUnavailable» | `homeSearch.ts`: `isMapReady: () => false` | «elegir da el lugar» |
| 8 | `homeSearch.test.ts`: editar descarta el lugar | `homeSearch.ts`: `chosenPlace` sin mirar `state.chosen` | «editar descarta» |
| 9 | `HomePage.test.ts`: sin «Quitar filtros» con filtros puestos | `HomePage.tsx`: pintar el botón de `FilterBar` | «sin Quitar filtros» |
| 10 | `HomePage.test.ts`: un solo formulario, sin anidar | `HomePage.tsx`: envolver el campo de texto en otro `form` | «un solo formulario» |
| 11 | `LegalPage.test.ts`: el texto no se interpreta | `LegalPage.tsx`: `dangerouslySetInnerHTML` | «texto escapado» |
| 12 | `LegalPage.test.ts`: el pie va fuera de `main` | `HomePage.tsx` o `LegalPage.tsx`: mover el `footer` dentro de `main` | «región de información» |
| 13 | `photos.test.ts`: sin ficheros de más | Copia temporal de una foto con otro nombre en la carpeta | «sin ficheros de más» |
| 14 | `LegalPage.test.ts`: cada entrada de `credits.json` aparece en la sección | `PhotoCredits.tsx`: pintar `credits.slice(1)` | «cada entrada aparece» |
| 15 | `LegalPage.test.ts`: `privacy` no lleva créditos | `LegalPage.tsx`: pintar `PhotoCredits` con las dos claves | «privacy sin créditos» |
| 16 | `LegalPage.test.ts`: el autor con marcado se escapa | `PhotoCredits.tsx`: `dangerouslySetInnerHTML` en el autor | «autor escapado» |

Los demás tests nuevos fallan antes de implementar, porque el módulo o el marcado no existen. Se ven en rojo por la razón esperada.

## Afirmaciones no verificadas
- React 19 en StrictMode llama dos veces al inicializador de `useState` y conserva el estado en el montaje simulado. El diseño no depende de ello (lectura pura y consumo idempotente), pero vitest corre en `node` sin DOM y no lo ejecuta: se comprueba en el navegador en desarrollo (una petición y el lugar aplicado).
- `setLoadedMap` (MapView) y `setCenterRequest` (MapPage), lanzados en el mismo evento `load`, se pintan en el mismo lote. Si no, el centrado se marcaría como atendido sin mapa.
- `easeTo` con duración 0 emite `movestart` y `moveend`, también si la vista no cambia. Se consulta con Context7 al implementar T6.
- El navegador no envía el formulario con el Intro que confirma un IME. `PlaceField` sale antes de `preventDefault` en ese caso.
- Vite resuelve los `url()` de `home.css` y emite ficheros con huella; no los incrusta, porque pasan de 4 KiB.
- El presupuesto de altura a 375 × 667: el h1 cabe en una línea con Bricolage a 24 px y la cita ocupa unos 25 px.
- Con el teclado del móvil, `visualViewport` encoge y la lista se acorta. No se puede medir con la emulación.
- La hoja de MapLibre y el código del mapa no piden nada a terceros en las rutas sin mapa.
- La descripción de D-9 mide entre 70 y 160 puntos de código. Lo comprueba el test de T1.

## Skills que aplican
- `sdd`: flujo, plantillas, una tarea cada vez y validación.
- Las skills `react-ts` y `testing` aún no existen; se siguen AGENTS.md y la constitución.
- Context7 para MapLibre (`easeTo`, eventos) y React (StrictMode) al implementar T6.
