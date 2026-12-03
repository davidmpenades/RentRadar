# Validación — 020-collapsible-panels
Rama: `feature/020-collapsible-panels` (último commit al empezar, `dbf5c06`) · Entorno: frontend en el host (Vite de desarrollo, puerto 5173), Chrome DevTools MCP con `emulate` solo de viewport (sin móvil ni táctil) y stack de Docker Compose con `backend` y `db` arriba (API pública y de sesión).

Fecha: 2026-12-03 · T1 a T7 y T9 hechas. Esta validación cierra la T8: cada RF contra su criterio y su «Prueba», a 375 × 667, 667 × 375, 1280 × 800, 899 × 800 y 900 × 800. Revisada tras la vuelta 1 de `/sdd-validate`: contraste del borde y del anillo contra el mapa real, zona del aviso a 375 y 667 px y consola en los cinco anchos. Y tras la vuelta 2: recuento de combinaciones del aviso y teclado a 667 × 375 con el círculo de la barra cubierto. Y tras la T9 (D-12 y D-14: halo blanco, anillo en el círculo visible y círculo de la barra 4 px más abajo): posición del círculo, centro del anillo, distancias y contraste de las 24 combinaciones, rehechos en «Medidas por ancho», «Contraste» y «Teclado».

Veredictos: **cumple**, **con límite** (fallo conocido frente al texto del RF, descrito en «Límites registrados») y **sin probar** (se cumple con lo medido, pero una parte del criterio no se pudo medir; la nota dice cuál).

## Entorno
| Elemento | Estado |
|---|---|
| Vite de desarrollo | Puerto 5173, ya levantado. No se lanza, para ni relanza desde la sesión. |
| Stack de Docker Compose | `backend` y `db` arriba y sanos. No se ejecutó `up`, `migrate`, `build` ni `restart`. |
| Cuenta de prueba | `t20-a@example.com`, creada desde el formulario de `/register` con autorización expresa, para el aviso real de RF-14. Contraseña generada en la propia página con `crypto` y no devuelta ni guardada; sin pulsar el ojo y sin capturas ni snapshots con el campo relleno. La sesión se cerró con el reintento de la salida (`GET /api/v1/auth/session/` después: sin usuario). Ninguna sesión abierta. La cuenta queda en la base de datos de desarrollo, sin contraseña conocida, y debe excluirse del volcado de la demo. |
| Navegador | Una pestaña, sin sesión salvo durante la prueba del aviso. El navegador del MCP se reinició una vez durante la validación (cambiaron los identificadores de página, sin más efecto). |
| `git diff dev..HEAD --name-only` | Sin cambios en `backend/`, `backend/openapi.json`, los tipos generados, `package.json` ni su fichero de bloqueo: solo `frontend/src/`, `specs/020-collapsible-panels/` y `MEMORY.md`. |

## Cómo se midió
- **Rectángulos:** `getBoundingClientRect` desde la página, con la animación terminada (esperas de 0,9 a 1,8 s). Controles del mapa: `.maplibregl-ctrl-top-right` (extensión), `.maplibregl-ctrl-attrib` y el grupo de zoom. Chips: los doce botones con `aria-pressed`. «Corta» es una intersección de más de 0,5 px entre rectángulos.
- **Estados:** las cuatro combinaciones de barra y panel (desplegada/plegada × desplegado/plegado) se alcanzan con `click()` sobre los círculos y se miden en cada una, en cada ancho, tras un arranque limpio con recarga. Otras pulsaciones son clics reales del MCP (el chip, el círculo «Filtros» en la prueba de filtros, la primera vez que se pulsa «Quitar filtros», «Salir» y los «Reintentar») y el resto, `click()` desde la página; el teclado, con pulsaciones reales (Tab, Mayús+Tab, Intro y Espacio).
- **Peticiones:** un `initScript` que envuelve `fetch` y registra cada llamada a `/api/`. El fallo del aviso se provoca rechazando solo el `POST` a `/api/v1/auth/logout/` en ese mismo envoltorio (como en la 016, sin cortar el resto de la red).
- **Cálculos** de contraste con la fórmula de WCAG 2.x sobre los colores calculados por el navegador.
- **Anillo y contorno (T9):** captura de la página a 1× con `take_screenshot`, movimiento reducido emulado y el foco puesto con `focus()` desde la página (el estado `:focus-visible` se comprobó en cada caso). Centro del círculo con `getBoundingClientRect` sobre `.fold-circle`; los píxeles con el color del anillo a 15–20 px de ese centro se ajustan a una circunferencia (mínimos cuadrados, tres pasadas sin los valores atípicos) con Python (Pillow). Se cuenta también el color del anillo a 16–18 px del centro de la zona pulsable que no esté en la circunferencia ajustada (un segundo anillo centrado en la zona). Las capturas están guardadas fuera del repositorio, en la carpeta `capturas-020-17` del responsable: 24 de combinaciones y 20 de foco.

## Medidas por ancho
Resumen de las cuatro combinaciones por ancho. En todas: círculo visible de 28 × 28 px y zona pulsable de 44 × 44 px, zona pulsable entera dentro de la pantalla, 0 cortes (salvo el panel desplegado a mano a 667 × 375 que cubre el círculo de la barra, ver «Límites registrados») de la zona o del círculo de la barra con ningún chip, ni con la atribución, ni con el zoom, ni con la zona del círculo del panel, ni del círculo del panel con ningún control; lienzo y contenedor del mapa con la misma medida (diferencia 0 px en ancho y alto) y extensión de los controles de 118 px desde el borde superior de la zona (zoom hasta 118 px, atribución hasta 20 px). Desbordamiento horizontal: ninguno (`scrollWidth` igual a `clientWidth`).

| Ancho | Arranque (barra / panel) | Zona del mapa, barra desplegada → plegada | Círculo y zona de la barra desplegada | Zona del círculo del panel |
|---|---|---|---|---|
| 375 × 667 | desplegada / desplegado | 503 → 611 px (+108) | círculo x 8–36, y 160–188; zona x 0–44, y 156–200 (borde de la barra 164, borde de los chips 156) | desplegado x 165,5–209,5, y 378,2–422,2; plegado y 623–667 |
| 667 × 375 | desplegada / **plegado** | 211 → 319 px (+108) | igual que a 375 | desplegado (a mano) y 113–157; plegado y 331–375 |
| 1280 × 800 | desplegada / desplegado | 680 → 744 px (+64) | círculo x 408–436, y 114–142; zona x 400–444, y 110–154 (borde de la barra 120, borde de los chips 105; la zona empieza 5 px por debajo) | desplegado x 378–422, y 438–482; plegado x 0–44 |
| 899 × 800 | desplegada / desplegado | 636 → 744 px (+108) | círculo y 160–188; zona x 0–44, y 156–200 | desplegado x 427,5–471,5, y 458–502; plegado y 756–800 |
| 900 × 800 | desplegada / desplegado | 680 → 744 px (+64) | círculo y 114–142; zona x 400–444, y 110–154 | desplegado x 378–422, y 438–482; plegado x 0–44 |

- **Barra plegada:** círculo en el mismo x, 4 px por debajo del borde superior de la zona del mapa (y 60–88, zona y 56–100).
- **Posición del círculo de la barra (T9, D-12):** el círculo queda 4 px por debajo del borde superior de su zona pulsable, con la barra desplegada y plegada; los centros medidos con `getBoundingClientRect` son (22, 174) desplegada y (22, 74) plegada por debajo de 900 px, y (422, 128) y (422, 74) desde 900 px, en los cinco anchos. La zona pulsable no se movió (mismas medidas que antes de la T9), así que sus cortes con chips, atribución, zoom y zona del círculo del panel son los ya medidos; lo nuevo es el círculo, el halo y el anillo (siguiente punto).
- **Distancia del radio de 18 px (halo y anillo) a los chips y a la parte de arriba de la zona del mapa (T9):** por debajo de 900 px (375, 667 y 899), con la barra desplegada, el borde del radio de 18 px queda a 0 px del borde inferior de los chips (156; lo toca, no lo corta) y a 100 px del de la zona del mapa; con la barra plegada, a 0 px del de la zona del mapa (y 56). Desde 900 px (900 y 1280), con la barra desplegada, a 5 px de los chips (borde inferior 105, con barras de desplazamiento finas que ocupan sitio; 5,09 px en distancia euclídea) y a 54 px de la zona del mapa; con los chips en 110 (barras que no ocupan sitio, el peor caso), la cuenta da 0 px (marcada como cuenta: no es una medida); con la barra plegada, a 0 px de la zona del mapa. Ningún caso por debajo de 0.
- **Por debajo de 900 px**, el borde derecho de la zona del círculo de la barra queda a la izquierda de la atribución: −6,4 px a 375 y −298,4 px a 667 (a 899, igual que a 375).
- **Chevron** (ángulo de `transform` medido): barra 0° desplegada y 180° plegada; panel por debajo de 900 px 180° desplegado y 0° plegado; desde 900 px 270° desplegado (hacia la izquierda) y 90° plegado (hacia la derecha). A 899 y 900 px cambia de disposición con la misma altura.
- **Peticiones de bienes** (1 por pulsación de la barra, 0 por el panel), con movimiento normal: 375, 667, 1280, 899 y 900 px (plegar y desplegar la barra: 1 y 1; plegar el panel: 0). Con movimiento reducido emulado, a 375 × 667: plegar la barra 1, desplegarla 1; zona 503 → 611 → 503.
- **Lienzo** igual al contenedor tras cada pulsación (p. ej. `375x611` y `375x503`; `canvas.width` y `canvas.height` coinciden).

## Contraste (3:1 en elementos gráficos)
Criterio de la spec (con la T9). RF-1 y RF-2: «el contraste del chevron con el relleno del círculo y, en cada fondo del mapa (016), el del borde del círculo o el de su halo blanco (D-14) es de al menos 3:1». RF-4: «en cada fondo, el anillo contra el halo es de al menos 3:1». Se aplica el 3:1 del criterio 1.4.11 de WCAG 2.x (contraste de componentes de interfaz; el 2.4.7 solo exige que el foco sea visible), que es el que la 016 pide al anillo.

Colores calculados por el navegador: relleno `rgb(255, 255, 255)`; borde de 1 px y chevron `rgb(18, 63, 159)`; halo `rgb(255, 255, 255)` de 2 px; punto y anillo de foco `rgb(22, 71, 184)`; el punto con borde blanco de 2 px.

| Par | Contraste | Umbral | Resultado |
|---|---|---|---|
| Chevron contra el relleno | 9,39 | 3 | cumple |
| Borde contra el relleno | 9,39 | 3 | cumple |
| Punto contra el relleno del círculo | 7,99 | 3 | cumple (el punto además se distingue por su forma y su borde blanco, no solo por el color) |
| Anillo contra el halo, en 20 capturas de foco (cada ángulo de 5° a 5°) | de 7,57 a 7,99 | 3 | cumple |

### Borde o halo contra el mapa real (24 combinaciones)
- **Cómo se obtienen los colores:** captura de la página a 1× con el movimiento reducido emulado; centro de cada círculo con `getBoundingClientRect` sobre `.fold-circle`; lectura de los píxeles con Python (Pillow) en la corona de 14,5 a 20 px de radio, que es lo que rodea al borde y al halo. En cada píxel se toma el mayor de dos contrastes de WCAG 2.x: contra el borde `rgb(18, 63, 159)` y contra el halo blanco. En la barra desplegada no se cuentan los píxeles por encima del círculo (chips y cabecera, que son interfaz).
- **Las 24 combinaciones:** 3 anchos (375 × 667, 667 × 375 y 1280 × 800) × las cuatro de barra y panel (A desplegada y desplegado, B plegada y desplegado, C desplegada y plegado, D plegada y plegado) × con los bienes del mapa y solo el estilo (texto «zzzzzz» sin resultados). Cada captura da el mínimo de los dos círculos; con la barra plegada y filtros el punto entra en la corona, así que solo vale la medida con los bienes (no medible, n. m.).
- **Resultado:** ningún píxel por debajo de 3:1 en ninguna de las 24 combinaciones; el mínimo es 3,07. Solo con el borde (sin halo) habría bajado hasta 1,01:1 (contra los círculos de datos del mapa, de un azul casi igual, y etiquetas oscuras del estilo).

Mínimo de la corona, con los bienes / solo el estilo (círculo de la barra, círculo del panel):

| Ancho | Combinación | Círculo de la barra | Círculo del panel |
|---|---|---|---|
| 375 × 667 | A | 7,58 / 7,58 | 3,07 / 4,32 |
| 375 × 667 | B | 7,11 / n. m. | 3,13 / 4,32 |
| 375 × 667 | C | 7,58 / 7,58 | 4,32 / 4,32 |
| 375 × 667 | D | 7,11 / n. m. | 4,32 / 4,32 |
| 667 × 375 | A | cubierto por el panel | 3,15 / 3,15 |
| 667 × 375 | B | 5,49 / n. m. | 3,11 / 3,13 |
| 667 × 375 | C | 6,85 / 6,85 | 3,08 / 4,32 |
| 667 × 375 | D | 5,49 / n. m. | 3,07 / 3,69 |
| 1280 × 800 | A | 3,11 / 3,11 | 3,28 / 3,28 |
| 1280 × 800 | B | 7,16 / n. m. | 3,28 / 3,28 |
| 1280 × 800 | C | 3,07 / 3,07 | 6,33 / 6,33 |
| 1280 × 800 | D | 7,60 / n. m. | 6,33 / 6,33 |

- **Referencia anterior** (fondos de la 016, no medidos sobre el mapa): borde contra `#F2F3F0`, `#E6E9E5`, `#C2C8CA`, `#EAEAE5`, `#E0E0E0`, `#D5D5D5`, `#FFFFFF` y `#B2B2B2`, de 4,43 a 9,39; contra el negro puro 2,24; contra las etiquetas `#666666` y `#495E91`, 1,63 y 1,47; relleno blanco contra esos tres fondos oscuros, 21,00, 5,74 y 6,38.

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
- **667 × 375, panel desplegado a mano y barra desplegada (círculo de la barra cubierto por el panel):** siete Mayús+Tab reales desde «Resultados» (las seis paradas del mapa del orden de Tab y el círculo; solo se comprobó dónde caía la última) llegan a «Filtros»; un Mayús+Tab más y un Tab real vuelven a «Filtros». Con el foco ahí: rectángulo x 0–44, y 156–200 (dentro del panel, x 0–667 e y 135–375; el centro del círculo cae bajo un elemento del panel), `:focus-visible` verdadero, y, tras la T9, `outline` de 2 px sólido en el círculo visible y ninguno en el botón. Intro y Espacio reales sobre ese círculo cubierto: `aria-expanded` pasa de `true` a `false` (la barra se desmonta) y vuelve a `true` (la barra reaparece), con cada una de las dos teclas y el foco siempre en «Filtros», nunca en `body`; «Resultados» sigue en `true` (el panel ya tapaba un control, así que plegar la barra no lo pliega: RF-13). Consola sin errores. No se midió si el anillo se ve a través del panel: el botón enfocado está dentro del rectángulo del panel, que lo cubre.
- **Anillo de foco (T9):** el círculo visible lleva `outline` de 2 px sólido `rgb(22, 71, 184)` con desfase de 2 px (el anillo de la 016, a 16–18 px del centro, pegado al halo de 14–16 px) y el botón no lleva ninguno (`outline-style: none`), con `:focus-visible` verdadero en cada caso. En los chips, 2 px con desfase −5 px; en el mapa y sus controles, 3 px `rgb(20, 24, 31)` con desfase 2 px (el de la 006).
- **Centro del anillo contra el del círculo visible (T9):** ajuste por píxeles en las 20 capturas de foco, con el foco puesto en cada círculo con su pieza desplegada y plegada, a 375 × 667, 667 × 375, 899 × 800, 900 × 800 y 1280 × 800. Desvío (x, y) en px:

| Ancho | Barra desplegada | Barra plegada | Panel desplegado | Panel plegado |
|---|---|---|---|---|
| 375 × 667 | 0,00 / 0,00 | 0,00 / 0,00 | +0,55 / −0,28 | +0,51 / +0,01 |
| 667 × 375 | −0,01 / 0,00 (con el panel plegado) | −0,05 / +0,04 | +0,50 / +0,01 | +0,49 / +0,01 |
| 899 × 800 | 0,00 / −0,02 | −0,05 / +0,06 | +0,50 / 0,00 | +0,50 / 0,00 |
| 900 × 800 | 0,00 / 0,00 | −0,04 / +0,06 | −0,01 / 0,00 | +0,01 / 0,00 |
| 1280 × 800 | −0,01 / +0,02 | −0,05 / +0,05 | −0,01 / 0,00 | 0,00 / 0,00 |

  Todos dentro de ±1 px (el +0,5 del círculo del panel por debajo de 900 px es el redondeo al píxel entero de un centro en x.5). Radio mediano del anillo de 16,87 a 16,99 px; 36 de 36 sectores de 10° con color de anillo en las capturas donde no hay otra pieza encima, y 34 de 36 en las barras plegadas con filtros activos, donde el punto de filtros (que sale del círculo) tapa dos. Ningún píxel con el color del anillo a 16–18 px del centro de la zona pulsable fuera de la circunferencia ajustada (0 en las 20; sin segundo anillo centrado en la zona). A 667 × 375 con la barra y el panel desplegados el panel cubre el círculo de la barra y su anillo no se ve (ver «Límites registrados»); en ese caso solo se comprobó el estilo calculado, y la captura de «barra desplegada» de esa fila es con el panel plegado.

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

- **Zona del aviso** (`.notice-zone`): su borde superior es el borde inferior de los controles más 8 px. A 1280 px: y 246 con los controles hasta 238 (barra desplegada) y y 182 con los controles hasta 174 (barra plegada). A 375 × 667 y 667 × 375, con `data-open` puesto a mano en la tarjeta (sin sesión, como en la T6) y en las cuatro combinaciones de barra y panel: controles hasta 282 y zona desde 290 con la barra desplegada, controles hasta 174 y zona desde 182 con la plegada; la diferencia es de 8 px en las 8 combinaciones. En las combinaciones en que el aviso no cabe, su tarjeta empieza justo ahí (8 px).
- **`--free-top`:** 190 px con la barra desplegada y 126 px con la plegada (el desplazamiento de los controles, 64 px), a 1280 px; 234 y 126 px a 375 y 667 px (108 px de diferencia, medidos en las cuatro combinaciones a cada ancho).
- **Tras la T9 (que solo toca `fold.css`):** repetidas a 375 × 667 y 667 × 375 (las cuatro combinaciones de cada uno) y a 899, 900 y 1280 (barra desplegada y plegada, con el panel desplegado), con `data-open` puesto a mano: la zona del aviso empieza en y 290 y 182 a 375, 667 y 899 y en y 246 y 182 desde 900, con los controles 8 px más arriba, y `--free-top` vale 234 y 126 por debajo de 900 px y 190 y 126 desde 900 px; sin cambios.
- **Resultado:** ninguna medida muestra el aviso cortando un control del mapa; en las cuatro combinaciones en que la zona libre es menor que el aviso, cubre el panel o la zona de su círculo, como admite la spec (D-10).
- **Cierre:** el reintento de la salida con la red de vuelta retiró el aviso y cerró la sesión.

## Fallo del estilo (RF-15)
Medido en la T7 (commit `dbf5c06`), con un `initScript` que deja pendiente el `fetch` de `/styles/positron` y lo rechaza a mano, a 375 × 667, 667 × 375 y 1280 × 800: con el estilo fallido, 0 círculos, ni barra ni panel, el árbol de accesibilidad solo contiene la alerta y «Reintentar» (136 × 44 px) enfocado cuando el foco estaba en un círculo (nunca en `body`); con el foco en `body` al fallar, «Reintentar» no lo roba. Tras «Reintentar» con éxito, el estado de un arranque nuevo (375 × 667 y 1280 × 800 todo desplegado; 667 × 375 panel plegado y barra desplegada) aunque antes hubiera algo plegado.
- **Tras «Reintentar» con Intro** y el estilo restablecido, a 667 × 375: los círculos vuelven (panel plegado) y `document.activeElement` es `body` (ver «Límites registrados»).

## Movimiento reducido, almacenamiento y consola
- **Movimiento reducido:** `emulate` admite `prefersReducedMotion`. Con `no-preference`, `.fold-chevron` tiene `transition-duration: 0.2s` sobre `transform`, y a los 60 ms el giro va por la mitad (`matrix(0.68, 0.73, …)`) y a los 460 ms ha terminado. Con `reduce` (`matchMedia` verdadero): `transition-duration: 0s` y `transition-property: none` en ambos chevrons; a los 60 ms el giro ya es el final. Plegar y desplegar sigue haciendo una petición por pulsación de la barra (ver «Medidas por ancho»).
- **Almacenamiento:** tras plegar y desplegar ambas piezas, en todos los anchos, `localStorage` y `sessionStorage` con 0 entradas; la cookie `csrftoken` (la única visible) sin cambios.
- **Consola:** 0 errores a 375 × 667, 667 × 375, 1280 × 800, 899 × 800 y 900 × 800, con movimiento normal: carga limpia de `/map`, plegar y desplegar dos veces la barra y el panel, y consola listada al final en cada ancho (sin desbordamiento horizontal en ninguno). También sin errores en el recorrido de teclado, en la prueba del aviso y en la T7. Los únicos mensajes son los dos avisos del estilo de OpenFreeMap (`layers[highway-shield-non-us].filter[1]` y `layers[highway-shield-us-interstate].filter[1]`: «Expected value to be of type number, but found null instead»), anteriores a esta spec.

## Comprobaciones del cierre
- **vitest** (suite entera, tras la T9): 43 ficheros y 1564 tests, todos en verde. **`npm run build`**: correcto (el único aviso es el tamaño del chunk de MapLibre, anterior a la spec).
- **eslint** de los ficheros tocados por la T7 y de `fold.test.ts` (T9): sin salida.
- **Consola** tras la T9: 0 errores en los cinco anchos; solo los dos avisos del estilo de OpenFreeMap ya registrados.

## Resultado por RF
| RF | Veredicto | Evidencia |
|---|---|---|
| RF-1 | **con límite** | vitest: sentido del chevron por estado (`FoldButton.test.ts`) y halo y posición del círculo de la barra en `fold.css` (`fold.test.ts`, leído como texto). Navegador: 28 y 44 px, posiciones, zona desde x = 0 y x = 400, círculo 4 px por debajo del borde superior de su zona (centros medidos), radio de 18 px a 0 px de los chips y de la zona del mapa por debajo de 900 px y a 5 px de los chips desde 900 px (0 con la cuenta de los chips en 110), chevron 0° y 180°; chevron y punto contra el relleno 9,39 y 7,99; borde o halo contra el mapa real, 3,07 como mínimo en las 24 combinaciones. **Límite:** a 667 × 375 con el panel desplegado a mano, el panel cubre el círculo de la barra (ver «Límites registrados»). |
| RF-2 | **con límite** | vitest: sentido del chevron por estado y disposición, y el halo del círculo del panel. Navegador: tamaños, posiciones y ángulos a los cinco anchos (180°/0° por debajo de 900 px, 270°/90° desde 900 px); borde o halo contra el mapa real, 3,07 como mínimo en las 24 combinaciones. **Límite:** el hook `useWideLayout` no tiene test de vitest (el entorno no calcula layout); lo cubre el navegador (899 frente a 900 px). |
| RF-3 | cumple | vitest: `aria-expanded` y nombre en `FoldButton.test.ts`. Navegador: `aria-expanded` coherente con lo que se ve en las cuatro combinaciones, a los cinco anchos; nombres «Filtros» y «Resultados» en el árbol, sin cambio con el estado. |
| RF-4 | **con límite** | vitest: el anillo se dibuja en el círculo visible, el botón no lleva anillo propio y el anillo queda pegado al halo (`fold.test.ts`, leído como texto). Navegador, solo con teclado, a 375 × 667 y 1280 × 800: orden de Tab de 24 paradas, Intro y Espacio con el foco en el mismo círculo. Anillo (T9): centro a menos de 1 px del círculo visible en los dos círculos, desplegados y plegados, a los cinco anchos (hasta 0,55 px); radio de 16,9 a 17,0 px; anillo contra halo de 7,57 a 7,99:1; sin segundo anillo en la zona. **Límite:** a 667 × 375 con el panel desplegado a mano, el círculo de la barra enfocado queda bajo el panel y su anillo no se ve (con el teclado funciona; ver «Límites registrados»). |
| RF-5 | cumple | Navegador: la zona del mapa gana 108 px y 64 px (375, 667, 899 y 1280, 900), el árbol de accesibilidad y Tab no llegan al campo ni a los chips con la barra plegada. |
| RF-6 | cumple | vitest: `foldView.test.ts` y los tests de filtros ya existentes. Navegador: mismo chip y texto tras plegar y desplegar, filtros en la petición con la barra plegada, texto aún sin lanzar con una sola petición. |
| RF-7 | cumple | vitest: marcado con y sin filtros. Navegador: punto y descripción solo plegada y con filtros; tres espacios no cuentan; punto contra el relleno 7,99:1. |
| RF-8 | cumple | Navegador: «Quitar filtros» con la barra plegada, petición sin filtros, punto fuera, foco en la cabecera del panel, sin chip ni texto al desplegar. |
| RF-9 | **con límite** | vitest: marcado plegado sin tarjetas ni botones (`ResultsPanel.test.ts`). Navegador: 0 peticiones y mismo tamaño del lienzo al plegar, sin tarjetas ni botones. **Límite:** el árbol de accesibilidad contiene también el landmark `complementary "Bienes en esta zona"` que envuelve la región de estado (decisión D9 del plan), no solo el círculo y la región. |
| RF-10 | sin probar | vitest: región montada con su texto plegada y desplegada. Navegador: mismo elemento y texto al plegar, un anuncio por estado (observado en la región con un `MutationObserver`), error simulado anunciado con el panel plegado y sin desplegarse. **Sin medir:** que un lector de pantalla real anuncie esa región con el `aside` plegado; el MCP solo da el árbol de accesibilidad (ver «Lo que no se pudo verificar»). |
| RF-11 | sin probar | Navegador: lienzo igual al contenedor (diferencia 0 px) tras cada pulsación, a los cinco anchos, sin banda vacía. **Sin medir:** que el centro y el zoom no cambian (la página no expone el mapa) y las capturas de las teselas hasta el borde; solo se observa que el cuadro pedido a la API es el mismo antes y después. |
| RF-12 | sin probar | Ningún test automático de la regla de petición con un cambio de zona (la «Prueba» de la spec lo pedía); la evidencia es solo de navegador. Navegador: una petición por pulsación de la barra a los cinco anchos, con movimiento normal y reducido (375 × 667), y 0 por el panel; 24 bienes en el panel antes y después. **Sin medir:** que el cuadro pedido cubre la zona visible nueva (sin acceso a los límites del mapa) y el caso de la zona demasiado grande. |
| RF-13 | **con límite** | vitest: regla, 521 y 522 px, transiciones y secuencia de 899 × 450 (`foldState.test.ts`). Navegador: arranque a los tres anchos, límite de 899 × 521 y 522, giro con ida y vuelta, secuencia de 899 × 450 y desplegado a mano a 667 × 375 que no se pliega. **Límite:** con el panel desplegado a mano a 667 × 375, el panel tapa el «−» del zoom (el panel solo se pliega al pasar de no tapar a tapar); el círculo de la barra también queda cubierto, ver el límite de RF-1. |
| RF-14 | **con límite** | vitest: `LogoutNotice.test.ts` (reglas de anclaje) y `freeZoneTop.test.ts`. Navegador, con el aviso real: 12 combinaciones medidas, sin cortar ningún control del mapa y con `--free-top` siguiendo los controles; la zona del aviso empieza 8 px bajo los controles en las 8 combinaciones medidas a 375 × 667 y 667 × 375 y en las de 1280 × 800. **Límite:** con la zona libre menor que el aviso (375 × 667 con todo desplegado y 667 × 375 con el panel plegado y la barra desplegada, más las dos combinaciones con el panel desplegado a mano a 667 × 375), el aviso cubre el panel y su círculo (D-10). |
| RF-15 | cumple | vitest: reinicio tras el reintento (`foldState.test.ts`, T7). Navegador (T7): sin círculos con el estilo fallido, foco en «Reintentar» si estaba en un círculo, círculos de vuelta con el estado de un arranque nuevo, a los tres anchos. El foco tras «Reintentar» con éxito no es parte de RF-15 (ver el límite). |
| RNF almacenamiento | cumple | `localStorage` y `sessionStorage` vacíos; cookies sin cambios. |
| RNF movimiento | cumple | vitest: `fold.css` anula la transición con movimiento reducido. Navegador: 0,2 s con movimiento normal y 0 s con movimiento reducido emulado. |
| RNF rendimiento | cumple | Una petición por pulsación de la barra; ninguna por el panel. |

## Límites registrados
- **RF-1, círculo de la barra cubierto por el panel (667 × 375 con el panel desplegado a mano):** el círculo de la barra tiene `z-index: 10` en `fold.css`, el mismo que el `aside` del panel y en el mismo contexto de apilamiento (deducido del resultado, no comprobado en el árbol de estilos), que va después en el DOM y lo cubre. Con la barra desplegada, el centro del círculo cae bajo el panel (`elementFromPoint` devuelve un elemento del panel), de modo que no se puede pulsar con ratón ni con el dedo, y el clic del MCP falla por no poder interactuar; con el teclado funciona (Tab, Intro y Espacio, medido a 667 × 375: ver «Teclado»), aunque el botón enfocado queda tapado por el panel. Tras la T9 el límite sigue igual: el círculo y su anillo (`outline` calculado de 2 px en el círculo) quedan bajo el panel y el foco no se ve.
- **RF-13, 667 × 375 con el panel desplegado a mano:** el panel de 240 px tapa el «−» del zoom; el panel solo se pliega al pasar de no tapar a tapar, no cuando ya tapaba porque el visitante lo desplegó.
- **RF-14, zona libre insuficiente (D-10):** el aviso cubre la zona pulsable del círculo del panel (667 × 375 con el panel plegado y la barra desplegada: aviso y 290–364, zona y 331–375) o el panel entero (375 × 667 con todo desplegado: aviso y 290–420, panel desde y 400,2) mientras está visible. Nunca cubre un control del mapa.
- **RF-9, el `aside` plegado sigue siendo un landmark (D9 del plan):** el árbol de accesibilidad con el panel plegado contiene el `complementary` con su nombre y, dentro, la región de estado y su encabezado, además del círculo.
- **RF-2, `useWideLayout` sin test unitario:** el hook que da la disposición al círculo del panel no tiene test de vitest (el entorno de vitest no calcula layout); lo cubre el navegador (899 y 900 px).
- **Foco tras «Reintentar» con el teclado (anterior a la 020):** cuando el reintento del estilo tiene éxito, el botón «Reintentar» se desmonta y el foco cae en `body` (medido con Intro a 667 × 375). `retry()` de `MapView.tsx` no cambia respecto a `dev`; la 020 solo añade el foco a «Reintentar» al fallar.

## Lo que no se pudo verificar y por qué
- **Anuncio en un lector de pantalla real (RF-10):** el MCP solo permite leer el árbol de accesibilidad y observar los cambios de texto de la región; que la región con el `aside` plegado se anuncie en un lector real queda sin probar (afirmación no verificada del plan).
- **Centro y zoom tras plegar la barra (RF-11) y cobertura del cuadro pedido (RF-12):** la página no expone el mapa y la herramienta no lee sus límites; solo se compararon los tamaños del lienzo y de su contenedor y las URL de las peticiones (el cuadro es el mismo antes y después).
- **Pintado de teselas hasta el borde (RF-11):** no se tomaron capturas de ese borde; se midió que el búfer de dibujo del lienzo coincide con la zona.
- **Contraste con otro encuadre del mapa:** los colores de alrededor de cada círculo se leyeron con la vista inicial del mapa; con otro encuadre o zoom cambian las etiquetas y los bienes que quedan cerca, y con ellos los píxeles por debajo de 3:1.
- **Texto ampliado al 200 % y zoom del navegador:** fuera de alcance de la spec.

## Veredicto
De los quince RF, seis cumplen (RF-3, RF-5, RF-6, RF-7, RF-8 y RF-15); seis cumplen con un límite, es decir, con un fallo conocido frente al texto del RF (RF-1, RF-2, RF-4, RF-9, RF-13 y RF-14); y tres quedan sin probar en una parte del criterio, con la nota en su fila (RF-10, RF-11 y RF-12). Los RNF de almacenamiento, movimiento y rendimiento cumplen.

Un límite no viene de una decisión de la spec y pide decisión del responsable: el círculo de la barra cubierto por el panel a 667 × 375 (cambiar el `z-index` o aceptarlo), con el foco que no se ve. El contraste del borde y del anillo contra el mapa real, que era el otro, queda resuelto por la T9 (halo blanco de 2 px y anillo centrado en el círculo; 3,07:1 como mínimo en las 24 combinaciones). El resto (D-10, el landmark del `aside` plegado, `useWideLayout` sin test, el panel que tapa el zoom a 667 × 375 desplegado a mano, el foco tras «Reintentar») ya constan como decisiones del plan o como comportamiento anterior a la spec. La spec se cumple con esos límites si el responsable los acepta; hasta entonces sigue en «aprobada».
