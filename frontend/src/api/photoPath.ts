export type PhotoSize = "large" | "thumb";

export function photoPath(assetId: string, photoId: string, size: PhotoSize): string {
  return `/api/v1/public/assets/${encodeURIComponent(assetId)}/photos/${encodeURIComponent(photoId)}/${size}/`;
}
