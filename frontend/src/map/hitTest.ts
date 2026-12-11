import { haversineMeters, type GeoPoint } from "./geodesy";

type HitTarget = GeoPoint & { public_id: string; privacy_radius: number };

// Se mide contra los datos y no contra lo pintado: los círculos de la misma celda están deduplicados y no llevan identificador
export function assetsAtPoint(point: GeoPoint, assets: readonly HitTarget[]): string[] {
  return assets
    .filter((asset) => haversineMeters(point, asset) <= asset.privacy_radius)
    .map((asset) => asset.public_id);
}
