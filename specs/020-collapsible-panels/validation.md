# Validación — 020-collapsible-panels
Rama: `feature/020-collapsible-panels` (último commit al empezar, `dbf5c06`) · Entorno: frontend en el host (Vite de desarrollo, puerto 5173), Chrome DevTools MCP con `emulate` solo de viewport (sin móvil ni táctil) y stack de Docker Compose con `backend` y `db` arriba (API pública y de sesión).

Fecha: 2026-12-03 · T1 a T7 hechas. Esta validación cierra la T8: cada RF contra su criterio y su «Prueba», a 375 × 667, 667 × 375, 1280 × 800, 899 × 800 y 900 × 800.

Veredictos: **cumple**, **con límite** (fallo conocido frente al texto del RF, descrito en «Límites registrados») y **sin probar** (se cumple con lo medido, pero una parte del criterio no se pudo medir; la nota dice cuál).

## Entorno
| Elemento | Estado |
|---|---|
| Vite de desarrollo | Puerto 5173, ya levantado. No se lanza, para ni relanza desde la sesión. |
| Stack de Docker Compose | `backend` y `db` arriba y sanos. No se ejecutó `up`, `migrate`, `build` ni `restart`. |
| Cuenta de prueba | `t20-a@example.com`, creada desde el formulario de `/register` con autorización expresa, para el aviso real de RF-14. Contraseña generada en la propia página con `crypto` y no devuelta ni guardada; sin pulsar el ojo y sin capturas ni snapshots con el campo relleno. La sesión se cerró con el reintento de la salida (`GET /api/v1/auth/session/` después: sin usuario). Ninguna sesión abierta. |
| Navegador | Una pestaña, sin sesión salvo durante la prueba del aviso. El navegador del MCP se reinició una vez durante la validación (cambiaron los identificadores de página, sin más efecto). |
| `git diff dev..HEAD --name-only` | Sin cambios en `backend/`, `backend/openapi.json`, los tipos generados, `package.json` ni su fichero de bloqueo: solo `frontend/src/`, `specs/020-collapsible-panels/` y `MEMORY.md`. |

## Cómo se midió
- **Rectángulos:** `getBoundingClientRect` desde la página, con la animación terminada (esperas de 0,9 a 1,8 s). Controles del mapa: `.maplibregl-ctrl-top-right` (extensión), `.maplibregl-ctrl-attrib` y el grupo de zoom. Chips: los doce botones con `aria-pressed`. «Corta» es una intersección de más de 0,5 px entre rectángulos.
- **Estados:** las cuatro combinaciones de barra y panel (desplegada/plegada × desplegado/plegado) se alcanzan con `click()` sobre los círculos y se miden en cada una, en cada ancho, tras un arranque limpio con recarga. Otras pulsaciones son clics reales del MCP (el chip, el círculo «Filtros» en la prueba de filtros, la primera vez que se pulsa «Quitar filtros», «Salir» y los «Reintentar») y el resto, `click()` desde la página; el teclado, con pulsaciones reales (Tab, Mayús+Tab, Intro y Espacio).
- **Peticiones:** un `initScript` que envuelve `fetch` y registra cada llamada a `/api/`. El fallo del aviso se provoca rechazando solo el `POST` a `/api/v1/auth/logout/` en ese mismo envoltorio (como en la 016, sin cortar el resto de la red).
- **Cálculos** de contraste con la fórmula de WCAG 2.x sobre los colores calculados por el navegador.

## Medidas por ancho
Resumen de las cuatro combinaciones por ancho. En todas: círculo visible de 28 × 28 px y zona pulsable de 44 × 44 px, zona pulsable entera dentro de la pantalla, 0 cortes de la zona o del círculo de la barra con ningún chip, ni con la atribución, ni con el zoom, ni con la zona del círculo del panel, ni del círculo del panel con ningún control; lienzo y contenedor del mapa con la misma medida (diferencia 0 px en ancho y alto) y extensión de los controles de 118 px desde el borde superior de la zona (zoom hasta 118 px, atribución hasta 20 px). Desbordamiento horizontal: ninguno (`scrollWidth` igual a `clientWidth`).

| Ancho | Arranque (barra / panel) | Zona del mapa, barra desplegada → plegada | Círculo y zona de la barra desplegada | Zona del círculo del panel |
|---|---|---|---|---|
| 375 × 667 | desplegada / desplegado | 503 → 611 px (+108) | círculo x 8–36, y 156–184; zona x 0–44, y 156–200 (borde de la barra 164, borde de los chips 156) | desplegado x 165,5–209,5, y 378,2–422,2; plegado y 623–667 |
| 667 × 375 | desplegada / **plegado** | 211 → 319 px (+108) | igual que a 375 | desplegado (a mano) y 113–157; plegado y 331–375 |
| 1280 × 800 | desplegada / desplegado | 680 → 744 px (+64) | círculo x 408–436, y 110–138; zona x 400–444, y 110–154 (borde de la barra 120, borde de los chips 105; la zona empieza 5 px por debajo) | desplegado x 378–422, y 438–482; plegado x 0–44 |
| 899 × 800 | desplegada / desplegado | 636 → 744 px (+108) | círculo y 156–184; zona x 0–44, y 156–200 | desplegado x 427,5–471,5, y 458–502; plegado y 756–800 |
| 900 × 800 | desplegada / desplegado | 680 → 744 px (+64) | círculo y 110–138; zona x 400–444, y 110–154 | desplegado x 378–422, y 438–482; plegado x 0–44 |

- **Barra plegada:** círculo en el mismo x, arriba de la zona del mapa (y 56–84, zona y 56–100).
- **Por debajo de 900 px**, el borde derecho de la zona del círculo de la barra queda a la izquierda de la atribución: −6,4 px a 375 y −298,4 px a 667 (a 899, igual que a 375).
- **Chevron** (ángulo de `transform` medido): barra 0° desplegada y 180° plegada; panel por debajo de 900 px 180° desplegado y 0° plegado; desde 900 px 270° desplegado (hacia la izquierda) y 90° plegado (hacia la derecha). A 899 y 900 px cambia de disposición con la misma altura.
- **Peticiones de bienes** (1 por pulsación de la barra, 0 por el panel), con movimiento normal: 375, 667, 1280, 899 y 900 px (plegar y desplegar la barra: 1 y 1; plegar el panel: 0). Con movimiento reducido emulado, a 375 × 667: plegar la barra 1, desplegarla 1; zona 503 → 611 → 503.
- **Lienzo** igual al contenedor tras cada pulsación (p. ej. `375x611` y `375x503`; `canvas.width` y `canvas.height` coinciden).

## Contraste (3:1 en elementos gráficos)
Colores calculados por el navegador: relleno `rgb(255, 255, 255)`; borde de 1 px y chevron `rgb(18, 63, 159)`; punto `rgb(22, 71, 184)` con borde blanco de 2 px.

| Par | Contraste | Umbral | Resultado |
|---|---|---|---|
| Chevron contra el relleno | 9,39 | 3 | cumple |
| Borde contra el relleno | 9,39 | 3 | cumple |
| Punto contra el relleno del círculo | 7,99 | 3 | cumple (el punto además se distingue por su forma y su borde blanco, no solo por el color) |
| Borde contra los fondos claros del mapa (`#F2F3F0` 8,43; `#E6E9E5` 7,67; `#C2C8CA` 5,55; `#EAEAE5` 7,78; `#E0E0E0` 7,11; `#D5D5D5` 6,39; `#FFFFFF` 9,39; `#B2B2B2` 4,43) | de 4,43 a 9,39 | 3 | cumple |
| **Borde contra el peor fondo (negro puro)** | **2,24** | 3 | **no llega** |
| Borde contra la etiqueta de calle `#666666` / de agua `#495E91` | 1,63 / 1,47 | 3 | no llega (fondos oscuros del estilo, 016) |
| Relleno blanco contra los mismos fondos oscuros (negro puro; `#666666`; `#495E91`) | 21,00; 5,74; 6,38 | 3 | cumple |

El borde no llega a 3:1 contra el peor fondo (RF-1, RF-2). En cada fondo de referencia de la 016, el borde o el relleno blanco superan 3:1 (como mínimo 4,43), de modo que el círculo se reconoce sobre todos ellos; el texto de los RF mide el borde, y el borde solo no lo cumple contra las etiquetas oscuras. Se registra como límite.

## Filtros (RF-6, RF-7, RF-8), a 375 × 667
- **RF-6:** con el chip «Bicicleta eléctrica» y el texto «bici», la petición lleva `category=ebike&q=bici` y el panel dice «3 bienes en esta zona con estos filtros». Con la barra plegada: una petición con los mismos filtros y el panel igual. Al desplegar, el mismo chip marcado y el mismo texto. Texto aún sin lanzar (valor y pulsación del círculo con 30 ms de diferencia): una sola petición, con `q=bicicleta`.
- **RF-7:** con la barra plegada y filtros, el círculo lleva el punto (12 × 12 px, y 53–65) y `aria-describedby` apunta a «Hay filtros aplicados»; el nombre sigue siendo «Filtros». Con la barra desplegada: ni punto ni descripción. Un texto de tres espacios: sin punto ni descripción. Árbol de accesibilidad con la barra plegada: `button "Filtros" description="Hay filtros aplicados"`.
- **RF-8:** con la barra plegada, categoría y texto «zzzzzz» que no encuentra nada, el panel dice «No hay bienes en esta zona con estos filtros» con «Quitar filtros». Al pulsarlo (clic real): una petición sin filtros, el punto y la descripción desaparecen con la barra aún plegada, el foco pasa a la cabecera del panel («24 bienes en esta zona»), y al desplegar la barra no hay chip marcado ni texto.

## Panel (RF-9, RF-10), a 375 × 667 y 667 × 375
- **Árbol de accesibilidad con el panel plegado** (667 × 375): `button "Resultados"` (sin `expanded`) y `complementary "Bienes en esta zona"` que envuelve la región de estado con su encabezado «24 bienes en esta zona». Sin tarjetas ni botones de acción. Con la barra plegada (375 × 667): el árbol no contiene el campo ni ningún chip.
- **Plegar y desplegar el panel:** 0 peticiones a la API; el lienzo conserva su medida (`375x503`); la región de estado es el mismo elemento antes y después (`===`) y su texto no cambia.
- **Anuncios:** con el panel plegado y plegar la barra, la región pasa por «Buscando bienes…» y «24 bienes en esta zona», una vez cada uno (un cambio de texto por estado, observado con un `MutationObserver` sobre la región).
- **Error simulado** (`fetch` rechazado): la región muestra «No hay conexión. Comprueba tu red y vuelve a intentarlo.», sigue siendo el mismo elemento, el panel sigue plegado (`aria-expanded="false"`, `data-folded`) y no tiene botones.

## Estado inicial y cambios de tamaño (RF-13)
- **Arranque:** 375 × 667 y 1280 × 800, barra y panel desplegados; 667 × 375, panel plegado y barra desplegada, sin que el panel tape ningún control.
- **Límite de 899 px de ancho:** 521 px de alto, panel plegado (zona 357 px; el panel de 240 px quedaría a 1 px de tapar); 522 px de alto, panel desplegado (zona 358 px; el borde superior del panel coincide con el borde inferior de los controles, 282 px).
- **Giro** sin recargar la página (mismo documento): 375 × 667 con el panel desplegado → 667 × 375: panel plegado → 375 × 667: sigue plegado.
- **899 × 450:** arranque con el panel plegado; plegar la barra (zona 286 → 394 px) lo deja plegado; desplegar el panel a mano lo despliega (su borde superior en 210 px, por debajo de los controles, 174 px); desplegar la barra lo pliega; volver a plegar la barra no lo despliega.
- **Desplegado a mano a 667 × 375**, pasar a 667 × 374: el panel sigue desplegado.

## Teclado (RF-4): orden de Tab
Recorrido con Tab real desde el inicio del documento, a 375 × 667 y 1280 × 800 (el mismo orden, 24 paradas):

1. enlace de la marca «RentRadar»; 2. «Entrar»; 3. «Registrarse»; 4. campo «Buscar por título»; 5 a 16. los doce chips (de «Bicicleta eléctrica» a «Otros»); 17. círculo **«Filtros»**; 18. región «Mapa de bienes en alquiler»; 19. «OpenFreeMap»; 20. «© OpenMapTiles»; 21. «OpenStreetMap»; 22. «Acercar»; 23. «Alejar»; 24. círculo **«Resultados»**.

- Con la barra plegada, el orden es «Registrarse» → «Filtros» → mapa (Mayús+Tab y Tab reales, a los dos anchos).
- **Intro y Espacio** sobre cada círculo, con cada pieza desplegada y plegada: pliegan y despliegan, y el foco sigue en el mismo círculo (`document.activeElement` es el botón, nunca `body`).
- **Anillo de foco:** en los círculos, `outline` de 2 px sólido `rgb(22, 71, 184)` con desfase de −6 px (el anillo queda a 2 px del círculo de 28 px); en los chips, 2 px con desfase −5 px; en el mapa y sus controles, 3 px `rgb(20, 24, 31)` con desfase 2 px (el de la 006).

## Aviso real de salida (RF-14)
Con sesión iniciada (`t20-a@example.com`), solo el `POST` de salida rechazado, clic real en «Salir» y aviso abierto; cuatro combinaciones por ancho. «Cabe» compara la zona libre (entre los controles más 8 px y el bloque del panel con su círculo, o a la derecha de la columna y su círculo) con el aviso.

| Ancho | Barra / panel | Aviso | Zona libre | Resultado |
|---|---|---|---|---|
| 1280 × 800 | desplegada / desplegado | 560 × 74, x 571–1131, y 718–792 (a 8 px del fondo) | 858 px de ancho | sin cortes; a la derecha de la columna y su círculo |
| 1280 × 800 | plegada / desplegado | igual | 858 px | sin cortes |
| 1280 × 800 | plegada / plegado | x 382–942 | 1236 px | sin cortes |
| 1280 × 800 | desplegada / plegado | x 382–942 | 1236 px | sin cortes |
| 375 × 667 | desplegada / desplegado | 359 × 130, x 8–367, y 290–420 | 88,2 px (< 130) | **cubre el panel y su círculo**; empieza 8 px bajo los controles; sin cortar controles ni el círculo de la barra |
| 375 × 667 | plegada / desplegado | y 240,2–370,2 | 196,2 px | sin cortes; a 8 px sobre la zona del círculo del panel |
| 375 × 667 | plegada / plegado | y 485–615 | 441 px | sin cortes; a 8 px sobre la zona del círculo |
| 375 × 667 | desplegada / plegado | y 485–615 | 333 px | sin cortes |
| 667 × 375 | desplegada / desplegado (a mano) | 560 × 74, x 53,5–613,5, y 290–364 | negativa (el panel de 240 px ocupa casi toda la zona) | sin cortar controles; cubre el panel |
| 667 × 375 | plegada / desplegado (a mano) | y 182–256 | negativa | sin cortar controles; cubre el panel |
| 667 × 375 | plegada / plegado | y 249–323 | 149 px | sin cortes; a 8 px sobre la zona del círculo |
| 667 × 375 | desplegada / plegado (arranque) | y 290–364 | 41 px (< 74) | **cubre la zona del círculo del panel** (y 331–375); sin cortar controles |

- **Zona del aviso** (`.notice-zone`): su borde superior es el borde inferior de los controles más 8 px, a 1280 px: y 246 con los controles hasta 238 (barra desplegada) y y 182 con los controles hasta 174 (barra plegada). En las combinaciones en que el aviso no cabe, su tarjeta empieza justo ahí (8 px).
- **`--free-top`:** 190 px con la barra desplegada y 126 px con la plegada (el desplazamiento de los controles, 64 px), a 1280 px; 234 y 126 px a 375 y 667 px (108 px de diferencia).
- **Resultado:** ninguna medida muestra el aviso cortando un control del mapa; en las dos combinaciones en que la zona libre es menor que el aviso, cubre el panel y su círculo, como admite la spec (D-10).
- **Cierre:** el reintento de la salida con la red de vuelta retiró el aviso y cerró la sesión.

## Fallo del estilo (RF-15)
Medido en la T7 (commit `dbf5c06`), con un `initScript` que deja pendiente el `fetch` de `/styles/positron` y lo rechaza a mano, a 375 × 667, 667 × 375 y 1280 × 800: con el estilo fallido, 0 círculos, ni barra ni panel, el árbol de accesibilidad solo contiene la alerta y «Reintentar» (136 × 44 px) enfocado cuando el foco estaba en un círculo (nunca en `body`); con el foco en `body` al fallar, «Reintentar» no lo roba. Tras «Reintentar» con éxito, el estado de un arranque nuevo (375 × 667 y 1280 × 800 todo desplegado; 667 × 375 panel plegado y barra desplegada) aunque antes hubiera algo plegado.
- **Tras «Reintentar» con Intro** y el estilo restablecido, a 667 × 375: los círculos vuelven (panel plegado) y `document.activeElement` es `body` (ver «Límites registrados»).

## Movimiento reducido, almacenamiento y consola
- **Movimiento reducido:** `emulate` admite `prefersReducedMotion`. Con `no-preference`, `.fold-chevron` tiene `transition-duration: 0.2s` sobre `transform`, y a los 60 ms el giro va por la mitad (`matrix(0.68, 0.73, …)`) y a los 460 ms ha terminado. Con `reduce` (`matchMedia` verdadero): `transition-duration: 0s` y `transition-property: none` en ambos chevrons; a los 60 ms el giro ya es el final. Plegar y desplegar sigue haciendo una petición por pulsación de la barra (ver «Medidas por ancho»).
- **Almacenamiento:** tras plegar y desplegar ambas piezas, en todos los anchos, `localStorage` y `sessionStorage` con 0 entradas; la cookie `csrftoken` (la única visible) sin cambios.
- **Consola:** 0 errores, revisada al final del recorrido de teclado a 1280 × 800, al final de la prueba del aviso a 667 × 375 y en la T7 (tres anchos). No se listó la consola al final de cada ancho de la tabla de medidas. Los únicos mensajes son los dos avisos del estilo de OpenFreeMap (`layers[highway-shield-non-us].filter[1]` y `layers[highway-shield-us-interstate].filter[1]`: «Expected value to be of type number, but found null instead»), anteriores a esta spec.

## Comprobaciones del cierre
- **vitest** (suite entera): 43 ficheros y 1557 tests, todos en verde. **`npm run build`**: correcto (el único aviso es el tamaño del chunk de MapLibre, anterior a la spec).
- **eslint** de los ficheros tocados por la T7: sin salida.

## Resultado por RF
| RF | Veredicto | Evidencia |
|---|---|---|
| RF-1 | **con límite** | vitest: sentido del chevron por estado (`FoldButton.test.ts`). Navegador: 28 y 44 px, posiciones, zona desde x = 0 y x = 400, sin cortes con chips, atribución, zoom ni zona del panel, a los cinco anchos y en los dos estados; chevron 0° y 180°; chevron y punto contra el relleno 9,39 y 7,99. **Límite:** el borde contra el peor fondo da 2,24:1, menos de 3:1. |
| RF-2 | **con límite** | vitest: sentido del chevron por estado y disposición. Navegador: tamaños, posiciones y ángulos a los cinco anchos (180°/0° por debajo de 900 px, 270°/90° desde 900 px). El contraste es el de RF-1 (el mismo límite). El hook `useWideLayout` no tiene test de vitest: lo cubre el navegador (899 frente a 900 px). |
| RF-3 | cumple | vitest: `aria-expanded` y nombre en `FoldButton.test.ts` y `ResultsPanel.test.ts`. Navegador: `aria-expanded` coherente con lo que se ve en las cuatro combinaciones, a los cinco anchos; nombres «Filtros» y «Resultados» en el árbol, sin cambio con el estado. |
| RF-4 | cumple | Navegador, solo con teclado, a 375 × 667 y 1280 × 800: orden de Tab de 24 paradas, Intro y Espacio con el foco en el mismo círculo, anillo de 2 px `rgb(22, 71, 184)` a 2 px. Sin test de vitest, como pide la spec. |
| RF-5 | cumple | Navegador: la zona del mapa gana 108 px y 64 px (375, 667, 899 y 1280, 900), el árbol de accesibilidad y Tab no llegan al campo ni a los chips con la barra plegada. |
| RF-6 | cumple | vitest: `foldView.test.ts` y los tests de filtros ya existentes. Navegador: mismo chip y texto tras plegar y desplegar, filtros en la petición con la barra plegada, texto aún sin lanzar con una sola petición. |
| RF-7 | cumple | vitest: marcado con y sin filtros. Navegador: punto y descripción solo plegada y con filtros; tres espacios no cuentan; punto contra el relleno 7,99:1. |
| RF-8 | cumple | Navegador: «Quitar filtros» con la barra plegada, petición sin filtros, punto fuera, foco en la cabecera del panel, sin chip ni texto al desplegar. |
| RF-9 | **con límite** | vitest: marcado plegado sin tarjetas ni botones (`ResultsPanel.test.ts`). Navegador: 0 peticiones y mismo tamaño del lienzo al plegar, sin tarjetas ni botones. **Límite:** el árbol de accesibilidad contiene también el landmark `complementary "Bienes en esta zona"` que envuelve la región de estado (decisión D9 del plan), no solo el círculo y la región. |
| RF-10 | cumple | vitest: región montada con su texto plegada y desplegada. Navegador: mismo elemento y texto al plegar, un anuncio por estado, error simulado anunciado con el panel plegado y sin desplegarse. El anuncio en un lector de pantalla real no se pudo comprobar (ver «Lo que no se pudo verificar»). |
| RF-11 | sin probar | Navegador: lienzo igual al contenedor (diferencia 0 px) tras cada pulsación, a los cinco anchos, sin banda vacía. **Sin medir:** que el centro y el zoom no cambian (la página no expone el mapa) y las capturas de las teselas hasta el borde; solo se observa que el cuadro pedido a la API es el mismo antes y después. |
| RF-12 | sin probar | vitest: `scheduler.test.ts`. Navegador: una petición por pulsación de la barra a los cinco anchos, con movimiento normal y reducido (375 × 667), y 0 por el panel; 24 bienes en el panel antes y después. **Sin medir:** que el cuadro pedido cubre la zona visible nueva (sin acceso a los límites del mapa) y el caso de la zona demasiado grande. |
| RF-13 | **con límite** | vitest: regla, 521 y 522 px, transiciones y secuencia de 899 × 450 (`foldState.test.ts`). Navegador: arranque a los tres anchos, límite de 899 × 521 y 522, giro con ida y vuelta, secuencia de 899 × 450 y desplegado a mano a 667 × 375 que no se pliega. **Límite:** con el panel desplegado a mano a 667 × 375, el panel tapa el «−» del zoom y el círculo de la barra (la spec lo permite: solo se pliega al pasar de no tapar a tapar). |
| RF-14 | **con límite** | vitest: `LogoutNotice.test.ts` (reglas de anclaje) y `freeZoneTop.test.ts`. Navegador, con el aviso real: 12 combinaciones medidas, sin cortar ningún control del mapa y con `--free-top` siguiendo los controles. **Límite:** con la zona libre menor que el aviso (375 × 667 con todo desplegado y 667 × 375 con el panel plegado y la barra desplegada, más las dos combinaciones con el panel desplegado a mano a 667 × 375), el aviso cubre el panel y su círculo (D-10). |
| RF-15 | cumple | vitest: reinicio tras el reintento (`foldState.test.ts`, T7). Navegador (T7): sin círculos con el estilo fallido, foco en «Reintentar» si estaba en un círculo, círculos de vuelta con el estado de un arranque nuevo, a los tres anchos. El foco tras «Reintentar» con éxito no es parte de RF-15 (ver el límite). |
| RNF almacenamiento | cumple | `localStorage` y `sessionStorage` vacíos; cookies sin cambios. |
| RNF movimiento | cumple | vitest: `fold.css` anula la transición con movimiento reducido. Navegador: 0,2 s con movimiento normal y 0 s con movimiento reducido emulado. |
| RNF rendimiento | cumple | Una petición por pulsación de la barra; ninguna por el panel. |

## Límites registrados
- **RF-13, 667 × 375 con el panel desplegado a mano:** el panel (240 px sobre una zona de 211 px con la barra desplegada, o 319 px con la plegada) tapa el «−» del zoom y, con la barra desplegada, el círculo de la barra. Con la barra desplegada, el centro de ese círculo cae bajo el panel (`elementFromPoint` devuelve un elemento del panel) y el clic del MCP falla por no poder interactuar; por teclado sí se alcanza (Tab e Intro).
- **RF-14, zona libre insuficiente (D-10):** el aviso cubre la zona pulsable del círculo del panel (667 × 375 con el panel plegado y la barra desplegada: aviso y 290–364, zona y 331–375) o el panel entero (375 × 667 con todo desplegado: aviso y 290–420, panel desde y 400,2) mientras está visible. Nunca cubre un control del mapa.
- **RF-9, el `aside` plegado sigue siendo un landmark (D9 del plan):** el árbol de accesibilidad con el panel plegado contiene el `complementary` con su nombre y, dentro, la región de estado y su encabezado, además del círculo.
- **RF-2, `useWideLayout` sin test unitario:** el hook que da la disposición al círculo del panel no tiene test de vitest (el entorno de vitest no calcula layout); lo cubre el navegador (899 y 900 px).
- **RF-1 y RF-2, contraste del borde:** 2,24:1 contra el negro puro y 1,63 y 1,47 contra las etiquetas de calle y de agua, por debajo de 3:1; el relleno blanco da 5,74 o más sobre esos fondos y el borde 4,43 o más sobre los claros.
- **Foco tras «Reintentar» con el teclado (anterior a la 020):** cuando el reintento del estilo tiene éxito, el botón «Reintentar» se desmonta y el foco cae en `body` (medido con Intro a 667 × 375). `retry()` de `MapView.tsx` no cambia respecto a `dev`; la 020 solo añade el foco a «Reintentar» al fallar.

## Lo que no se pudo verificar y por qué
- **Anuncio en un lector de pantalla real (RF-10):** el MCP solo permite leer el árbol de accesibilidad y observar los cambios de texto de la región; que la región sin vista se anuncie en un lector real queda sin probar (afirmación no verificada del plan).
- **Centro y zoom tras plegar la barra (RF-11) y cobertura del cuadro pedido (RF-12):** la página no expone el mapa y la herramienta no lee sus límites; solo se compararon los tamaños del lienzo y de su contenedor y las URL de las peticiones (el cuadro es el mismo antes y después).
- **Pintado de teselas hasta el borde (RF-11):** no se tomaron capturas; se midió que el búfer de dibujo del lienzo coincide con la zona.
- **Zona libre del aviso a 375 × 667 y 667 × 375, borde superior de la zona del aviso:** la igualdad «controles + 8 px» de `.notice-zone` solo se midió a 1280 × 800; a los otros anchos se midió la tarjeta (8 px bajo los controles cuando no cabe).
- **Texto ampliado al 200 % y zoom del navegador:** fuera de alcance de la spec.

## Veredicto
Ningún RF está en FALLO. De los quince, ocho cumplen sin reservas (RF-3, RF-4, RF-5, RF-6, RF-7, RF-8, RF-10 y RF-15), cinco cumplen con un límite registrado (RF-1, RF-2, RF-9, RF-13 y RF-14) y dos quedan sin probar en una parte del criterio (RF-11 y RF-12). El límite que no viene de una decisión de la spec es el contraste del borde (2,24:1 contra el peor fondo, que pide 3:1): requiere decidir si se ajusta el texto de RF-1 (que lo mida el círculo entero) o el borde. La spec se cumple con esos límites; hasta la aprobación, sigue en «aprobada».
