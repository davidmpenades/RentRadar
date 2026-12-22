import { useEffect, useRef } from "react";

import { es } from "../i18n/es";
import { renderTransform, sourceRect, type EditorState, type Size } from "./frame";

// El mismo recorte y giro que se enviarán, dibujados desde la imagen de trabajo
const PREVIEW: Size = { width: 400, height: 300 };

function drawPreview(canvas: HTMLCanvasElement, working: ImageBitmap, { size, turns, frame }: EditorState): void {
  const context = canvas.getContext("2d");
  if (context === null) return;
  context.setTransform(...renderTransform(frame, turns, size, canvas.width));
  const area = sourceRect(frame, turns, size);
  const ratio = working.width / size.width;
  context.drawImage(working, area.x * ratio, area.y * ratio, area.width * ratio, area.height * ratio, area.x, area.y, area.width, area.height);
}

export function PhotoPreviews({ working, editor }: { working: ImageBitmap; editor: EditorState }) {
  const cardRef = useRef<HTMLCanvasElement>(null);
  const detailRef = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    if (cardRef.current) drawPreview(cardRef.current, working, editor);
    if (detailRef.current) drawPreview(detailRef.current, working, editor);
  }, [working, editor]);

  return (
    <div className="flex items-end gap-3">
      <figure className="grid shrink-0 gap-1">
        <canvas ref={cardRef} {...PREVIEW} aria-hidden="true" className="h-19 w-24 rounded-xl bg-neutral object-cover" />
        <figcaption className="text-sm text-muted">{es.ownAsset.editor.cardPreview}</figcaption>
      </figure>
      <figure className="grid w-full max-w-44 min-w-0 gap-1">
        <canvas ref={detailRef} {...PREVIEW} aria-hidden="true" className="aspect-[4/3] w-full rounded-xl bg-neutral" />
        <figcaption className="text-sm text-muted">{es.ownAsset.editor.detailPreview}</figcaption>
      </figure>
    </div>
  );
}
