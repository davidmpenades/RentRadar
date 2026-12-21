import type { RefObject } from "react";

import kayak960 from "../assets/cover/kayak-960.webp?no-inline";
import kayak1600 from "../assets/cover/kayak-1600.webp?no-inline";
import barbecue from "../assets/landing/barbecue.webp?no-inline";
import boat from "../assets/landing/boat.webp?no-inline";
import { es } from "../i18n/es";
import { CoverPin, PinPauseButton } from "./CoverPin";
import { usePin3d } from "./pin/usePin3d";

type HomeCoverProps = {
  scrollRef: RefObject<HTMLElement | null>;
  sheetRef: RefObject<HTMLElement | null>;
};

// Portada recogida: la foto a sangre con el titular, el pin y dos fotos con giro, todo decorativo menos el titular
export function HomeCover({ scrollRef, sheetRef }: HomeCoverProps) {
  const pin3d = usePin3d({ scrollRef, sheetRef });
  return (
    <div className="cover">
      <div className="cover-stage">
        <div aria-hidden="true" className="cover-bg">
          <img
            srcSet={`${kayak960} 960w, ${kayak1600} 1600w`}
            sizes="100vw"
            src={kayak1600}
            alt=""
            width={1600}
            height={1200}
            fetchPriority="high"
          />
        </div>
        <div className="cover-front">
          <div aria-hidden="true" className="cover-photo cover-photo-1">
            <img src={barbecue} alt="" width={640} height={640} />
          </div>
          {/* Con lazy y oculta por debajo de 900 px, ahí no se pide */}
          <div aria-hidden="true" className="cover-photo cover-photo-2">
            <img src={boat} alt="" width={640} height={640} loading="lazy" />
          </div>
          <div className="cover-inner">
            <CoverPin boxRef={pin3d.boxRef} canvasRef={pin3d.canvasRef} is3d={pin3d.is3d} frozen={pin3d.frozen} />
            <div className="cover-text">
              <h1 className="cover-title">{es.home.title}</h1>
              <p className="cover-subtitle">{es.home.subtitle}</p>
            </div>
          </div>
          {pin3d.showsToggle && <PinPauseButton paused={pin3d.paused} onToggle={pin3d.toggle} />}
        </div>
      </div>
    </div>
  );
}
