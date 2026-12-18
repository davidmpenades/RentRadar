import { categoryInitial } from "./categoryInitial";

// La caja y el radio los pone quien la usa; sin inicial queda la superficie sola
export function CategoryInitial({ slug, className }: { slug: string | null; className: string }) {
  return (
    <span aria-hidden="true" className={`flex items-center justify-center bg-neutral font-display font-bold text-neutral-ink ${className}`}>
      {categoryInitial(slug)}
    </span>
  );
}
