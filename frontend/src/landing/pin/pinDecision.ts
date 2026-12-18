export type PinSignals = {
  wide: boolean;
  finePointer: boolean;
  reducedMotion: boolean;
  saveData: boolean;
  scrollEffect: boolean;
};

// Sin la API de conexión se trata como ahorro de datos desactivado
export const saveDataOf = (nav: Navigator): boolean =>
  (nav as Navigator & { connection?: { saveData?: boolean } }).connection?.saveData === true;

// Sin el efecto de recogida la portada es estática: no se descarga un 3D que no se vería animado
export const shouldLoadPin3d = ({ wide, finePointer, reducedMotion, saveData, scrollEffect }: PinSignals): boolean =>
  wide && finePointer && !reducedMotion && !saveData && scrollEffect;
