import type { Size } from "./frame";
import type { RenderPorts } from "./renderFrame";

// Los puertos con el navegador de verdad: solo se pueden comprobar en uno, no en vitest.
// Los usan el Worker y el hilo principal.

// La orientación del fichero se aplica al descodificar: el bitmap ya sale derecho
export function decodeImage(file: Blob): Promise<ImageBitmap> {
  return createImageBitmap(file, { imageOrientation: "from-image" });
}

export function shrinkImage(bitmap: ImageBitmap, size: Size): Promise<ImageBitmap> {
  return createImageBitmap(bitmap, { resizeWidth: size.width, resizeHeight: size.height, resizeQuality: "high" });
}

// Lienzo fuera de pantalla, para el Worker
export const offscreenRenderPorts: RenderPorts<ImageBitmap> = {
  createCanvas(width, height) {
    const canvas = new OffscreenCanvas(width, height);
    const context = canvas.getContext("2d");
    if (context === null) throw new Error("No hay contexto 2D fuera de pantalla");
    return { context, toJpeg: (quality) => canvas.convertToBlob({ type: "image/jpeg", quality }) };
  },
};

// Lienzo del documento, para la vuelta al hilo principal
export const documentRenderPorts: RenderPorts<ImageBitmap> = {
  createCanvas(width, height) {
    const canvas = document.createElement("canvas");
    canvas.width = width;
    canvas.height = height;
    const context = canvas.getContext("2d");
    if (context === null) throw new Error("No hay contexto 2D");
    return {
      context,
      toJpeg: (quality) => new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, "image/jpeg", quality)),
    };
  },
};
