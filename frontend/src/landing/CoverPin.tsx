import type { RefObject } from "react";

import pin from "../assets/cover/pin.webp?no-inline";
import { es } from "../i18n/es";

type CoverPinProps = {
  boxRef: RefObject<HTMLDivElement | null>;
  canvasRef: RefObject<HTMLCanvasElement | null>;
  is3d: boolean;
};

// La imagen está siempre; el lienzo la sustituye cuando el 3D ya ha pintado
export function CoverPin({ boxRef, canvasRef, is3d }: CoverPinProps) {
  return (
    <div ref={boxRef} aria-hidden="true" className={is3d ? "cover-pin is-3d" : "cover-pin"}>
      <img src={pin} alt="" width={480} height={453} />
      <canvas ref={canvasRef} />
    </div>
  );
}

type PinPauseButtonProps = {
  paused: boolean;
  onToggle: () => void;
};

export function PinPauseButton({ paused, onToggle }: PinPauseButtonProps) {
  return (
    <button type="button" aria-pressed={paused} onClick={onToggle} className="cover-pause">
      {es.pin.pause}
    </button>
  );
}
