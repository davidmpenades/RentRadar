import type { ReactNode, Ref } from "react";

import { isPlainLeftClick } from "./navigation";

type AppLinkClick = Parameters<typeof isPlainLeftClick>[0] & { preventDefault: () => void };

// Con un clic simple navega sin recargar; con un modificador o con otro botón, lo decide el navegador
export function followAppLink(event: AppLinkClick, to: string, onNavigate: (path: string) => void): void {
  if (!isPlainLeftClick(event)) return;
  event.preventDefault();
  onNavigate(to);
}

type AppLinkProps = {
  to: string;
  onNavigate: (path: string) => void;
  className?: string;
  ariaLabel?: string;
  ariaCurrent?: "page";
  ref?: Ref<HTMLAnchorElement>;
  children: ReactNode;
};

export function AppLink({ to, onNavigate, className, ariaLabel, ariaCurrent, ref, children }: AppLinkProps) {
  return (
    <a
      ref={ref}
      href={to}
      onClick={(event) => followAppLink(event, to, onNavigate)}
      aria-label={ariaLabel}
      aria-current={ariaCurrent}
      className={className}
    >
      {children}
    </a>
  );
}
