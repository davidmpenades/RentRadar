# Validación — 035-visual-redesign
Rama: `feature/035-visual-redesign` · Estado de la spec: **implementada** · Medido el 21-12-2026 sobre el build de producción (`vite preview`) servido con el proxy de `/api`, salvo donde se indica otra cosa.

Veredictos: **cumple**, **con límite** (parte no medible o medida que el RF no cubre, descrita) y **defecto** (la medida muestra algo que el RF no admite).

## Entorno
| Elemento | Estado |
|---|---|
| Línea base (18-12-2026) | Backend 6 180 pasadas y 59 omitidas; vitest 96 ficheros y 3 317 pruebas; JS 417 979 B, CSS 18 413 B y trabajador del mapa 143 267 B (gzip -9 por fichero del build) |
| Al terminar | vitest 101 ficheros y 3 213 pruebas en verde. Desglose desde las 3 317 de la línea base: −150 de los cuatro ficheros de iconos de categoría, +57 nuevas (fonts 5, coverAssets 4, topBarHeight 1, pinDecision 5, pinState 17, categoryInitial 20, CategoryInitial.render 2, PinPauseButton.render 2 e imageVisibility 1) y −11 en ficheros que siguen (4 de iconos dentro de AssetDetailView y AssetCard; y de clase, tamaño o valor: 2 de radios de ResultsPanel, 2 del collage de HomePage, 1 de la clase del nombre de TopBar y 2 de valores de capas del favicon). `tsc -b`, eslint y `npm run build` en verde tras borrar `dist` y los `tsbuildinfo`. Sin cambios en `backend/` ni en `deploy/` respecto a `dev` (`git diff dev --stat -- backend deploy` vacío): el backend no se vuelve a ejecutar |
| Navegador | Chrome con el MCP de DevTools a 375 × 667 (móvil táctil), 1280 × 800 y 667 × 375, y a 900 × 450, 900 × 700 y 1920 × 1080 en la ficha. Más de 90 capturas de validación fuera del repositorio |
| Cuentas de prueba | Sesiones de `t30-a` y `t30-b` (@example.com) en la base de desarrollo, creadas con la orden expresa del responsable para esta validación (no se crearon cuentas ni bienes nuevos) y borradas al cerrar; un único mensaje «prueba de validación» de `t30-b` a `t30-a` en una conversación ya existente |

## Cómo se midió
- **Peso:** `npm run build` y `gzip -9` por fichero de `dist/assets`.
- **Red:** lista de peticiones del navegador sobre el build, a 375 × 667 con y sin movimiento reducido y a 1280 × 800 con puntero fino.
- **CPU 4×:** `longtask` desde el inicio del documento y fotograma máximo por `requestAnimationFrame`, en 375 × 667 móvil táctil.
- **Contraste:** sobre píxeles de captura (el texto se oculta con `color: transparent` y se mide el píxel más claro de la caja de cada línea), no sobre el color calculado, salvo donde se indica.
- **Pausa:** ratón real, teclado y estado de las animaciones (`getAnimations`) con el MCP; la pestaña oculta se simula con `visibilityState` y el evento.
- **Regresión de la cabecera:** comparada contra `dev` con un build de la rama base en un worktree temporal, ya retirado.
- **Mutaciones:** cada una sobre copia, con `sha256` antes y después y restauración; constan en el informe de cada tarea.

## Resumen por RF
| RF | Veredicto | Verificación |
|---|---|---|
| RF-1 una dirección visual | cumple | Fondo `#0a1020`, bordes de 1 px, radios 14, 12, 22 y 28, botones planos, inicial sobre superficie neutra en lugar de iconos 3D, cabecera con jerarquía y ficha repartida: ninguno de los seis rasgos anticuados queda en portada, mapa ni ficha a los tres anchos. `color-scheme: dark` en `<html>` (lo fija `indexHtml.test`) y `select`, fecha, casilla, área de texto y barras de desplazamiento salen oscuros. La portada lleva ahora la barbacoa y el puerto deportivo en lugar de la pista de tenis y la piscina de azulejos |
| RF-2 cabecera | cumple | A 375: marca 145 × 44, «Entrar» 73 × 44 (secundario, borde de 1 px) y «Registrarse» 116 × 44 (primario ámbar). Con el texto ampliado, la comparación con `dev` halló una regresión con sesión (la rama desbordaba desde el 150 %); corregida en `25d049e` (el nombre cede ancho y se recorta). Tras la corrección, con sesión no desborda del 100 % al 200 %; anónimo desborda desde el 150 % (+30, +94 y +158 px al 150, 175 y 200 %), frente al 125 % de `dev` (+31, +111, +191 y +272 px al 125, 150, 175 y 200 %): límite previo, menor que antes |
| RF-3 ficha | cumple | A 1280 × 800, con foto y descripción normales: rejilla de 643 × 483 más datos, y 145 px de hueco bajo el contenido (tope 186). A 900 × 700, 1920 × 1080, 375 y 667 × 375, con foto vertical, sin foto, título de 100 caracteres y descripción larga, sin desbordes y con el orden de foco intacto. Sin foto a 1280 el hueco es de 201 px y a 1920 × 1080 de 425 px: el RF solo mide la ficha con foto a 1280 |
| RF-4 recogida | cumple | Capturas a 0, 18 y 55 dvh, al final y de vuelta, a 375, 667 × 375 y 1280: a 18 dvh el contenido tiene opacidad 0 y `visibility: hidden`, a 55 dvh la foto es una tarjeta (`inset(0 12px round 28px)`); al volver arriba se deshace. Lo desvanecido sale de la tabulación (Mayús+Tab salta de «¿Qué buscas?» a «Registrarse») y del árbol de accesibilidad (el `h1` no aparece desplazado y sí arriba). El subtítulo «Mira qué se alquila a pocos kilómetros de ti.» va dentro de lo que se desvanece y aparece en el árbol de accesibilidad con la portada arriba; a 667 × 375 se ajustó (relleno, titular de `9vh` como máximo y subtítulo en una línea) porque el escenario mide 247 px y se cortaba |
| RF-5 sin movimiento | **con límite** | Con movimiento reducido, a 375 y a 1280: portada recogida (`clip-path: none`, margen de 12 px, radio de 28 px), sin animaciones (0 animaciones en el bloque del pin), pin quieto, tres anillos visibles (opacidades 0,8, 0,6 y 0,4) y sin botón de pausa. Sin soporte de `animation-timeline`: **simulado** (`CSS.supports` falso y regla `@supports` quitada por CSSOM), no probado en Firefox; la flotación y las ondas van dentro de ese mismo `@supports` |
| RF-6 peso | cumple | Véase «Pesos» |
| RF-7 sin terceros | cumple | Hosts únicos de las peticiones: solo el propio origen; en el mapa, los de OpenFreeMap que ya existían. `dist/` no contiene `fonts.googleapis`, `gstatic` ni CDN; los demás `http` son espacios de nombres, textos de librerías, atribuciones del mapa y créditos |
| RF-8 contraste, foco, teclado, 44 px | **con límite** | Véase «Contrastes». Controles ≥ 44 px en todo lo medido, foco visible en cabecera, buscador, chips, pausa, tarjetas, ficha y círculos de plegado (siete capturas), y recorrido de teclado completo del buscador, el mapa y la ficha (Enter abre, Escape cierra y el foco vuelve a la tarjeta). Límites: el titular baja de 4,5:1 mientras se desvanece; el contorno del botón de pausa contra la foto no llega a 3:1 (lo delimita su relleno); la línea de los círculos del mapa llega justo a 3:1 contra su relleno |
| RF-9 pin | cumple | El pin es una sola imagen (renderizada una vez, sin círculo oscuro) y los tres anillos son elipses CSS, iguales a todos los anchos y con o sin movimiento reducido |
| RF-10 pin flotante y ondas | cumple (a falta de la vista del responsable) | El pin sube y baja con un ciclo de 2,4 s (10 px a 1280 y 6 a 375) y las ondas nacen cuando llega abajo. A 1280 con puntero fino y sin movimiento reducido las cinco animaciones (pin y cuatro ondas) son infinitas y el botón existe; a 375 táctil, tras dos ciclos (4,8 s), ninguna sigue en marcha, el pin queda sin transformación y las ondas en reposo, sin botón. Con movimiento reducido, quieto desde el principio. Ninguna carga pide un trozo de JavaScript del pin. Medidas en «Sin three» |
| RF-11 pausa y visibilidad | cumple | Botón de icono de 44 × 44 (pausa y reproducir) cuyo nombre cambia entre «Pausar la animación» y «Reanudar la animación», sin `aria-pressed`; anillo de foco solo con teclado (véase «Botón de pausa de icono»). Al pausar o desplazar el pin fuera de la pantalla se detienen el pin y las cuatro ondas (`animation-play-state: paused`, tiempo detenido y dos capturas separadas 1 s idénticas); al volver, siguen. Pausa solo en memoria: sin cambios en `localStorage`, `sessionStorage` ni cookies, y tras recargar vuelve a no pausado. Pausa con ratón y con teclado en «Sin three» |

## Pesos (RF-6, gzip -9 por fichero del build)
| Pieza | Medida | Línea base | Tope | Resultado |
|---|---|---|---|---|
| JavaScript principal | 416 872 B | 417 979 B | 459 776 B (+10 %) | cumple (−1 107 B) |
| CSS | 19 540 B | 18 413 B | 23 016 B (+25 %) | cumple (+1 127 B) |
| Fuentes (Unbounded y Manrope, solo latin) | 75 428 B | — | 100 000 B | cumple |
| Trabajador del mapa | 142 740 B | 143 267 B | no cambia | cumple (el nombre y el contenido no cambian; la diferencia con la línea base es de la medida y existe también sin esta spec) |

Ruta móvil a 375 × 667 (documento aparte del JS y el CSS): fotos, fuentes e icono, 168 793 B (`kayak-960` 45 526, barbacoa 43 970, pin 3 446, fuentes 75 428 e icono 423); antes eran 259 524 B, con la piscina de 124 942 B para una miniatura de unos 140 px. El puerto (63 042 B) solo se pide desde 900 px. Con la ruta ancha no se suma ningún trozo: `dist/assets` solo tiene el JavaScript principal y el trabajador del mapa. Vite descarta por defecto los comentarios legales al minimizar; los avisos de licencia de lo empaquetado constan en `third-party-licenses.md` (10 549 B), en la raíz de `dist`.

## Red (RF-5, RF-7, RF-10)
- 375 × 667 móvil táctil, con y sin movimiento reducido: documento, JS, CSS, `kayak-960`, barbacoa, `pin`, las dos fuentes, la sesión y el icono; no se pide ningún trozo del pin, ni `kayak-1600`, ni el puerto, ni las fotos del collage. La segunda foto de la portada era un `<img loading="lazy">` oculto y Chrome lo pedía igualmente (se vio con la foto de tenis en una medición y con el puerto en otra, aun sin emulación móvil); ahora es un fondo CSS del elemento oculto y a 375 no se descarga.
- 1280 × 800 con puntero fino: documento, JS, CSS, `kayak-1600`, barbacoa, `pin`, puerto, fuentes y la sesión; ningún otro JavaScript.
- 1280 × 800 con movimiento reducido: el mismo JavaScript y sin el botón de pausa.

## Rendimiento con CPU 4× (375 × 667 móvil táctil, build)
| Fase | Con efecto | Con movimiento reducido |
|---|---|---|
| Carga | 1 tarea larga de 123 ms | 2 de 81 y 55 ms |
| Recogida (80 pasos de 50 ms) | 0 tareas largas, fotograma máximo 11,3 ms | 0, 11,2 ms |
| Ir a `/map` | 54, 83, 120 y 97 ms | 51, 71, 138, 85 y 72 ms |
| Abrir una ficha | 59 ms | 62 ms |

Con 4× a 1280 × 800 (medida con el 3D, antes de quitarlo): la carga tiene cinco tareas largas (190, 75, 59, 53 y 170 ms) y el recorrido de recogida ninguna. Las tareas de carga y del mapa se repiten con movimiento reducido, así que no son del efecto. Límite: el navegador del MCP va a unos 90 Hz y el desplazamiento por `scrollTop` no mide el coste de composición de un móvil real.

## Contrastes (sobre píxeles de captura)
| Pareja | Medida | Umbral |
|---|---|---|
| Titular arriba, peor píxel por línea, 375 | 11,29 y 11,37 | 4,5 |
| Titular arriba, peor píxel por línea, 667 × 375 / 900 × 450 | 11,39 y 11,97 / 11,49 y 12,27 | 4,5 |
| Titular arriba, peor píxel por línea, 1280 | 6,09 y 12,17 (la primera línea roza el cielo claro de la foto) | 4,5 |
| Subtítulo (`#f1f4ff`), peor píxel por línea, 375 | 12,44 y 12,23 | 4,5 |
| Subtítulo, peor píxel por línea, 667 × 375 / 900 × 450 / 1280 | 11,56 / 11,42 / 12,81 y 12,73 | 4,5 |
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
| Recarga y navegación atrás con la portada desplazada | El contenedor no restaura el desplazamiento: vuelve a 0 con la portada completa, `visibility` visible y el foco en el contenedor de avisos, fuera de lo desvanecido. Atrás desde «Ver el mapa» deja la portada en 0 y el movimiento sin fin reactivado |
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
Sin mensajes nuevos en portada, mapa, ficha ni pantallas heredadas. Valen como existentes los avisos de MapLibre `highway-shield` y los de Vite y React DevTools.

## Tests existentes editados o borrados
Los de iconos de categoría (cuatro ficheros, 150 pruebas, más 4 de `AssetDetailView.test` y `AssetCard.test`) y las aserciones de clase, tamaño o fichero que un RF cambia, tal como permite «Sin cambio de comportamiento»: `bg-white` en `PhotoCarousel.test` (la aserción de `sizes` se conserva, porque el atributo sigue existiendo), el collage en `HomePage.test` (dos pruebas; que el collage de la entrada y del registro está oculto a la tecnología de apoyo y fuera del formulario ya lo comprueban `LoginForm.test` y `RegistrationForm.test`), los radios de `ResultsPanel.test`, la marca de 36 px de `TopBar.test`, dos aserciones de `indexHtml.test`, dos pruebas de valores de capas del favicon en `icon.test` (reescrito para comprobar contraste y que la silueta usa el color de acento) y la clase que reservaba el nombre al lector de pantalla en `TopBar.test`; el nombre visible a 375 se mide en el navegador. Además, una edición que la spec no prevé: `HomePage.test` busca ahora el primer `<div>` y no un `<div>` al principio del marcado, porque React antepone un `<link rel="preload">` por cada imagen no diferida al renderizar en servidor; la aserción de clases no cambia.

## Ronda de correcciones antes del PR
- **Pin** (medidas que llevaron a quitar el 3D): sin giro, sin inclinación y sin puntero; flotaba con un ciclo de 2,4 s y el 3D desplazaba el pin 11 px frente a 10 del CSS a 1280. Comparación del 3D contra la imagen con CSS a 1280 en la misma fase, sobre la región del pin (suma RGB de 0 a 765): abajo 1,28 de media (3,45 sobre píxeles ámbar; 0,09 % con diferencia mayor de 60), mitad 1,50 (4,06; 0,30 %) y arriba 1,91 (5,76; 0,49 %). Por eso el responsable decidió quitar three (130 kB diferidos), ver «Sin three».
- **Pausa a 1280** (con el 3D): clic de ratón real, cuatro animaciones en `paused`, `currentTime` idéntico 800 ms después y dos capturas idénticas; Espacio reanuda y Intro pausa. Se repitió sin three en «Sin three».
- **Movimiento reducido** (375 y 1280): 0 animaciones, sin botón de pausa, tres anillos visibles y pin quieto.
- **375 con CPU 4×**: la imagen anima 4,8 s y queda en reposo; ver «Sin three».
- **Fotos**: barbacoa en la primera y puerto en la segunda. La segunda es un fondo CSS del elemento oculto por debajo de 900 px, porque como `<img loading="lazy">` oculta Chrome la pedía a 375 aun así; ahora no se descarga. Capturas antes y después a 375 × 667, 667 × 375 y 1280 × 800 con movimiento reducido en las dos series.
- **Subtítulo**: «Mira qué se alquila a pocos kilómetros de ti.» a 667 × 375 se cortaba; se ajustaron relleno, titular y márgenes y cabe en una línea. Contrastes en su tabla.
- **Licencias**: `build.license` de Vite genera `third-party-licenses.md` en la raíz de `dist`, sin carpeta con punto. La configuración del proxy sirve cualquier fichero de `dist` con `try_files`, de modo que se serviría en `/third-party-licenses.md`; el proxy no se ha tocado.
- **Favicon**: pin ámbar con anillo oscuro; la prueba de `icon.test` lee `--color-accent` de la hoja de estilos.
- **Mutaciones** (cada una con restauración del fichero y comprobación de su suma): `pinDecision` (`wide && finePointer` → `wide && !finePointer`), `pinFloat` (ya borrado con el 3D), favicon (relleno de silueta y de disco) y `sizes` de `PhotoCarousel` (tercer tramo `2rem` → `3rem`).
- **Foco**: la regla global es `:focus-visible { outline: 2px solid var(--color-accent) }`, igual que en `dev`. Con solo ratón, ni el logo ni nada recibe el anillo; con Tab sí. No hace falta cambiar nada.
- **Recuento**: 3 317 → 3 223, desglose en «Entorno». Aquí hubo un hallazgo previo: `npm run build` fallaba en la rama desde un fichero de pruebas cuyo nombre solo difería en mayúsculas de otro (TS1149); se renombró a `CategoryInitial.render.test.ts`.

## Sin three
Decisión del responsable: con 3D e imagen a la misma fase la diferencia media es de 1,3 a 1,9 sobre 765, así que el 3D se quita y la imagen con CSS es la única versión.
- **Qué cambia:** fuera `three` (package.json y lock; el lock solo pierde las entradas de three), la escena, sus tipos, la página de render y el `import()`. El movimiento del pin no termina con pantalla ancha (≥ 900 px), puntero fino, sin movimiento reducido y efecto de recogida; con el botón de pausa. En los demás casos, dos ciclos (4,8 s), reposo y sin botón. Sin ahorro de datos como señal: ya no hay descarga que evitar.
- **Compilación desde cero:** borrados `dist` y los `tsbuildinfo`; `tsc -b`, eslint, vitest (3 211) y build en verde. En `dist` no hay trozo del pin (solo `index` y el trabajador del mapa) y no queda la librería: las dos apariciones de la palabra «three» son del texto inglés de dos mensajes de MapLibre («either three or four numeric values»). `node_modules` ya no tiene la carpeta.
- **Licencias que conserva `build.license`:** maplibre-gl 6.14.0 (BSD-3-Clause), react-dom 19.3.1, react 19.3.1, scheduler 0.28.0 y zod 4.6.7 (MIT).
- **Pesos** (`gzip -9` por fichero): JS principal 416 838 B (antes 418 188), CSS 19 555 B, fuentes 75 436 B, trabajador del mapa 142 740 B; no hay trozo diferido. Aviso de licencias, 10 549 B.
- **Red:** a 375 × 667 táctil (con y sin movimiento reducido) y a 1280 × 800 (con y sin movimiento reducido) solo se pide `index-*.js`; ningún trozo del pin. Consola sin mensajes a 1280.
- **Movimiento a 1280 con ratón:** a los 6,5 s, cinco animaciones (pin y cuatro ondas) en marcha, todas infinitas; botón de 185 × 44 con `aria-pressed="false"`. Desplazamiento de arriba a abajo: 347,9 → 337,7 px (10,2 px). Capturas de abajo, arriba y de las ondas a 600 y 1 800 ms en el ciclo.
- **Pausa a 1280:** clic de ratón real en el botón → `aria-pressed="true"`, clase de pausa, las cinco animaciones en `paused` con el mismo `currentTime` un segundo después (nota: justo tras el clic el navegador tardó un fotograma en aplicar la pausa y lo leído seguía avanzando; a partir del fotograma siguiente, estable) y dos capturas separadas 1 s con diferencia máxima 0. Con teclado: Espacio reanuda (cinco `running`) e Intro pausa (`currentTime` idéntico 800 ms después); `:focus-visible` verdadero con contorno de 3 px blanco. Al desplazar el contenedor 700 px las cinco pasan a `paused` y al volver a `running`.
- **375 × 667 táctil:** cinco animaciones de dos iteraciones, 6,2 px de recorrido, 0 en marcha a los 6 s, pin sin transformación en reposo, ondas con opacidades 0, 0,8, 0,6 y 0,4 (tres anillos), sin botón. Con CPU 4×: tareas largas solo en la carga (166, 71, 53 y 50 ms, todas antes de 0,5 s) y ninguna posterior; nada en marcha a los 6,5 s.
- **Movimiento reducido** (375 y 1280): 0 animaciones, sin botón, pin sin transformación y tres anillos.
- **Mutaciones:** `wide && finePointer` → `wide && !finePointer` en `pinDecision`: fallan 2 de 5 pruebas; restaurado con la suma original. En `pinState`, quitar la condición `endless` del `toggle`: falla «no pausa nada mientras el movimiento no es sin fin»; restaurado.
- **Pruebas que desaparecen con el 3D (12):** `pinFloat.test.ts` entero (4: tres de `pinRise` y la que leía el ciclo del CSS); en `pinDecision.test.ts` 5 (cuatro de `saveDataOf` y la de que el ahorro de datos apaga); en `pinState.test.ts` 3 (pasar a 3D tras el primer fotograma, volver a la imagen si falla la descarga y si se pierde el contexto). `pinDecision` y `pinState` se adaptan al nuevo estado (`endless`, `isMoving`).
- **Capturas** (fuera del repositorio): `fix-sin3d-1280-{marcha,abajo,arriba,onda-600,onda-1800,pausa-raton-a,pausa-raton-b,pausa-teclado-foco,reducido}.png` y `fix-sin3d-375-{abajo,arriba,onda-600,reducido}.png`.

## Botón de pausa de icono
- **Por qué la portada no se movía en el navegador del responsable:** en este equipo `gsettings get org.gnome.desktop.interface enable-animations` da `false` (animaciones del sistema desactivadas) y el navegador por defecto, según `xdg-settings get default-web-browser`, es Chromium. Con las animaciones del sistema apagadas el navegador informa `prefers-reduced-motion: reduce`, y con movimiento reducido el pin queda quieto y no hay botón (RF-5, RF-10): el comportamiento es el correcto y no se cambia nada por esto. Reproducido en el build con `prefers-reduced-motion: reduce` emulado a 1280 × 800: 0 animaciones y sin botón.
- **Cambio** (RF-11, tarea C2): el botón pasa a ser de icono, de 44 × 44, con el icono de la acción siguiente (pausa mientras se mueve, reproducir mientras está pausado) y el nombre en `aria-label` que cambia entre «Pausar la animación» y «Reanudar la animación». Sin `aria-pressed`. El elemento es el mismo en los dos estados, así que el foco no se pierde al pulsarlo.
- **Prueba:** `PinPauseButton.render.test` (2 pruebas: el nombre cambia y no hay `aria-pressed`). Antes de implementar fallaban las dos (el botón tenía el texto fijo y `aria-pressed`); tras implementar pasan.
- **Contraste** (sobre los colores del relleno, ahora opaco): icono `#eef2ff` contra relleno `#0a1020` 16,95:1; con el puntero encima (`#1a2440`) 13,71:1; borde `#7083b8` contra relleno 5,08:1; anillo blanco de foco contra relleno 18,96:1. Todo por encima de 3:1.
- **1280 × 800 con puntero fino:** botón de 44 × 44 con nombre «Pausar la animación», sin `aria-pressed`, siete animaciones en marcha (las cinco del pin y de las ondas, más las dos de la recogida). Clic de ratón: el nombre pasa a «Reanudar la animación», el icono a reproducir, las cinco del pin y las ondas quedan en `paused` con el tiempo estable, el foco sigue en el botón y `:focus-visible` es falso (contorno `none`, sin anillo). Con Shift+Tab y Tab: `:focus-visible` verdadero, contorno de 3 px blanco con halo oscuro. Intro reanuda: nombre «Pausar la animación» y siete animaciones en marcha.
- **375 × 667 táctil:** sin botón; cinco animaciones de dos iteraciones. Consola sin mensajes.
- **Capturas** (fuera del repositorio, comprobadas con `sha256sum`: las cuatro son distintas): `fix-boton-1280-marcha.png`, `fix-boton-1280-pausa.png`, `fix-boton-1280-foco-teclado.png` y `fix-boton-375-sin-boton.png`. A 375 no hay botón (RF-11), por eso no hay captura de pausa ni de foco a ese ancho.

## Capturas de rondas anteriores: qué prueban y qué no
No se han rehecho; se anota lo que cada una puede demostrar.
- `fix-sin3d-375-abajo.png`, `fix-sin3d-375-arriba.png` y `fix-sin3d-375-onda-600.png` son idénticas byte a byte, así que no prueban el movimiento a 375. La prueba es la medida por script (6,2 px de recorrido).
- `fix-sin3d-1280-pausa-raton-a.png`, `fix-sin3d-1280-pausa-raton-b.png` y `fix-sin3d-1280-pausa-teclado-foco.png` son idénticas byte a byte. La pausa con ratón se apoya en `currentTime`, no en esas capturas.
- La carpeta de capturas se perdió y se rehízo desde la carpeta temporal de la sesión; las de la ronda del 3D ya no existen.

## Hallazgos y límites que se aceptan
1. **El 3D se ha quitado** (RF-10): el pin 3D y la imagen con CSS no se distinguían (diferencia media de 1,3 a 1,9 sobre 765). La imagen se renderizó una vez con three y la escena queda en la historia de git; si hay que cambiar el pin, hay que rehacer la imagen.
2. **Titular con contraste bajo mientras se desvanece** (RF-8): es el propio efecto; el texto está a opacidad 0 a 18 dvh.
3. **Cabecera anónima con el texto al 150 % o más**: «Registrarse» queda fuera de la ventana a 375 px. Ya ocurría en `dev` desde el 125 %, y con esta rama empieza más tarde.
4. **Cabecera a 320 px**: desborda (362 frente a 320; en `dev`, 343); la spec exige 375 px.
5. **Fotos de la portada**: la maqueta usaba una bicicleta eléctrica y una piscina con jardín que no constan con autor y licencia en el repositorio; la portada lleva la barbacoa y el puerto deportivo, que sí constan en los créditos de las fotos de demostración.
6. **Ruta móvil**: sin `pool.webp` (125 kB); las fotos, las fuentes y el icono suman 168 801 B. El puerto, de 63 kB, solo se pide desde 900 px.
7. **Ficha sin foto**: hueco de 201 px a 1280 y de 425 px a 1920 × 1080 (el RF solo mide la ficha con foto a 1280).
8. **Botón de pausa**: el contorno contra la foto clara queda por debajo de 3:1; lo delimita su relleno, que da unos 5:1.
9. **Círculos del mapa**: la línea llega a 3,00:1 contra su relleno en el borde de un círculo aislado y no se distingue donde se apilan varios.
10. **Mapa a 667 × 375**: la barra de filtros ocupa unos 215 de 375 px y deja unos 160 px de mapa; el panel va plegado. A 1280 la barra deja el campo y los chips en dos filas, con una barra de desplazamiento horizontal nativa gruesa bajo los chips. Es anterior a esta spec.
11. **Portada a 667 × 375**: el pin a 120 px, el titular de `9vh` como máximo y el subtítulo en una línea se reajustaron; a 900 × 450 la segunda foto (x de 366 a 573, y de 93 a 255) no toca el titular (x hasta 316) ni el subtítulo (empieza en y 336).
12. **Firefox y navegadores sin `animation-timeline`**: solo simulado (según la compatibilidad publicada, Firefox lo admite desde la 159: no se ha probado en él). Sin probar: contraste forzado, transparencia reducida, pestaña realmente en segundo plano y desplegable abierto de un `select`.
13. **`check-pins.sh` no comprueba npm**: las versiones exactas de las fuentes se sostienen con `save-exact`, `ignore-scripts` y `npm ci`; `npm audit --omit=dev` da 0 vulnerabilidades.
14. **La identificación de la foto del kayak con la de `assets/landing`** (misma fotografía, recorte cuadrado) es una comparación aproximada de imagen (diferencia media de 0,56 sobre 255 a 64 × 64), no de píxeles.
15. **Sin portar de la maqueta**: el mapa pequeño de la ficha y «Más bienes cerca» (necesitan lógica nueva), y la bicicleta eléctrica y la piscina con jardín de las fotos (no constan en el repositorio).
16. **Copias de la 034**: `backup.sh` hace solo `pg_dump` en formato personalizado y `restore-check.sh` cuenta filas, no ficheros; el script de comprobación de copias no cuenta fotos.
17. **Movimiento reducido en vivo**: las señales (movimiento reducido, puntero fino, anchura) se leen una vez al montar; cambiarlas con la página abierta no actualiza el movimiento hasta recargar.
18. **Fuera de la spec** (D6 y D7): el mensaje del registro cerrado y las bandas blancas de las fotos verticales.

## Revisión de `/sdd-validate` (una pasada, tres revisores)
- **Calidad, seguridad y documentación: sin bloqueos.** Se reprodujeron vitest (100 ficheros y 3 222 pruebas en aquel momento; tras las correcciones, 101 y 3 223), `tsc -b`, eslint y los pesos; el lock de npm (versiones exactas, integridad, sin scripts de instalación y `npm audit --omit=dev` con 0 vulnerabilidades); la ausencia de terceros, `eval`, almacenamiento y peticiones en el 3D; y el uso de la API de three, Vite, Tailwind y CSS según su documentación.
- **Arreglado con commit** (redacción y cobertura): la explicación de la licencia de las dependencias, la lista de carpetas de `architecture.md`, el supuesto de Firefox del plan, un comentario de `HomePage.test`, un comentario del hook del pin y dos pruebas nuevas (`CategoryInitial` decorativa y `imageVisibility`), cada una con su mutación.
- **Regresión hallada y corregida durante la validación:** con texto ampliado y sesión, la cabecera desbordaba desde el 150 % y `dev` no (`25d049e`).
- **Para el responsable:** el contorno del botón de pausa (su relleno oscuro y opaco es lo que lo delimita contra la foto clara) y la línea de los círculos del mapa en el límite de 3:1.

## Veredicto
La spec se cumple, con los límites descritos en RF-5, RF-8 y RF-10 y en «Hallazgos», y queda implementada. Sin defectos que bloqueen: la única regresión medida está corregida y los tres revisores no encuentran bloqueos.
