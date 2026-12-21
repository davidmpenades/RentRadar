# Tareas 035 — Rediseño visual
Cada tarea es un commit que deja vitest, build y eslint en verde; su [x] va en ese mismo commit.

- [x] **T1. Dependencias, fuentes propias y spike del peso de three.** RF-6, RF-7
  - Añadir three 0.187.0, @fontsource-variable/unbounded 5.3.1 y @fontsource-variable/manrope 5.3.2 exactas en `dependencies`, y quitar Bricolage (paquete, lock e import).
  - Regenerar el lock con `npm install --ignore-scripts`.
  - Escribir fonts.css con los dos `@font-face` latin, copiar las licencias OFL a `assets/fonts/` y añadir fonts.test.
  - Spike sin commitear: un build de prueba con un `import()` de las clases de la escena, medido con `gzip -9`; comprobar si three trae sus tipos.
  - Commit: `build(frontend): self-host Unbounded and Manrope and add three`
  - Hecho cuando:
    - check-pins da 0 y `npm audit --omit=dev` no da nada nuevo;
    - el diff del lock solo trae `resolved` de registry.npmjs.org con `integrity`;
    - dist lleva solo los dos woff2 latin, como ficheros y con un total ≤ 100 000 B;
    - el trozo del spike mide ≤ 140 000 B con `gzip -9` (si no, parar);
    - fonts.test falla quitando una licencia.

- [x] **T2. Tokens y esquema oscuro, con las pantallas heredadas legibles.** RF-1, RF-8
  - En `@theme`: valores nuevos con los mismos nombres y los tokens nuevos de la tabla de decisiones. En `:root`: `color-scheme: dark` y `--top-bar-height`. Actualizar los metas de index.html y su test.
  - Botones planos, chips y campos de 1 px, cristal oscuro y focos por contexto (mapa y círculos de plegado).
  - Clases de color de las pantallas heredadas (`bg-white` → `bg-surface`, `text-white` → `text-accent-ink` o `text-night`) y aserciones `bg-white` de LoginForm.test y RegistrationForm.test.
  - Commit: `style(frontend): switch the design tokens to the night palette`
  - Hecho cuando:
    - fold.test, surfaces.test, LogoutNotice.test y foldState.test pasan sin editarse;
    - a 375 y 1280, entrada, registro, mensajería, perfil, legales y error se leen sin texto claro sobre blanco, con el foco visible;
    - los controles de MapLibre siguen blancos.

- [x] **T3. Cabecera con nombre y jerarquía.** RF-2, RF-8
  - Logo ámbar en línea (BrandMark), «RentRadar» visible a todos los anchos, «Entrar» secundario y «Registrarse» principal.
  - En TopBar.test, borrar la prueba del nombre oculto y la del `img` de 36 px.
  - Commit: `feat(frontend): show the brand name and rank the header actions`
  - Hecho cuando: a 375 × 667 la marca y los dos botones caben sin desbordar y cada caja mide ≥ 44 px; con sesión siguen la campana y el menú.

- [x] **T4. Escena del pin y su imagen.** RF-9
  - pinScene.ts sin el ojo y con los anillos, y `render.html` de desarrollo.
  - Exportar la WebP de 480 × 453 a `assets/cover/pin.webp`, con su procedencia en README.md y coverAssets.test.
  - Tipos de three según la decisión.
  - Commit: `feat(frontend): add the pin scene and its rendered image`
  - Hecho cuando:
    - coverAssets.test confirma 480 × 453, alfa y ningún bloque EXIF, XMP ni ICCP;
    - la página de render no muestra ningún cilindro;
    - `tsc -b` pasa en modo estricto;
    - el build no incluye pinScene.

- [x] **T5. Portada con la foto del kayak, en estado recogido.** RF-1, RF-5, RF-8
  - HomeCover con `srcset` de 960w y 1600w (`?no-inline`), el velo, el titular, las dos fotos con rotación y el pin en imagen, más la hoja con el buscador.
  - Collage fuera de la portada (sigue en entrada y registro); borrar su bloque de HomePage.test.
  - Ampliar coverAssets.test con los dos kayaks (1600 × 1200 y 960 × 720, sin metadatos) y añadir topBarHeight.test.
  - Commit: `feat(frontend): add the kayak cover to the home page`
  - Hecho cuando:
    - el resto de HomePage.test pasa sin editarse;
    - a 375 × 667, 1280 × 800 y 667 × 375 la portada recogida se lee con la foto y sin ella;
    - las imágenes no salen en base64 dentro del JS ni del CSS;
    - el collage sigue detrás de la entrada desde 900 px.

- [x] **T6. Recogida al desplazar.** RF-4, RF-5
  - cover.css: línea de tiempo en el contenedor de la portada, `clip-path` y desvanecido con `visibility` discreta, dentro de `@supports` y `prefers-reduced-motion: no-preference`.
  - `animation-timeline` después del atajo y `animation-duration: 1ms`.
  - Commit: `feat(frontend): gather the home cover on scroll`
  - Hecho cuando:
    - a 375 × 667 y 1280 × 800 la foto se recoge y el contenido desaparece antes de que llegue la hoja, y al subir se deshace;
    - Mayús+Tab no entra en lo desvanecido y el árbol de accesibilidad no lo muestra;
    - con movimiento reducido queda estática;
    - con la CPU a 4× no hay tareas de más de 50 ms atribuibles al efecto.

- [x] **T7. Pin 3D en pantalla ancha con pausa.** RF-10, RF-11, RF-5, RF-6
  - pinDecision.ts y pinState.ts, con sus tests primero.
  - usePin3d (sondeo de WebGL2, `import()`, `vite:preloadError`, desplazamiento, `visibilitychange`, `webglcontextlost` y limpieza), CoverPin con el lienzo y el botón con `aria-pressed`, y el texto en es.ts.
  - Commit: `feat(frontend): load the 3D pin on wide screens`
  - Hecho cuando:
    - una mutación de cada condición de `shouldLoadPin3d` y de `isDrawing` hace fallar su test;
    - a 1280 × 800 con ratón el 3D gira, se pausa, deja de dibujar bajo la hoja y con la pestaña oculta;
    - a 375 × 667 y con movimiento reducido no se pide el trozo (captura de red);
    - con la descarga bloqueada o sin WebGL2 queda la imagen, sin error visible;
    - el trozo diferido mide ≤ 140 000 B.

- [x] **T8. Ficha repartida desde 900 px.** RF-3
  - Rejilla con áreas (título y datos en la segunda columna, foto en la primera) sin cambiar el DOM, superficie de datos y `SIZES` nuevo.
  - En PhotoCarousel.test, quitar `bg-white` y la aserción de `sizes`.
  - Commit: `feat(frontend): split the asset detail into photo and data columns`
  - Hecho cuando:
    - a 1280 × 800, con una foto y una descripción normales, el hueco bajo el contenido es ≤ 186 px;
    - a 900 y 1920, con foto vertical, sin foto, título de 100 caracteres y descripción larga, no hay desbordes;
    - el orden de foco no cambia.

- [x] **T9. Retirada de los iconos de categoría, y tarjetas y mapa de la maqueta.** RF-1, RF-8
  - categoryInitial.ts con su test, que cubre `__proto__`, `constructor`, `null`, una clave desconocida y las doce claves. CategoryInitial en AssetCard, AssetDetailView, PhotoCarousel, OwnAssetCard y AssetThumbnail.
  - Borrar las doce WebP, CategoryImage.tsx, categoryImage.ts, los cuatro tests, testing/categoryFiles.ts y `validateCategoryWebp`, y las aserciones de categoría del Blast radius.
  - Tarjetas de 96 × 76 con radio de 12, panel con radio de 24 y color de los círculos del mapa.
  - Commit: `feat(frontend): replace category icons with initial surfaces`
  - Hecho cuando:
    - no queda ninguna referencia a `assets/categories` y el build no emite esas imágenes;
    - una foto rota muestra la inicial sin icono roto;
    - una categoría desconocida deja la superficie sin letra;
    - la lista del mapa se lee a 375 y 1280.

- [x] **T10. Documentación.** RF-7, RF-6
  - security.md: directivas de CSP que implican las fuentes y el 3D (`font-src 'self'`, `script-src 'self'` sin `unsafe-eval`, `img-src` con `data:` y `blob:` por MapLibre).
  - architecture.md: `assets/fonts/`, `assets/cover/`, `landing/pin/` y `ui/CategoryInitial`; sin `assets/categories/`. Licencia MIT de three, si el trozo no la conserva.
  - Commit: `docs: record the 035 fonts, 3D chunk and CSP notes`
  - Hecho cuando: ningún documento nombra `CategoryImage`, `categoryImage` ni `assets/categories`, y las tres directivas constan con su motivo.

## Cambios después de la validación
- [x] **C1. Sin three: el pin es la WebP con CSS.** RF-5, RF-6, RF-9, RF-10, RF-11
  - Quitar three (package.json y lock), la escena, `three.d.ts`, la página de render y el `import()`; adaptar pinDecision, pinState y el hook al movimiento sin fin con pausa frente a dos ciclos y reposo; borrar los tests que solo probaban el 3D; conservar `build.license`.
  - Commit: `refactor(frontend): drop three and keep the pin as a CSS-animated image`
  - Hecho cuando:
    - `dist` no contiene «three» y la lista de red a 375 y a 1280 no pide ningún trozo del pin;
    - a 1280 con ratón, la pausa con ratón y con teclado detiene el pin y las ondas; a 375 y con movimiento reducido no hay botón;
    - la mutación de pinDecision falla y se restaura;
    - tsc, eslint, vitest y la compilación desde cero en verde.
- [x] **C2. Botón de pausa de icono.** RF-11
  - Pasar el botón a icono (pausa y reproducir) de 44 × 44, con el nombre que cambia entre «Pausar la animación» y «Reanudar la animación» y sin `aria-pressed`; el anillo de foco solo con teclado.
  - Commit: `feat(frontend): turn the pin pause into an icon button`
  - Hecho cuando:
    - el test del nombre falla antes de implementar y pasa después;
    - el contraste del icono contra su relleno es de 3:1 o más;
    - con ratón no sale el anillo de foco y con Tab sí;
    - tsc, eslint, vitest y la compilación desde cero en verde.
