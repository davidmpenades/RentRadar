import { es } from "../i18n/es";

// Object.hasOwn y no `in`: una clave como __proto__ o constructor no debe devolver nada heredado
export function categoryInitial(slug: string | null): string {
  if (slug === null || !Object.hasOwn(es.categories, slug)) return "";
  const name = es.categories[slug as keyof typeof es.categories];
  return name.charAt(0).toLocaleUpperCase("es");
}
