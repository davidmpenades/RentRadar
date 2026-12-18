export type Chunk = { id: string; payload: number; size: number };
type Size = { width: number; height: number };
export type ImageHeader = Size & { alphaIndicator: boolean };

const RIFF_HEADER_BYTES = 12;
const CHUNK_HEADER_BYTES = 8;
const VP8_HEADER_BYTES = 10;
const VP8L_HEADER_BYTES = 5;

function fourCC(view: DataView, offset: number): string {
  let text = "";
  for (let i = 0; i < 4; i += 1) text += String.fromCharCode(view.getUint8(offset + i));
  return text;
}

// Los tamaños se operan como números sin signo: 0xFFFFFFFF nunca puede volverse negativo
export function readChunks(view: DataView): Chunk[] | null {
  const chunks: Chunk[] = [];
  let position = RIFF_HEADER_BYTES;
  while (position < view.byteLength) {
    if (position + CHUNK_HEADER_BYTES > view.byteLength) return null;
    const size = view.getUint32(position + 4, true);
    const end = position + CHUNK_HEADER_BYTES + size + (size % 2);
    if (end > view.byteLength) return null;
    chunks.push({ id: fourCC(view, position), payload: position + CHUNK_HEADER_BYTES, size });
    position = end;
  }
  return chunks;
}

// Fotograma clave con la firma 9D 01 2A; ancho y alto en los 14 bits bajos
function readLossyHeader(view: DataView, { payload, size }: Chunk): ImageHeader | null {
  if (size < VP8_HEADER_BYTES) return null;
  const isKeyFrame = (view.getUint8(payload) & 0x01) === 0;
  const hasSignature =
    view.getUint8(payload + 3) === 0x9d && view.getUint8(payload + 4) === 0x01 && view.getUint8(payload + 5) === 0x2a;
  if (!isKeyFrame || !hasSignature) return null;
  return {
    width: view.getUint16(payload + 6, true) & 0x3fff,
    height: view.getUint16(payload + 8, true) & 0x3fff,
    alphaIndicator: false,
  };
}

// Byte 0x2F y 32 bits: ancho menos uno, alto menos uno, indicador de alfa y versión
function readLosslessHeader(view: DataView, { payload, size }: Chunk): ImageHeader | null {
  if (size < VP8L_HEADER_BYTES || view.getUint8(payload) !== 0x2f) return null;
  const bits = view.getUint32(payload + 1, true);
  if (bits >>> 29 !== 0) return null;
  return {
    width: (bits & 0x3fff) + 1,
    height: ((bits >>> 14) & 0x3fff) + 1,
    alphaIndicator: ((bits >>> 28) & 0x01) === 1,
  };
}

export const readImageHeader = (view: DataView, image: Chunk) =>
  image.id === "VP8L" ? readLosslessHeader(view, image) : readLossyHeader(view, image);
