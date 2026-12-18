import { mountPinScene } from "./pinScene";

// Página solo de desarrollo: exporta la imagen del pin desde la misma escena que el 3D
const STILL_ANGLE = 0.6;
const WEBP_QUALITY = 0.9;

declare global {
  interface Window {
    pinRender: {
      toDataUrl: () => string;
      showStill: (angle: number) => void;
      pauseLive: () => void;
    };
  }
}

function canvasNamed(id: string): HTMLCanvasElement {
  const element = document.getElementById(id);
  if (!(element instanceof HTMLCanvasElement)) throw new Error(`Falta el lienzo ${id}`);
  return element;
}

const stillCanvas = canvasNamed("still");
const still = mountPinScene(stillCanvas, {
  preserveDrawingBuffer: true,
  pixelRatio: 1,
  onContextLost: () => undefined,
});
still.renderStill(STILL_ANGLE);

const live = mountPinScene(canvasNamed("live"), {
  preserveDrawingBuffer: false,
  pixelRatio: window.devicePixelRatio,
  onContextLost: () => undefined,
});
live.setDrawing(true);

window.pinRender = {
  toDataUrl: () => stillCanvas.toDataURL("image/webp", WEBP_QUALITY),
  showStill: (angle) => still.renderStill(angle),
  pauseLive: () => live.setDrawing(false),
};
