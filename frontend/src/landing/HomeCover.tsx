import kayak960 from "../assets/cover/kayak-960.webp?no-inline";
import kayak1600 from "../assets/cover/kayak-1600.webp?no-inline";
import pin from "../assets/cover/pin.webp?no-inline";
import pool from "../assets/landing/pool.webp?no-inline";
import sportsArea from "../assets/landing/sports-area.webp?no-inline";
import { es } from "../i18n/es";

// Portada recogida: la foto a sangre con el titular, el pin y dos fotos con giro, todo decorativo menos el titular
export function HomeCover() {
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
            <img src={pool} alt="" width={640} height={640} />
          </div>
          {/* Con lazy y oculta por debajo de 900 px, ahí no se pide */}
          <div aria-hidden="true" className="cover-photo cover-photo-2">
            <img src={sportsArea} alt="" width={640} height={640} loading="lazy" />
          </div>
          <div className="cover-inner">
            <img src={pin} alt="" width={480} height={453} aria-hidden="true" className="cover-pin" />
            <div className="cover-text">
              <h1 className="cover-title">{es.home.title}</h1>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
