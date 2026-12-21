import type { RefObject } from "react";

import pin from "../assets/cover/pin.webp?no-inline";
import { es } from "../i18n/es";

type CoverPinProps = {
  boxRef: RefObject<HTMLDivElement | null>;
  endless: boolean;
  frozen: boolean;
};

// Una elipse por estado de la onda: el CSS mueve cada una al estado siguiente en cada ciclo
const RIPPLES = [0, 1, 2, 3];

// El pin es una imagen y las ondas, elipses de la página; el CSS mueve las dos
export function CoverPin({ boxRef, endless, frozen }: CoverPinProps) {
  const classes = ["cover-pin", endless ? "is-endless" : "", frozen ? "is-frozen" : ""].filter(Boolean).join(" ");
  return (
    <div ref={boxRef} aria-hidden="true" className={classes}>
      <div className="cover-ripples">
        {RIPPLES.map((index) => (
          <span key={index} className={`cover-ripple cover-ripple-${index}`} />
        ))}
      </div>
      <img src={pin} alt="" width={480} height={453} />
    </div>
  );
}

type PinPauseButtonProps = {
  paused: boolean;
  onToggle: () => void;
};

// El icono muestra la acción que hará el botón, no el estado en que está
export function PinPauseButton({ paused, onToggle }: PinPauseButtonProps) {
  return (
    <button type="button" aria-label={paused ? es.pin.resume : es.pin.pause} onClick={onToggle} className="cover-pause">
      <svg aria-hidden="true" viewBox="0 0 24 24" width="24" height="24" fill="currentColor">
        {paused ? <path d="M8 5v14l11-7z" /> : <path d="M7 5h3.5v14H7zM13.5 5H17v14h-3.5z" />}
      </svg>
    </button>
  );
}
