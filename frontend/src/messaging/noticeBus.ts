// Reparte el hecho de que llegó un aviso, nunca su contenido: cada pantalla vuelve a pedir lo suyo por REST
export function createNoticeBus() {
  const listeners = new Set<() => void>();
  return {
    subscribe(listener: () => void): () => void {
      listeners.add(listener);
      return () => {
        listeners.delete(listener);
      };
    },
    publish(): void {
      for (const listener of listeners) listener();
    },
  };
}
