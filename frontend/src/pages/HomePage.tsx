import type { MouseEvent } from "react";

import { isPlainLeftClick } from "../app/navigation";
import { es } from "../i18n/es";

type HomePageProps = {
  onNavigate: (path: string) => void;
};

export function HomePage({ onNavigate }: HomePageProps) {
  const goToMap = (event: MouseEvent<HTMLAnchorElement>) => {
    if (!isPlainLeftClick(event)) return;
    event.preventDefault();
    onNavigate("/map");
  };

  return (
    <div className="h-full overflow-y-auto">
      <main className="flex flex-col items-center gap-6 p-4 text-center">
        <h1 className="text-2xl font-bold text-balance">{es.home.title}</h1>
        <a href="/map" onClick={goToMap} className="btn btn-secondary">
          {es.home.goToMap}
        </a>
      </main>
    </div>
  );
}
