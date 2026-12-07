import type { AppNavigator } from "./navigation";

type Pending = { id: number; search: unknown };

// Guarda en memoria lo puesto en la página de inicio hasta que el mapa lo lee; nada se escribe en el navegador
export function createSearchHandoff() {
  let pending: Pending | null = null;
  let nextId = 1;
  return {
    offer(search: unknown): void {
      pending = { id: nextId++, search };
    },
    // No borra nada: React puede leer dos veces antes de consumir
    peek(): Pending | null {
      return pending;
    },
    // Por id, para que un consumo tardío no borre una entrega más nueva
    consume(id: number): void {
      if (pending?.id === id) pending = null;
    },
  };
}

export type SearchHandoff = ReturnType<typeof createSearchHandoff>;

type LaunchDependencies = {
  handoff: SearchHandoff;
  navigator: Pick<AppNavigator, "getPath" | "navigate">;
};

// Solo desde la página de inicio: una segunda pulsación ya ocurre en /map y dejaría una entrega para la próxima visita
export function launchSearch({ handoff, navigator }: LaunchDependencies, search: unknown): void {
  if (navigator.getPath() !== "/") return;
  handoff.offer(search);
  navigator.navigate("/map");
}
