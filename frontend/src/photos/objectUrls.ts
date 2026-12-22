// Una URL de objeto retiene el fichero en memoria hasta revocarla: cada clave tiene una como mucho
type ObjectUrlPorts = { create(blob: Blob): string; revoke(url: string): void };

export type ObjectUrlStore = ReturnType<typeof createObjectUrlStore>;

export function createObjectUrlStore({ create, revoke }: ObjectUrlPorts) {
  const urls = new Map<string, string>();

  function release(key: string): void {
    const url = urls.get(key);
    if (url === undefined) return;
    urls.delete(key);
    revoke(url);
  }

  return {
    get: (key: string) => urls.get(key),
    set(key: string, blob: Blob): string {
      release(key);
      const url = create(blob);
      urls.set(key, url);
      return url;
    },
    release,
    releaseAll(): void {
      for (const key of [...urls.keys()]) release(key);
    },
  };
}
