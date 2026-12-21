# Validación — 035-visual-redesign
Rama: `feature/035-visual-redesign` · Estado de la spec: **en curso** · Medido el 21-12-2026 sobre el build de producción (`vite preview`) servido con el proxy de `/api`, salvo donde se indica otra cosa.

Veredictos: **cumple**, **con límite** (parte no medible o medida que el RF no cubre, descrita) y **defecto** (la medida muestra algo que el RF no admite).

## Entorno
| Elemento | Estado |
|---|---|
| Línea base (18-12-2026) | Backend 6 180 pasadas y 59 omitidas; vitest 96 ficheros y 3 317 pruebas; JS 417 979 B, CSS 18 413 B y trabajador del mapa 143 267 B (gzip -9 por fichero del build) |
| Al terminar | vitest 100 ficheros y 3 222 pruebas en verde (salen cuatro ficheros de iconos de categoría y las aserciones de clase que un RF cambia; entran fonts, coverAssets, topBarHeight, pinDecision, pinState, categoryInitial, CategoryInitial e imageVisibility); `npm run build` (con `tsc -b` estricto) y eslint de lo tocado en verde. Sin cambios en `backend/` ni en `deploy/` respecto a `dev` (`git diff dev --stat -- backend deploy` vacío): el backend no se vuelve a ejecutar |
| Navegador | Chrome con el MCP de DevTools a 375 × 667 (móvil táctil), 1280 × 800 y 667 × 375, y a 900 × 450, 900 × 700 y 1920 × 1080 en la ficha. Más de 90 capturas de validación fuera del repositorio |
| Cuentas de prueba | Sesiones de `t30-a` y `t30-b` (@example.com) en la base de desarrollo, creadas con la orden expresa del responsable para esta validación (no se crearon cuentas ni bienes nuevos) y borradas al cerrar; un único mensaje «prueba de validación» de `t30-b` a `t30-a` en una conversación ya existente |

## Cómo se midió
- **Peso:** `npm run build` y `gzip -9` por fichero de `dist/assets`.
- **Red:** lista de peticiones del navegador sobre el build, a 375 × 667 con y sin movimiento reducido y a 1280 × 800 con puntero fino.
- **CPU 4×:** `longtask` desde el inicio del documento y fotograma máximo por `requestAnimationFrame`, en 375 × 667 móvil táctil.
- **Contraste:** sobre píxeles de captura (el texto se oculta con `color: transparent` y se mide el píxel más claro de la caja de cada línea), no sobre el color calculado, salvo donde se indica.
- **3D y pausa:** ratón, teclado y recuento de llamadas de dibujo (`drawElements`) con el MCP; la pestaña oculta se simula con `visibilityState` y el evento.
- **Regresión de la cabecera:** comparada contra `dev` con un build de la rama base en un worktree temporal, ya retirado.
- **Mutaciones:** cada una sobre copia, con `sha256` antes y después y restauración; constan en el informe de cada tarea.

## Resumen por RF
| RF | Veredicto | Verificación |
|---|---|---|
| RF-1 una dirección visual | cumple | Fondo `#0a1020`, bordes de 1 px, radios 14, 12, 22 y 28, botones planos, inicial sobre superficie neutra en lugar de iconos 3D, cabecera con jerarquía y ficha repartida: ninguno de los seis rasgos anticuados queda en portada, mapa ni ficha a los tres anchos. `color-scheme: dark` en `<html>` (lo fija `indexHtml.test`) y `select`, fecha, casilla, área de texto y barras de desplazamiento salen oscuros. La foto de la piscina de la portada se lee como azulejos azules (véase «Hallazgos») |
| RF-2 cabecera | cumple | A 375: marca 145 × 44, «Entrar» 73 × 44 (secundario, borde de 1 px) y «Registrarse» 116 × 44 (primario ámbar). Con el texto ampliado, la comparación con `dev` halló una regresión con sesión (la rama desbordaba desde el 150 %); corregida en `25d049e` (el nombre cede ancho y se recorta). Tras la corrección, con sesión no desborda del 100 % al 200 %; anónimo desborda desde el 150 % (+30, +94 y +158 px al 150, 175 y 200 %), frente al 125 % de `dev` (+31, +111, +191 y +272 px al 125, 150, 175 y 200 %): límite previo, menor que antes |
| RF-3 ficha | cumple | A 1280 × 800, con foto y descripción normales: rejilla de 643 × 483 más datos, y 145 px de hueco bajo el contenido (tope 186). A 900 × 700, 1920 × 1080, 375 y 667 × 375, con foto vertical, sin foto, título de 100 caracteres y descripción larga, sin desbordes y con el orden de foco intacto. Sin foto a 1280 el hueco es de 201 px y a 1920 × 1080 de 425 px: el RF solo mide la ficha con foto a 1280 |
| RF-4 recogida | cumple | Capturas a 0, 18 y 55 dvh, al final y de vuelta, a 375, 667 × 375 y 1280: a 18 dvh el contenido tiene opacidad 0 y `visibility: hidden`, a 55 dvh la foto es una tarjeta (`inset(0 12px round 28px)`); al volver arriba se deshace. Lo desvanecido sale de la tabulación (Mayús+Tab salta de «¿Qué buscas?» a «Registrarse») y del árbol de accesibilidad (el `h1` no aparece desplazado y sí arriba) |
| RF-5 sin movimiento | **con límite** | Con movimiento reducido, a 375 y a 1280: portada recogida (`clip-path: none`, margen de 12 px, radio de 28 px), sin animaciones, imagen del pin y ninguna petición del trozo de three. Sin soporte de `animation-timeline`: **simulado** (`CSS.supports` falso y regla `@supports` quitada por CSSOM), no probado en Firefox |
| RF-6 peso | cumple | Véase «Pesos» |
| RF-7 sin terceros | cumple | Hosts únicos de las peticiones: solo el propio origen; en el mapa, los de OpenFreeMap que ya existían. `dist/` no contiene `fonts.googleapis`, `gstatic` ni CDN; los demás `http` son espacios de nombres, textos de librerías, atribuciones del mapa y créditos |
| RF-8 contraste, foco, teclado, 44 px | **con límite** | Véase «Contrastes». Controles ≥ 44 px en todo lo medido, foco visible en cabecera, buscador, chips, pausa, tarjetas, ficha y círculos de plegado (siete capturas), y recorrido de teclado completo del buscador, el mapa y la ficha (Enter abre, Escape cierra y el foco vuelve a la tarjeta). Límites: el titular baja de 4,5:1 mientras se desvanece; el contorno del botón de pausa contra la foto no llega a 3:1 (lo delimita su relleno); la línea de los círculos del mapa llega justo a 3:1 contra su relleno |
| RF-9 pin | cumple | La imagen a 375 y el 3D a 1280 tienen esfera, cono y tres anillos, sin círculo oscuro y con los mismos colores. Comparación visual, no de píxeles |
| RF-10 3D | **con límite** | A 1280 con puntero fino y sin movimiento reducido, el trozo `pinScene` se pide tras pintar y el pin pasa a 3D; a 375 y con movimiento reducido no se pide. Sin WebGL2, con el trozo inaccesible y con el contexto perdido: queda la imagen, sin botón y sin errores propios en consola (el 404 y el aviso «Context Lost» son del navegador y de three). **Límite:** el giro no se aprecia: esfera y cono son un sólido de revolución y la diferencia entre dos fotogramas con el puntero a izquierda y a derecha en la esfera es nula (0,26 sobre 765); lo único que se mueve a la vista es el latido de los anillos |
| RF-11 pausa y visibilidad | cumple | Botón de 185 × 44 con nombre «Pausar la animación» y `aria-pressed`; llamadas de dibujo por segundo: en marcha 720, tras pausar 0, desvanecido (desde 144 px de desplazamiento) 0, con la pestaña oculta simulada 0, y al volver 720. Pausa solo en memoria: sin cambios en `localStorage`, `sessionStorage` ni cookies, y tras recargar vuelve a no pausado |

## Pesos (RF-6, gzip -9 por fichero del build)
| Pieza | Medida | Línea base | Tope | Resultado |
|---|---|---|---|---|
| JavaScript principal | 418 075 B | 417 979 B | 459 776 B (+10 %) | cumple (+96 B) |
| CSS | 19 206 B | 18 413 B | 23 016 B (+25 %) | cumple (+793 B) |
| Fuentes (Unbounded y Manrope, solo latin) | 75 428 B | — | 100 000 B | cumple |
| Trozo diferido de three | 130 083 B | — | 140 000 B | cumple |
| Trabajador del mapa | 142 740 B | 143 267 B | no cambia | cumple (el nombre y el contenido no cambian; la diferencia con la línea base es de la medida y existe también sin esta spec) |

Ruta móvil a 375 × 667 (documento aparte del JS y el CSS): fotos, fuentes e icono, 259 524 B; la mayor es `pool.webp`, de 124 942 B, para una miniatura de unos 140 px. Con 3D a 1280 el total baja 965 276 B. El trozo de three no conserva el comentario de licencia (Vite descarta por defecto los comentarios legales al minimizar); la licencia MIT consta en `docs/architecture.md`, y conservarla en el build (`build.license` o una página de avisos) queda como decisión del responsable.

## Red (RF-5, RF-7, RF-10)
- 375 × 667 móvil táctil, con y sin movimiento reducido: documento, JS, CSS, `kayak-960`, `pool`, `pin`, las dos fuentes, la sesión y el icono; no se pide `pinScene`, ni `kayak-1600`, ni las fotos del collage. Tampoco `sports-area`, que va con `loading="lazy"` y oculta por debajo de 900 px. En una medición de la tarea del 3D, con la emulación móvil activada, el navegador sí llegó a pedir `kayak-1600` y `sports-area`; no se repitió en la de validación, hecha con la ventana ya a 375, y la causa no se averiguó (con el servidor de desarrollo ocurre porque el ancho vale 981 un instante al arrancar el documento).
- 1280 × 800 con puntero fino: `kayak-1600`, `pool`, `pin`, `sports-area`, fuentes y, al final, `pinScene`.
- 1280 × 800 con movimiento reducido: sin `pinScene` y sin el botón de pausa.

## Rendimiento con CPU 4× (375 × 667 móvil táctil, build)
| Fase | Con efecto | Con movimiento reducido |
|---|---|---|
| Carga | 1 tarea larga de 123 ms | 2 de 81 y 55 ms |
| Recogida (80 pasos de 50 ms) | 0 tareas largas, fotograma máximo 11,3 ms | 0, 11,2 ms |
| Ir a `/map` | 54, 83, 120 y 97 ms | 51, 71, 138, 85 y 72 ms |
| Abrir una ficha | 59 ms | 62 ms |

Con 4× a 1280 × 800 y el 3D en marcha: la carga tiene cinco tareas largas (190, 75, 59, 53 y 170 ms; la última, el arranque del 3D) y el recorrido de recogida ninguna. Las tareas de carga y del mapa se repiten con movimiento reducido, así que no son del efecto. Límite: el navegador del MCP va a unos 90 Hz y el desplazamiento por `scrollTop` no mide el coste de composición de un móvil real.

## Contrastes (sobre píxeles de captura)
| Pareja | Medida | Umbral |
|---|---|---|
| Titular arriba, peor píxel por línea, 375 | 11,25 y 11,97 | 4,5 |
| Titular arriba, peor píxel por línea, 1280 | 11,68 y 12,69 | 4,5 |
| Titular durante el desvanecido (opacidad 0,5) | 2,70 y 2,88 a 375; 2,79 y 3,18 a 1280 | 4,5 |
| Botón de pausa, texto sobre su fondo | 9,84 | 4,5 |
| Pausa, borde contra el interior / contra la foto | 2,95 / 1,68 mínimo (mediana 3,14 / 2,47) | 3 |
| Círculos del mapa, línea `#9a4505` contra el mapa de fuera / contra su relleno | 3,84 / 3,00 mínimo (mediana 5,84 / 4,29) | 3 |
| Título y cabecera de tarjeta sobre el cristal, con mapa blanco debajo | 11,77 | 4,5 |
| Categoría, precio ámbar sobre el cristal | 6,35 y 7,49 | 4,5 |
| Ficha: título / precio ámbar / secundario | 16,95 / 9,85 / 8,35 | 4,5 |
| «Contactar» sobre ámbar | 10,56 | 4,5 |
| Foco ámbar sobre página, superficie y cristal | 10,79 / 9,85 / 7,49 | 3 |
| Foco de la pausa sobre la foto (anillo blanco con halo) | 18,96 y 15,60 | 3 |
| Foco de los círculos de plegado sobre blanco, cristal y mapa claro | 3,74 / 3,51 / 3,21 | 3 |

El titular baja de 4,5:1 por debajo de una opacidad de 0,69 a 375 y 0,67 a 1280, es decir, a partir de unos 37 y 46 px de desplazamiento (unos 6 dvh); a 18 dvh ya es invisible. El modelo `opacidad × texto + (1 − opacidad) × fondo` se validó contra una captura real a opacidad 0,5 (error de hasta 1,3 niveles por canal). La spec no fija umbral durante la transición.

## Casos límite de la spec
| Caso | Resultado |
|---|---|
| Recarga y navegación atrás con la portada desplazada | El contenedor no restaura el desplazamiento: vuelve a 0 con la portada completa, `visibility` visible y el foco en el contenedor de avisos, fuera de lo desvanecido. Atrás desde «Ver el mapa» deja la portada en 0 y el 3D reactivado |
| Foto rota o ausente | Forzada en el DOM (tarjetas y ficha, a 375 y 1280): sale la superficie con la inicial y ningún icono roto; el carrusel pasa a su estado de fallo con «Foto 1 de 4 no disponible». Una categoría desconocida (forzada con `category_slug: "__proto__"`) deja la superficie neutra sin letra. Tests: `categoryInitial`, `CategoryInitial` e `imageVisibility` |
| Portada con la foto lenta o rota | Con las fotos ocultas el titular se lee igual sobre la superficie neutra (13,0:1) |
| Título de 100 caracteres, descripción larga y precio largo | Ficha a 900 y 1920 y a 375: sin desbordes, título partido; precio `9999999999.99 €` sin desborde a 375. **No medido** en la tarjeta del panel a 375 |
| Foto vertical en la ficha | Se dibuja sin deformar, con la superficie neutra a los lados |
| Una sola foto en la ficha | No medido por separado |
| Fuente que no llega, conexión lenta | No medido; las fuentes tienen `font-display: swap` en `styles/fonts.css` |
| Escribir en el buscador y pulsar «Buscar» desde que se pinta | El buscador y el botón son los de siempre, fuera de la capa que se desvanece; solo se midieron las tareas largas (tabla anterior), no el tiempo hasta poder escribir |

## Pantallas heredadas (con sesión, a 375 y a 1280)
Bandeja, campana con y sin avisos, conversación, menú de cuenta, perfil con y sin bienes (`OwnAssetCard`), entrada, registro, legal, privacidad y 404: sin desborde horizontal, 0 controles de menos de 44 px, 0 parejas de texto por debajo de 4,5:1 (mínimo 6,88, en la fila seleccionada), foco ámbar de 2 px visible (8,12 a 10,79:1) y ningún color del tema anterior. A 1280, entrada y registro conservan el mosaico de fotos tras la tarjeta. La consola está vacía en todas.

## Consola
Sin mensajes nuevos en portada, mapa, ficha ni pantallas heredadas. Valen como existentes los avisos de MapLibre `highway-shield` y los de Vite y React DevTools. Con fallos forzados del 3D: el 404 del trozo que escribe el navegador y, al forzar la pérdida del contexto, el aviso «THREE.WebGLRenderer: Context Lost.» de la propia librería.

## Tests existentes editados o borrados
Los de iconos de categoría (cuatro ficheros) y las aserciones de clase, tamaño o fichero que un RF cambia, tal como permite «Sin cambio de comportamiento»: `bg-white` y `sizes` en `PhotoCarousel.test`, el collage en `HomePage.test`, los radios de `ResultsPanel.test` y la cadena miniatura → categoría de `AssetCard.test`. Además, una edición que la spec no prevé: `HomePage.test` busca ahora el primer `<div>` y no un `<div>` al principio del marcado, porque React antepone un `<link rel="preload">` por cada imagen no diferida al renderizar en servidor; la aserción de clases no cambia.

## Hallazgos y límites que se aceptan
1. **El giro del pin no se ve** (RF-10). Es una propiedad de la escena aprobada en la maqueta (sólido de revolución con material uniforme); el código gira la escena y sigue al puntero. A la vista, el 3D es la imagen con los anillos latiendo.
2. **Titular con contraste bajo mientras se desvanece** (RF-8): es el propio efecto; el texto está a opacidad 0 a 18 dvh.
3. **Cabecera anónima con el texto al 150 % o más**: «Registrarse» queda fuera de la ventana a 375 px. Ya ocurría en `dev` desde el 125 %, y con esta rama empieza más tarde.
4. **Cabecera a 320 px**: desborda (362 frente a 320; en `dev`, 343); la spec exige 375 px.
5. **Foto de la piscina de la portada**: es la foto vacía de azulejos del repositorio y a 375, 667 y 1280 no se reconoce una piscina; la maqueta usaba otra imagen que no está en el repositorio. Cambiar la foto es una línea en `HomeCover.tsx`.
6. **`pool.webp` en la ruta móvil**: 125 kB para una miniatura de unos 140 px, la pieza más pesada de esa ruta. Entra dentro de los topes.
7. **Ficha sin foto**: hueco de 201 px a 1280 y de 425 px a 1920 × 1080 (el RF solo mide la ficha con foto a 1280).
8. **Botón de pausa**: el contorno contra la foto clara queda por debajo de 3:1; lo delimita su relleno, que da unos 5:1.
9. **Círculos del mapa**: la línea llega a 3,00:1 contra su relleno en el borde de un círculo aislado y no se distingue donde se apilan varios.
10. **Mapa a 667 × 375**: la barra de filtros ocupa unos 215 de 375 px y deja unos 160 px de mapa; el panel va plegado. A 1280 la barra deja el campo y los chips en dos filas, con una barra de desplazamiento horizontal nativa gruesa bajo los chips. Es anterior a esta spec.
11. **Portada a 667 × 375**: la foto de la piscina y el pin a 120 px se reajustaron en T6; a 900 × 450 la segunda foto pisa parte del titular.
12. **Firefox y navegadores sin `animation-timeline`**: solo simulado (según la compatibilidad publicada, Firefox lo admite desde la 159: no se ha probado en él). Sin probar: contraste forzado, transparencia reducida, pestaña realmente en segundo plano y desplegable abierto de un `select`.
13. **`@types/three` no se añade** (no está aprobada): `landing/pin/three.d.ts` declara solo lo usado y puede desviarse de la API real.
14. **`check-pins.sh` no comprueba npm**: las versiones exactas de three y las fuentes se sostienen con `save-exact`, `ignore-scripts` y `npm ci`; `npm audit --omit=dev` da 0 vulnerabilidades.
15. **La identificación de la foto del kayak con la de `assets/landing`** (misma fotografía, recorte cuadrado) es una comparación aproximada de imagen (diferencia media de 0,56 sobre 255 a 64 × 64), no de píxeles.
16. **Sin portar de la maqueta**: el párrafo bajo el titular, el mapa pequeño y «Más bienes cerca» (texto o funciones nuevas); la segunda foto con giro es `sports-area` y no la bicicleta eléctrica de la maqueta, que no está en el repositorio.
17. **Fuera de la spec** (D6 y D7): el mensaje del registro cerrado y las bandas blancas de las fotos verticales.

## Revisión de `/sdd-validate` (una pasada, tres revisores)
- **Calidad, seguridad y documentación: sin bloqueos.** Se reprodujeron vitest (100 ficheros y 3 222 pruebas), `tsc -b`, eslint y los pesos; el lock de npm (versiones exactas, integridad, sin scripts de instalación y `npm audit --omit=dev` con 0 vulnerabilidades); la ausencia de terceros, `eval`, almacenamiento y peticiones en el 3D; y el uso de la API de three, Vite, Tailwind y CSS según su documentación.
- **Arreglado con commit** (redacción y cobertura): la explicación de la licencia de three, la lista de carpetas de `architecture.md`, el supuesto de Firefox del plan, un comentario de `HomePage.test`, un comentario de `usePin3d` y dos pruebas nuevas (`CategoryInitial` decorativa y `imageVisibility`), cada una con su mutación.
- **Regresión hallada y corregida durante la validación:** con texto ampliado y sesión, la cabecera desbordaba desde el 150 % y `dev` no (`25d049e`).
- **Para el responsable:** si el RF-10 («gira despacio») se acepta con el giro invisible; conservar o no la licencia de three en el build; el contorno del botón de pausa y la línea de los círculos del mapa en el límite de 3:1; la foto de la piscina; quitar la aserción de clase añadida en `TopBar.test` (el nombre visible a 375 ya está medido en el navegador).

## Veredicto
La spec se cumple, con los límites descritos en RF-5, RF-8 y RF-10, y queda en curso para la decisión del responsable. Sin defectos que bloqueen: la única regresión medida está corregida y los tres revisores no encuentran bloqueos.
