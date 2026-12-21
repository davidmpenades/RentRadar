# Imágenes de la portada

## kayak-1600.webp y kayak-960.webp
- Qué son: la foto de fondo de la portada, en dos anchos (1600 × 1200 y 960 × 720 px) para el `srcset`. Sin EXIF, XMP ni perfil de color.
- Procedencia: la misma fotografía que `src/assets/landing/kayak.webp`, que es un recorte cuadrado de 640 px. Su autor (André Lergier), su página de origen y su licencia (Unsplash License) constan en `src/assets/landing/credits.json` y se muestran en la página de créditos. Las dos de esta carpeta son reescalados de esa misma foto, sin otro recurso de terceros.
- Huella (sha256), para detectar un cambio del fichero:
  - `kayak-1600.webp`: `486861d92d08d8e45fcc299fce52774d6d42013a0f22596f5a12100862387f0f`
  - `kayak-960.webp`: `8ae13429b2e7011a7e2f8cf412483842187880f455c164b21f8cf95606bd7c95`
- Se importan siempre con `?no-inline`, para que salgan como ficheros y nunca en base64 dentro del JavaScript ni del CSS.

## pin.webp
- Qué es: el pin de la marca, de 480 × 453 px, con fondo transparente y sin anillos: el CSS (`cover.css`) lo hace flotar y dibuja las ondas del suelo como elipses.
- Procedencia: render de una escena propia (esfera y cono ámbar, cámara de 32°), hecho una vez con three.js 0.187.0, que ya no es dependencia. La escena está en la historia de git, en el commit `f208875`. No lleva ningún recurso de terceros.
- Calidad y tamaño: WebP con alfa, calidad 0,9, unos 3,5 kB. Sin EXIF, XMP ni perfil de color (se quitó el bloque `ICCP` del contenedor sin recodificar los píxeles).
- Huella (sha256): `b6f39967e2e8aaca3569943db5662e23e602b680fe8d097b8bc2f47c8afd7964`
- Si hay que cambiarlo, se rehace la imagen con esa escena o con otra herramienta y se comprueba con `npx vitest run src/landing/coverAssets.test.ts`.
