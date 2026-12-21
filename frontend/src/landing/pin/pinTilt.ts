export type PinPointer = { x: number; y: number };

// Hasta dónde se inclina el pin por seguir al puntero y cuánto se balancea solo, en radianes
export const POINTER_RANGE = 0.3;
export const SWAY_X = 0.08;
export const SWAY_Z = 0.12;
const SWAY_X_RADIANS_PER_SECOND = 0.7;
const SWAY_Z_RADIANS_PER_SECOND = 0.5;

const clampUnit = (value: number): number => Math.max(-1, Math.min(1, value));

// El puntero va de -1 a 1 respecto al centro del lienzo; a tiempo 0 y con el puntero en el centro el pin está en reposo, como la imagen
export function pinTilt(elapsedSeconds: number, pointer: PinPointer): { x: number; z: number } {
  return {
    x: SWAY_X * Math.sin(elapsedSeconds * SWAY_X_RADIANS_PER_SECOND) + clampUnit(pointer.y) * POINTER_RANGE,
    z: SWAY_Z * Math.sin(elapsedSeconds * SWAY_Z_RADIANS_PER_SECOND) - clampUnit(pointer.x) * POINTER_RANGE,
  };
}
