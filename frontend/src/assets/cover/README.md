# Imágenes de la portada

## kayak-1600.webp y kayak-960.webp
- Qué son: la foto de fondo de la portada, en dos anchos (1600 × 1200 y 960 × 720 px) para el `srcset`. Sin EXIF, XMP ni perfil de color.
- Procedencia: la misma fotografía que `src/assets/landing/kayak.webp`, que es un recorte cuadrado de 640 px. Su autor (André Lergier), su página de origen y su licencia (Unsplash License) constan en `src/assets/landing/credits.json` y se muestran en la página de créditos. Las dos de esta carpeta son reescalados de esa misma foto, sin otro recurso de terceros.
- Huella (sha256), para detectar un cambio del fichero:
  - `kayak-1600.webp`: `486861d92d08d8e45fcc299fce52774d6d42013a0f22596f5a12100862387f0f`
  - `kayak-960.webp`: `8ae13429b2e7011a7e2f8cf412483842187880f455c164b21f8cf95606bd7c95`
- Se importan siempre con `?no-inline`, para que salgan como ficheros y nunca en base64 dentro del JavaScript ni del CSS.

## pin.webp
- Qué es: el pin de la marca, de 480 × 453 px, con fondo transparente y sin anillos: las ondas del suelo son elipses CSS (`cover.css`), las mismas con esta imagen y con el 3D.
- Procedencia: render de la escena propia de `src/landing/pin/pinScene.ts`, la misma que dibuja la versión tridimensional. No lleva ningún recurso de terceros.
- Calidad y tamaño: WebP con alfa, calidad 0,9 (`toDataURL("image/webp", 0.9)`), unos 3,5 kB. Sin EXIF, XMP ni perfil de color.

### Cómo regenerarla
1. Arranca el servidor de desarrollo del frontend (`npm run dev`) y abre `/src/landing/pin/render.html`. El lienzo de la izquierda es el fotograma en reposo (pin abajo), con la densidad de píxeles en 1.
2. En la consola del navegador, `window.pinRender.toDataUrl()` devuelve la imagen como `data:image/webp;base64,…`.
3. Decodifica el base64 y guárdalo como `pin.webp`.
4. Chrome añade un bloque `ICCP` (perfil sRGB): se quita del contenedor RIFF, se borra el bit de perfil (0x20) de las banderas del bloque `VP8X` y se actualiza el tamaño del RIFF, sin recodificar los píxeles.
5. Comprueba con `npx vitest run src/landing/coverAssets.test.ts`.
