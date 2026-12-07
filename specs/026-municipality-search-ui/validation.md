# Validación — 026-municipality-search-ui
Rama: `feature/026-municipality-search-ui` (último commit al empezar la validación, `82dd3bf`; tras la vuelta 1 de `/sdd-validate`, `3a8cd54`) · Entorno: frontend en el host (Vite de desarrollo, puerto 5173), Chrome DevTools MCP con `emulate` de viewport (móvil y táctil en 375 × 667 y 667 × 375) y stack de Docker Compose con `backend` y `db` arriba (API pública de solo lectura).

Fecha: 2026-12-07 · T1 a T8 hechas. Esta validación cierra la T9: cada RF contra su criterio y su «Prueba», a 375 × 667, 667 × 375, 1280 × 800, 899 × 574 y 900 × 600 (los dos últimos, el límite de 900 px y la altura que fija el umbral del panel plegado). Revisada tras la vuelta 1 de `/sdd-validate`: se corrigió el código en cinco puntos (ver «Cambios tras la revisión»), se midieron el RF-8 con un municipio pequeño y uno enorme y el RF-12 con el aviso, el chevron, el círculo «Resultados» y los contrastes, y se reclasificaron los veredictos.

Veredictos: **cumple**, **con límite** (fallo conocido frente al texto del RF o parte del criterio que solo se prueba con vitest, descrito en «Límites registrados») y **sin probar** (una parte del criterio no se pudo medir; la nota dice cuál).

## Entorno
| Elemento | Estado |
|---|---|
| Vite de desarrollo | Puerto 5173, ya levantado. No se lanza, para ni relanza desde la sesión. |
| Stack de Docker Compose | `backend` y `db` arriba. No se ejecutó `up`, `migrate`, `build` ni `restart`. Ninguna orden tocó la base de datos de desarrollo; solo se usó la API pública de lectura desde el navegador. |
| Navegador | Una pestaña, sin sesión de usuario. |
| Pruebas automáticas | `npx vitest run`: 50 ficheros, 1 797 pruebas, en verde. `npx eslint` de los ficheros tocados y `npm run build`: en verde. |
| `git diff dev...HEAD --name-status` | 25 ficheros (17 añadidos y 8 modificados) sin este documento y 26 con él: solo `frontend/src/` (api, map, search, state, styles, i18n, pages) y `specs/026-municipality-search-ui/`. Sin cambios en `backend/`, `backend/openapi.json`, los tipos generados, `package.json` ni su fichero de bloqueo. |
| Dependencias | Ninguna nueva. zod 4 y MapLibre 6.14.0 se verificaron con la documentación vigente y con el contenedor, nunca con código de bibliotecas fuera del repositorio. |

## Cómo se midió
- **Rectángulos:** `getBoundingClientRect` desde la página, con la animación terminada (esperas de 0,6 a 1,5 s). «Corta» es una intersección de más de 0,5 px entre rectángulos.
- **Campo y lista:** el texto se escribe con el setter nativo del campo y un evento `input` (como hace React) y se espera 1,3 s (300 ms de espera de la petición más la respuesta). El teclado se probó con pulsaciones reales (`ArrowDown`, Intro, Tab, Escape).
- **Centrado:** el mapa no es accesible desde fuera, así que, solo en la página de la sesión de validación y sin cambiar el código del repositorio, se envolvió `Map.prototype.easeTo` para guardar la instancia y medir con `map.project`. Zona libre de centrado = rectángulo de la zona del mapa menos el panel desplegado (a la izquierda desde 900 px, abajo por debajo), menos lo que ocupan la atribución (arriba) y el zoom (a la derecha). El diámetro esperado es el del círculo de igual área con radio/512 del mundo Mercator de MapLibre (confirmado con la documentación de la biblioteca: tamaño de tesela 512) y se compara con el menor lado de la zona libre menos 16 px.
- **Peticiones:** `performance.getEntriesByType('resource')` y el panel de red del MCP. El 429 real se alcanzó variando `q` (las peticiones idénticas las sirve la caché del navegador, `private max-age=60`); la red cortada, con la emulación de red del MCP.
- **Aviso:** sin sesión no se puede provocar el fallo real del cierre de sesión; se abrió la tarjeta poniendo a mano `data-open` y quitando `inert` desde la página.
- **Contraste:** fórmula de WCAG 2.x sobre los colores de las variables CSS del tema y sobre los colores calculados por el navegador.
- **Capturas:** guardadas fuera del repositorio, en la carpeta de capturas de la 026 del responsable (una carpeta de compilación ignorada por git): lista a 375 × 667, 667 × 375 y 1280 × 800 tras el último `npm run build` del flujo de medida, más las de las tareas T6 y T7.

## Resumen por RF
| RF | Veredicto | Verificación |
|---|---|---|
| RF-1 fila «Dónde» | cumple | Barra y fila medidas en los cinco anchos (tabla «Barra y círculos»). |
| RF-2 petición, 300 ms y cancelar | cumple | Navegador (una petición con «va» tras 300 ms, el tecleo rápido hace una, «v» y solo espacios no piden, U+200B, U+202E y U+0007 se quitan) y vitest del reductor y del controlador, con la cancelación al editar fijada y demostrada con una mutación. |
| RF-3 lista | cumple | 8 resultados: 5 opciones a la vista a 1280 × 800, la cita al pie fuera de la zona que se desplaza, orden de la API, homónimo, nombre doble y nombre con comas (tabla «Lista»). |
| RF-4 colocación | **con límite** | 0 cortes en los cinco anchos con 1, 5 y 8 resultados; a 899 × 574 con el panel desplegado no cabe ninguna opción entera (límite 1) y no se midió el caso de 3 resultados (límite 2). |
| RF-5 estados | cumple | Buscando, N municipios (solo anunciado), sin resultados, 429 real con segundos y red cortada con «Reintentar». |
| RF-6 borrar | cumple | 44 × 44, foco al campo, lista cerrada, sin petición nueva. |
| RF-7 elegir | **con límite** | Ratón (clic), Intro sobre la opción activa, Intro con la lista abierta: cumple en navegador. La respuesta tardía solo está en vitest (límite 4). |
| RF-8 centrado | **con límite** | Cinco municipios (Montgat, Santa Coloma de Gramenet, València, Lorca y Cáceres) en cuatro disposiciones, con el centro a 0,0 px y el diámetro igual al esperado; el zoom máximo se mide con Montgat. La cota no se alcanza con datos reales y solo está en vitest (límite 3). |
| RF-9 mapa sin cargar | **con límite** | Estilo retrasado 7 s: aviso «El mapa aún no está disponible…», texto y opciones intactos, sin error en consola; al cargar, la misma opción centra. El estilo fallido con «Reintentar» solo está en vitest (límite 4). |
| RF-10 petición de bienes | cumple | Una petición al ir lejos y ninguna al repetir el mismo municipio. |
| RF-11 barra plegada | cumple | La fila sale del árbol, el texto se conserva al desplegar, el foco va al círculo «Filtros». |
| RF-12 recálculo de la 020 | **con límite** | Alturas de barra 160/120, zona 451/624 px, umbral 573 plegado y 574 desplegado a 899 px, círculos, chevron y contrastes medidos; el aviso a 667 × 375 con la barra desplegada se sale de la pantalla (límite 5). |
| RF-13 privacidad y forma | cumple | Red solo al origen, almacenamiento vacío, cookies sin cambios; esquema estricto con pruebas de mecanismo. |

## Barra y círculos (RF-1, RF-12 y revalidación de la 020)
Medidas con la barra desplegada, tras recarga limpia, con la fila «Dónde» presente. En todos los anchos: círculo visible de 28 × 28 px y zona pulsable de 44 × 44 px; la zona del círculo «Filtros» no corta el campo «Dónde», el de «Buscar por título» ni ningún chip; no corta la fila; no se solapa con el zoom ni con la atribución con la barra plegada.

| Ancho × alto | Altura de la barra | Zona del mapa, barra desplegada → plegada | Panel al arrancar | Zona del círculo «Filtros» (desplegada → plegada) |
|---|---|---|---|---|
| 375 × 667 | 160 | 451 → 611 (+160) | desplegado | x 0–44, y 212–256 → y 56–100 |
| 667 × 375 | 160 | 159 → 319 (+160) | plegado | x 0–44, y 212–256 → y 56–100 |
| 899 × 574 | 160 | 358 → 518 (+160) | desplegado | x 0–44, y 212–256 → y 56–100 |
| 900 × 600 | 120 | 424 → 544 (+120) | desplegado | x 400–444, y 172–216 → y 56–100 |
| 1280 × 800 | 120 | 624 → 744 (+120) | desplegado | x 400–444, y 172–216 → y 56–100 |

- **Umbral del panel plegado (RF-12):** a 899 px de ancho, con 573 px de alto el panel arranca plegado y con 574 px, desplegado; coincide con el cálculo de la spec (574 px) y lo fija un test que falla con las alturas de barra anteriores.
- **Peticiones de bienes (020), a 375 × 667:** plegar la barra, 1; desplegarla, 1; plegar el panel, 0.
- **Chevron (ángulo de `transform`):** barra 0° desplegada; panel, desde 900 px, −90° (270°, hacia la izquierda) desplegado y 90° plegado; por debajo de 900 px, 180° desplegado y 0° plegado. Coincide con la 020.
- **Círculo «Resultados»:** a 1280 × 800, zona x 378–422, y 466–510 desplegado y x 0–44 plegado (la barra mide 56 px más que en la 020, por lo que el círculo, centrado en la columna, baja 28 px); a 667 × 375, zona x 311,5–355,5 y y 331–375 con el panel plegado y y 113–157 desplegado.
- **Contraste del círculo (020):** borde y chevron rgb(18, 63, 159) sobre el relleno blanco: 9,39; el borde sobre el suelo del mapa, 8,58; sobre el agua, 5,85. Igual en los dos círculos.
- **Aviso flotante (020, RF-14),** con la tarjeta abierta a mano:
  - 1280 × 800: tarjeta x 571–1131, y 718–792; no toca zoom, atribución, «Filtros», «Resultados», panel, campo ni chips.
  - 375 × 667 (panel desplegado): tarjeta x 8–367, y 342–472; no toca zoom, atribución, «Filtros», campo ni chips; sí toca la zona del círculo «Resultados» y el panel, como prevé la 020 cuando la zona libre es menor que el aviso. Con la lista de sugerencias abierta, el aviso queda encima de la lista (z-index 20 frente a 15) y tapa unos 28 px de ella.
  - 667 × 375, barra desplegada (arranque, panel plegado): la zona del aviso empieza en y 342 (en la 020, y 290, porque los controles bajan 52 px con la barra de 160 px) y la tarjeta ocupa y 342–416 con una pantalla de 375: se sale 41 px por abajo y los botones «Reintentar» y «Cerrar aviso» (y 357–401) quedan 26 px fuera de la pantalla. Entre donde acaban los controles y el borde de la zona hay 33 px y la tarjeta necesita 68 como mínimo, así que no se puede resolver con CSS sin dejar de cumplir que el aviso no tape los controles del mapa (límite 5).
  - 667 × 375, barra plegada: tarjeta y 249–323, botones y 264–308, entera en pantalla.

## Lista (RF-3, RF-4)
Lista abierta, con la barra desplegada. «Opciones enteras» es cuántas opciones caben enteras dentro de la zona que se desplaza; con la cita al pie siempre (RF-3). Todas las listas quedan dentro de la pantalla y ninguna corta la atribución, el zoom ni los círculos de la 020.

| Ancho × alto (panel) | 1 resultado (alto, enteras) | 5 resultados | 8 resultados | Rectángulo con 8 (x, y → x, y) |
|---|---|---|---|---|
| 375 × 667 (desplegado) | 73 px, 1 | 130 px, 2 | 130 px, 2 | 48,240 → 313,370 |
| 375 × 667 (plegado) | 73 px, 1 | 249 px, 5 | 249 px, 5 | 48,240 → 313,489 |
| 667 × 375 (plegado) | 73 px, 1 | 83 px, **1** | 83 px, **1** | 48,240 → 605,323 |
| 899 × 574 (desplegado) | 64 px, **0** | 64 px, **0** | 64 px, **0** | 48,240 → 837,304 |
| 900 × 600 (desplegado) | 73 px, 1 | 182 px, 3 | 182 px, 3 | 12,176 → 388,358 |
| 1280 × 800 (desplegado) | 73 px, 1 | 249 px, 5 | 249 px, 5 | 12,176 → 388,425 |

- No se encontró una búsqueda con exactamente 3 resultados; se midieron 1, 5 y 8 (límite 2).
- **Opciones:** 44 px de alto cada una; con «va» a 1280 × 800 se ven 5 y las 3 restantes se alcanzan con el desplazamiento y con las flechas; la cita queda visible al pie sin desplazar.
- **Homónimo:** «La Zarza» devuelve cinco opciones, entre ellas Badajoz y Valladolid, distinguidas por la provincia; ninguna provincia queda cortada.
- **Nombre doble:** «Ayala/Aiara» (Araba/Álava) entero, sin cortar.
- **Nombre con comas:** «Castell d'Aro, Platja d'Aro i s'Agaró» se corta con puntos suspensivos a 375 px y la provincia (Girona) queda entera.
- **Contraste de la lista sobre el mapa:** nombre sobre blanco 17,79; provincia sobre blanco 8,80; nombre sobre la opción activa 14,51; provincia sobre la opción activa 7,18; borde (color apagado) sobre el blanco 8,80, sobre el suelo del mapa 8,04 y sobre el agua 5,49. Todos por encima de 4,5 (texto) y de 3 (borde).
- **Teclado y árbol de accesibilidad:** el campo es un `combobox` con nombre «Dónde», `autocomplete="list"`, `haspopup="listbox"` y `expanded`; hay una región de estado con «8 municipios», la lista `listbox` «Municipios» y la cita fuera de ella. Dos pulsaciones de `ArrowDown` dejan `aria-activedescendant` en la segunda opción (`aria-selected="true"`) y ningún elemento de la lista entra en el orden de Tab. Tab del campo va a «Filtros», con anillo de foco visible; Mayús+Tab vuelve al campo; Intro sobre la opción activa la elige, cierra la lista y deja el foco en el campo; Escape cierra sin borrar el texto y el foco no sale del campo. Con red cortada, Tab llega a «Reintentar» (RF-5) y salir del conjunto cierra la lista. Tras el cambio de `aria-expanded`, el campo solo se anuncia desplegado cuando hay opciones.
- **Capturas** (fuera del repositorio): lista a 375 × 667 con el panel desplegado, a 667 × 375 y a 1280 × 800; esta última muestra 5 opciones, la cita al pie, el zoom y la atribución libres y la columna de resultados debajo.

## Estados (RF-5 a RF-7, RF-9)
- **Buscando:** «Buscando…» en la lista y en la región de estado.
- **Sin resultados:** «No hay municipios con ese nombre», sin cita ni opciones.
- **429 real:** «Demasiadas búsquedas. Espera 8 segundos.» con el `retry_after` de la respuesta (provocado variando `q` hasta pasar de 120 por minuto), sin reintento automático y sin botón.
- **Red cortada:** aviso genérico con «Reintentar»; al volver la red, «Reintentar» pide de nuevo. Sin traza ni texto del servidor.
- **Borrar lugar:** 44 × 44 px, nombre accesible, vacía, cierra, deja el foco en el campo y no hay petición nueva; con el campo vacío no existe.
- **Elegir:** clic en una opción, Intro sobre la opción activa y Intro sin opción activa con resultados (elige la primera) cierran la lista, ponen el nombre en el campo y dejan el foco en él. Con «Bilbao» tecleado e Intro inmediato el campo queda con «Bilbao», la lista cerrada y el foco en el campo; no se midió el centro del mapa en ese recorrido y el caso de la petición pendiente se apoya sobre todo en las pruebas del controlador.
- **Mapa sin cargar:** con la hoja de estilo retrasada 7 s, elegir muestra «El mapa aún no está disponible. Vuelve a elegir cuando cargue.», el campo y las opciones siguen igual, no hay lienzo ni error en consola; cuando carga, volver a elegir centra el mapa en València.
- **Solo vitest (límite 4):** una respuesta tardía tras editar o elegir (pruebas del controlador con temporizadores y peticiones simuladas) y el estilo fallido con «Reintentar» con éxito (D-18; pruebas y código de `handleStyleFailed`).

## Centrado (RF-8, RF-10)
Se eligió, desde el campo, cada municipio y se midió tras 1,5 s: error del punto del municipio respecto al centro de la zona libre (px, x e y), zoom y diámetro del círculo de igual área frente al esperado (menor lado de la zona libre menos 16 px).

| Disposición | Zona libre (izq., arriba, der., abajo) | Municipio | Zoom | Error del centro | Diámetro / esperado |
|---|---|---|---|---|---|
| 375 × 667, panel desplegado | 0, 20, 321, 184 | Santa Coloma de Gramenet | 11,497 | 0,0 / 0,0 | 148 / 148 |
| | | València | 9,393 | 0,0 / 0,0 | 148 / 148 |
| | | Cáceres | 7,566 | 0,0 / 0,0 | 148 / 148 |
| 375 × 667, panel plegado | 0, 20, 321, 451 | Santa Coloma de Gramenet | 12,538 | 0,0 / 0,0 | 305 / 305 |
| | | València | 10,434 | 0,0 / 0,0 | 305 / 305 |
| | | Cáceres | 8,607 | 0,0 / 0,0 | 305 / 305 |
| 667 × 375 (plegado) | 0, 20, 613, 159 | Santa Coloma de Gramenet | 11,228 | 0,0 / 0,0 | 123 / 123 |
| | | València | 9,124 | 0,0 / 0,0 | 123 / 123 |
| | | Cáceres | 7,297 | 0,0 / 0,0 | 123 / 123 |
| 1280 × 800 (desplegado) | 400, 20, 1226, 624 | Santa Coloma de Gramenet | 13,485 | 0,0 / 0,0 | 588 / 588 |
| | | València | 11,381 | 0,0 / 0,0 | 588 / 588 |
| | | Cáceres | 9,554 | 0,0 / 0,0 | 588 / 588 |
| | | **Montgat (286,36 ha)** | **14 (el máximo)** | 0,0 / 0,0 | 534 / 588 |
| | | Lorca (167 527,26 ha) | 9,622 | 0,0 / 0,0 | 588 / 588 |

- Tras cada elección: el campo conserva el nombre, la lista queda cerrada, el foco está en el campo y el panel nunca muestra «Acerca el mapa para ver los bienes» (València: «24 bienes en esta zona»; los otros: «No hay bienes en esta zona»).
- **Municipio pequeño (zoom máximo):** en los datos de la API no hay municipios de pocas decenas de hectáreas; el menor de los 14 consultados es Montgat, con 286,36 ha. A 1280 × 800 su círculo a zoom 14 mide 534 px y cabe en los 588 de la zona libre, así que el zoom queda en el máximo (14) y el círculo, centrado dentro de ella. En las demás disposiciones la zona libre es menor y el círculo no llega a 14.
- **Municipio enorme (la cota):** Cáceres, el mayor, con 175 022,91 ha, y Lorca, con 167 527,26 ha, caben enteros y centrados (diámetro = esperado). Con Cáceres a 1280 × 800 el cuadro de bienes pedido es de 11 × 26 = 286 celdas frente al máximo de 2 200 de la 006: la cota queda muy lejos y no se alcanza en ninguna disposición medida. La regla (la cota gana a la condición 1) solo se prueba en vitest, en `centering.test.ts` (límite 3).
- **Duración:** con movimiento normal el mapa deja de moverse a los 214 ms de elegir (medido con `isMoving`; el movimiento es de 200 ms); con movimiento reducido emulado el centrado es inmediato (a los 40 ms ya no se mueve y el zoom y el centro ya cambiaron).
- **Petición de bienes (RF-10):** ir a un municipio lejano genera una sola petición de bienes; elegir otra vez el mismo municipio no genera ninguna.
- **Radio:** el diámetro medido en pantalla coincide con el esperado con radio/512; el centro cae exacto.
- **Municipio mediano (círculo a 8 px de los bordes):** los municipios medianos (Santa Coloma de Gramenet, València, Cáceres, Lorca) quedan con el diámetro igual al menor lado libre menos 16 px, es decir, a 8 px de los bordes del lado limitante.

## Privacidad y forma de la respuesta (RF-13)
- **Red:** las peticiones de la sesión de búsqueda, elección y borrado van solo al origen de la aplicación (la API pública del propio sitio); las teselas y el estilo del mapa, los de la 006, no cambian.
- **Almacenamiento:** `localStorage.length` y `sessionStorage.length`, 0 después de buscar, elegir y borrar; `document.cookie` idéntico antes y después. Las cookies que ya trae la sesión (la del token de CSRF) existían antes de usar el campo.
- **Esquema estricto:** no contiene rectángulos de España, solo tipos, números finitos, latitud −90 a 90, longitud −180 a 180, `area_hectares` positivo y como máximo 8 resultados.
- **Pruebas de mecanismo de la T2** (cómo se hicieron de verdad): 10 mutaciones del cliente y del esquema (dirección absoluta, texto sin codificar, `credentials: "include"`, `object` en lugar de `strictObject` en la lista y en el resultado, sin tope de 8, sin rango de latitud, área sin `positive`, `retry_after` sin tope, lectura del cuerpo de un error), cada una con al menos una prueba que falla. Se aplicaron **sobre el propio `municipalities.ts`, no sobre una copia**, con un script que calculó la huella sha256 antes y después y restauró el fichero; las dos huellas son idénticas. Es una desviación de la T2, que pedía copias y 7 mutaciones: son 10 porque se añadieron tres (el segundo `strictObject`, el tope de `retry_after` y la lectura del cuerpo). Lo que pedía la tarea se cubre; el método no.
- **Pruebas de mecanismo posteriores a la revisión,** con el mismo método (huella antes y después, ficheros restaurados): espera de 301 y de 299 ms, `edited` sin cancelar, `aria-expanded` ligado al estado abierto y la barra con las alturas anteriores (la prueba anterior de alturas pasaba también con ellas y se sustituyó).

## Consola
Sin errores en 375 × 667, 667 × 375, 1280 × 800, 899 × 574 y 900 × 600 durante la validación, salvo los provocados a propósito (los 429 y la red cortada, que el navegador registra como fallos de red). Solo avisos del estilo del mapa de terceros (`highway-shield-*`) y los mensajes de Vite y de React DevTools.

## Cambios tras la revisión
Cinco cambios de código, uno por commit, cada uno con su prueba y su mutación: constante propia de 300 ms para la espera de las sugerencias; `cancel` antes de `schedule` al editar (abortar no devuelve el cupo del 429; el motivo es que el RF-2 lo exige); `aria-expanded` solo con opciones a la vista; fuera `visibleOptions` de `listBox.ts` (sin uso en producción); y un test que fija el umbral de 574 px en lugar del que pasaba con cualquier altura. Un cambio de documentación: la frase del RF-8 sobre el municipio mayor, que no se cumple con datos reales (ver «Centrado»).

## Límites registrados
1. **899 × 574 con el panel desplegado: ninguna opción entera (RF-4).** La lista mide 64 px y las opciones se ven cortadas; se puede desplazar, manejar con teclado y elegir con Intro (elige la primera), y plegar el panel libera sitio (5 opciones). Aceptado por el responsable; queda pendiente de la 007.
2. **Caso de exactamente 3 resultados sin medir (RF-3 y RF-4):** no se encontró una búsqueda con 3; se midieron 1, 5 y 8.
3. **La cota de la zona máxima no se alcanza en el navegador (RF-8):** con datos reales de España el círculo cabe siempre antes (Cáceres: 286 celdas frente a 2 200); solo en vitest. El zoom máximo sí se midió (Montgat).
4. **Solo vitest (RF-7 y RF-9):** la respuesta tardía tras editar o elegir y el estilo fallido con «Reintentar» con éxito.
5. **Aviso a 667 × 375 con la barra desplegada (RF-12):** la tarjeta se sale 41 px de la pantalla y los botones quedan 26 px fuera. Con la barra plegada cabe entera. No tiene arreglo solo con CSS: entre los controles y el borde de la zona quedan 33 px y la tarjeta necesita 68, y subirla taparía los controles del mapa (020). Empeora lo validado en la 020 (tarjeta y 290–364, entera) porque la barra crece 52 px; el aviso solo aparece si falla el cierre de sesión.
6. **667 × 375: una opción entera** (83 px). Caso previsto por la spec («en 667 × 375 caben menos opciones a la vez»), dentro de lo aceptado.

## Riesgos aceptados y deuda
- **O2:** con el aviso y la lista abiertos a la vez a 375 × 667, el aviso (z-index 20) tapa unos 28 px de la parte baja de la lista (z-index 15); queda encima, así que cumple la letra del RF-4, pero esas opciones no se pueden pulsar. Aceptado.
- **O5:** `placeSearch` conserva `results` en fase `pending` y la interfaz nunca los pinta; y `placeStatus` con `retryAfterSeconds ?? 0` permitiría «Espera 0 segundos», que el esquema (`retry_after` ≥ 1) impide hoy.
- **O7:** `PlaceField` y `handleCenter` leen elementos con selectores globales y con clases internas de MapLibre (`.maplibregl-ctrl-attrib`, el grupo de zoom); si una subida de versión las cambia, la zona libre se calcularía sin atribución ni zoom sin avisar.
- **O8:** el cableado de `MapPage` (reutilización en `handleMoveEnd`, foco al plegar, estilo fallido, `mapReadyRef`) no tiene test; se ve en navegador, salvo el estilo fallido (límite 4).
- **O9:** `centering.ts` reescribe a mano la proyección Mercator (recorte a ±89,9° frente al ±85,05° de MapLibre); sin efecto en España; defendible para mantenerla pura.
- **O10:** `z.strictObject` rechaza cualquier campo nuevo de la API 012 y el buscador caería al error genérico hasta actualizar el cliente (D-6); tenerlo presente al ampliar ese contrato.
- **O11:** si un nombre elegido superara los 64 caracteres del campo, no se podría editar y `placeQuery` devolvería `null`; sin casos reales hoy.
- **O12:** `COVER_LIMIT_FOLDED_PX` se compara con una resta de la misma fórmula (tautológica); el umbral de 574 px sí queda fijado por un test.
- **O13:** `readJson` está repetido por tercera vez (`municipalities.ts`); extraerlo a un módulo común queda como tarea posterior, fuera de esta spec.
- **O14:** que `moveend` se emita aunque `easeTo` no mueva nada no lo garantiza la documentación; se comprobó en el navegador (elegir el mismo municipio dos veces no genera petición ni deja la bandera de centrado colgada).

## Decisiones de implementación a revisar
- `centering.ts` se dividió en tres módulos hermanos de `map/` (`centering.ts`, `listBox.ts`, `requestReuse.ts`) para no superar el tamaño razonable de un fichero; sin cambio de comportamiento.
- El estado de la búsqueda se expone como un descriptor (`placeStatus`) y su texto en castellano sale de `placeStatusText`, en lugar de guardar el texto en el reductor; así las pruebas del reductor no dependen del idioma.
- `PlaceField` recibe la disposición (`narrow` o `wide`) como propiedad y no la lee de la ventana, para poder probarlo con `renderToStaticMarkup`.
- La subordinada de D-9 que contradecía D-6 (sin `area_hectares`) se ajustó al recorte aprobado: ya no hay rama «sin área → zoom máximo».
- Las pruebas de mecanismo de la T6 se hicieron sobre el propio fichero, con huella sha256 antes y después (los tests leen el origen con `?raw`).

## Veredicto
**Cumple con seis límites registrados.** De los 13 RF, 8 cumplen (RF-1, RF-2, RF-3, RF-5, RF-6, RF-10, RF-11 y RF-13) y 5 cumplen con límite: RF-4 (límites 1 y 2), RF-7 (4), RF-8 (3), RF-9 (4) y RF-12 (5). Los límites son: 1 (899 × 574, sin opciones enteras), 2 (caso de 3 resultados), 3 (cota solo en vitest), 4 (respuesta tardía y estilo fallido solo en vitest), 5 (aviso a 667 × 375 con la barra desplegada fuera de pantalla) y 6 (667 × 375, una opción entera). Vitest, eslint y build en verde; consola limpia; sin cambios en el backend, el contrato ni las dependencias.
