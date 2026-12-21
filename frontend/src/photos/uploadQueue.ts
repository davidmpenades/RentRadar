import type { PhotoFailure } from "../api/assetPhotos";

// La cola solo guarda ids y estados: los ficheros viven fuera, junto a quien los sube
export const MAX_PHOTOS_PER_ASSET = 10;

export type QueueItem =
  | { id: string; status: "queued" }
  | { id: string; status: "uploading" }
  // El orden en que el servidor las recibió, para saber cuál es la portada
  | { id: string; status: "uploaded"; order: number }
  | { id: string; status: "failed"; failure: PhotoFailure }
  // La respuesta se perdió: pudo guardarse y nunca se reintenta sola
  | { id: string; status: "unknown" };

export type QueueState = { items: readonly QueueItem[]; uploadedCount: number };

export type QueueAction =
  | { type: "add"; ids: readonly string[]; serverPhotos: number }
  | { type: "start"; id: string }
  | { type: "uploaded"; id: string }
  | { type: "failed"; id: string; failure: PhotoFailure }
  | { type: "lost"; id: string }
  | { type: "retry"; id: string }
  | { type: "remove"; id: string };

export const initialQueue: QueueState = { items: [], uploadedCount: 0 };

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

// Con fotos en el servidor la portada ya existe: sin ninguna, es la primera que llegó a subirse
export function coverId(state: QueueState, serverPhotos: number): string | null {
  if (serverPhotos > 0) return null;
  let cover: { id: string; order: number } | null = null;
  for (const item of state.items) {
    if (item.status === "uploaded" && (cover === null || item.order < cover.order)) cover = { id: item.id, order: item.order };
  }
  return cover?.id ?? null;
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
    case "uploaded": {
      const next = replace(state, action.id, "uploading", () => ({ id: action.id, status: "uploaded", order: state.uploadedCount }));
      return next === state ? state : { ...next, uploadedCount: state.uploadedCount + 1 };
    }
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
