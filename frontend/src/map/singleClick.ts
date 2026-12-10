// Un doble clic para acercar emite dos clics antes del dblclick: el primero espera a ver si llega el segundo
export const SINGLE_CLICK_DELAY_MS = 250;

type SingleClickOptions<Handle, Point> = {
  delayMs: number;
  setTimer: (callback: () => void, ms: number) => Handle;
  clearTimer: (handle: Handle) => void;
  onSingle: (point: Point) => void;
};

export function createSingleClick<Handle, Point>(options: SingleClickOptions<Handle, Point>) {
  const { delayMs, setTimer, clearTimer, onSingle } = options;
  // Envuelto en un objeto: un manejador de temporizador válido podría valer 0
  let pending: { handle: Handle } | undefined;

  function cancel(): void {
    if (!pending) return;
    clearTimer(pending.handle);
    pending = undefined;
  }

  return {
    click(point: Point): void {
      // El segundo clic anula al primero: el doble clic lo atiende el mapa, que acerca
      if (pending) {
        cancel();
        return;
      }
      const handle = setTimer(() => {
        pending = undefined;
        onSingle(point);
      }, delayMs);
      pending = { handle };
    },
    // Idempotente: StrictMode monta, desmonta y vuelve a montar
    cancel,
  };
}
