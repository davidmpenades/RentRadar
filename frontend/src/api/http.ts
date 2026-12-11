const JSON_CONTENT_TYPE = /^application\/json\s*(;|$)/i;

export function hasJsonContentType(response: Response): boolean {
  return JSON_CONTENT_TYPE.test(response.headers.get("Content-Type")?.trim() ?? "");
}

// Sin JSON declarado o con el cuerpo roto devuelve undefined; el resto de errores se propaga
export async function readJsonOrUndefined(response: Response): Promise<unknown> {
  if (!hasJsonContentType(response)) return undefined;
  try {
    return await response.json();
  } catch (error) {
    if (error instanceof SyntaxError) return undefined;
    throw error;
  }
}
