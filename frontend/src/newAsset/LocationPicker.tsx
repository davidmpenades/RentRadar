import { useMemo, type RefObject } from "react";

import { es } from "../i18n/es";
import type { GeoPoint } from "../map/geodesy";
import { PlaceField } from "../search/PlaceField";
import { usePlaceSuggestions, type PlaceUserEvent } from "../search/usePlaceSuggestions";
import type { LocationAction, LocationState } from "./locationState";
import { PickerMap } from "./PickerMap";

type LocationPickerProps = {
  location: LocationState;
  radius: number;
  error: string | undefined;
  attempt: number;
  inputRef: RefObject<HTMLInputElement | null>;
  dispatch: (action: LocationAction) => void;
};

export function LocationPicker({ location, radius, error, attempt, inputRef, dispatch }: LocationPickerProps) {
  // El municipio se puede elegir aunque no haya mapa: su centro ya es el punto
  const bridge = useMemo(
    () => ({ isMapReady: () => true, onCenter: (municipality: Extract<LocationAction, { type: "chosen" }>["municipality"]) => dispatch({ type: "chosen", municipality }) }),
    [dispatch],
  );
  const place = usePlaceSuggestions(bridge);
  const { municipality, point, mapFailed, pins } = location;
  const center = useMemo<GeoPoint | null>(
    () => (municipality ? { latitude: municipality.latitude, longitude: municipality.longitude } : null),
    [municipality],
  );

  const dispatchPlace = (event: PlaceUserEvent) => {
    if (event.type === "edited" || event.type === "clear") dispatch({ type: "cleared" });
    place.dispatch(event);
  };

  return (
    <div className="grid gap-3">
      <p className="text-muted">{es.newAsset.location.help}</p>
      <PlaceField
        state={place.state}
        placement="belowField"
        warning={error ? { message: error, attempt } : undefined}
        inputRef={inputRef}
        dispatch={dispatchPlace}
      />
      {center && point && !mapFailed && (
        <>
          <p className="text-sm text-muted">{es.newAsset.location.mapHelp}</p>
          <PickerMap
            center={center}
            point={point}
            radius={radius}
            onPin={(next) => dispatch({ type: "pinned", point: next })}
            onFailed={() => dispatch({ type: "mapFailed" })}
          />
        </>
      )}
      {municipality && mapFailed && <p>{es.newAsset.location.noMap}</p>}
      <div role="status" aria-live="polite" className="text-sm">
        {/* La clave cambia con cada vez: así se vuelve a anunciar */}
        {pins > 0 && <span key={pins}>{es.newAsset.location.pinned}</span>}
      </div>
    </div>
  );
}
