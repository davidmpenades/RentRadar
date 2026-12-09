# Validación — 024-home
Rama: `feature/024-home` (último commit al empezar la validación, `ffd917e`) · Entorno: frontend en el host (Vite de desarrollo, puerto 5173, con la aprobación del responsable), Chrome DevTools, una pestaña, sin sesión de usuario.

Fecha: 2026-12-09 · T1 a T10 hechas. Esta validación cierra la spec: cada RF contra su criterio y su «Prueba», a 375 × 667, 1280 × 800 y 667 × 375, y a 899 × 574 y 900 × 600 (el límite de 900 px y la lista del mapa).

Veredictos: **cumple**, **con límite** (parte del criterio que solo se prueba con vitest o que no se midió, descrita en «Límites registrados») y **sin probar** (nada del criterio se midió en el navegador).

## Entorno
| Elemento | Estado |
|---|---|
| Vite de desarrollo | Puerto 5173, lanzado en segundo plano con la aprobación del responsable. |
| Stack de Docker Compose | `backend` y `db` arriba. No se ejecutó `up`, `build`, `restart` ni `exec`. Ninguna orden tocó la base de datos de desarrollo; solo se usó la API pública de lectura desde el navegador (municipios y bienes). |
| Pruebas automáticas | `npx vitest run`: 57 ficheros, 1 960 pruebas, en verde. `npx eslint` de los ficheros tocados y `npm run build`: en verde. |
| `git diff dev...HEAD` | Solo `frontend/src/`, `frontend/index.html` y `specs/024-home/`. Sin cambios en `backend/`, `backend/openapi.json`, los tipos generados ni `package.json` y su fichero de bloqueo. Los únicos binarios son las 8 fotos del collage. |
| Tests de la 008 y la 026 | `FilterBar.test.ts`, `PlaceField.test.ts`, `placeSearch.test.ts`, `usePlaceSuggestions.test.ts`, `listBox.test.ts`, `fold.test.ts` y `foldState.test.ts`: ninguno modificado en la rama. |
| Dependencias | Ninguna nueva. |

## Cómo se midió
- **Rectángulos:** `getBoundingClientRect` desde la página, con esperas de 1,5 a 4,5 s. «Corta» es una intersección de más de 0,5 px.
- **Lista de municipios:** el texto se escribe con el setter nativo del campo y un evento `input` (como hace React) y se espera 1,7 s. Con 1, 5 y 8 resultados se usan «Montgat», «ron» y «va» (3 resultados en el mapa: «Alcañiz»). Las opciones, Flecha abajo, Intro, Escape y Tab se pulsaron con teclas reales.
- **Centrado:** el mapa no es accesible desde fuera; solo en la página de la sesión de validación y sin cambiar el código del repositorio, se envolvió `Map.prototype.easeTo` para guardar la instancia. El desvío es la posición de `map.project` del municipio menos el centro de la zona libre, calculada con los mismos rectángulos que usa la página (zona, atribución, zoom y panel desplegado). Los municipios: Montgat (286 ha), Alcoy (12 996 ha) y Cáceres (175 023 ha).
- **Peticiones:** `performance.getEntriesByType('resource')` y el panel de red del MCP.
- **Estilo retrasado:** solo en la página, un `fetch` envuelto que retrasa 7 s cada petición al servidor de estilos (el estilo tarda en total unos 20 s).
- **Caché:** recarga ignorando la caché (el navegador revalida y responde 304 a lo que ya tenía); no es un perfil de navegador nuevo. Lo que se comprueba es el conjunto de orígenes contactados.
- **Tab:** pulsaciones reales desde el principio de la página con un registro del elemento enfocado.
- **Capturas:** guardadas fuera del repositorio, en la carpeta de capturas de la 024 (compilación ignorada por git): pie y explicación a 375 × 667 y 1280 × 800, lista abierta a 1280 × 800 y la página a 667 × 375.

## Resumen por RF
| RF | Veredicto | Verificación |
|---|---|---|
| RF-1 rutas | **con límite** | `/` se queda en `/`; `/map/` pasa a `/map` y Atrás vuelve a la página anterior; `/legal` y `/privacy` dan la página no encontrada; el logo (`href="/"`) navega sin recargar. «Entrar con éxito → /map» sin probar en el navegador (límite 2). |
| RF-2 formulario y piezas únicas | **con límite** | Árbol de accesibilidad, un solo `form role="search"`, sin formulario anidado, barra del mapa de 160/160/160/120/120 px y una copia de cada pieza. Borrar, reintentar y la lista con teclado se heredan de componentes sin cambios (límite 8). |
| RF-3 lista bajo el campo | **con límite** | A 4 px y con el ancho del campo en 5 anchos; 5 opciones y cita a 1280 × 800; 3 opciones enteras a 375 × 667; el mapa, sin cortes en 5 anchos. Límites 1, 3 y 4. |
| RF-4 elegir sin navegar | cumple | Flecha + Intro: sigue en `/`, nombre en el campo, lista cerrada, foco en el campo, cero peticiones de bienes y sin «mapa no disponible». |
| RF-5 llegada con búsqueda | **con límite** | Centrado a 0,0 px con 3 municipios a 3 anchos, una petición por combinación y estilo retrasado. La respuesta retrasada de otra petición no se probó ni con vitest ni en el navegador (límite 5). |
| RF-6 búsqueda de un solo uso | cumple | Recarga, Atrás, Adelante, estilo retrasado con salida antes de cargar; dirección sin consulta ni fragmento; almacenamiento y cookies sin cambios. |
| RF-7 piezas inválidas | **con límite** | Solo vitest; la entrega es en memoria y no se puede inyectar una pieza inválida desde el navegador sin tocar el código (límite 6). Consola sin errores. |
| RF-8 explicación | cumple | Textos literales, visible sin desplazar a 1280 × 800, alcanzable desplazando a 375 × 667, enlace de 44 px con `rel="noreferrer"` y alcanzado por Tab; sin correo ni contraseña en el código. |
| RF-9 metadatos | cumple | HTML servido por el servidor de desarrollo con descripción, cinco etiquetas Open Graph, un icono y ninguna preconexión ni enlace a un tercero; el mapa sigue pidiendo sus teselas. |
| RF-10 pie | cumple | Región de información fuera de la principal, cita literal, nada enfocable, entero a 375 y 1280 y ausente del mapa, la entrada, el registro y la página no encontrada. |
| RF-11 «Buscar» | **con límite** | Historial, red, doble pulsación, Intro, aviso, foco y alturas. Parte de los casos de bloqueo y la API caída, solo con vitest (límite 7). |
| RF-12 collage | cumple | 4 × 2 a 1280 y 4 tiras de 120 px a 375, solo 4 fotos pedidas en móvil, 422,8 KiB, red del propio origen, foto bloqueada sin imagen rota y cero desplazamiento de maquetación. |

## RF-1 — rutas
| Comprobación | Resultado |
|---|---|
| Abrir `/` | La página de inicio; la dirección sigue siendo `/`. |
| Abrir `/map/` | La dirección pasa a `/map`; Atrás vuelve a `/` (la entrada anterior), no a la forma con barra. |
| Abrir `/legal` y `/privacy` | Título «Página no encontrada» y ningún pie. |
| Logo | Enlace a `/`; desde `/map` lleva a `/` en el mismo documento (un marcador de la ventana sobrevive: no recarga). |
| «Ver el mapa» | Lleva a `/map` sin recargar. |
| Entrar con éxito | Sin probar (límite 2). |

Vitest: `route.test.ts` cubre `/`, las formas con barra de `/map`, `/login` y `/register` y las variantes 404, entre ellas `/legal`, `/privacy`, `/legal/`, `/privacy/` y `/LEGAL`; `TopBar.test.ts`, el logo a `/`.

## RF-2 — formulario y piezas únicas
- **Árbol de accesibilidad a 1280 × 800:** un `banner`, un `main` con el h1 «Busca bienes en alquiler», una región de búsqueda con los h2 «¿Qué buscas?» y «¿Dónde?», el campo «Buscar por título», 12 botones de categoría, el combobox «Dónde», el botón «Buscar», el enlace «Ver el mapa» y la explicación; un `contentinfo` fuera del `main`.
- **Formularios:** 1 en la página de inicio y 1 en el mapa; 0 anidados; 1 región de búsqueda en cada una.
- **Barra del mapa (alto y fila «Dónde»):**

| Ancho | Alto de la barra | Fila «Dónde» |
|---|---|---|
| 375 × 667 | 160 px | 52 px |
| 667 × 375 | 160 px | 52 px |
| 899 × 574 | 160 px | 52 px |
| 900 × 600 | 120 px | 52 px |
| 1280 × 800 | 120 px | 52 px |

- **Una sola copia:** los textos `es.search.label`, `placeholder` y `clearText` solo los usa `TextSearchField`; los de `es.place.*`, `PlaceField` y `placeSearch`; los chips, `CategoryChips`. La etiqueta del grupo «Categorías» está en `FilterBar` y en `HomePage` (D-P6, aceptado).
- **Sin «Quitar filtros»** en la página de inicio: `HomePage.tsx` no usa esa etiqueta; vitest de T3 (mutaciones 9 y 10).
- **Alturas:** «Buscar» 48 px y «Ver el mapa» 44 px.
- **Recorrido con teclado:** véase «Tab real».

## RF-3 — lista bajo el campo
Página de inicio, con la lista abierta (hueco con el campo, diferencia de bordes izquierdo y derecho, y altura). Todas las medidas dan hueco de 4 px, bordes iguales (0 px) y el mismo hueco tras desplazar la página 40 px.

| Ancho | Resultados | Alto de la lista | Opciones enteras | Cita visible |
|---|---|---|---|---|
| 1280 × 800 | 1 | 73 px | 1 | sí |
| 1280 × 800 | 5 y 8 | 249 px | **5** | sí |
| 900 × 600 | 5 y 8 | 162 px | 3 | sí |
| 899 × 574 | 5 y 8 | 82 px | 1 | sí |
| 375 × 667 | 5 y 8 | 175 px | **3** | sí |
| 667 × 375 (tras enfocar, sin desplazar antes) | 5 y 8 | 124 px | 2 | sí |

- **375 × 667 con 1 resultado («Montgat»):** 1 opción de 44 px; el hueco con el campo no cambia tras desplazar la página 40 px. Las demás medidas de hueco y de borde, a 1280 × 800.
- **375 × 667:** el campo «Dónde» acaba en y = 480 (umbral del plan, 494 o menos).
- **667 × 375:** el campo «Dónde» está bajo el pliegue sin desplazar (y = 432 de una pantalla de 375); al enfocarlo, el navegador lo sube y la lista mide 124 px (2 opciones y la cita; con 1 resultado, 73 px). Es el límite 1.

Mapa (026, RF-4) con la barra desplegada y 1, 3, 5 y 8 resultados: en los cinco anchos la lista no corta la atribución, el zoom ni los círculos de plegado y queda dentro de la pantalla.

| Ancho | Opciones enteras con 1 / 3 / 5 / 8 resultados |
|---|---|
| 1280 × 800 | 1 / 3 / 5 / 5 |
| 900 × 600 | 1 / 3 / 3 / 3 |
| 899 × 574 | 0 / 0 / 0 / 0 (límite 3, ya registrado en la 026) |
| 375 × 667 | 1 / 2 / 2 / 2 |
| 667 × 375 | 1 / 1 / 1 / 1 |

Vitest: `listBelowField.test.ts` (fórmulas, tope de 5 y cabecera y pie restados) y `listBox.test.ts` sin cambios.

## RF-4 — elegir sin navegar
Con teclas reales (Flecha abajo e Intro) sobre «Montgat»: la dirección sigue en `/`, el campo dice «Montgat», `aria-expanded` pasa a `false`, el foco queda en el campo, 0 peticiones de bienes, 0 entradas nuevas en el historial y no aparece «El mapa aún no está disponible». Vitest: `homeSearch.test.ts` (T4, mutaciones 7 y 8).

## RF-5 — llegada con búsqueda
**Centrado.** Desvío entre la posición del municipio y el centro de la zona libre, en píxeles (x, y):

| Ancho | Montgat | Alcoy | Cáceres | Peticiones de bienes |
|---|---|---|---|---|
| 1280 × 800 | 0,0 · 0,0 | 0,0 · 0,0 | 0,0 · 0,0 | 1 cada uno |
| 375 × 667 (panel desplegado) | 0,0 · 0,0 | 0,0 · 0,0 | 0,0 · 0,0 | 1 cada uno |
| 667 × 375 (panel plegado) | 0,0 · 0,0 | 0,0 · 0,0 | 0,0 · 0,0 | 1 cada uno |

Zoom resultante a 1280 × 800: 14 (Montgat), 11,45 (Alcoy) y 9,55 (Cáceres); `easeTo` se llama una vez en cada llegada.

**Combinaciones a 1280 × 800.** La dirección queda en `/map`, sin consulta ni fragmento, en el mismo documento, y hay exactamente una petición de bienes desde que se muestra el mapa:

| Combinación | Consulta de la única petición | En la barra |
|---|---|---|
| Solo texto («  bici  ») | `…&q=bici` | «bici» (recortado) |
| Solo categoría (Barco) | `…&category=boat` | Barco activo |
| Texto y categoría | `…&category=boat&q=lancha` | «lancha» y Barco |
| Solo lugar (Montgat) | cuadro de Montgat, sin filtros | campo «Montgat» |
| Las tres | cuadro de Montgat y `category=boat&q=lancha` | las tres |
| Nada | vista inicial | vacía |

**Estilo retrasado.** A 1,5 s de pulsar «Buscar», con el estilo aún sin cargar, la barra ya muestra «lancha» y Barco y el campo «Dónde» «Montgat» (lista cerrada), sin centrar ni haber pedido bienes. Al cargar, el centrado queda a 0,0 px y sale una sola petición, con el cuadro de Montgat y `category=boat&q=lancha`.

Vitest: `arrival.test.ts` y `arrivalStart.test.ts` (T5 y T6, mutaciones 2 a 6).

## RF-6 — búsqueda de un solo uso
| Caso | Resultado |
|---|---|
| Recargar `/map` tras una llegada con búsqueda | Vista inicial: campo de texto y «Dónde» vacíos, ninguna categoría activa, una petición de la vista inicial. |
| Atrás | `/` con el formulario vacío, la lista cerrada y el foco en la zona de contenido. |
| Adelante | `/map` en la vista inicial, todo vacío, una petición sin filtros. |
| Salir antes de que cargue el estilo y volver con Adelante | Vista inicial vacía; ningún centrado aplicado; una petición sin filtros. |
| Dirección | Siempre `/map`, sin consulta ni fragmento. |
| Almacenamiento y cookies | Antes y después de la llegada: 0 elementos en el almacenamiento local, 0 en el de sesión y la misma cookie `csrftoken`. |

Vitest: `searchHandoff.test.ts` (dos lecturas, consumo por id, doble envío) y `arrivalStart.test.ts`.

## RF-7 — piezas inválidas
Vitest de `parseArrival` (T5): cada pieza válida, ausente, de tipo erróneo y fuera de rango o de lista, y la independencia de piezas (mutación 5). En el navegador no se pudo inyectar una entrega inválida porque la entrega vive en memoria y solo la crea el botón «Buscar» (límite 6). La consola de la página de inicio y la del mapa no tienen errores en ninguna de las medidas anteriores.

## RF-8 — explicación
- Los textos son los de D-9, literales (vitest: igualdad con el texto aprobado, sin mayúsculas sostenidas, sin `@`, «contraseña» ni «registr»).
- **1280 × 800:** el formulario acaba en y = 486 y el título de la explicación ocupa de y = 658 a 686, dentro de la pantalla sin desplazar.
- **375 × 667:** el enlace está en y = 980 y, tras desplazar, queda en 607–651 (dentro de 667); sin desbordamiento horizontal.
- **Enlace:** 44 px de alto, `rel="noreferrer"`, destino `https` de LinkedIn fijado por el responsable, parada 20 del Tab real. No se abrió: lleva a un servicio externo (límite 9).
- **Código:** ni `frontend/src` (fuera de los tests antiguos de la entrada) ni el código servido contienen un correo ni una contraseña de cuenta de demostración. No se buscó en `backend/` (límite 14).

## RF-9 — metadatos estáticos
Petición real al servidor de desarrollo: `lang="es"`, la descripción de D-9 (70 a 160 caracteres, comprobado por vitest), `og:title` («RentRadar»), `og:description` (la misma), `og:type` (`website`), `og:locale` (`es_ES`), `og:site_name` («RentRadar»), un solo icono SVG, el color de tema y el esquema; ninguna preconexión, `dns-prefetch`, `preload` ni dirección de un tercero (0 coincidencias). Con la página de inicio no hay peticiones de teselas; en `/map` salen 7 a `tiles.openfreemap.org` y el mapa se pinta. Vitest: `indexHtml.test.ts` (T1, mutación 1).

## RF-10 — pie
- **375 × 667:** el pie ocupa de y = 615 a 667, la cita en una línea, sin desbordamiento.
- **667 × 375:** al final de la página, de y = 323 a 375 (52 px), sin desbordamiento horizontal.
- **899 × 574 y 900 × 600:** de y = 522 a 574 y de y = 548 a 600, sin desbordamiento.
- **1280 × 800:** al final de la página, de y = 748 a 800.
- **Árbol de accesibilidad:** `contentinfo`, hermano de `main` y no dentro de él, con el texto «Obra derivada de NGMEP CC-BY 4.0 ign.es» (cita literal, sin «Continua»).
- **Nada enfocable:** 0 enlaces, botones o campos; tras el enlace de contacto, un Tab más saca el foco de la página.
- **Ausencia:** `/map`, `/login`, `/register`, `/legal` y `/privacy` (página no encontrada): 0 pies.
- Vitest: `HomePage.test.ts` (cita literal, un solo pie después de `main`, sin enlaces; mutación 18) y `route.test.ts` (`/legal` y `/privacy` dan la página no encontrada; mutación 17).

## RF-11 — «Buscar»
| Caso | Resultado |
|---|---|
| Intro con la lista abierta (Flecha + Intro) | Elige y no navega. |
| Segundo Intro, con la lista cerrada | Navega a `/map` con una entrada nueva en el historial, sin consulta ni fragmento y en el mismo documento. |
| Foco tras navegar | En la zona de contenido, no en `body`. |
| Intro en «¿Qué buscas?» (texto «barca») | Navega a `/map` con el texto puesto, una sola entrada. |
| Doble pulsación de «Buscar» | Una sola navegación: un Atrás vuelve a `/`. |
| Texto sin elegir en «Dónde» (Escape e Intro) | No navega; aviso «Elige un municipio de la lista» como alerta; `aria-invalid="true"`; `aria-describedby` apunta a la alerta; el foco queda en el campo. |
| Editar el campo o dejarlo vacío | El aviso desaparece; con el campo vacío no aparece. |
| «Buscar» y «Ver el mapa» | 48 px y 44 px. |
| Atrás tras la navegación | `/` con el formulario vacío y la lista cerrada. |

Vitest: `homeSearch.test.ts` (regla de lo que viaja, bloqueo, aviso y reglas de Intro) y `searchHandoff.test.ts` (doble envío, mutación 4). No se midieron en el navegador: texto y categoría puestos con un texto sin elegir, Intro con una petición pendiente y la API de municipios caída (límite 7).

## RF-12 — collage
| Medida | 1280 × 800 | 375 × 667 |
|---|---|---|
| Teselas visibles | 8 de 316,3 × 285 px (4 × 2) | 4 de 93,8 × 120 px (más altas que anchas) |
| Cobertura de la zona del collage | 100 % (la unión coincide con la zona) | 100 % (franja de 120 px) |
| Fotos pedidas | 8 | 4 (piscina, kayak, caravana, zona deportiva) |
| Collage | `aria-hidden="true"`, 0 elementos enfocables o `img`, sin texto | igual |
| Desplazamiento de maquetación (CLS) | 0 | 0 |
| 667 × 375 | — | 4 teselas de 167 × 120 px y solo las 4 fotos de móvil |
| 899 × 574 | — | 4 teselas de 221 × 120 px (hasta 899 px, la disposición de móvil) |
| 900 × 600 | 8 teselas de 221 × 285 px | — |
| Foto bloqueada (una dirección inexistente) | Fondo sólido `#dfe8ff`, 0 `img`, el formulario no se mueve | igual |

- **Red de la página de inicio** (recarga ignorando la caché y una búsqueda en «Dónde»): 104 recursos, todos de `localhost:5173`; la fuente, de `node_modules` del propio origen; 0 peticiones de teselas; la API, solo `/api/v1/auth/session/` y `/api/v1/public/municipalities/`.
- **Peso de las 8 fotos** (ficheros en disco, sin compresión de transporte): 422,8 KiB frente al objetivo de 600 KiB (barbacoa 43 970 B, barco 63 042, canoa 55 278, caravana 30 118, kayak 42 142, piscina 124 642, esquí 13 272 y zona deportiva 60 524). Las 4 de móvil suman 251,4 KiB.
- Vitest: `photos.test.ts` (8 WebP de 640 × 640, sin EXIF ni XMP, anotación completa, categoría válida y sin ficheros de más; mutación 13).

## Tab real a 1280 × 800
Pulsaciones reales desde el principio de la página `/` (foco inicial en `body`). Orden de las 20 paradas hasta el enlace de contacto:

| N.º | Elemento |
|---|---|
| 1 a 3 | Enlaces «RentRadar», «Entrar» y «Registrarse» (barra superior) |
| 4 | Campo «Buscar por título» |
| 5 a 16 | Los 12 botones de categoría: Bicicleta eléctrica, Caravana, Autocaravana, Furgoneta, Piscina, Barbacoa, Zona deportiva, Barco, Kayak, Piragua, Esquí y Otros |
| 17 | Combobox «Dónde» |
| 18 | Botón «Buscar» |
| 19 | Enlace «Ver el mapa» |
| 20 | Enlace «Pídela por LinkedIn» |

Un Tab más saca el foco de la página: no hay trampa y el pie no tiene nada enfocable.

## Pruebas de mecanismo
| # | Test | Mutación | Resultado |
|---|---|---|---|
| 1 | `indexHtml.test.ts`, sin recursos de terceros | `dns-prefetch` a las teselas en `index.html` | Falla (T1) |
| 2 a 4 | `searchHandoff.test.ts` | `peek` que borra; `consume` sin id; sin guarda de `/` | Fallan (T5) |
| 5 | `arrival.test.ts` | todo vacío si una pieza falla | Falla (T5) |
| 6a, 6b y 6c | `arrivalStart.test.ts` | pedir también al cargar con lugar; no vaciar el lugar; ignorar `edited` | Fallan (T6) |
| 7 y 8 | `homeSearch.test.ts` | `isMapReady` falso; `chosenPlace` sin mirar `chosen` | Fallan (T4) |
| 9 y 10 | `HomePage.test.ts` | botón «Quitar filtros»; un `form` dentro de otro | Fallan (T3) |
| 13 | `photos.test.ts` | una foto de más en la carpeta | Falla (T8) |
| 17 | `route.test.ts` | `/legal` resuelve a `home` | Falla solo el caso de `/legal`; huella restaurada (T10, esta sesión) |
| 18 | `HomePage.test.ts` | un enlace dentro del pie | Fallan «lleva la cita…» y «no tiene enlaces ni nada enfocable»; huella restaurada (T10, esta sesión) |
| 11, 12, 14, 15 y 16 | `LegalPage.test.ts` | — | Trasladadas a la 027 |

Las mutaciones 1 a 10 y 13 se hicieron en las tareas T1 a T8 (constan como hechas en `tasks.md`) y no se repitieron en esta validación; la 17 y la 18, sí, sobre una copia de `frontend` fuera del repositorio, con la suite completa tras cada una, la misma huella de los tests en el repositorio y en la copia, y la huella del fichero mutado restaurada.

## Límites registrados
| N.º | Límite |
|---|---|
| 1 | A 667 × 375, el campo «Dónde» queda bajo el pliegue sin desplazar (y = 432 de 375) y, tras enfocarlo, la lista mide 124 px: 2 opciones enteras con 5 u 8 resultados y 1 con un solo resultado. La spec no fija cuántas (RF-3). |
| 2 | «Entrar con éxito lleva a `/map`» no se probó en el navegador: no hay una credencial utilizable en la sesión de validación. El destino (`navigator.replace("/map")` en `AppShell`) no se ha tocado en esta spec y no tiene un test propio. |
| 3 | A 899 × 574 la lista de la página de inicio deja 1 opción entera y la del mapa, ninguna con el panel desplegado (límite heredado de la 026, pendiente de la 007). No es un criterio de esta spec. |
| 4 | El teclado virtual del móvil y el texto ampliado al 200 % no se midieron (riesgos aceptados de la spec). |
| 5 | RF-5: que una respuesta de otra petición, como la de la vista inicial sin filtros retrasada, no pise la búsqueda, y que el panel y los círculos nunca muestren bienes de otra petición, no tiene test ni medida en el navegador: se cumple por construcción (con un lugar, la carga del mapa no pide bienes y la única petición sale del fin del centrado). `arrivalStart.test.ts` (mutación 6) solo prueba las funciones puras: centrar o pedir, aplicar el lugar una vez y que editar lo descarta. Tampoco hay test del arranque de `MapPage` (filtros iniciales, lugar pendiente). El centrado inmediato (duración 0, sin los 200 ms) no se midió: el código lo fija con `instant`. Con un municipio cuyo centrado no cambie la vista (el plan proponía Valencia) no se comprobó que haya fin de movimiento; MapLibre emite `movestart` y `moveend` con duración 0 aunque la vista no cambie (código instalado y documentación). Las cinco combinaciones se midieron solo a 1280 × 800; el centrado, a los tres anchos con «solo lugar». |
| 6 | RF-7: la validación de cada pieza solo se prueba con vitest. |
| 7 | RF-11: «texto y categoría puestos con un texto sin elegir no navega», «Intro con una petición pendiente» y «la API de municipios caída» solo se prueban con vitest. |
| 8 | RF-2: borrar, reintentar y recorrer la lista con el teclado en la página de inicio no se repitieron en el navegador; son los mismos componentes que en el mapa, sin cambios y con sus tests de la 008 y la 026 en verde. Se comprobaron Flecha abajo, Intro, Escape y Tab. |
| 9 | El enlace de contacto lleva a un servicio externo y no se abrió: no se comprobó que el destino responda. |
| 10 | La caché «vacía» es una recarga que ignora la caché (304 en lo ya descargado), no un perfil nuevo; las medidas se hicieron con el servidor de desarrollo (no con la compilación) y el peso de las fotos sale de los ficheros en disco. La compresión de transporte y una red lenta no se midieron. |
| 11 | El mapa emite dos avisos del estilo de teselas de un tercero (`highway-shield-*`) en la consola; no son errores de la aplicación y no aparecen en la página de inicio. |
| 12 | Hasta la 027 no hay aviso legal ni privacidad, ni una nota de que el enlace de contacto y el servidor de teselas son terceros (D-23). |
| 13 | No se midió el contraste: la spec no trae colores nuevos y ningún texto va sobre una foto ni sobre el mapa; el pie usa el color y la superficie de la 016. |
| 14 | RF-8: el criterio dice «ni el repositorio» pero solo se buscó en `frontend/` y en el código servido. `backend/` trae `demo@example.com` en el comando de demostración de bienes (anterior a la 024, dirección de ejemplo y contraseña aleatoria), que el frontend no incluye. Decide el responsable si el criterio se acota a «frontend y código servido». |

## Decisiones para revisar
- D-23: `/legal`, `/privacy`, la sección «Créditos de las fotos» y los enlaces del pie pasan a la 027.
- D-P14: sin `AppLink` en esta spec: con el pie sin enlaces solo hay dos copias de la navegación sin recarga (barra y página de inicio); se extrae en el tercer uso, en la 027.
- La etiqueta del grupo «Categorías» está en dos sitios (D-P6).

## Veredicto
`/sdd-validate`, una vuelta con tres revisores (calidad, seguridad y documentación vigente): ningún bloqueante. Ningún RF queda incumplido sin límite registrado y no hay fallo de lógica, seguridad ni privacidad. Los hallazgos de redacción de esta validación se corrigieron en este documento.

La spec se cumple, con los 14 límites registrados arriba.
