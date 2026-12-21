import type { RefObject } from "react";

import pin from "../assets/cover/pin.webp?no-inline";
import { es } from "../i18n/es";

type CoverPinProps = {
  boxRef: RefObject<HTMLDivElement | null>;
  canvasRef: RefObject<HTMLCanvasElement | null>;
  is3d: boolean;
  frozen: boolean;
};

// Una elipse por estado de la onda: el CSS mueve cada una al estado siguiente en cada ciclo
const RIPPLES = [0, 1, 2, 3];

// La imagen está siempre; el lienzo la sustituye cuando el 3D ya ha pintado. Las ondas son las mismas con las dos
export function CoverPin({ boxRef, canvasRef, is3d, frozen }: CoverPinProps) {
  const classes = ["cover-pin", is3d ? "is-3d" : "", frozen ? "is-frozen" : ""].filter(Boolean).join(" ");
  return (
    <div ref={boxRef} aria-hidden="true" className={classes}>
      {/* Con otra clave al pasar a 3D o volver a la imagen, las ondas empiezan de nuevo a la vez que el pin */}
      <div key={is3d ? "live" : "once"} className="cover-ripples">
        {RIPPLES.map((index) => (
          <span key={index} className={`cover-ripple cover-ripple-${index}`} />
        ))}
      </div>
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
