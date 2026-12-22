import { useEffect, useId, useLayoutEffect, useRef, useState, type KeyboardEvent, type PointerEvent } from "react";

import { es } from "../i18n/es";
import {
  canEdit,
  canRotate,
  editorReducer,
  frameKeyAction,
  initialEditor,
  renderTransform,
  resizeStep,
  rotatedSize,
  type EditorAction,
  type EditorState,
} from "./frame";
import { photoMessage, type PhotoMessageCode } from "./photoMessages";
import { createBrowserPhotoPreparer, type OpenedPhoto, type PreparedPhoto } from "./photoPreparer";
import { handleDialogCancel } from "./dialogCancel";
import { PhotoPreviews } from "./PhotoPreviews";

type PhotoEditorProps = {
  file: File;
  onUse: (photo: PreparedPhoto) => void;
  onChoose: (file: File) => void;
  onClose: () => void;
};

// Cada estado recuerda de qué fichero es: al sustituirlo, el anterior deja de valer sin más
type Loaded =
  | { file: File; kind: "failed"; code: PhotoMessageCode }
  | { file: File; kind: "ready"; photo: OpenedPhoto<ImageBitmap>; editor: EditorState };

type Drag = { pointerId: number; mode: "move" | "resize"; x: number; y: number; scale: number; from: EditorState };

export function PhotoEditor({ file, onUse, onChoose, onClose }: PhotoEditorProps) {
  const [preparer] = useState(createBrowserPhotoPreparer);
  const [loaded, setLoaded] = useState<Loaded | null>(null);
  const [preparing, setPreparing] = useState(false);
  const dialogRef = useRef<HTMLDialogElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const frameRef = useRef<HTMLDivElement>(null);
  const drag = useRef<Drag | null>(null);
  // Dos pulsaciones en el mismo instante no preparan dos veces
  const busy = useRef(false);
  const titleId = useId();
  const helpId = useId();

  const current = loaded?.file === file ? loaded : null;
  const ready = current?.kind === "ready" ? current : null;

  // Se cierra antes de quitarlo del documento para que el navegador devuelva el foco
  useLayoutEffect(() => {
    const dialog = dialogRef.current;
    if (dialog && !dialog.open) dialog.showModal();
    return () => dialog?.close();
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    let opened: OpenedPhoto<ImageBitmap> | null = null;
    preparer.open(file, controller.signal).then(
      (outcome) => {
        if (outcome.kind === "failed") {
          if (!controller.signal.aborted) setLoaded({ file, kind: "failed", code: outcome.reason });
          return;
        }
        if (controller.signal.aborted) return outcome.photo.dispose();
        if (!canEdit(outcome.photo.size)) {
          outcome.photo.dispose();
          return setLoaded({ file, kind: "failed", code: "crop_too_small" });
        }
        opened = outcome.photo;
        setLoaded({ file, kind: "ready", photo: opened, editor: initialEditor(opened.size) });
      },
      () => {
        // El motivo no se escribe en la consola: puede llevar el nombre del fichero
        if (!controller.signal.aborted) setLoaded({ file, kind: "failed", code: "unreadable" });
      },
    );
    return () => {
      controller.abort();
      opened?.dispose();
    };
  }, [file, preparer]);

  const photo = ready?.photo;
  const turns = ready?.editor.turns;

  // La imagen de trabajo se pinta girada; el marco va encima en porcentajes
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas || !photo || turns === undefined) return;
    const working = { width: photo.working.width, height: photo.working.height };
    const shown = rotatedSize(working, turns);
    canvas.width = shown.width;
    canvas.height = shown.height;
    const context = canvas.getContext("2d");
    if (context === null) return;
    context.setTransform(...renderTransform({ x: 0, y: 0, ...shown }, turns, working, shown.width));
    context.drawImage(photo.working, 0, 0);
  }, [photo, turns]);

  useEffect(() => {
    if (photo) frameRef.current?.focus();
  }, [photo]);

  const apply = (action: EditorAction, from?: EditorState) => {
    if (preparing) return;
    setLoaded((value) => (value?.kind === "ready" ? { ...value, editor: editorReducer(from ?? value.editor, action) } : value));
  };

  const onKeyDown = (event: KeyboardEvent) => {
    if (!ready || event.ctrlKey || event.metaKey || event.altKey) return;
    const action = frameKeyAction(event.key, event.shiftKey, ready.editor);
    if (action === null) return;
    event.preventDefault();
    apply(action);
  };

  const startDrag = (mode: Drag["mode"], event: PointerEvent<HTMLElement>) => {
    const box = canvasRef.current?.getBoundingClientRect();
    if (!ready || !box || box.width === 0) return;
    event.stopPropagation();
    event.currentTarget.setPointerCapture(event.pointerId);
    const shown = rotatedSize(ready.editor.size, ready.editor.turns);
    drag.current = { pointerId: event.pointerId, mode, x: event.clientX, y: event.clientY, scale: shown.width / box.width, from: ready.editor };
  };

  const onPointerMove = (event: PointerEvent) => {
    const start = drag.current;
    if (!start || start.pointerId !== event.pointerId) return;
    const dx = (event.clientX - start.x) * start.scale;
    const dy = (event.clientY - start.y) * start.scale;
    // El marco crece desde el centro: la esquina sigue al puntero con el doble de su avance
    apply(start.mode === "move" ? { type: "move", dx, dy } : { type: "resize", width: start.from.frame.width + 2 * dx }, start.from);
  };

  const endDrag = () => {
    drag.current = null;
  };

  const confirm = () => {
    if (!ready || busy.current) return;
    busy.current = true;
    setPreparing(true);
    const settle = () => {
      busy.current = false;
      setPreparing(false);
    };
    ready.photo.prepare(ready.editor.frame, ready.editor.turns).then(
      (outcome) => {
        settle();
        // Si entretanto se sustituyó o se cerró, este resultado ya no vale
        if (!dialogRef.current?.open) return;
        if (outcome.kind === "prepared") onUse(outcome.photo);
        else setLoaded({ file, kind: "failed", code: outcome.reason });
      },
      () => {
        settle();
        setLoaded({ file, kind: "failed", code: "cannotPrepare" });
      },
    );
  };

  const shown = ready ? rotatedSize(ready.editor.size, ready.editor.turns) : null;
  const percent = (value: number, total: number) => `${(value / total) * 100}%`;
  const text = es.ownAsset.editor;

  return (
    <dialog
      ref={dialogRef}
      aria-labelledby={titleId}
      onCancel={(event) => handleDialogCancel(event, onClose)}
      className="fixed inset-0 m-0 h-dvh max-h-none w-screen max-w-none overflow-y-auto bg-night p-3 text-ink [@media(max-height:26rem)]:p-2"
    >
      <div className="mx-auto grid max-w-[75rem] gap-3 sm:h-full sm:grid-cols-[minmax(0,1fr)_18rem]">
        <div className="flex min-h-0 min-w-0 items-center justify-center">
          {ready && shown ? (
            <div className="relative w-fit overflow-hidden select-none">
              <canvas ref={canvasRef} aria-hidden="true" className="block max-h-[55dvh] max-w-full sm:max-h-[calc(100dvh-1.5rem)]" />
              <div
                ref={frameRef}
                role="application"
                tabIndex={0}
                aria-label={text.frameLabel}
                aria-describedby={helpId}
                onKeyDown={onKeyDown}
                onPointerDown={(event) => startDrag("move", event)}
                onPointerMove={onPointerMove}
                onPointerUp={endDrag}
                onPointerCancel={endDrag}
                style={{
                  left: percent(ready.editor.frame.x, shown.width),
                  top: percent(ready.editor.frame.y, shown.height),
                  width: percent(ready.editor.frame.width, shown.width),
                  height: percent(ready.editor.frame.height, shown.height),
                }}
                className="absolute cursor-move touch-none border-2 border-white shadow-[0_0_0_9999px_rgb(0_0_0/0.6)] focus-visible:outline-4 focus-visible:outline-offset-[-6px] focus-visible:outline-accent"
              >
                {/* Solo para puntero: con teclado, + y − y sus botones hacen lo mismo */}
                <span
                  aria-hidden="true"
                  onPointerDown={(event) => startDrag("resize", event)}
                  className="absolute right-0 bottom-0 grid size-11 cursor-nwse-resize touch-none place-items-end p-1"
                >
                  <span className="size-4 border-r-4 border-b-4 border-accent" />
                </span>
              </div>
            </div>
          ) : (
            <p role={current ? "alert" : "status"} className="max-w-prose text-center">
              {current?.kind === "failed" ? photoMessage({ code: current.code }).text : text.opening}
            </p>
          )}
        </div>
        <div className="flex flex-col justify-center gap-3 [@media(max-height:26rem)]:gap-2">
          <h2 id={titleId} className="text-xl font-bold">
            {text.title}
          </h2>
          <p id={helpId} className="sr-only">
            {text.help}
          </p>
          {ready && (
            <>
              <PhotoPreviews working={ready.photo.working} editor={ready.editor} />
              <div className="grid grid-cols-[auto_auto_1fr] gap-2">
                <button
                  type="button"
                  aria-label={text.smaller}
                  onClick={() => apply({ type: "resize", width: ready.editor.frame.width - resizeStep(shown!) })}
                  className="btn btn-secondary"
                >
                  −
                </button>
                <button
                  type="button"
                  aria-label={text.larger}
                  onClick={() => apply({ type: "resize", width: ready.editor.frame.width + resizeStep(shown!) })}
                  className="btn btn-secondary"
                >
                  +
                </button>
                <button type="button" aria-disabled={!canRotate(ready.editor)} onClick={() => apply({ type: "rotate" })} className="btn btn-secondary">
                  {text.rotate}
                </button>
              </div>
            </>
          )}
          <div className="grid grid-cols-2 gap-2">
            <label aria-disabled={preparing} className="btn btn-secondary relative px-2! has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-accent">
              {text.chooseAnother}
              <input
                type="file"
                accept="image/*"
                // Sustituirla a medio preparar dejaría pasar la anterior
                disabled={preparing}
                className="sr-only"
                onChange={(event) => {
                  const next = event.target.files?.[0];
                  event.target.value = "";
                  if (next) onChoose(next);
                }}
              />
            </label>
            <button type="button" onClick={onClose} className="btn btn-secondary px-2!">
              {text.cancel}
            </button>
          </div>
          {ready && (
            <button type="button" aria-disabled={preparing} onClick={confirm} className="btn btn-primary">
              {preparing ? text.preparing : text.use}
            </button>
          )}
        </div>
      </div>
    </dialog>
  );
}
