import { describe, expect, it, vi } from "vitest";

import { handleDialogCancel } from "./dialogCancel";

const cancelEvent = (fromDialog: boolean) => {
  const dialog = {};
  return { target: fromDialog ? dialog : {}, currentTarget: dialog, preventDefault: vi.fn() } as unknown as Parameters<typeof handleDialogCancel>[0];
};

describe("el cancel del editor", () => {
  it("el del propio diálogo (Escape) cierra el editor sin dejar que el navegador lo cierre solo", () => {
    const event = cancelEvent(true);
    const onClose = vi.fn();

    handleDialogCancel(event, onClose);

    expect(event.preventDefault).toHaveBeenCalledOnce();
    expect(onClose).toHaveBeenCalledOnce();
  });

  it("el que sube desde el selector de ficheros no lo cierra: se perdería el encuadre", () => {
    const onClose = vi.fn();

    handleDialogCancel(cancelEvent(false), onClose);

    expect(onClose).not.toHaveBeenCalled();
  });
});
