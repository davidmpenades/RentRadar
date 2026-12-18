# Imágenes de la portada

## pin.webp
- Qué es: el pin de la marca con sus tres anillos, de 480 × 453 px, con fondo transparente.
- Procedencia: render de la escena propia de `src/landing/pin/pinScene.ts`, la misma que dibuja la versión tridimensional. No lleva ningún recurso de terceros.
- Calidad y tamaño: WebP con alfa, calidad 0,9 (`toDataURL("image/webp", 0.9)`), unos 12 kB. Sin EXIF, XMP ni perfil de color.

### Cómo regenerarla
1. Arranca el servidor de desarrollo del frontend (`npm run dev`) y abre `/src/landing/pin/render.html`. El lienzo de la izquierda es el fotograma fijo, con la densidad de píxeles en 1.
2. En la consola del navegador, `window.pinRender.toDataUrl()` devuelve la imagen como `data:image/webp;base64,…`.
3. Decodifica el base64 y guárdalo como `pin.webp`.
4. Chrome añade un bloque `ICCP` (perfil sRGB): se quita del contenedor RIFF, se borra el bit de perfil (0x20) de las banderas del bloque `VP8X` y se actualiza el tamaño del RIFF, sin recodificar los píxeles.
5. Comprueba con `npx vitest run src/landing/coverAssets.test.ts`.
