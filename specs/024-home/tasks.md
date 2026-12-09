# Tareas 024 — Página de inicio
Plan: specs/024-home/plan.md

Cada tarea termina con `npx vitest run`, `npm run build` y `npx eslint` de los ficheros tocados en verde, un commit y `git log --oneline -3`. Los tests de la 008 y la 026 (`FilterBar.test.ts`, `PlaceField.test.ts`, `placeSearch.test.ts`, `usePlaceSuggestions.test.ts`, `listBox.test.ts`, `fold.test.ts`, `foldState.test.ts`) no se modifican en ninguna tarea. Cada test nuevo que pudiera pasar sin implementar se demuestra con su mutación (tabla del plan), sobre una copia fuera del repositorio.

- [x] **T1. Metadatos estáticos sin preconexión.** RF-9
  - Commit: `feat(meta): add description and Open Graph tags, drop tile preconnect`
  - Hecho cuando:
    - `indexHtml.test.ts` exige la descripción de D-9 (70 a 160 puntos de código), las cinco etiquetas Open Graph con sus valores, el icono SVG una vez, el color de tema y el esquema, y prohíbe preconexiones y cualquier `href` o `src` de terceros;
    - el test falla antes del cambio y la mutación 1 lo pone en rojo;
    - una petición real al servidor de desarrollo devuelve esas etiquetas;
    - el mapa sigue cargando sus teselas.

- [x] **T2. Página de inicio en `/` y logo a `/`.** RF-1, RF-2
  - Commit: `feat(home): serve the home page at / and point the logo to it`
  - Hecho cuando:
    - `/` resuelve a `home` y `/map/` sigue normalizándose; `route.test.ts` lo cubre, junto con `/home` e `/index.html` como 404;
    - `TopBar.test.ts` exige el logo a `/`;
    - `HomePage` pinta su contenedor con desplazamiento, `main`, el h1 de D-9 y «Ver el mapa» a `/map` (sin recargar salvo con modificador), y `HomePage.test.ts` lo cubre;
    - en el navegador: `/` se queda en `/`, el logo vuelve a `/` sin recargar, entrar lleva a `/map` y «Ir al mapa» de la página no encontrada sigue en `/map`.

- [x] **T3. Campo de texto y categorías compartidos.** RF-2
  - Commit: `refactor(search): share the text field and category chips with the home page`
  - Hecho cuando:
    - existen `TextSearchField` y `CategoryChips` (solo los chips; cada uso conserva su `div role="group"`, D-P6);
    - `FilterBar` los usa con un marcado idéntico, comparado antes y después con un script temporal fuera del repositorio en tres estados;
    - la página de inicio tiene un `form role="search"` con el h2 «¿Qué buscas?», el campo y el grupo «Categorías» en una fila, con su propio estado de filtros;
    - `HomePage.test.ts` cubre el h2, el nombre accesible, el grupo, el formulario único sin anidar y la ausencia de «Quitar filtros» con filtros puestos; las mutaciones 9 y 10 lo ponen en rojo;
    - en el navegador, la barra del mapa mide 160 px a 375 y 899 px y 120 px a 900 y 1280 px, y se comporta igual.

- [x] **T4. «¿Dónde?» en la página de inicio: lista bajo el campo y elegir sin navegar.** RF-2, RF-3, RF-4
  - Commit: `feat(home): place the municipality list below its field and keep the choice`
  - Hecho cuando:
    - `listBelowField` y la prop `placement` de `PlaceField` existen, y `listBelowField.test.ts` está en verde;
    - `homePlaceBridge` y `chosenPlace` están cubiertos por `homeSearch.test.ts`: elegir con clic, con Intro y con Intro pendiente da el lugar elegido y nunca «mapUnavailable»; editar o borrar lo descartan; las mutaciones 7 y 8 lo ponen en rojo;
    - en el navegador, a 375 × 667, 667 × 375, 899, 900 y 1280 × 800, con 1, 5 y 8 resultados, la lista queda bajo el campo (4 px como mucho) y con su ancho (±1 px), también tras desplazar;
    - el campo «Dónde» acaba en 494 px o menos a 375 × 667; 5 opciones y la cita a 1280 × 800;
    - elegir deja `/`, el nombre en el campo y el foco en él, sin peticiones de bienes;
    - los criterios de la 026 (RF-4) en el mapa se miden de nuevo y no cambian.

- [x] **T5. Entrega de un solo uso, validación y filtros iniciales del mapa.** RF-5, RF-6, RF-7
  - Commit: `feat(map): hand the home search over to the map once`
  - Hecho cuando:
    - `createSearchHandoff` y `launchSearch` están cubiertos por `searchHandoff.test.ts`: dos lecturas iguales (el caso de StrictMode), consumo idempotente y por id, doble envío con una sola entrega;
    - `parseArrival` y `arrivalFilters` están cubiertos por `arrival.test.ts`: cada pieza válida, ausente, de tipo erróneo y fuera de rango o de lista, y la independencia de las piezas;
    - `suggestionSchema` se exporta sin cambiar `municipalities.test.ts`;
    - `main.tsx` crea la entrega y `AppShell` la pasa;
    - `MapPage` la lee sin borrarla, la consume al montarse y arranca con los filtros válidos;
    - las mutaciones 2 a 5 ponen sus tests en rojo;
    - en el navegador, `/map` sin entrega se comporta como hoy: una petición de la vista inicial y la consola sin errores.

- [x] **T6. Lugar aplicado al cargar el mapa, una sola petición.** RF-5, RF-6
  - Commit: `feat(map): center on the handed-over place when the map loads`
  - Hecho cuando:
    - `arrivalOnReady` y `arrivalOnPlaceEvent` están cubiertos por `arrivalStart.test.ts`: con lugar se centra y no se pide al cargar; sin lugar se pide; se aplica una vez, también tras «Reintentar»; editar o borrar antes de cargar lo descarta;
    - las tres mutaciones de la prueba de mecanismo (6a, 6b, 6c) ponen sus tests en rojo;
    - `arrivalPlaceState` está cubierto, y `createPlaceSearch` acepta un estado inicial sin cambiar `usePlaceSuggestions.test.ts`;
    - `CenterRequest.instant` centra sin animación;
    - el centrado de la 026 desde el mapa sigue con sus 200 ms.

- [x] **T7. Botón «Buscar», aviso de lugar sin elegir e Intro.** RF-2, RF-11
  - Commit: `feat(home): add the search button and the unchosen place warning`
  - Hecho cuando:
    - `searchSubmission`, `placeWarningAfter` y `placeEnterTarget` están cubiertos por vitest;
    - `HomePage.test.ts` cubre «Buscar» (`type="submit"`, `btn`) y el aviso;
    - `PlaceField` sin `warning` pinta el mismo marcado (`PlaceField.test.ts` sin cambios);
    - en el navegador, con cada combinación (solo texto, solo categoría, texto y categoría, solo lugar, y las tres):
      - la dirección queda en `/map` sin consulta, sin petición del documento y con exactamente una petición de bienes con ese texto y esa categoría;
      - con lugar, el centro queda ±2 px en el centro de la zona libre (municipio pequeño, mediano y Cáceres, a 375 × 667, 667 × 375 y 1280 × 800);
    - con el estilo retrasado, el campo y la barra muestran lo puesto desde el principio;
    - recargar, Atrás y Adelante no vuelven a aplicar la búsqueda, y el almacenamiento y las cookies no cambian;
    - texto sin elegir en «¿Dónde?» no navega, muestra y anuncia el aviso y deja el foco en el campo; el aviso se quita al editar o al elegir;
    - Intro con la lista abierta elige y no navega;
    - doble pulsación: una sola navegación;
    - el foco no queda en `body`.

- [x] **T8. Collage de fotos.** RF-12
  - Parada: antes de descargar nada, se presentan las fotos candidatas (categoría, autor, página, licencia de Unsplash o de Pexels, y por qué no traen personas reconocibles, marcas, rótulos ni matrículas legibles) y se espera la aprobación del responsable. Cada foto corresponde a una de las 12 categorías del mapa. Las descargas van a una carpeta fuera del repositorio, guardando el código HTTP; si convertir a WebP exige instalar algo o usar el stack, se para.
  - Commit: `feat(home): add the photo collage behind the search form`
  - Hecho cuando:
    - hay 8 WebP de 640 × 640 sin metadatos y `credits.json` completo;
    - `photos.test.ts` está en verde y la mutación 13 lo pone en rojo;
    - `home.css` pinta 4 tiras en una franja de 120 px a 375 × 667 y 4 × 2 a 1280 × 800, y el collage cubre su zona a los tres anchos;
    - con la caché vacía, la red solo tiene el propio origen y a 375 px solo descarga 4 fotos;
    - el peso total servido está medido (objetivo 600 KiB; si se pasa, se recomprime);
    - con una foto bloqueada la zona queda sólida y sin icono roto;
    - el formulario no se mueve al cargar las fotos;
    - las medidas de T4 a 375 × 667 se repiten con la franja (al menos 3 opciones enteras sin desplazar);
    - se mide también a 899 y 900 px.

- [x] **T9. Explicación de la demostración.** RF-8
  - Parada: si el destino del enlace de contacto sigue siendo `[ENLACE DE CONTACTO: lo fija el responsable]`, la tarea no empieza.
  - Commit: `feat(home): explain the demo and how to ask for an account`
  - Hecho cuando:
    - los textos de D-9 están en `es.ts`, literales y sin mayúsculas sostenidas;
    - `CONTACT_URL` tiene el destino fijado y el enlace lleva `rel="noreferrer"`, sin precarga;
    - `HomePage.test.ts` cubre el texto, el destino (https y LinkedIn) y la ausencia de `@` y de «contraseña»;
    - a 1280 × 800 se ven sin desplazar el formulario entero y el título de la explicación; a 375 × 667 se alcanza desplazando;
    - el enlace mide 44 px y se alcanza con Tab;
    - el correo de demostración no aparece en el código servido ni en el repositorio del frontend.

- [ ] **T10. Aviso legal, privacidad, créditos de las fotos y pie.** RF-1, RF-10
  - Parada: si faltan los textos de «Aviso legal» o de «Privacidad», o si «Privacidad» no dice que lo buscado solo va a la API propia, que el servidor de teselas se contacta al abrir el mapa y que el enlace de contacto lleva a un servicio externo, la tarea no empieza. No se pone relleno. Tampoco empieza sin la presentación de los créditos de las fotos aprobada por el responsable (borrador en D-9).
  - Commit: `feat(legal): add the legal pages, photo credits and footer`
  - Hecho cuando:
    - `/legal` y `/privacy` resuelven, y `/legal/` y `/privacy/` se sustituyen sin entrada nueva en el historial; `route.test.ts` cubre las variantes 404;
    - `AppLink` sustituye las tres copias de la navegación sin recarga;
    - `SiteFooter` está en la página de inicio y en las legales, fuera de `main`;
    - `PhotoCredits` pinta en `/legal`, desde `credits.json`, la sección «Créditos de las fotos» con una entrada por foto (autor como enlace a su página y licencia) y la presentación aprobada, que dice «por cortesía»; `/privacy`, el pie y la página de inicio no la tienen;
    - `LegalPage.test.ts` cubre enlaces, destinos, la cita literal, el texto aportado escapado, «Volver al inicio» y los créditos (cada entrada del fichero aparece, ninguna de más, `privacy` sin ellos, autor con marcado escapado, sin lenguaje de obligación); las mutaciones 11, 12, 14, 15 y 16 lo ponen en rojo;
    - en el navegador, a los tres anchos:
      - el pie se ve entero;
      - los enlaces, también los 8 de los créditos, miden 44 px, se alcanzan con Tab y no recargan la aplicación (los de crédito salen a Unsplash o Pexels solo al pulsarlos);
      - la red de `/legal`, con la caché vacía, solo contiene el propio origen;
      - la página legal se desplaza con la barra fija, también con Av Pág tras navegar;
      - el pie no aparece en el mapa, la entrada, el registro ni la página no encontrada.
