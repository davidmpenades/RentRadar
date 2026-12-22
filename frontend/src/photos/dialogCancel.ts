import type { SyntheticEvent } from "react";

// El selector de ficheros emite su propio cancel, que sube hasta el diálogo que lo contiene
export function handleDialogCancel(event: SyntheticEvent<HTMLDialogElement>, onClose: () => void): void {
  if (event.target !== event.currentTarget) return;
  event.preventDefault();
  onClose();
}
