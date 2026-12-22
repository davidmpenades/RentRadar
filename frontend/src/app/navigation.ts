type HistoryLike = {
  readonly state: unknown;
  back(): void;
  pushState(data: unknown, unused: string, url: string): void;
  replaceState(data: unknown, unused: string, url: string): void;
};

type NavigatorOptions = {
  history: HistoryLike;
  getPathname: () => string;
  getSearch: () => string;
  addPopStateListener: (listener: () => void) => void;
};

// Estado de la entrada de la ficha abierta desde el mapa: cerrar puede volver atrás
export const FROM_MAP_STATE = { fromMap: true } as const;

export function closeDetailAction(state: unknown): "back" | "toMap" {
  const fromMap = typeof state === "object" && state !== null && "fromMap" in state && state.fromMap === true;
  return fromMap ? "back" : "toMap";
}

// Estado de la conversación abierta desde la bandeja: volver puede ir atrás sin añadir entradas
export const FROM_INBOX_STATE = { fromInbox: true } as const;

export function closeConversationAction(state: unknown): "back" | "toInbox" {
  const fromInbox = typeof state === "object" && state !== null && "fromInbox" in state && state.fromInbox === true;
  return fromInbox ? "back" : "toInbox";
}

// Estado de la página de un bien al que se llega tras crearlo: solo sirve para anunciarlo
export const JUST_CREATED_STATE = { justCreated: true } as const;

export function wasJustCreated(state: unknown): boolean {
  return typeof state === "object" && state !== null && "justCreated" in state && state.justCreated === true;
}

export type AppNavigator = {
  getPath(): string;
  getSearch(): string;
  navigate(path: string, state?: unknown): void;
  replace(path: string): void;
  back(): void;
  getState(): unknown;
  subscribe(listener: () => void): () => void;
};

type ClickLike = {
  button: number;
  metaKey: boolean;
  ctrlKey: boolean;
  shiftKey: boolean;
  altKey: boolean;
  defaultPrevented: boolean;
};

export function createNavigator({ history, getPathname, getSearch, addPopStateListener }: NavigatorOptions): AppNavigator {
  const listeners = new Set<() => void>();
  const notify = () => {
    for (const listener of listeners) listener();
  };
  // pushState y replaceState no emiten popstate: se avisa a mano
  addPopStateListener(notify);

  return {
    getPath: getPathname,
    getSearch,
    navigate(path, state = null) {
      if (path === getPathname()) return;
      history.pushState(state, "", path);
      notify();
    },
    // popstate avisa a quien escucha; aquí no hay que notificar
    back() {
      history.back();
    },
    getState() {
      return history.state;
    },
    replace(path) {
      history.replaceState(null, "", path);
      notify();
    },
    subscribe(listener) {
      listeners.add(listener);
      return () => {
        listeners.delete(listener);
      };
    },
  };
}

// Con un modificador o con otro botón, el enlace se abre como decida el navegador (otra pestaña, otra ventana)
export function isPlainLeftClick(event: ClickLike): boolean {
  return (
    event.button === 0 &&
    !event.metaKey &&
    !event.ctrlKey &&
    !event.shiftKey &&
    !event.altKey &&
    !event.defaultPrevented
  );
}
