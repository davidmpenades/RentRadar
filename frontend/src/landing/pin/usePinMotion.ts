import { useEffect, useReducer, useRef, type RefObject } from "react";

import { shouldLoopPin, type PinSignals } from "./pinDecision";
import { INITIAL_PIN_STATE, isMoving, pinOnScreen, pinReducer, showsToggle } from "./pinState";

// Se leen una sola vez al pintar la portada y no salen de esta función
function readPinSignals(): PinSignals {
  return {
    wide: window.matchMedia("(min-width: 900px)").matches,
    finePointer: window.matchMedia("(pointer: fine)").matches,
    reducedMotion: window.matchMedia("(prefers-reduced-motion: reduce)").matches,
    scrollEffect: CSS.supports("animation-timeline", "scroll()"),
  };
}

type PinMotionRefs = {
  scrollRef: RefObject<HTMLElement | null>;
  sheetRef: RefObject<HTMLElement | null>;
};

export function usePinMotion({ scrollRef, sheetRef }: PinMotionRefs) {
  const boxRef = useRef<HTMLDivElement>(null);
  const [state, dispatch] = useReducer(pinReducer, INITIAL_PIN_STATE);

  useEffect(() => {
    if (shouldLoopPin(readPinSignals())) dispatch({ type: "start" });
  }, []);

  const endless = state.endless;
  useEffect(() => {
    const box = boxRef.current;
    const scroller = scrollRef.current;
    const sheet = sheetRef.current;
    if (!endless || !box || !scroller || !sheet) return;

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
  }, [endless, scrollRef, sheetRef]);

  return {
    boxRef,
    endless,
    // Sin fin pero no en marcha (pausa, fuera de pantalla o pestaña oculta): el pin y las ondas se paran juntos
    frozen: endless && !isMoving(state),
    paused: state.paused,
    showsToggle: showsToggle(state),
    toggle: () => dispatch({ type: "toggle" }),
  };
}
