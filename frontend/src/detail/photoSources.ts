import { photoPath } from "../api/photoPath";

// Ancho de la miniatura que guarda el servidor
export const THUMB_WIDTH = 400;

export function photoSources(assetId: string, photo: { public_id: string; width: number }) {
  const large = photoPath(assetId, photo.public_id, "large");
  // Con una grande que no pasa de la miniatura, repetir el descriptor no aporta nada
  if (photo.width <= THUMB_WIDTH) return { src: large, srcSet: undefined };
  const thumb = photoPath(assetId, photo.public_id, "thumb");
  return { src: large, srcSet: `${thumb} ${THUMB_WIDTH}w, ${large} ${photo.width}w` };
}
