export type PinSignals = {
  wide: boolean;
  finePointer: boolean;
  reducedMotion: boolean;
  scrollEffect: boolean;
};

// Sin el efecto de recogida la portada es estática: un botón de pausa no pausaría nada
export const shouldLoopPin = ({ wide, finePointer, reducedMotion, scrollEffect }: PinSignals): boolean =>
  wide && finePointer && !reducedMotion && scrollEffect;
