import { useEffect, useId, useRef, type ReactNode } from "react";

type ConfirmDialogProps = {
  open: boolean;
  title: string;
  // La descripción que el lector de pantalla lee tras el título
  children: ReactNode;
  confirmLabel: string;
  cancelLabel: string;
  onConfirm: () => void;
  onCancel: () => void;
};

// El estado de abierto vive en quien lo usa: el diálogo solo lo refleja con showModal y close,
// y el navegador devuelve el foco a quien lo abrió al cerrarse
export function ConfirmDialog({ open, title, children, confirmLabel, cancelLabel, onConfirm, onCancel }: ConfirmDialogProps) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const titleId = useId();
  const bodyId = useId();

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    if (open && !dialog.open) dialog.showModal();
    else if (!open && dialog.open) dialog.close();
  }, [open]);

  return (
    <dialog
      ref={dialogRef}
      aria-labelledby={titleId}
      aria-describedby={bodyId}
      // Escape no cierra por su cuenta: avisa a quien lo usa, que decide y lo cierra por el estado
      onCancel={(event) => {
        event.preventDefault();
        onCancel();
      }}
      className="m-auto w-[min(26rem,calc(100%-2rem))] rounded-surface border border-line bg-surface p-5 text-ink backdrop:bg-night/75"
    >
      <div className="grid gap-4">
        <h2 id={titleId} className="text-xl font-bold text-balance">
          {title}
        </h2>
        <div id={bodyId} className="grid gap-2 wrap-anywhere">
          {children}
        </div>
        <div className="flex flex-wrap justify-end gap-3">
          {/* Primero, para que reciba el foco al abrir: lo seguro es no hacer nada */}
          <button type="button" onClick={onCancel} className="btn btn-secondary">
            {cancelLabel}
          </button>
          <button type="button" onClick={onConfirm} className="btn btn-primary">
            {confirmLabel}
          </button>
        </div>
      </div>
    </dialog>
  );
}
