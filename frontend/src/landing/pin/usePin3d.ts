import { useEffect, useReducer, useRef, type RefObject } from "react";

import { saveDataOf, shouldLoadPin3d, type PinSignals } from "./pinDecision";
import type { PinScene } from "./pinScene";
import { INITIAL_PIN_STATE, isDrawing, pinOnScreen, pinReducer, showsToggle } from "./pinState";

// Se leen una sola vez al pintar la portada y no salen de esta función
function readPinSignals(): PinSignals {
  return {
    wide: window.matchMedia("(min-width: 900px)").matches,
    finePointer: window.matchMedia("(pointer: fine)").matches,
    reducedMotion: window.matchMedia("(prefers-reduced-motion: reduce)").matches,
    saveData: saveDataOf(navigator),
    scrollEffect: CSS.supports("animation-timeline", "scroll()"),
  };
}

// Three escribe en la consola si no hay contexto: se comprueba antes de descargarlo
function canCreateWebGl2(): boolean {
  try {
    const gl = document.createElement("canvas").getContext("webgl2");
    if (!gl) return false;
    gl.getExtension("WEBGL_lose_context")?.loseContext();
    return true;
  } catch {
    return false;
  }
}

type Pin3dRefs = {
  scrollRef: RefObject<HTMLElement | null>;
  sheetRef: RefObject<HTMLElement | null>;
};

export function usePin3d({ scrollRef, sheetRef }: Pin3dRefs) {
  const boxRef = useRef<HTMLDivElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const sceneRef = useRef<PinScene | null>(null);
  const [state, dispatch] = useReducer(pinReducer, INITIAL_PIN_STATE);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas || !shouldLoadPin3d(readPinSignals()) || !canCreateWebGl2()) return;

    let active = true;
    const fail = () => {
      active = false;
      sceneRef.current?.dispose();
      sceneRef.current = null;
      dispatch({ type: "failed" });
    };
    const onPreloadError = (event: Event) => {
      event.preventDefault();
      if (active) fail();
    };

    dispatch({ type: "start" });
    window.addEventListener("vite:preloadError", onPreloadError);
    import("./pinScene")
      .then(({ mountPinScene }) => {
        if (!active) return;
        sceneRef.current = mountPinScene(canvas, {
          preserveDrawingBuffer: false,
          pixelRatio: window.devicePixelRatio,
          onContextLost: fail,
        });
        dispatch({ type: "firstFrame" });
      })
      // Con preventDefault el import resuelve vacío y el desestructurado lanza: el fallo ya está tratado
      .catch(() => {
        if (active) fail();
      })
      .finally(() => window.removeEventListener("vite:preloadError", onPreloadError));

    return () => {
      active = false;
      window.removeEventListener("vite:preloadError", onPreloadError);
      sceneRef.current?.dispose();
      sceneRef.current = null;
    };
  }, []);

  const is3d = state.mode === "3d";
  useEffect(() => {
    const box = boxRef.current;
    const scroller = scrollRef.current;
    const sheet = sheetRef.current;
    if (!is3d || !box || !scroller || !sheet) return;

    let frame = 0;
    const measure = () => {
      frame = 0;
      const pin = box.getBoundingClientRect();
      const view = scroller.getBoundingClientRect();
      dispatch({
        type: "seen",
        onScreen: pinOnScreen({
          pinTop: pin.top,
          pinBottom: pin.bottom,
          viewTop: view.top,
          viewBottom: view.bottom,
          sheetTop: sheet.getBoundingClientRect().top,
          // La visibilidad se hereda del bloque que se desvanece al desplazar
          faded: getComputedStyle(box).visibility === "hidden",
        }),
      });
    };
    const schedule = () => {
      if (frame === 0) frame = requestAnimationFrame(measure);
    };
    const onVisibilityChange = () => dispatch({ type: "pageVisibility", hidden: document.hidden });

    scroller.addEventListener("scroll", schedule, { passive: true });
    window.addEventListener("resize", schedule);
    document.addEventListener("visibilitychange", onVisibilityChange);
    onVisibilityChange();
    schedule();
    return () => {
      cancelAnimationFrame(frame);
      scroller.removeEventListener("scroll", schedule);
      window.removeEventListener("resize", schedule);
      document.removeEventListener("visibilitychange", onVisibilityChange);
    };
  }, [is3d, scrollRef, sheetRef]);

  const drawing = isDrawing(state);
  useEffect(() => {
    sceneRef.current?.setDrawing(drawing);
  }, [drawing]);

  return {
    boxRef,
    canvasRef,
    is3d,
    // Con el 3D parado (pausa, fuera de pantalla o pestaña oculta) las ondas se paran con él
    frozen: is3d && !drawing,
    paused: state.paused,
    showsToggle: showsToggle(state),
    toggle: () => dispatch({ type: "toggle" }),
  };
}
