export type MenuEvent =
  | { type: "toggle" }
  | { type: "escape" }
  | { type: "pointerDown"; inside: boolean }
  // Hacia dónde va el foco; «none» es un destino desconocido, como un clic que no enfoca
  | { type: "focusOut"; destination: "inside" | "outside" | "none" }
  | { type: "optionActivated" }
  | { type: "resize"; focusInside: boolean };

export type MenuStep = { open: boolean; focusButton: boolean };

// Función pura del menú de la cuenta: qué pasa con el menú y si el foco vuelve al botón
export function nextMenuStep(open: boolean, event: MenuEvent): MenuStep {
  switch (event.type) {
    case "toggle":
      return { open: !open, focusButton: false };
    case "escape":
      return { open: false, focusButton: open };
    case "pointerDown":
      // Fuera, el foco lo lleva el propio clic a donde cae
      return { open: open && event.inside, focusButton: false };
    case "focusOut":
      // Sin destino no se cierra: en Safari y Firefox de Mac un clic en una opción no enfoca y la cerraría antes de activarla
      return { open: open && event.destination !== "outside", focusButton: false };
    case "optionActivated":
      return { open: false, focusButton: true };
    case "resize":
      return { open: false, focusButton: open && event.focusInside };
  }
}
