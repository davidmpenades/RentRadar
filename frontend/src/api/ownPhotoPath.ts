import type { PhotoSize } from "./photoPath";

const PUBLIC_ID = /^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/;

// Los identificadores salen de la API ya validados; si alguno no tiene la forma de un UUID es un error del código
export function ownPhotoPath(assetId: string, photoId: string, size: PhotoSize): string {
  if (!PUBLIC_ID.test(assetId) || !PUBLIC_ID.test(photoId)) {
    throw new RangeError("El identificador de la foto propia no es un UUID");
  }
  return `/api/v1/me/assets/${assetId}/photos/${photoId}/${size}/`;
}
