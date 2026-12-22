import type { PhotoFailure } from "../api/assetPhotos";

// La cola solo guarda ids y estados: los ficheros viven fuera, junto a quien los sube
export const MAX_PHOTOS_PER_ASSET = 10;

export type QueueItem =
  | { id: string; status: "queued" }
  | { id: string; status: "uploading" }
  | { id: string; status: "uploaded" }
  | { id: string; status: "failed"; failure: PhotoFailure }
  // La respuesta se perdió: pudo guardarse y nunca se reintenta sola
  | { id: string; status: "unknown" };

export type QueueState = { items: readonly QueueItem[] };

export type QueueAction =
  | { type: "add"; ids: readonly string[]; serverPhotos: number }
  | { type: "start"; id: string }
  | { type: "uploaded"; id: string }
  | { type: "failed"; id: string; failure: PhotoFailure }
  | { type: "lost"; id: string }
  | { type: "retry"; id: string }
  | { type: "remove"; id: string };

export const initialQueue: QueueState = { items: [] };

// Las subidas ya cuentan entre las del servidor; el resto sigue ocupando sitio hasta quitarla de la cola
export function remainingSlots(state: QueueState, serverPhotos: number): number {
  const waiting = state.items.filter((item) => item.status !== "uploaded").length;
  return Math.max(0, MAX_PHOTOS_PER_ASSET - serverPhotos - waiting);
}

// Una a la vez y en el orden de la selección
export function nextToUpload(state: QueueState): string | null {
  if (state.items.some((item) => item.status === "uploading")) return null;
  return state.items.find((item) => item.status === "queued")?.id ?? null;
}

function replace(state: QueueState, id: string, from: QueueItem["status"], to: (item: QueueItem) => QueueItem): QueueState {
  const target = state.items.find((item) => item.id === id);
  if (target?.status !== from) return state;
  return { ...state, items: state.items.map((item) => (item.id === id ? to(item) : item)) };
}

export function queueReducer(state: QueueState, action: QueueAction): QueueState {
  switch (action.type) {
    case "add": {
      const known = new Set(state.items.map((item) => item.id));
      const room = remainingSlots(state, action.serverPhotos);
      const fresh: QueueItem[] = [];
      for (const id of action.ids) {
        if (fresh.length >= room) break;
        if (known.has(id)) continue;
        known.add(id);
        fresh.push({ id, status: "queued" });
      }
      return fresh.length === 0 ? state : { ...state, items: [...state.items, ...fresh] };
    }
    case "start":
      return nextToUpload(state) === action.id ? replace(state, action.id, "queued", () => ({ id: action.id, status: "uploading" })) : state;
    case "uploaded":
      return replace(state, action.id, "uploading", () => ({ id: action.id, status: "uploaded" }));
    case "failed":
      return replace(state, action.id, "uploading", () => ({ id: action.id, status: "failed", failure: action.failure }));
    case "lost":
      return replace(state, action.id, "uploading", () => ({ id: action.id, status: "unknown" }));
    case "retry":
      return replace(state, action.id, "failed", () => ({ id: action.id, status: "queued" }));
    case "remove": {
      const target = state.items.find((item) => item.id === action.id);
      if (target === undefined || target.status === "uploading") return state;
      return { ...state, items: state.items.filter((item) => item.id !== action.id) };
    }
  }
}
