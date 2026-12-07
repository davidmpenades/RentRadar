# Tareas 026 — Buscador de municipios en la barra de filtros
Spec: specs/026-municipality-search-ui/spec.md · Plan: specs/026-municipality-search-ui/plan.md

Orden de cada tarea con código (T1 a T8):
1. Se escriben solo los tests y se ejecutan: cada test que falla, por la razón esperada.
2. Cada test que pasa sin implementar se demuestra con una mutación (sobre copias, con sha256 antes y después, sin tocar ficheros versionados) o se quita.
3. Código mínimo hasta el verde y verificación de la tarea.

Verificación de cada tarea: `npx vitest run`, `npm run build` y `npx eslint <ficheros tocados>`, desde `frontend/`. Toda medida marcada «medir» en el plan se toma en el navegador; si contradice la spec, se para.

Antes de cada commit:
- `git add` por ruta exacta, nunca con `.` ni `-A`. La casilla `[x]` de la tarea va dentro del commit de la propia tarea.
- `git diff --cached --name-status`: solo las rutas de la tarea, y ninguna en `backend/`, `schema.gen.ts` ni `package*.json`.
- La comprobación de commits del responsable debe dar 0; si no, se para. Después, `git log --oneline -3`.

Sin push, PR ni merge. Sin migrate ni acceso a la base de datos de desarrollo.

- [x] **T1. Texto y estado de la búsqueda.** RF-2, RF-3, RF-5, RF-6, RF-7, RF-9, RF-11
  - Qué: `frontend/src/search/placeSearch.ts` y `placeSearch.test.ts`. Primero el test:
    - `stripInvisible` quita un carácter de cada categoría (Cc, Cf como U+200B y U+202E, Zl, Zp, Co y un sustituto suelto), construido con `String.fromCodePoint` y nunca literal, y deja letras con tilde, ñ, apóstrofo, barra y coma;
    - `placeQuery` recorta, devuelve `null` con 0 o 1 puntos de código y con solo espacios, acepta 2 y 64, rechaza 65 y cuenta como 1 una letra astral;
    - la tabla de eventos del plan, evento a evento, con sus guardas (respuesta de otra consulta, respuesta después de elegir, de Escape, de borrar y de ocultar), flechas en los límites, Intro abierta, cerrada, con opción activa, pendiente y pendiente con una edición, elegir con y sin mapa cargado, salida del foco;
    - `placeStatusText` en cada fase, con 1 y con 7 segundos y con 1 y 8 resultados.
  - Commit: `feat(search): add place text rules and search state`
  - Hecho cuando: los tests fallan antes por el módulo que falta y pasan después; vitest, build y eslint en verde.
  - Prueba: vitest. Mecanismo: ninguno.

- [ ] **T2. Petición y esquema de las sugerencias.** RF-13, RF-2, RF-5
  - Qué: `frontend/src/api/municipalities.ts` y `municipalities.test.ts`. Antes, Context7 sobre zod 4.6.7 (`z.number` frente a infinitos y `NaN`, `z.strictObject`, `.max` en listas); nunca se lee código de librerías fuera del repositorio. Primero el test:
    - la dirección es `/api/v1/public/municipalities/?q=…`, relativa;
    - `"a&b=c d"` se codifica como `q=a%26b%3Dc+d`;
    - `credentials: "omit"` y sin cabeceras;
    - el esquema acepta una respuesta válida;
    - el esquema rechaza: cada campo con un tipo erróneo, `area_hectares` ausente, latitud de ±90,01, longitud de ±180,01, `1e999`, área de 0, negativa o `null`, 9 resultados, un campo de más o de menos en un resultado y en la raíz, y una cita vacía;
    - 200 sin JSON → inválida; 400, 405 y 500 → genérico, sin leer el cuerpo; 429 con `retry_after` 7 → `ThrottledError(7)`; 429 con `retry_after` 0, decimal, ausente o sin JSON → genérico; sin red; tiempo máximo con un temporizador de prueba; aborto, que sale como `AbortError`.
  - Commit: `feat(api): add the municipality suggestions client`
  - Hecho cuando: los tests fallan antes y pasan después; vitest, build y eslint en verde.
  - Prueba: vitest.
  - Mecanismo (RF-13, privacidad), cada mutación sobre una copia y con sha256: dirección absoluta; `q` sin codificar; `credentials: "include"`; `z.object` en lugar de `z.strictObject`; sin `.max(8)`; sin el rango de latitud; área sin `positive`. Cada una hace fallar al menos un test con el mensaje esperado.

- [ ] **T3. Controlador y hook de la búsqueda.** RF-2, RF-5, RF-6, RF-7, RF-11
  - Qué: `frontend/src/search/usePlaceSuggestions.ts` y `usePlaceSuggestions.test.ts`. Primero el test, con reloj y `fetch` falsos definidos en el propio test, que respetan `AbortSignal`: nada a los 299 ms y una petición a los 300; «valencia» tecleado deprisa deja una sola petición; una respuesta tardía no cambia el estado; Intro pendiente llama a `onCenter` una vez con la primera; borrar y ocultar abortan; tras un 429 no hay más peticiones al avanzar el reloj; «Reintentar» pide al momento; un error desconocido se registra y sale como genérico.
  - Commit: `feat(search): add the place suggestions controller`
  - Hecho cuando: los tests fallan antes y pasan después; vitest, build y eslint en verde.
  - Prueba: vitest. Mecanismo: ninguno.

- [ ] **T4. Centrado, colocación de la lista y reutilización del cuadro.** RF-4, RF-8, RF-10
  - Qué: `frontend/src/map/centering.ts` y `centering.test.ts`. Antes, Context7 sobre MapLibre 6.14.0 (tamaño del mundo y radio) o, si no basta, lectura dentro del contenedor; nunca código de librerías fuera del repositorio. `centering.ts` puede dividirse en módulos hermanos de `map/` (por ejemplo, la colocación de la lista y la reutilización del cuadro) si el corte es limpio; se anota en la validación. Primero el test:
    - el radio de 13 465 ha;
    - `freeZoneFrom` con los rectángulos recalculados de 375 × 667 (panel desplegado y plegado), 667 × 375 y 1280 × 800;
    - un municipio pequeño da 14; uno mediano hace que el diámetro proyectado sea `D` (±0,5 px); Cáceres da la cota, y con la cota − 0,01 `requestBox` responde `tooLarge`; con `D ≤ 0`; la cota gana aunque supere 14; el punto proyectado cae en el centro de la zona libre (±0,5 px);
    - `listBox` en los cinco anchos con el panel desplegado y plegado: nunca corta la atribución, el zoom ni la zona del círculo «Resultados», 5 opciones como máximo y altura nunca negativa;
    - `canReuseLoaded` con el mismo cuadro y filtros, otro cuadro, otros filtros, cargando, con fallo, sin pedir y con una clave `null`.
  - Commit: `feat(map): add centering, list placement and request reuse rules`
  - Hecho cuando: los tests fallan antes y pasan después; vitest, build y eslint en verde.
  - Prueba: vitest. Mecanismo: ninguno.

- [ ] **T5. Campo y lista de sugerencias.** RF-1, RF-3, RF-4, RF-5, RF-6
  - Qué: `frontend/src/search/PlaceField.tsx` y `PlaceField.test.ts`, y el bloque `place` de `frontend/src/i18n/es.ts`. Primero el test de marcado: etiqueta «Dónde» asociada y distinta de «Buscar por título»; `role="combobox"`, `aria-expanded`, `aria-controls` y `aria-activedescendant`; `maxlength="64"`, `autocomplete="off"`, `spellcheck="false"`; sin `name`; «Borrar lugar» `type="button"` solo con texto; 8 opciones `role="option"` con nombre y provincia y `aria-selected` en la activa; un nombre con `<b>` aparece escapado; la cita fuera de la zona `role="listbox"`; la región `role="status"` siempre presente con el número de resultados; el texto de cada fase; «Reintentar» solo en el error genérico. El componente no se monta todavía.
  - Commit: `feat(search): add the place field and suggestion list`
  - Hecho cuando: los tests fallan antes y pasan después; vitest, build y eslint en verde.
  - Prueba: vitest. Mecanismo: ninguno.

- [ ] **T6. Fila «Dónde» en la barra y recálculo de la 020.** RF-1, RF-12
  - Qué: `frontend/src/search/FilterBar.tsx` y `FilterBar.test.ts`, `frontend/src/styles/fold.css` y `fold.test.ts`, y `frontend/src/state/foldState.test.ts`, en un solo commit, sin dejar ningún test en rojo. Primero los tests:
    - la fila `data-place-row` es la última hija de `data-filter-bar` y contiene a sus hijos;
    - `--fold-bar-gap` es el relleno inferior de la raíz en píxeles de Tailwind (4), sin redeclararse desde 900 px;
    - `--fold-bar-left` sale de `min-[900px]:w-[400px]`;
    - las alturas de `foldState.test.ts` se leen de `FilterBar.tsx`; el umbral se deriva de la fórmula: plegado en el umbral − 1 y desplegado en el umbral;
    - se quitan `FILTER_BAR`, `expect(16 * 4)` y los tests de los chips como última fila.
    - Los tests derivados que pasan con las clases viejas se demuestran con una mutación sobre una copia de `FilterBar.tsx`. Después, la estructura del plan y `fold.css`. `MapPage` aún no pasa hijos: la fila queda vacía.
  - Commit: `feat(search): add the place row to the filter bar and recompute fold measures`
  - Hecho cuando: vitest, build y eslint en verde; en el navegador (medir):
    - la barra mide 160 px a 375 × 667, 667 × 375 y 899 px, y 120 a 900 y 1280 × 800 (±1);
    - la zona del mapa mide 451 px a 375 × 667 y 624 a 1280 × 800;
    - el círculo «Filtros» (28 px y zona de 44 × 44) no corta la fila, el campo ni los chips, con la barra plegada y desplegada, en los cinco anchos;
    - a 899 px de ancho el panel empieza plegado con 573 de alto y desplegado con 574;
    - el aviso provocado no corta ningún control; la consola sin errores. Si una medida contradice la spec, se para.
  - Prueba: vitest y navegador. Mecanismo: ninguno.

- [ ] **T7. Buscador montado en la página.** RF-2, RF-3, RF-4, RF-5, RF-6, RF-11, RF-13
  - Qué: `frontend/src/pages/MapPage.tsx`: el controlador con `fetchMunicipalitySuggestions` y `window.setTimeout`; `PlaceField` como hijo de `FilterBar`; `hidden` al plegar la barra (con el foco al círculo «Filtros») y al fallar el estilo; `onCenter` provisional, que no mueve el mapa hasta la T8. Sin tests unitarios nuevos: el cableado solo traduce.
  - Commit: `feat(map): mount the place search in the filter bar`
  - Hecho cuando: vitest, build y eslint en verde; en el navegador:
    - con «va», una petición tras 300 ms; teclear deprisa deja una viva; «v» y solo espacios no piden y cierran; pegar U+200B lo quita;
    - 5 de 8 opciones a la vista, con desplazamiento y la cita al pie; flechas, Intro, Escape y la salida del foco (D-16), con «Reintentar» alcanzable con Tab;
    - «Borrar lugar» de 44 × 44 deja el foco en el campo y no pide;
    - estados: sin resultados, 429 real (121 peticiones seguidas desde la página) y red cortada con «Reintentar»;
    - rectángulos de la lista frente a la atribución, el zoom, el aviso y los círculos en los cinco anchos (medir); si cabe una o dos opciones enteras a 667 × 375, se sigue y se documenta con la medida; si no cabe ni una entera, se para;
    - con la barra plegada, ni campo ni lista en el árbol ni con Tab, y al desplegar el mismo texto con la lista cerrada;
    - red solo al origen; almacenamiento y cookies sin cambios; la consola sin errores.
  - Prueba: navegador. Mecanismo: ninguno.

- [ ] **T8. Centrado del mapa al elegir.** RF-7, RF-8, RF-9, RF-10
  - Qué: `frontend/src/map/MapView.tsx` (`centerRequest` → `easeTo` de 200 ms, atendida aunque no haya mapa) y `frontend/src/pages/MapPage.tsx` (`mapReadyRef`, `freeZoneFrom` con los rectángulos, `centering`, `lastKeyRef`, `centeringRef` y la reutilización en el `moveend`). Sin tests unitarios nuevos: la lógica está probada en la T3 y la T4.
  - Commit: `feat(map): center the map on the chosen municipality`
  - Hecho cuando: vitest, build y eslint en verde; en el navegador:
    - elegir cierra la lista, pone el nombre y deja el foco en el campo, y una respuesta tardía no reabre la lista; Intro pendiente elige la primera;
    - municipio pequeño (zoom 14), mediano (círculo a 8 px de los bordes) y Cáceres (cota, sin «Acerca el mapa») a 375 × 667 (panel desplegado y plegado), 667 × 375 y 1280 × 800, con el centro ±2 px;
    - con movimiento reducido, sin animación;
    - una petición de bienes al ir lejos y ninguna al repetir el mismo municipio;
    - con el estilo retrasado, el aviso de mapa no disponible y después el centrado (D-18); la consola sin errores.
  - Prueba: navegador. Mecanismo: ninguno.

- [ ] **T9. Validación en navegador.** RF-1 a RF-13
  - Qué: `specs/026-municipality-search-ui/validation.md` y, al terminar, `/sdd-validate` (una sola vuelta). Recorrido RF por RF con el MCP de Chrome DevTools a 375 × 667, 667 × 375, 1280 × 800, 899 y 900 px:
    - medidas de la barra, la fila, la lista, los círculos de la 020 y el aviso, y revalidación de la 020 en sus cinco anchos;
    - capturas; contraste de la lista sobre el mapa; recorrido solo con teclado y árbol de accesibilidad;
    - homónimo («La Zarza»), nombre doble («Ayala/Aiara»), nombre con comas, búsqueda sin resultados, 429 y red cortada;
    - centrado y petición de bienes; almacenamiento y cookies; red solo al origen;
    - `git diff dev...HEAD --name-status` sin `backend/`, `schema.gen.ts` ni `package*.json`; consola sin errores.
    - Veredicto.
  - Commit: `docs(spec-026): record the validation`
  - Hecho cuando: cada RF tiene su prueba o su verificación registrada con su resultado y el veredicto está escrito; lo que no se cumple queda dicho sin matizar.

- [ ] **T10. Cierre.**
  - Empieza solo cuando `/sdd-validate` ha pasado sin bloqueantes.
  - Qué: dos commits, uno por fichero. `specs/026-municipality-search-ui/spec.md` con «Estado: implementada» (`docs(spec-026): mark as implemented`). `MEMORY.md`: la 026 cerrada y los aprendizajes, en unas 50 líneas como máximo (`docs: record spec 026 in the project memory`).
  - Hecho cuando: el veredicto es afirmativo, la spec dice «implementada» y `MEMORY.md` refleja el estado, sin datos sensibles y dentro del límite.
