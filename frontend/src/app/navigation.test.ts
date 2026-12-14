import { describe, expect, it, vi } from "vitest";

import {
  closeConversationAction,
  closeDetailAction,
  createNavigator,
  FROM_INBOX_STATE,
  FROM_MAP_STATE,
  isPlainLeftClick,
} from "./navigation";

function fakeBrowser(initialPath: string, initialState: unknown = null) {
  let path = initialPath;
  let state = initialState;
  let popStateListener: (() => void) | null = null;
  const search = "?next=%2Fmessages";
  const history = {
    get state() {
      return state;
    },
    pushState: vi.fn((data: unknown, _unused: string, url: string) => {
      state = data;
      path = url;
    }),
    replaceState: vi.fn((data: unknown, _unused: string, url: string) => {
      state = data;
      path = url;
    }),
    // Atrás: el navegador vuelve a la entrada anterior y emite popstate
    back: vi.fn(() => {
      path = "/map";
      state = null;
      popStateListener?.();
    }),
  };
  const navigator = createNavigator({
    history,
    getPathname: () => path,
    getSearch: () => search,
    addPopStateListener: (listener) => {
      popStateListener = listener;
    },
  });
  // Simula Atrás o Adelante: el navegador ya cambió la dirección cuando emite popstate
  const goBackTo = (previous: string) => {
    path = previous;
    popStateListener?.();
  };
  return { history, navigator, goBackTo };
}

describe("createNavigator", () => {
  it("getPath devuelve la dirección actual del navegador", () => {
    const { navigator } = fakeBrowser("/map");
    expect(navigator.getPath()).toBe("/map");
  });

  it("getSearch devuelve la consulta actual del navegador", () => {
    const { navigator } = fakeBrowser("/login");
    expect(navigator.getSearch()).toBe("?next=%2Fmessages");
  });

  it("navigate añade una entrada al historial y avisa a quien escucha", () => {
    const { history, navigator } = fakeBrowser("/map");
    const listener = vi.fn();
    navigator.subscribe(listener);

    navigator.navigate("/register");

    expect(history.pushState).toHaveBeenCalledExactlyOnceWith(null, "", "/register");
    expect(history.replaceState).not.toHaveBeenCalled();
    expect(navigator.getPath()).toBe("/register");
    expect(listener).toHaveBeenCalledTimes(1);
  });

  it("navigate a la dirección actual no toca el historial ni avisa", () => {
    const { history, navigator } = fakeBrowser("/map");
    const listener = vi.fn();
    navigator.subscribe(listener);

    navigator.navigate("/map");

    expect(history.pushState).not.toHaveBeenCalled();
    expect(history.replaceState).not.toHaveBeenCalled();
    expect(listener).not.toHaveBeenCalled();
  });

  it("replace sustituye la entrada actual, sin añadir otra, y avisa", () => {
    const { history, navigator } = fakeBrowser("/register");
    const listener = vi.fn();
    navigator.subscribe(listener);

    navigator.replace("/map");

    expect(history.replaceState).toHaveBeenCalledExactlyOnceWith(null, "", "/map");
    expect(history.pushState).not.toHaveBeenCalled();
    expect(navigator.getPath()).toBe("/map");
    expect(listener).toHaveBeenCalledTimes(1);
  });

  it("un popstate avisa a quien escucha sin tocar el historial", () => {
    const { history, navigator, goBackTo } = fakeBrowser("/register");
    const listener = vi.fn();
    navigator.subscribe(listener);

    goBackTo("/map");

    expect(listener).toHaveBeenCalledTimes(1);
    expect(navigator.getPath()).toBe("/map");
    expect(history.pushState).not.toHaveBeenCalled();
    expect(history.replaceState).not.toHaveBeenCalled();
  });

  it("avisa a todos los que escuchan", () => {
    const { navigator } = fakeBrowser("/map");
    const first = vi.fn();
    const second = vi.fn();
    navigator.subscribe(first);
    navigator.subscribe(second);

    navigator.navigate("/register");

    expect(first).toHaveBeenCalledTimes(1);
    expect(second).toHaveBeenCalledTimes(1);
  });

  it("quien se da de baja deja de recibir avisos", () => {
    const { navigator, goBackTo } = fakeBrowser("/map");
    const listener = vi.fn();
    const unsubscribe = navigator.subscribe(listener);

    unsubscribe();
    navigator.navigate("/register");
    navigator.replace("/map");
    goBackTo("/register");

    expect(listener).not.toHaveBeenCalled();
  });
});

describe("isPlainLeftClick", () => {
  const plain = { button: 0, metaKey: false, ctrlKey: false, shiftKey: false, altKey: false, defaultPrevented: false };

  it("un clic izquierdo sin modificadores es un clic simple", () => {
    expect(isPlainLeftClick(plain)).toBe(true);
  });

  it.each([
    ["el botón central", { button: 1 }],
    ["el botón derecho", { button: 2 }],
    ["Cmd", { metaKey: true }],
    ["Ctrl", { ctrlKey: true }],
    ["Mayúsculas", { shiftKey: true }],
    ["Alt", { altKey: true }],
    ["un evento ya cancelado", { defaultPrevented: true }],
  ])("con %s no lo es: el enlace sigue abriéndose como el navegador decida", (_label, change) => {
    expect(isPlainLeftClick({ ...plain, ...change })).toBe(false);
  });
});

describe("el estado de la entrada del historial", () => {
  it("navigate con estado lo guarda en la entrada nueva", () => {
    const { history, navigator } = fakeBrowser("/map");

    navigator.navigate("/map/assets/x", FROM_MAP_STATE);

    expect(history.pushState).toHaveBeenCalledExactlyOnceWith(FROM_MAP_STATE, "", "/map/assets/x");
    expect(navigator.getState()).toEqual({ fromMap: true });
  });

  it("navigate sin estado guarda null, como hasta ahora", () => {
    const { history, navigator } = fakeBrowser("/map", { fromMap: true });

    navigator.navigate("/profile");

    expect(history.pushState).toHaveBeenCalledExactlyOnceWith(null, "", "/profile");
    expect(navigator.getState()).toBeNull();
  });

  it("navigate a la dirección actual no cambia el estado", () => {
    const { history, navigator } = fakeBrowser("/map/assets/x", FROM_MAP_STATE);

    navigator.navigate("/map/assets/x");

    expect(history.pushState).not.toHaveBeenCalled();
    expect(navigator.getState()).toEqual({ fromMap: true });
  });

  it("replace deja el estado en null", () => {
    const { history, navigator } = fakeBrowser("/map/assets/x", FROM_MAP_STATE);

    navigator.replace("/map");

    expect(history.replaceState).toHaveBeenCalledExactlyOnceWith(null, "", "/map");
    expect(navigator.getState()).toBeNull();
  });

  it("getState lee el estado de la entrada actual, también al cargar la página", () => {
    const { navigator } = fakeBrowser("/map/assets/x", { fromMap: true });
    expect(navigator.getState()).toEqual({ fromMap: true });
  });
});

describe("back", () => {
  it("vuelve atrás en el historial y avisa a quien escucha por popstate", () => {
    const { history, navigator } = fakeBrowser("/map/assets/x", FROM_MAP_STATE);
    const listener = vi.fn();
    navigator.subscribe(listener);

    navigator.back();

    expect(history.back).toHaveBeenCalledTimes(1);
    expect(navigator.getPath()).toBe("/map");
    expect(listener).toHaveBeenCalledTimes(1);
    expect(history.pushState).not.toHaveBeenCalled();
    expect(history.replaceState).not.toHaveBeenCalled();
  });
});

describe("closeDetailAction", () => {
  it("vuelve atrás solo con el estado de haber llegado desde el mapa", () => {
    expect(closeDetailAction({ fromMap: true })).toBe("back");
    expect(closeDetailAction(FROM_MAP_STATE)).toBe("back");
  });

  it.each([
    null,
    undefined,
    {},
    { fromMap: false },
    { fromMap: "true" },
    { fromMap: 1 },
    { other: true },
    true,
    "fromMap",
    ["fromMap"],
    0,
  ])("va al mapa con el estado %j", (state) => {
    expect(closeDetailAction(state)).toBe("toMap");
  });
});

describe("closeConversationAction", () => {
  it("vuelve atrás solo con el estado de haber llegado desde la bandeja", () => {
    expect(closeConversationAction({ fromInbox: true })).toBe("back");
    expect(closeConversationAction(FROM_INBOX_STATE)).toBe("back");
  });

  it.each([null, undefined, {}, { fromInbox: false }, { fromInbox: "true" }, { fromInbox: 1 }, { fromMap: true }, true, "fromInbox", 0])(
    "va a la bandeja con el estado %j",
    (state) => {
      expect(closeConversationAction(state)).toBe("toInbox");
    },
  );
});
