# Plan 035 — Rediseño visual
Spec: specs/035-visual-redesign/spec.md (aprobada)

## Resumen
La dirección «Nocturno con recogida» se lleva al React, Tailwind v4 y CSS reales; no se copia el JavaScript plano de la maqueta. Se hace en cinco pasos:
- **Tokens:** se cambian los valores de los tokens de `@theme` sin cambiar sus nombres. Los pocos usos que dejarían de leerse (`bg-white` con tinta clara, `text-white` sobre ámbar) pasan a tokens nuevos.
- **Fuentes:** Unbounded y Manrope se autoalojan y solo se emite el subconjunto latin.
- **Portada:** la foto del kayak a sangre se recoge en una tarjeta con una línea de tiempo de desplazamiento, la del contenedor que desplaza la portada (no el documento).
- **Pin:** una sola WebP (renderizada una vez, sin el «ojo» y sin anillos) que flota con CSS; los anillos son ondas CSS. Sin three ni versión 3D: en pantalla ancha, con puntero fino y sin movimiento reducido el movimiento no termina y tiene botón de pausa; en el resto de casos dura dos ciclos y queda en reposo.
- **Ficha y tarjetas:** la ficha reparte foto y datos desde 900 px. Los iconos 3D de categoría se retiran de toda la interfaz y, sin foto, queda una superficie neutra con la inicial.

No cambian el backend, la API, las rutas, los textos (salvo los de RF-2 y RF-11) ni el orden de foco.

## Maqueta aprobada
Valores de la dirección elegida. Lo que no figura aquí no se porta.

**Paleta**
- Fondo de página y barra: `#0a1020`.
- Superficie (tarjetas, hoja, panel, ficha): `#121a2e`. Fondo de campo: `#0d1426`.
- Superficie neutra (sin foto): `#1d2850`, con la inicial en `#c7d2f5`.
- Texto: `#eef2ff`. Texto secundario: `#a9b4d0`. Texto sobre la foto de portada: `#f1f4ff`.
- Líneas: `#26325a` (separadores) y `#7083b8` (bordes de campos, chips y botón secundario). Fondo al pasar el puntero: `#1a2440`.
- Acento único ámbar: `#ffb547`; al pasar el puntero, `#ffc56b`; texto sobre ámbar, `#1a1203`. El precio va en ámbar.
- Círculos de los bienes en el mapa: `#9a4505`, con relleno de opacidad 0,2 y línea de 2 px.
- Velo detrás del titular de portada: degradado horizontal de `rgb(8 13 28 / 0.84)` (hasta el 82 %) a transparente, con máscara vertical que se funde entre el 0–18 % y el 84–100 %. Desborda el bloque de texto 56 px por arriba, 120 a la derecha, 60 por abajo y 140 a la izquierda.

**Fuentes**
- Titulares, marca y precio grande: Unbounded Variable (pesos 200–900).
- Texto: Manrope Variable (pesos 200–800); el cuerpo va a 500.
- Solo el subconjunto latin, con `font-display: swap`.
- Titular de portada: `clamp(2rem, 1.2rem + 4.2vw, 4.5rem)`, peso 700, interlineado 1,02, espaciado −0,04 em, ancho máximo 13ch y `text-wrap: balance`.
- Título de la ficha: `clamp(1.75rem, 1.2rem + 2vw, 2.5rem)`, interlineado 1,1, espaciado −0,02 em.
- Marca: 1,125 rem, peso 700, espaciado −0,01 em.

**Radios y bordes**
- Botones y campos: 14 px. Chips: 12 px. Tarjetas: 16 px. Miniaturas: 12 px.
- Foto de la ficha y tarjeta del buscador: 22 px. Hoja y panel: 24 px. Escenario de portada recogido y borde superior de la hoja: 28 px. Botón de pausa: 12 px.
- Bordes de 1 px en campos, chips y botón secundario.
- Botón principal plano, ámbar y sin sombra ni degradado.
- Campos de 48 px de alto. Controles de al menos 44 px.

**Efecto de recogida**
- La foto ocupa el escenario (`object-fit: cover`, centrada al 50 % / 60 %) bajo la barra. El escenario mide la altura visible de la portada menos 72 px, con 470 px como mínimo cuando la altura lo permite.
- Al desplazar el contenedor de la portada:
  - el escenario pasa de `clip-path: inset(0 round 0)` a `inset(0 12px round 28px)` en los primeros 55dvh;
  - su contenido (titular, pin, fotos y botón de pausa) pasa de opacidad 1 a 0 en los primeros 18dvh, con `visibility` de `visible` a `hidden` al final.
- El bloque de la portada mide 18dvh más que el escenario, y la hoja del buscador sube sobre él con margen negativo. La hoja tiene fondo de página, radio superior de 28 px y relleno de 28 px (40 px desde 900 px).
- Estado base (movimiento reducido o navegador sin soporte): la portada ya recogida, con margen lateral de 12 px, radio de 28 px y sin animación.

**Fotos con rotación sobre la portada**
- Primera: 38 % del ancho del escenario (24 % desde 900 px), proporción 4:3, radio 18 px, sombra `0 20px 50px rgb(0 0 0 / 0.45)`, giro de 4°, arriba 8 % (10 % desde 900 px) y a la derecha 6 % (8 %).
- Segunda, solo desde 900 px: 22 % del ancho, giro de −5°, arriba 14 % y a la derecha 36 %.
- Giros fijos, sin paralaje; se desvanecen con el resto del contenido.
- Subtítulo bajo el titular: «Mira qué se alquila a pocos kilómetros de ti.», en la fuente de texto, sobre el mismo velo, y se desvanece con el resto del contenido.

**Pin**
- Escena (procedencia de la WebP; se renderizó una vez y ya no está en el repositorio):
  - Cabeza esférica de radio 0,62 a la altura 1,55.
  - Punta en cono de radio 0,5 y altura 1,15, invertida, a la altura 0,72.
  - Material ámbar `#ffb547` con metalicidad 0,25 y rugosidad 0,35.
  - Cámara de 32° en (0; 2,1; 7,2) mirando a (0; 0,6; 0).
  - Luz ambiente blanca de 1,1 y direccional `#ffe2b0` de 3,2 en (3; 5; 4).
  - **Sin el cilindro oscuro (el «ojo»)**.
- Imagen: 480 × 453 px, fondo transparente y sin anillos. Se ve a 220 px de ancho por debajo de 900 px y a 360 px desde ahí (a la derecha 8 % y abajo 6 % del escenario).
- Movimiento (CSS, solo `transform` y `opacity`):
  - Flota: la imagen sube y baja en vertical con la curva senoidal, ciclo de 2,4 s y 3 % de su altura (unos 10 px a 1280). No gira, no se inclina y no sigue el puntero. El reposo es abajo.
  - Ondas: cuatro elipses concéntricas dentro del bloque del pin, con la perspectiva de la cámara de la escena: radios del suelo 0,5; 1,3; 2,0; 2,7 y 3,4 como estados de una onda (opacidad 0; 0,8; 0,6; 0,4 y 0). Cada elipse recorre un tramo entre dos estados consecutivos en cada ciclo, así que al terminar un ciclo el conjunto es idéntico al del reposo (tres anillos visibles) y la onda de entrada nace en el centro cuando el pin llega abajo. El borde es fijo y las elipses se dimensionan en el estado mayor y solo se reducen.
  - Pantalla ancha (≥ 900 px), puntero fino, sin movimiento reducido y con el efecto de recogida: el pin y las ondas se repiten sin fin y se detienen con la pausa y cuando el pin no se ve (fuera de la pantalla, bajo la hoja o con la pestaña oculta).
  - En el resto de casos corren 2 ciclos (4,8 s) y se detienen en reposo, sin botón.
  - Con movimiento reducido o sin el efecto de recogida, sin animación: los tres anillos del reposo.
- Botón de pausa: 44 px de alto, relleno de 16 px, borde de 1 px `#7083b8`, radio de 12 px y fondo `rgb(10 16 32 / 0.8)`, a 16 px de la esquina inferior derecha del escenario. Su foco es un anillo blanco de 3 px con halo `#0a1020` de 2 px, porque va sobre la foto.

**Desviaciones deliberadas de la maqueta (no son huecos)**
- Anillo de foco global de 2 px, no de 3: lo fija la prueba de los círculos de plegado.
- Barra de 56 px, no de 60/64: la fija su prueba.
- Panel del mapa de 400 px, no de 420: lo fijan sus pruebas.
- Las dos fotos con rotación de la portada son la barbacoa y el puerto deportivo, del repositorio y con su crédito, y no la bicicleta eléctrica ni la piscina con jardín de la maqueta, que no constan con autor y licencia; la segunda es un fondo CSS para que no se descargue por debajo de 900 px.
- No se portan:
  - el mapa pequeño ni «Más bienes cerca» de la ficha: son funciones nuevas;
  - la animación de entrada de los anillos de la maqueta (las ondas de RF-10 la sustituyen).

## Archivos y responsabilidades
| Archivo | Crea/Modifica | Responsabilidad | RF |
|---|---|---|---|
| frontend/package.json y package-lock.json | M | @fontsource-variable/unbounded 5.3.1 y @fontsource-variable/manrope 5.3.2 exactas en `dependencies`; se retira @fontsource-variable/bricolage-grotesque. Sin three | RF-6, RF-7 |
| frontend/src/styles/fonts.css | C | Dos `@font-face` propios con el woff2 latin de cada paquete (`format("woff2-variations")`, `font-display: swap` y el `unicode-range` latin de su wght.css) | RF-6, RF-7 |
| frontend/src/assets/fonts/unbounded/OFL.txt y manrope/OFL.txt | C | Licencia OFL de cada familia, copiada del LICENSE de su paquete | licencias |
| frontend/src/styles/fonts.test.ts | C | La carpeta de fuentes solo tiene las dos licencias, cada una con «SIL Open Font License» y el nombre de su familia; fonts.css declara solo esas dos familias, sin URL absolutas | RF-7 |
| frontend/src/styles/index.css | M | Valores de `@theme` (paleta, radios, fuentes), `color-scheme: dark`, `--top-bar-height: 3.5rem`, foco global y foco sobre el mapa; importa fonts.css y deja de importar Bricolage | RF-1, RF-4, RF-8 |
| frontend/index.html y src/app/indexHtml.test.ts | M | `theme-color` `#0A1020` y `color-scheme` `dark` | RF-1 |
| frontend/src/styles/buttons.css, fields.css, surfaces.css, fold.css | M | Botones planos de radio 14, chips y campos de 1 px, cristal oscuro, círculos de plegado sobre el mapa | RF-1, RF-8 |
| AccountDisclosure, ConnectionNotice, NotificationBell, LoginForm, RegistrationForm, MessagesPage, ConversationView, MessageComposer, InboxItem y PlaceField (.tsx) | M | Solo clases de color: `bg-white` → `bg-surface`, `text-white` sobre ámbar → `text-accent-ink`, la cifra de la campana sobre el rojo nuevo → `text-night` | RF-1, RF-8 |
| frontend/src/app/TopBar.tsx y app/BrandMark.tsx | M/C | Marca visible a todos los anchos con logo SVG ámbar en línea; «Entrar» secundario y «Registrarse» principal | RF-2 |
| frontend/src/i18n/es.ts | M | Nombres del botón de pausa: pausar y reanudar | RF-11 |
| frontend/src/landing/pin/pinDecision.ts (+ .test.ts) | C | `shouldLoopPin`, pura: ¿el movimiento no termina y tiene botón? | RF-10, RF-5 |
| frontend/src/landing/pin/pinState.ts (+ .test.ts) | C | Reductor del pin (sin fin, pausa, visibilidad) y `pinOnScreen`, puras | RF-11, RF-10 |
| frontend/src/landing/pin/usePinMotion.ts | C | Lee las señales al montar, escucha el desplazamiento y `visibilitychange` mientras el movimiento no termina, y limpia | RF-10, RF-11 |
| frontend/src/landing/HomeCover.tsx y landing/CoverPin.tsx | C | Escenario con la foto, velo, fotos con rotación, titular, pin con sus ondas y botón de pausa | RF-4, RF-9, RF-11 |
| frontend/src/assets/cover/kayak-1600.webp, kayak-960.webp, pin.webp y README.md | C | Foto de portada en dos anchos, imagen del pin y su procedencia | RF-4, RF-9 |
| frontend/src/landing/coverAssets.test.ts | C | La carpeta tiene exactamente esos cuatro ficheros; cada WebP sin EXIF, XMP ni ICCP y con sus dimensiones; el pin con alfa | RF-9, licencias |
| frontend/src/styles/cover.css | C | Estado base recogido y recogida dentro de `@supports` y de `prefers-reduced-motion: no-preference` | RF-4, RF-5 |
| frontend/src/app/topBarHeight.test.ts | C | `--top-bar-height` coincide con `h-14` de TopBar (número copiado de otro fichero) | RF-4 |
| frontend/src/pages/HomePage.tsx | M | Sustituye la caja con collage por HomeCover y la hoja del buscador; conserva el contenedor que desplaza, el formulario, «Ver el mapa», la explicación y el pie | RF-1, RF-4 |
| frontend/src/detail/AssetDetailView.tsx y PhotoCarousel.tsx | M | Rejilla de foto y datos desde 900 px, superficie de datos, `SIZES` nuevo y superficie con inicial | RF-3, RF-1 |
| frontend/src/ui/categoryInitial.ts (+ .test.ts) y ui/CategoryInitial.tsx | C | Inicial en mayúscula del nombre castellano de una clave conocida y superficie neutra decorativa | RF-1 |
| AssetCard.tsx, ResultsPanel.tsx, OwnAssetCard.tsx, AssetThumbnail.tsx | M | Miniatura sobre la superficie con inicial (sin cambiar de `src`); tarjetas y panel con la superficie y los radios de la maqueta | RF-1, RF-8 |
| frontend/src/map/MapView.tsx | M | Color de los círculos | RF-1 |
| ui/CategoryImage.tsx, panel/categoryImage.ts, assets/categories/*.webp (12), testing/categoryFiles.ts | D | Retirada de los iconos | RF-1 |
| frontend/src/testing/webp.ts | M | Se quita `validateCategoryWebp` y sus constantes; quedan `readChunks` y `readImageHeader` | — |
| docs/security.md, docs/architecture.md | M | Directivas CSP que implican las fuentes propias; estructura nueva | RF-7 |

## Modelo de datos y migraciones
Ninguno.

## Contrato de API
Sin cambios. Las fotos de los bienes siguen llegando por las rutas públicas de la 023.

## Lógica
- `categoryInitial(slug: string | null): string`
  - Busca la clave en `es.categories` con `Object.hasOwn`, para que `__proto__` o `constructor` no devuelvan nada heredado.
  - Devuelve la primera letra en mayúscula con `toLocaleUpperCase("es")`.
  - Con una clave desconocida, `null` (bien borrado en la mensajería) o la cadena vacía devuelve `""`.
- `shouldLoopPin({ wide, finePointer, reducedMotion, scrollEffect })`
  - Verdadero solo si se cumplen las cuatro condiciones: `wide` (≥ 900 px), puntero fino, sin movimiento reducido y navegador con el efecto (`scrollEffect`).
  - `scrollEffect` está porque sin el efecto (RF-5) no hay movimiento y un botón de pausa no pausaría nada.
  - El ahorro de datos ya no cuenta: no hay descarga que evitar.
  - Las señales se leen al montar la portada (`matchMedia` y `CSS.supports("animation-timeline", "scroll()")`) y no se envían, guardan ni registran.
- `pinReducer(state, event)`
  - Estado: `{ endless, paused, onScreen, pageHidden }`.
  - Eventos: `start` (el movimiento pasa a no terminar), `toggle`, `seen(onScreen)` y `pageVisibility(hidden)`.
  - Derivados: `isMoving(state)` (sin fin, no pausado, en pantalla y con la página visible) y `showsToggle(state)` (sin fin). Con movimiento sin fin e `isMoving` falso el CSS se detiene (`animation-play-state: paused`).
  - La pausa vive solo en memoria.
- `pinOnScreen({ pinTop, pinBottom, viewTop, viewBottom, sheetTop, faded })`
  - Verdadero si una franja del pin queda por encima de la hoja y dentro del contenedor, y el contenido no está desvanecido (`faded` es la `visibility` calculada del bloque que se desvanece).
  - Se evalúa en un `requestAnimationFrame` tras cada `scroll` o `resize` del contenedor. Solo escucha mientras el movimiento no termina.

## Interfaz
**Portada (móvil primero)**
- Lo que hay:
  - Escenario con la foto (`srcset` de 960w y 1600w, `sizes="100vw"`, `alt=""`, `fetchpriority="high"`, ancho y alto declarados, con `srcset` y `sizes` antes de `src`) y el velo detrás del titular.
  - Las fotos con rotación y el pin (decorativos, `aria-hidden`), y debajo la hoja con la tarjeta del buscador.
  - «Ver el mapa» como `btn-secondary` después del formulario. Luego la explicación de la demostración y el pie.
- El contenedor de la portada es el que se desplaza: lleva la línea de tiempo y el pegajoso usa `top: 0`.
- La altura visible es `100dvh − var(--top-bar-height)`.
- Por debajo de 500 px de alto el escenario no tiene mínimo y el pin baja a 120 px, para que a 667 × 375 el titular se vea antes de desvanecerse.
- Estados del pin:
  - dos ciclos y reposo, al principio y siempre que no se cumplan las condiciones de RF-10;
  - sin fin, tras pintar la portada con las condiciones de RF-10: aparece el botón y el pin y las ondas siguen en marcha;
  - detenido, con la pausa, fuera de la pantalla, bajo la hoja o con la pestaña oculta.
- Botón de pausa: botón de icono de 44 × 44 (pausa mientras se mueve, reproducir mientras está pausado, SVG decorativo), con el nombre en `aria-label` que cambia entre «Pausar la animación» y «Reanudar la animación», sin `aria-pressed`. Relleno opaco para que el contraste del icono se pueda medir. Es el mismo elemento en los dos estados, así que el foco no se pierde al pulsarlo. Solo existe con el movimiento sin fin.
- Foto lenta o rota: se lee sobre la superficie neutra de fondo.
- Lo desvanecido sale del orden de tabulación y del árbol de accesibilidad por `visibility: hidden`.

**Cabecera**
- Logo ámbar y «RentRadar» visibles a 375 px.
- «Entrar» como `btn-secondary`: transparente con borde de 1 px. «Registrarse» como `btn-primary`: ámbar y peso 700. Los dos de 44 px.
- Con sesión no cambia nada: campana y menú de cuenta.

**Mapa**
- Barra de filtros sobre fondo de página, con campos y chips nuevos.
- Panel con cristal oscuro y radio de 24 px.
- Tarjetas: miniatura de 96 × 76 px y radio de 12 sobre la superficie con inicial, título en dos líneas y precio en ámbar.
- Los controles de MapLibre y los círculos de plegado siguen claros, sobre el mapa claro.

**Ficha**
- Por debajo de 900 px, como hoy: título, foto y datos.
- Desde 900 px:
  - columnas `minmax(0, 1.35fr)` y `minmax(0, 1fr)` con 48 px de hueco y un ancho máximo de 1200 px;
  - la foto ocupa la primera columna en las dos filas, y en la segunda columna van el título y, debajo, los datos sobre una superficie de radio 22 con relleno de 28;
  - el DOM sigue con el título primero, así que no cambian ni el orden de lectura ni el de foco.
- Sin foto, o con la foto rota: superficie neutra 4:3 con la inicial (`aria-hidden`) y el texto «no disponible» para lectores.

**Pantallas heredadas** (entrada, registro, mensajería, perfil, legales, error): solo heredan los tokens y los cambios de clase de color de la tabla. No cambia su estructura.

## Decisiones
| Decisión | Opciones | Elegida | Qué evita | Coste |
|---|---|---|---|---|
| Fuentes y licencias OFL | a) paquete npm + `@font-face` propio con el woff2 latin, y el LICENSE copiado a `assets/fonts/<familia>/OFL.txt` con un test de carpeta · b) copiar los woff2 al repositorio sin dependencia · c) importar el wght.css del paquete | a | b deja las fuentes fuera de npm audit y de Dependabot; c emite todos los subconjuntos a dist | Ruta relativa a node_modules en fonts.css y una copia de licencia que hay que renovar al actualizar |
| Tokens y remapeo de usos | a) mismos nombres de `@theme` con valores nuevos (`ink` claro, `sky` = fondo de página, `accent` = ámbar, `danger` = rojo claro) + tokens nuevos (`surface`, `field`, `line`, `line-strong`, `neutral`, `neutral-ink`, `accent-ink`, `night`, `focus-mixed`), y cambio de clase solo donde se pierde la lectura (`bg-white`, `text-white` sobre ámbar o rojo) · b) hoja nueva con nombres nuevos y migrar los 32 usos · c) redefinir `--color-white` como superficie | a | b reescribe más clases de las que el rediseño necesita; c hace que «white» no sea blanco y la cifra de la campana se quedaría en 2,7:1 | Se editan aserciones de clase en LoginForm, RegistrationForm y PhotoCarousel (Blast radius); `@theme inline` donde un token apunta a otro; nunca `--color-*: initial` |
| Unidad de la recogida | a) `dvh` menos `--top-bar-height` en index.css, con un test que lee `h-14` de TopBar · b) `container-type: size` en el contenedor y `cqh` · c) medir con ResizeObserver y una propiedad CSS | a | b convierte el contenedor en bloque contenedor de los `fixed` y rompería la lista de municipios; c añade código y lecturas de layout | Un número copiado vigilado por test |
| PhotoCollage y landing/ | a) se quita solo de la portada; sigue en entrada y registro desde 900 px y assets/landing queda intacta · b) borrarlo · c) dejarlo bajo la foto de portada | a | b rompe la 027; c son dos fondos y ocho peticiones más | Se borra el bloque del collage de HomePage.test |
| Organización del pin | a) dentro de la feature de portada: `landing/pin/` (decisión, estado y hook) y `landing/HomeCover.tsx` · b) carpeta `hero/` nueva · c) una carpeta compartida | a | b parte una sola feature en dos carpetas; c es una abstracción especulativa con un solo uso | Ninguno |
| Versión 3D del pin | a) quitar three y dejar la WebP con CSS · b) mantener el 3D en pantalla ancha · c) mantener solo la imagen sin movimiento sin fin | a (decisión del responsable: con 3D e imagen a la misma fase la diferencia media es de 1,3 a 1,9 sobre 765) | b y c cuestan 130 kB de JavaScript diferido, sondeo de WebGL2, fallos de carga y contexto perdido, tipos propios de three y una escena que mantener, para un resultado que no se distingue | La WebP ya no se regenera desde una página del repositorio: la escena queda en la historia de git |
| WebP del pin y procedencia | a) fichero final versionado con su procedencia y huella en `assets/cover/README.md` · b) conservar la página de render con la escena para regenerarla · c) retocar la WebP de la maqueta | a | b obliga a mantener three solo para dibujar una vez; c no sale de la escena aprobada | Si hay que cambiar el pin, se rehace la imagen con la escena de la historia de git o con otra herramienta |
| Anillos del pin | a) renderizados dentro de la WebP desde la escena · b) elipses CSS ajustadas a la cámara | b (decisión del responsable: ondas de agua) | a no se puede animar con la imagen | Un ajuste a la cámara que, si cambia, hay que recalcular; el pin.webp se regenera sin anillos |
| Visibilidad del pin | a) `pinOnScreen` pura sobre rectángulos tras desplazar, más `visibilitychange` · b) IntersectionObserver con `rootMargin` negativo · c) centinela en CSS | a | b no ve la hoja ni el desvanecido; c duplica el rango del desvanecido | Una lectura de dos rectángulos por fotograma, solo en pantalla ancha y con el movimiento sin fin |
| Ficha ancha | a) rejilla con áreas y el DOM igual (título, foto, datos) · b) título dentro de la columna de datos con tarjeta pegajosa (maqueta) · c) título encima de las dos columnas | a | b cambia el orden de lectura; c deja la columna de datos más corta y peor reparto | Sin tarjeta pegajosa |
| Logo de la cabecera | a) SVG ámbar en línea en TopBar, e `icon.svg` intacto como favicon · b) mantener el `icon.svg` azul · c) recolorear `icon.svg` | a | b deja dos acentos; c rompe `icon.test` (silueta 3:1 sobre blanco en la pestaña) | Se borra la aserción del `img` de 36 × 36 en TopBar.test |
| Fotos con rotación de la portada | a) las dos de la maqueta · b) dos fotos de `assets/landing`, que ya tienen crédito (la barbacoa y el puerto) · c) ninguna | b | a trae una foto de la bicicleta que no está en el repositorio y sería una imagen nueva sin crédito; c quita parte de la identidad aprobada | Las fotos no son las de la maqueta; se importan con `?no-inline` y no entran en el JavaScript |
| Foco sobre el mapa y en los círculos de plegado | a) anillo global ámbar de 2 px; dentro de `.maplibregl-map`, `--color-night`; `.fold-button` redefine `--color-accent` a `--color-focus-mixed` (naranja medio, ≥ 3:1 sobre el halo blanco y sobre el panel oscuro) · b) anillo de dos tonos de 3 px | a | b rompe fold.test (alcance de 18 px y regla global literal) | Un valor de token por contexto |
| Superficie con inicial | a) la superficie siempre debajo y la foto encima con `hideOnError` (sin cambiar de `src`) · b) estado de error en React | a | b añade estado | `imageVisibility.ts` se queda |

## Blast radius
- Hojas globales: index.css, buttons.css, fields.css, surfaces.css y fold.css.
  - En index.css las líneas de `--fold-hit`, `--fold-visible` y `--panel-height` se quedan idénticas: las leen fold.test, LogoutNotice.test y foldState.test.
  - La regla global queda literal (`outline: 2px solid var(--color-accent)`) y el halo del círculo sigue en `#fff`.
  - En surfaces.css solo cambian valores: `--glass-bg` con alfa ≥ 0,8, el filtro `blur(…px)` y respaldos en hexadecimal de 6 cifras.
- Se conservan los nombres que fijan pruebas: `bg-sky`, `glass`, `btn`, `btn-primary`, `btn-secondary`, `.btn {` con mínimo de 2,75rem, `h-14`, `min-h-11`, `min-w-11` y `min-[900px]:w-[400px]`.
- Pruebas que se editan. Regla: una aserción que fija una clase, un tamaño o un fichero que el rediseño cambia se borra y se comprueba en el navegador; no se reescribe con la clase nueva.
  - app/indexHtml.test.ts: valores de `theme-color` y `color-scheme`.
  - app/TopBar.test.ts: se borran «oculta el nombre a la vista por debajo de 900 px» (RF-2) y la aserción del `img` de `/icon.svg` de 36 × 36.
  - pages/HomePage.test.ts: se borra el bloque «el collage de fotos».
  - login/LoginForm.test.ts y register/RegistrationForm.test.ts: se quita `bg-white` del `arrayContaining`.
  - detail/PhotoCarousel.test.ts: se quita `bg-white`, la aserción de `sizes` y las aserciones de la imagen de categoría. Se conservan las del texto «no disponible».
  - Por la retirada de iconos:
    - detail/AssetDetailView.test.ts: se borra el test de la imagen de categoría.
    - panel/AssetCard.test.ts: se borran la cadena miniatura → categoría, el cambio de `src` y las medidas de 72 px; se conservan «abre su ficha», la miniatura con foto y el ocultarse al fallar.
    - messaging/ConversationView.test.ts, messaging/InboxView.test.ts y profile/ProfileView.test.ts: se borran las aserciones del `src` de categoría.
- Pruebas que se borran: panel/categoryFiles.test.ts, panel/categoryWebp.test.ts, panel/categoryImageBuild.test.ts y panel/categoryImage.test.ts. Con ellas se borran testing/categoryFiles.ts y `validateCategoryWebp`. Se quedan `readChunks`, `readImageHeader` y `testing/categoryKeys.ts`, que usan photos.test y categories.test.
- Pruebas nuevas: fonts.test, coverAssets.test, topBarHeight.test, pinDecision.test, pinState.test y categoryInitial.test; no hay pruebas del 3D (pinFloat.test, `saveDataOf` y la carga y el fallo de la descarga se borran con él).
- Pantallas heredadas tocadas solo en clases de color: entrada, registro, mensajería (bandeja, conversación y redactor), perfil (OwnAssetCard), lista de municipios y menú de cuenta.
- Docs: architecture.md (líneas sobre `assets/categories/`, `ui/` y `panel/`) y security.md.

## Riesgos
| Riesgo | Mitigación |
|---|---|
| check-pins.sh no vigila npm (hueco previo) | Versiones exactas por `save-exact`, revisión del diff del lock (`resolved` de registry.npmjs.org con `integrity`) y `npm audit --omit=dev`; no se amplía aquí |
| Marca y dos botones no caben a 375 px con el logo de 36 px | Relleno horizontal de 12 px en los botones de la barra; si no cabe, marca a 1 rem; se mide a 375 |
| `clip-path` no va por el compositor y puede dar tareas largas con la CPU a 4× | Medición en validación; si falla, el escenario se recoge con `transform` en una capa propia |
| La recogida a 667 × 375 desvanece el titular antes de verlo | Sin altura mínima del escenario y pin de 120 px por debajo de 500 px de alto; comprobación en validación |
| El atajo `animation` reinicia `animation-timeline` | `animation-timeline` se declara después; `animation-duration: 1ms` para Firefox |
| Foco en el botón de pausa cuando se desvanece | Chrome aplica la corrección de foco al pasar a `visibility: hidden`; se comprueba con teclado y con Mayús+Tab |
| Vite incrusta en base64 lo que pesa menos de 4096 B | Imágenes con `?no-inline`; se comprueba en dist que los woff2 salen como ficheros |
| Rojo de error ilegible sobre fondo oscuro | `danger` pasa a un rojo claro; la cifra de la campana pasa a `text-night` |
| Contraste del texto sobre la foto en el peor píxel | Velo con máscara y medición sobre lo que se ve en la validación |
| Una política de contenido futura puede chocar con lo que añade esta spec | Nota en security.md con las directivas que implican las fuentes propias |

## Estrategia de tests
| RF | Cómo se verifica (pytest / vitest / Chrome DevTools) |
|---|---|
| RF-1 | vitest: categoryInitial.test, indexHtml.test (`color-scheme` `dark`). DevTools: capturas de portada, mapa y ficha a 375 × 667, 1280 × 800 y 667 × 375 contra la lista de rasgos anticuados (fondo lavanda, ficha medio vacía, bordes de 2 px, botones píldora, iconos 3D, cabecera sin jerarquía); controles nativos en oscuro |
| RF-2 | vitest: TopBar.test (marca a /, «Entrar» secundario, «Registrarse» principal, `btn` con mínimo de 2,75rem). DevTools a 375: nombre visible, cajas de 44 px medidas, con sesión y sin ella |
| RF-3 | DevTools a 900, 1280 × 800 y 1920: con foto, vertical, sin foto, una sola foto, título de 100 caracteres y descripción larga; a 1280 × 800 se mide que el hueco bajo el contenido no pasa de 186 px (la cuarta parte de 744); `currentSrc` de la foto |
| RF-4 | DevTools: capturas a 0, 9, 18 y 55dvh de desplazamiento y al volver arriba; árbol de accesibilidad y Tab/Mayús+Tab sin lo desvanecido; recarga y navegación atrás |
| RF-5 | vitest: pinDecision.test (sin efecto o con movimiento reducido, falso). DevTools con `prefers-reduced-motion: reduce`: portada recogida estática, pin y anillos quietos y sin botón; navegador sin soporte, en Firefox si está disponible |
| RF-6 | `npm run build` y `gzip -9` por fichero: JS principal ≤ 459 776 B, CSS ≤ 23 016 B, woff2 ≤ 100 000 B en total, trabajador = 143 267 B. Peticiones de red a 375 × 667 (con y sin movimiento reducido) y a 1280 × 800, con captura: ningún trozo de JavaScript del pin |
| RF-7 | vitest: fonts.test e indexHtml.test (sin recursos de terceros). DevTools: lista de peticiones solo al propio origen y a los del mapa; búsqueda de dominios externos en dist |
| RF-8 | DevTools: contraste de cada pareja sobre lo que se ve (texto 4,5:1, grande y componentes 3:1, el peor píxel de la foto bajo cada línea); foco ≥ 3:1 sobre cada fondo (página, superficie, foto, mapa, panel, halo de los círculos); recorrido con teclado y medida de 44 px; pasada mínima de las pantallas heredadas a 375 y 1280; colores forzados y contraste alto |
| RF-9 | vitest: coverAssets.test (pin de 480 × 453 con alfa y sin metadatos). DevTools: pin sin ojo y con los tres anillos en todas las condiciones; procedencia en el README |
| RF-10 | vitest: pinDecision.test (tabla de las cuatro señales). DevTools: a 1280 × 800 con ratón, movimiento sin fin; a 375 × 667 y sin puntero fino, dos ciclos y reposo; con movimiento reducido, quieto; desplazamiento medido en píxeles y fases del pin y las ondas |
| RF-11 | vitest: PinPauseButton.render.test (el nombre cambia entre pausar y reanudar y no hay `aria-pressed`) y pinState.test (pausa y reanuda, fuera de pantalla, bajo la hoja o desvanecido, página oculta, la pausa se conserva) y `pinOnScreen`. DevTools con ratón real y con teclado: botón de 44 × 44, nombre que cambia entre pausar y reanudar, sin `aria-pressed`, anillo de foco solo con teclado; el pin y las ondas se detienen y reanudan |

## Afirmaciones no verificadas
- Vite resuelve en fonts.css la ruta relativa a node_modules igual que en la maqueta.
- Vite descarta por defecto los comentarios legales al minimizar: `build.license` conserva en un fichero de la compilación los avisos de las dependencias que entran en el JavaScript.
- La WebP de `toDataURL` de Chrome lleva un bloque ICCP (perfil sRGB); se quita a nivel de contenedor, sin recodificar, y coverAssets.test comprueba que no quede ninguno.
- Los ficheros apaisados de 1600 × 1200 y 960 × 720 son la misma foto que `assets/landing/kayak.webp`: la comparación de la miniatura da una diferencia media de 0,56 sobre 255 con el recorte cuadrado, pero no es una comparación píxel a píxel.
- Chrome mueve el foco fuera de un elemento que pasa a `visibility: hidden`.
- El contenedor de la portada es el único que se desplaza; AppShell no cambia.
- Según la compatibilidad publicada, Firefox admite `animation-timeline` desde la 159 y no se ha probado en él. Si lo admite, el estado estático solo se verá con movimiento reducido.

## Skills que aplican
sdd, frontend-design, web-design-guidelines.
