import { useEffect, type RefObject } from "react";

import { freeZoneTop } from "./freeZoneTop";

const MAP_CONTROLS = ".maplibregl-ctrl-top-right";
const MAP_CONTAINER = ".maplibregl-map";
// Un mapa dentro de un formulario se desplaza con él y no reserva sitio para los avisos
const INLINE_MAP = "[data-inline-map]";

// Escribe en la zona dónde acaban el zoom y la atribución; va por style y no por estado de React para no repintar la página cuando cambia
export function useFreeZoneTop(zoneRef: RefObject<HTMLElement | null>) {
  useEffect(() => {
    const zone = zoneRef.current;
    if (!zone) return;
    let controls: Element | null = null;
    let mapContainer: Element | null = null;
    let published: number | null = null;

    const publish = () => {
      const freeTop = freeZoneTop(controls?.getBoundingClientRect().bottom ?? null, zone.getBoundingClientRect().top);
      if (freeTop === published) return;
      published = freeTop;
      zone.style.setProperty("--free-top", `${freeTop}px`);
    };

    const resizeObserver = new ResizeObserver(publish);
    // Los controles nacen y mueren con el mapa; se observa también su contenedor, porque plegar la barra los mueve sin cambiar su tamaño
    const findControls = () => {
      const found = [...zone.querySelectorAll(MAP_CONTROLS)].find((element) => !element.closest(INLINE_MAP)) ?? null;
      if (found === controls) return;
      if (controls) resizeObserver.unobserve(controls);
      if (mapContainer) resizeObserver.unobserve(mapContainer);
      controls = found;
      mapContainer = found?.closest(MAP_CONTAINER) ?? null;
      if (controls) resizeObserver.observe(controls);
      if (mapContainer) resizeObserver.observe(mapContainer);
      publish();
    };

    const mutationObserver = new MutationObserver(findControls);
    resizeObserver.observe(zone);
    mutationObserver.observe(zone, { childList: true, subtree: true });
    findControls();

    return () => {
      mutationObserver.disconnect();
      resizeObserver.disconnect();
      zone.style.removeProperty("--free-top");
    };
  }, [zoneRef]);
}
