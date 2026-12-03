# Plan 020 — Paneles plegables
Spec: specs/020-collapsible-panels/spec.md (aprobada)

## Resumen
Solo frontend. Cada pieza (barra de filtros y panel) tiene un círculo con chevron que la pliega y la despliega. Plegada, la pieza desaparece y solo queda su círculo; el panel plegado conserva únicamente su región de estado, oculta a la vista pero presente para los lectores de pantalla.

El plan se apoya en cinco ideas:
- El estado de plegado vive en `MapPage` y su lógica es pura y se prueba con vitest (`foldState`): el estado inicial, la regla de «el panel tapa un control» y su transición al cambiar el tamaño de la zona del mapa.
- Los dos círculos son un solo componente (`FoldButton`) que `MapPage` monta en la zona del mapa, fuera de la barra y del panel. Así es el mismo elemento plegado o desplegado y el foco no se pierde al pulsarlo.
- La barra se desmonta al plegarla y el contenedor del mapa crece; MapLibre lo detecta solo (spec, Contexto). El panel no cambia el tamaño del mapa porque va superpuesto.
- El aviso flotante sigue anclado por CSS (`:has()` y variables, como en la 016) y `useFreeZoneTop` pasa a observar también el contenedor del mapa, que es lo que se mueve al plegar la barra.
- Sin dependencias nuevas, sin cambios en el backend ni en el contrato, nada en el almacenamiento del navegador.

## Archivos y responsabilidades
| Archivo | Crea/Modifica | Responsabilidad | RF |
|---|---|---|---|
| `frontend/src/state/foldState.ts` | Crea | Lógica pura: regla `coversMapControls` con las medidas como parámetro, estado inicial y reductor (alternar la barra, alternar el panel, tamaño de la zona del mapa, reinicio) | RF-13, RF-15 |
| `frontend/src/state/foldState.test.ts` | Crea | Umbral de 521 y 522 px, las tres medidas de la spec, transiciones, secuencia de 899 × 450, secuencia de pulsaciones, reinicio y que la fórmula de la altura del panel coincide con `index.css` | RF-13, RF-15 |
| `frontend/src/state/foldView.ts` | Crea | Función pura `barView(fold, filters, styleFailed)`: dice si se monta la barra, si se monta su círculo y si hay filtros aplicados (`hasActiveFilters`) | RF-5 a RF-7, RF-15 |
| `frontend/src/state/foldView.test.ts` | Crea | La barra solo se monta desplegada y sin fallo de estilo, el círculo con cualquier estado salvo el fallo, y los filtros aplicados no dependen del plegado ni cuentan los espacios | RF-5 a RF-7, RF-15 |
| `frontend/src/ui/FoldButton.tsx` | Crea | El círculo: botón con `aria-expanded`, nombre fijo, chevron con sentido, punto y descripción accesible opcionales | RF-1 a RF-4, RF-7 |
| `frontend/src/ui/useWideLayout.ts` | Crea | Hook que dice si la ventana tiene 900 px o más (`matchMedia('(min-width: 900px)')`, suscrito con `useSyncExternalStore`); `MapPage` lo pasa como `layout` al círculo del panel. Sin test unitario (el entorno de vitest no calcula layout): se comprueba en el navegador | RF-2 |
| `frontend/src/ui/FoldButton.test.ts` | Crea | Marcado renderizado por estado: atributo, nombre, sentido del chevron, punto y descripción | RF-1 a RF-3, RF-7 |
| `frontend/src/styles/fold.css` | Crea (T9 lo modifica) | Tamaños (28 px visible, 44 px pulsable), halo blanco de 2 px alrededor del círculo (D-14, T9), posición del círculo en cada borde y disposición, giro del chevron de 200 ms, movimiento reducido, el anillo de foco dibujado en el círculo visible, con el color, el grosor y el desfase del global de `index.css` y pegado al halo (el botón no lleva anillo propio), y el círculo de la barra a 4 px del borde superior de su zona (el alcance del halo y del anillo, 18 px, menos el radio del círculo, 14 px). Las dos variables de la barra, `--fold-bar-gap` (8 px por debajo de 900 px y 10 px desde 900 px: de la barra de filtros al borde inferior de los chips; los 10 son el hueco con barras de desplazamiento que no ocupan sitio, y con la barra fina que sí ocupa sitio el borde de los chips queda 5 px más arriba, sin que la zona los corte) y `--fold-bar-left` (0 y 400 px), son constantes vigiladas: un test lee las clases de `FilterBar.tsx` de las que salen y falla si cambian | RF-1, RF-2, RF-4 |
| `frontend/src/styles/fold.test.ts` | Crea (T9 lo modifica) | `fold.css` e `index.css` leídos como texto: el halo blanco de 2 px y el anillo de foco en el círculo visible, con el color y el grosor leídos del anillo global de `index.css`, pegado al halo (el halo acaba donde empieza el anillo y ninguno pasa del radio 18 px), el botón sin anillo propio, el círculo de la barra a 4 px del borde superior de su zona, tamaños, giro y movimiento reducido en cada regla con transición, anillo global de foco, posición del círculo de la barra con las medidas de la 008 y las clases de `FilterBar.tsx` de las que salen las dos variables; posición del círculo del panel, con las declaraciones exactas de cada regla (fuera y dentro del `@media` de 900 px, plegado y desplegado) y las guardas de las medidas de `ResultsPanel.tsx` e `index.css` de las que salen | RF-1, RF-2, RF-4 |
| `frontend/src/styles/index.css` | Modifica | Importa `fold.css`; variables compartidas del círculo (zona de 44 px y su mitad) junto a `--panel-height` | RF-1, RF-2, RF-14 |
| `frontend/src/i18n/es.ts` | Modifica | «Filtros», «Resultados» y la descripción «Hay filtros aplicados» | RF-3, RF-7 |
| `frontend/src/pages/MapPage.tsx` | Modifica | Estado de plegado, círculos, barra montada o no, medidas de la zona, observador del tamaño de la zona del mapa (ventana y barra), reinicio tras el reintento | RF-5 a RF-8, RF-11 a RF-13, RF-15 |
| `frontend/src/panel/ResultsPanel.tsx` | Modifica | Plegado: la región de estado sigue montada y oculta a la vista; la lista y las acciones se desmontan; marca `data-folded` para el aviso | RF-9, RF-10 |
| `frontend/src/panel/ResultsPanel.test.ts` | Modifica | Hoy fija `h-(--panel-height)` y las esquinas del `aside`; pasa a probar desplegado y plegado | RF-9, RF-10 |
| `frontend/src/map/MapView.tsx` | Modifica | «Reintentar» del error del mapa puede recibir el foco al montarse | RF-15 |
| `frontend/src/map/useFreeZoneTop.ts` | Modifica | Observa también el contenedor del mapa, para republicar `--free-top` cuando plegar la barra mueve los controles | RF-14 |
| `frontend/src/styles/notice.css` | Modifica | Ancla el aviso a lo que ocupa el panel en cada estado y a su círculo, por debajo y desde 900 px | RF-14 |
| `frontend/src/app/LogoutNotice.test.ts` | Modifica | Lee `notice.css` como texto: se añaden las reglas del anclaje con el panel plegado | RF-14 |
| `specs/020-collapsible-panels/tasks.md` | Crea | Tareas | — |
| `specs/020-collapsible-panels/validation.md` | Crea | Evidencia de navegador y veredicto | RF-1 a RF-15 |
| `MEMORY.md` | Modifica | Al cerrar la spec | — |

No se tocan: `FilterBar.tsx` y su test (la barra se desmonta desde `MapPage`), `AppShell.tsx` (el host del aviso no cambia), `freeZoneTop.ts` (la fórmula no cambia), `backend/`, `backend/openapi.json`, `schema.gen.ts`, `package.json` ni su fichero de bloqueo.

## Modelo de datos y migraciones
Ninguno. No hay migraciones ni acceso a la base de datos.

## Contrato de API
Ninguno. Ni rutas, ni permisos, ni cuerpos nuevos. El anónimo y el usuario ven lo mismo. `openapi.json` y los tipos generados no cambian.

## Lógica
Funciones puras en `foldState.ts`; lo externo (medidas del navegador) entra como parámetro.
- `coversMapControls(measures)`: devuelve verdadero si, por debajo de 900 px de ancho, la altura del panel desplegado es mayor que la altura de la zona del mapa menos lo que ocupan los controles (118 px). Desde 900 px devuelve falso. `measures` lleva el ancho y el alto de la ventana, el tamaño de la `rem`, la altura de la zona del mapa y la extensión de los controles.
- `panelHeightFor(viewportHeight, remPx)`: el mayor de el 40 % del alto de la ventana y 15 `rem`, la misma fórmula que `--panel-height` en `index.css`. Un test lee `index.css` como texto y comprueba que la fórmula sigue siendo `max(40dvh, 15rem)`; si alguien la cambia, falla.
- Reductor de `FoldState = { barFolded, panelFolded, covered }`:
  - `start(covers)`: arranque nuevo: barra desplegada, panel plegado si `covers`, `covered = covers`;
  - `toggleBar` y `togglePanel`: alternan una pieza; `toggleBar` no pliega nada más;
  - `zoneResized(covers)`: cuando cambia el tamaño de la zona del mapa, por la ventana o por plegar o desplegar la barra, si antes no tapaba (`covered` falso) y ahora sí, y el panel está desplegado, lo pliega; nunca despliega; siempre actualiza `covered`. Un panel que ya tapaba porque el visitante lo desplegó no se pliega;
  - `reset(covers)`: igual que `start`, para el reintento del estilo.
- `barView(fold, filters, styleFailed)` en `foldView.ts`: devuelve `{ barMounted, buttonMounted, filtersApplied }`. La barra se monta solo desplegada y sin fallo del estilo; su círculo, con cualquier estado salvo el fallo del estilo; `filtersApplied` es `hasActiveFilters` y no depende del plegado. `MapPage` solo lo lee.
- El umbral de la spec (522 px de alto por debajo de 900 px de ancho) no es un número del código: sale de la fórmula con las medidas de la barra superior (56 px), de la barra de filtros (108 px), de los controles (118 px) y del panel (`max(40 %, 240 px)`). Los tests lo comprueban en 521 y en 522.

## Interfaz
- **Círculo**: botón de `FoldButton`, círculo visible de 28 px con chevron y zona pulsable de 44 × 44 px, centrada en el círculo en el del panel y colocada según D-12 (no centrada) en el de la barra. Un halo blanco de 2 px rodea el borde (radio de 14 a 16 px), siempre visible; con foco, el anillo de la 016 se dibuja en el círculo visible, no en la zona pulsable: centrado en él, de 16 a 18 px, pegado al halo y por encima de él, y el botón no lleva anillo propio; ni el halo ni el anillo pasan del radio 18 px (D-14). El chevron cambia de sentido con un giro de 200 ms; con movimiento reducido no hay giro. Los círculos no animan su posición: cambian de sitio de golpe.
- **Dónde está**: ambos círculos son hermanos de `MapView` y `ResultsPanel` dentro de la zona del mapa (que ya es `relative`), con `position: absolute` y variables de posición por borde:
  - barra desplegada: el círculo cruza el borde inferior de la barra y ni él, con su halo y su anillo de foco (radio 18 px, D-14), ni su zona pulsable suben por encima del borde inferior de los chips, medido con las barras de desplazamiento que no ocupan sitio (el peor caso). La zona pulsable (44 px de alto) empieza en ese borde de los chips y el círculo visible (28 px) queda 4 px por debajo del borde superior de su zona, con la barra desplegada y con la plegada: esos 4 px son el alcance del halo y del anillo (18 px) menos el radio del círculo (14 px), y es la regla, no un número suelto. Por debajo de 900 px, en el extremo izquierdo (zona desde x = 0); desde 900 px, en el extremo izquierdo de la parte del mapa a la derecha de los 400 px de la columna (zona desde x = 400). Con las medidas de la 008: por debajo de 900 px el borde inferior de los chips está en y = 156 y el de la barra en 164, así que el círculo va en y 160–188 y la zona en 156–200; desde 900 px, en 110 y 120, círculo en 114–142 y zona en 110–154 (con la barra de desplazamiento fina que ocupa sitio, los chips acaban en 105 y el radio 18 px queda 5 px por debajo de ellos; con la que no ocupa sitio, en 110, a ras: la cuenta del peor caso). El plan expresa la distancia de ese borde al borde inferior de la barra con las medidas del grupo de chips, no con estos números;
  - barra plegada: la zona pulsable pegada arriba de la zona del mapa (y 56) y el círculo 4 px por debajo (y 60–88), en el mismo x, de modo que el radio 18 px llega al borde superior de la zona del mapa y no se recorta;
  - panel por debajo de 900 px: la zona pulsable, centrada sobre el borde superior del panel; plegado, con la zona pegada al borde inferior de la zona del mapa y el círculo, centrado en ella, a 8 px del borde; desde 900 px: la zona, centrada sobre el borde derecho de la columna (x = 400) y en vertical en la zona del mapa; plegado, con la zona pegada al borde izquierdo y el círculo a 8 px de él. El sentido del chevron del panel depende de la disposición: `MapPage` la lee con `useWideLayout` y la pasa como `layout`.
- **Panel plegado**: el `aside` sigue montado con su cabecera y su región de estado, pero oculto a la vista con la técnica de «solo para lectores» (no `display: none`, que quitaría la región del árbol de accesibilidad); la lista y los botones de acción no se montan. El `aside` plegado sigue siendo un landmark con su nombre accesible, que envuelve la región de estado.
- **Foco al plegarse el panel por un cambio de tamaño**: si `zoneResized` pliega el panel y el foco estaba dentro del `aside`, el foco pasa al círculo del panel antes de que el panel se pliegue; si no, caería en `body`. La decisión es la función pura `shouldFocusPanelButton` (detalle de RF-13, no un requisito nuevo); plegar con el círculo no la necesita, porque el foco ya está en él.
- **Barra plegada**: no se monta; el mapa gana su altura. El texto y los filtros siguen en el estado de `MapPage`.
- **Punto**: pequeño círculo en la esquina del círculo de la barra, solo con la barra plegada y filtros aplicados; la descripción accesible («Hay filtros aplicados») va con `aria-describedby` y el nombre no cambia.
- **Orden de tabulación**: el círculo de la barra va justo después de la barra y antes de `MapView` (con la barra plegada es lo primero que se alcanza tras la barra superior); el del panel, justo antes de `ResultsPanel`, dentro de la zona del mapa; se registra en la validación.
- **Estados**: carga, vacío, error y éxito del panel no cambian; plegado solo se anuncian (RF-10).
- **Móvil primero**: se diseña a 375 px y se amplía; se verifica a 375 × 667, 667 × 375, 1280 × 800, 899 y 900 px.

## Decisiones
| Decisión | Opciones | Elegida | Qué evita | Coste |
|---|---|---|---|---|
| D1. Cómo saber que el panel tapa un control | A) Rectángulos reales (panel y controles) tras cargar el mapa. B) Función pura con las medidas como parámetro, leídas al montar y cada vez que cambia el tamaño de la zona del mapa. C) Media query fija en CSS | B | Con A, el panel se ve desplegado hasta que carga el mapa (parpadeo); con C, un número escrito a mano que no sigue a las medidas | La extensión de los controles (118 px) es una constante con nombre que se contrasta en el navegador; la fórmula de la altura del panel está duplicada y la vigila un test |
| D2. Dónde viven los círculos | A) Dentro de `FilterBar` y de `ResultsPanel`. B) Hermanos en la zona del mapa, montados por `MapPage` | B | Con A, el círculo desaparece con la pieza y el foco cae en `body`; el mismo elemento plegado o desplegado mantiene el foco | `MapPage` conoce la posición de cada círculo por CSS |
| D3. Qué queda del panel plegado | A) `display: none` en todo el `aside`. B) `aside` oculto a la vista, con la región montada y la lista y las acciones sin montar. C) Una segunda región solo para lectores | B | Con A, la región deja de anunciar; con C, dos anuncios por cada cambio | El `aside` plegado no es invisible para el árbol de accesibilidad: queda su región y el landmark con su nombre que la envuelve, como pide la spec (RF-9 dice «su círculo y la región de estado») |
| D4. Cómo sigue el aviso al panel y a los controles | A) CSS con `:has()`, atributos `data-` y variables, como en la 016, y `useFreeZoneTop` observando el contenedor del mapa. B) Publicar con JavaScript lo que ocupa cada pieza | A | Con B, un segundo mecanismo de medida y más repintados | El selector depende de `data-folded` del `aside`, que hay que mantener |
| D5. Animación al plegar | A) Transición de altura de la barra de 200 ms. B) La barra se monta y desmonta sin animar su altura; solo giran los chevrons (200 ms); los círculos no animan su posición | B | Con A, MapLibre redimensiona y redibuja unas cuatro veces por pulsación (el observador va con retardo) y cada una cancela y reprograma la petición | Plegar la barra es un cambio brusco; el criterio de la spec permite no animar |
| D6. Cómo sabe `MapPage` la disposición para el sentido del chevron del panel | A) Dos atributos de sentido en `FoldButton` y que el CSS elija por media query. B) Un hook con `matchMedia('(min-width: 900px)')` que pasa la prop `layout`, que `FoldButton` ya tiene | B (`useWideLayout.ts`) | Con A, cambia el contrato de `FoldButton` y los tests de la T2 | El hook no se prueba con vitest (sin layout), solo en el navegador; el 900 px está también en el CSS |
| D7. Altura del círculo del panel desde 900 px | A) Arriba, junto al círculo de la barra. B) Centrado en vertical en la zona del mapa | B | Con A, dos círculos juntos en x = 400 y cerca del zoom y la atribución | Con la barra plegada o desplegada la zona del mapa cambia y el círculo sigue su centro |
| D8. Dónde queda el círculo del panel plegado | A) El círculo visible pegado al borde. B) La zona pulsable pegada al borde y el círculo, centrado en ella, a 8 px | B | Con A, la zona de 44 px dejaría de estar centrada en el círculo, como define la spec | Plegado, el círculo queda a 8 px del borde y no a ras |
| D9. Qué queda en el árbol de accesibilidad con el panel plegado | A) Solo la región de estado, sin el `aside`. B) El `aside` con su nombre, que envuelve la región | B | Con A, habría que sacar la región del `aside` y cambiaría de sitio al plegar, con lo que se desmontaría | Un landmark más en el árbol; RF-9 se comprueba contando el círculo y la región dentro de él |
| D10. Cómo se separa el círculo del mapa (D-14) | A) Otro color para el borde y el anillo. B) Contorno de dos tonos: halo blanco de 2 px y anillo de foco pegado a él, en el botón. C) Lo mismo que B pero con el anillo dibujado en el círculo visible, no en el botón, y el círculo de la barra 4 px por debajo del borde superior de su zona. D) Aceptar el límite medido en la validación | C | Con A, un solo color tendría que contrastar a la vez con los círculos de datos del mapa, azules, y con las etiquetas oscuras del estilo; con B, el anillo del botón (44 px) quedaba 8 px por debajo del círculo de la barra, cuya zona no va centrada, y el círculo tapaba su parte de arriba (medido); con D, el borde y el anillo se quedan en 1,00:1 sobre los círculos de datos | `fold.css` quita el anillo del botón (con `!important`, porque la regla global no va en capa) y lo pone en el círculo con las mismas propiedades que el global, que un test lee de `index.css`; el halo y el anillo suman 4 px de alcance sobre el círculo, y el de la barra baja 4 px dentro de su zona para no subir por encima de los chips ni de la zona del mapa |

## Blast radius
- `MapPage.tsx` pasa de no tener estado de interfaz a llevarlo; no tiene test propio hoy, así que su regresión está en el navegador.
- `ResultsPanel.test.ts` fija la clase `h-(--panel-height)` del `aside` y sus esquinas; se reescribe para los dos estados.
- `LogoutNotice.test.ts` comprueba selectores de `notice.css`; las reglas nuevas no deben quitar `.notice-card[data-open]`.
- `useFreeZoneTop.ts` lo usa `AppShell` en todas las páginas: debe seguir funcionando sin mapa (registro, entrada y «Página no encontrada»), donde no hay contenedor del mapa que observar.
- `MapView.tsx` lo usan `MapPage` y su error de estilo: el foco inicial de «Reintentar» solo se activa con la marca nueva.
- La petición de bienes: plegar la barra emite `movestart` y `moveend` y el planificador (`scheduler.ts`) cancela y reprograma; no se toca.

## Riesgos
| Riesgo | Mitigación |
|---|---|
| La anchura de la atribución y los 118 px de los controles están medidos a 375 y 1280 px (008), no a los demás anchos | La T8 mide los controles a 667, 899 y 900 px y registra la diferencia con la constante |
| `useFreeZoneTop` no republica `--free-top` al plegar la barra (la lectura del código lo sugiere, sin comprobar en navegador) | Test del anclaje en CSS (T6) y comprobación en navegador con el aviso visible, plegando y desplegando |
| El aviso (`z-index` 20) cubre el círculo del panel (`z-index` inferior) cuando la zona libre es menor que el aviso | Es el comportamiento aceptado en la spec (D-10); el círculo se queda por debajo del aviso, nunca de los controles del mapa |
| Resuelto: el halo y el anillo (hasta el radio 18 px) del círculo de la barra llegaban por encima del borde inferior de los chips (−4 px a 375, 667 y 899 px) y, plegada, de la zona del mapa | El círculo baja 4 px dentro de su zona (D-12); la T9 mide la distancia del radio 18 px a los chips y a la zona del mapa en los cinco anchos y los dos estados, y el centro del anillo en los dos círculos |
| Girar el móvil entre dos tamaños con la emulación del navegador puede recargar la página (observado en proyectos anteriores al pasar de escritorio a móvil) | Para girar se redimensiona la página sin cambiar de modo; si recarga, se registra y se prueba con el cambio de tamaño real |

## Estrategia de tests
| RF | Cómo se verifica |
|---|---|
| RF-1 | vitest: sentido del chevron de la barra por estado (`FoldButton.test.ts`) y el halo blanco de 2 px en `fold.css` (`fold.test.ts`); navegador: 28 px y 44 × 44 px, zona desde x = 0 por debajo de 900 px y desde x = 400 desde 900 px, y, con la barra plegada y desplegada, que la zona pulsable no corta ningún chip, la atribución, el zoom ni la zona del círculo del panel y el círculo visible no corta ningún chip; contraste de 3:1 del chevron y, en cada píxel de la corona, del borde o del halo |
| RF-2 | vitest: sentido del chevron del panel por estado y disposición; navegador: tamaño, posición y contraste del borde o del halo |
| RF-3 | vitest: `aria-expanded` y nombre en las cuatro combinaciones (`FoldButton.test.ts`); navegador: árbol de accesibilidad |
| RF-4 | vitest: el anillo de foco en el círculo visible, el botón sin anillo propio y el anillo pegado al halo en `fold.css` (`fold.test.ts`); navegador, solo con teclado: Intro, Espacio, anillo de foco con el centro, medido por píxeles, a ±1 px del círculo visible, foco que no cae en `body`, orden de Tab, y el anillo contra el halo de 3:1 como mínimo en cada fondo |
| RF-5 | navegador: la zona del mapa gana 108 px (por debajo de 900 px) y 64 px (desde 900 px), ±1 px; los controles de filtro no están en el árbol |
| RF-6 | vitest: el estado de filtros no cambia al plegar (`filters.ts`, ya probado) y el reductor no toca filtros; navegador con la red |
| RF-7 | vitest: el círculo lleva punto y descripción solo plegado y con filtros; navegador: contraste del punto |
| RF-8 | navegador: «Quitar filtros» del panel con la barra plegada, petición, punto y foco |
| RF-9 | vitest: marcado plegado sin tarjetas ni acciones (`ResultsPanel.test.ts`); navegador: árbol de accesibilidad y lista de peticiones |
| RF-10 | vitest: la región de estado está montada y con su texto plegada y desplegada; navegador: no se desmonta al plegar y el panel no se despliega solo ante un error simulado |
| RF-11 | navegador: lienzo igual a su contenedor tras plegar y desplegar la barra, a los tres anchos |
| RF-12 | vitest: `scheduler.test.ts` solo cubre la espera, la cancelación y el descarte de respuestas viejas; la regla de petición con un cambio de zona no tiene test y la cubre el navegador: una petición por pulsación de la barra y ninguna por el panel |
| RF-13 | vitest: la regla y sus transiciones, en 521 y 522 px y en los tres anchos, y la secuencia de 899 × 450 con plegar y desplegar la barra (`foldState.test.ts`); navegador: arranque a los tres anchos, girando de 375 × 667 a 667 × 375 y de vuelta, y a 899 × 450 plegando y desplegando la barra |
| RF-14 | vitest: las reglas de anclaje del texto de `notice.css` con el panel plegado y desplegado (`LogoutNotice.test.ts`); navegador: rectángulos del aviso frente a círculos y controles en las cuatro combinaciones |
| RF-15 | vitest: el reinicio vuelve al estado inicial; navegador: estilo bloqueado, foco en «Reintentar» y círculos de vuelta |
| RNF almacenamiento | navegador: almacenamiento local y de sesión vacíos y cookies sin cambios tras plegar y desplegar |
| RNF movimiento | vitest: `fold.css` (como texto) anula la transición con movimiento reducido; navegador: emulación de la preferencia |

## Afirmaciones no verificadas
- Que MapLibre 6.14.0 redimensiona solo al plegar la barra (la documentación consultada es de la rama principal; RF-11 lo comprueba).
- Que el contenedor del mapa cambia de tamaño al plegar la barra y que observarlo basta para republicar `--free-top`.
- La atribución (324,6 px de ancho, pegada a la derecha) y los controles (118 px) están medidos a 375 y a 1280 px (008); a los demás anchos son estimaciones.
- El borde inferior de los chips desde 900 px está medido (T3, corrección): y = 105 con la barra de desplazamiento fina que ocupa sitio (grupo en y 57–119) y y = 110 con la que no ocupa sitio (grupo en y 62–114). El hueco de 10 px de `--fold-bar-gap` es el segundo caso; en el primero la zona no corta los chips.
- Que, con el círculo de la barra a 4 px del borde superior de su zona, el radio 18 px no toca ningún chip (con las barras de desplazamiento que no ocupan sitio) ni sale de la zona del mapa, y que el anillo dibujado en el círculo queda centrado (±1 px) en los dos círculos: lo mide la T9 en los cinco anchos.
- Que una región `role="status"` sin vista (técnica «solo para lectores») sigue anunciando en un lector real; el navegador solo permite comprobar el árbol de accesibilidad, no el anuncio.
- Que la zona de contenido mide el alto de la ventana menos 56 px en todos los anchos.
- Que la fórmula de la altura del panel (`max(40dvh, 15rem)`) se calcula igual con `innerHeight` que con `dvh` en un móvil con barra de direcciones que se esconde.

## Skills que aplican
- sdd (fases, tareas y validación).
- frontend-design (el círculo y su posición sobre el mapa).
- web-design-guidelines (revisión de accesibilidad de los círculos y de la región de estado antes de la validación).
