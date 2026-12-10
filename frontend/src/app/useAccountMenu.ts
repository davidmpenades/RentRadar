import { useCallback, useEffect, useRef, useState, type FocusEvent, type RefObject } from "react";

import { nextMenuStep, type MenuEvent } from "./accountMenu";

// Conecta la función pura del menú con el documento y la ventana, y solo mientras está abierto
export function useAccountMenu(buttonRef: RefObject<HTMLButtonElement | null>) {
  const [open, setOpen] = useState(false);
  // El estado del render llega viejo a un evento que salta dentro de otro: devolver el foco al botón dispara onBlur antes de repintar
  const openRef = useRef(false);
  const containerRef = useRef<HTMLDivElement>(null);

  const dispatch = useCallback(
    (event: MenuEvent) => {
      const step = nextMenuStep(openRef.current, event);
      openRef.current = step.open;
      setOpen(step.open);
      if (step.focusButton) buttonRef.current?.focus();
    },
    [buttonRef],
  );

  useEffect(() => {
    if (!open) return;
    const contains = (node: EventTarget | null) => node instanceof Node && !!containerRef.current?.contains(node);
    const onPointerDown = (event: PointerEvent) => dispatch({ type: "pointerDown", inside: contains(event.target) });
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") dispatch({ type: "escape" });
    };
    const onResize = () => dispatch({ type: "resize", focusInside: contains(document.activeElement) });
    // En captura: otros elementos pueden frenar el evento antes de que llegue al documento
    document.addEventListener("pointerdown", onPointerDown, true);
    document.addEventListener("keydown", onKeyDown);
    window.addEventListener("resize", onResize);
    return () => {
      document.removeEventListener("pointerdown", onPointerDown, true);
      document.removeEventListener("keydown", onKeyDown);
      window.removeEventListener("resize", onResize);
    };
  }, [open, dispatch]);

  const onBlur = useCallback(
    (event: FocusEvent<HTMLDivElement>) => {
      const next = event.relatedTarget;
      const destination = next === null ? "none" : event.currentTarget.contains(next) ? "inside" : "outside";
      dispatch({ type: "focusOut", destination });
    },
    [dispatch],
  );

  return {
    open,
    containerRef,
    onBlur,
    toggle: () => dispatch({ type: "toggle" }),
    optionActivated: () => dispatch({ type: "optionActivated" }),
  };
}
