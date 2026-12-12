// Controles C0, DEL y C1: el navegador elimina tabuladores y saltos de línea al interpretar una dirección
function hasControlCharacter(value: string): boolean {
  for (let index = 0; index < value.length; index++) {
    const code = value.charCodeAt(index);
    if (code <= 0x1f || (code >= 0x7f && code <= 0x9f)) return true;
  }
  return false;
}

// Destino válido: ruta relativa que empieza por una sola barra, sin esquema, sin host y sin barra invertida
export function validReturnPath(raw: unknown): string | null {
  if (typeof raw !== "string") return null;
  if (!raw.startsWith("/") || raw.startsWith("//")) return null;
  if (raw.includes("\\") || hasControlCharacter(raw)) return null;
  return raw;
}

export function loginPathFor(path: string): string {
  const valid = validReturnPath(path);
  return valid === null ? "/login" : `/login?next=${encodeURIComponent(valid)}`;
}
