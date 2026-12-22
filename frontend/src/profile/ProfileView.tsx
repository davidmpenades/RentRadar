import type { Ref } from "react";

import { AppLink } from "../app/AppLink";
import { es } from "../i18n/es";
import { DisplayNameField, type DisplayNameFieldProps } from "./DisplayNameField";
import { OwnAssetCard } from "./OwnAssetCard";
import { ownAssetsStatusText, type OwnAssetsView } from "./profileState";

type ProfileViewProps = {
  email: string;
  displayName: DisplayNameFieldProps;
  view: OwnAssetsView;
  onRetry: () => void;
  onOpenAsset: (path: string) => void;
  // Recibe el foco al pulsar «Reintentar»: el botón desaparece y el foco no debe perderse
  statusRef: Ref<HTMLDivElement>;
};

// Solo marcado: el acceso y las peticiones los decide la página
export function ProfileView({ email, displayName, view, onRetry, onOpenAsset, statusRef }: ProfileViewProps) {
  // Con la propuesta y la pantalla baja (móvil en horizontal) se aprieta el espaciado para que los dos botones entren sin desplazar
  const compact = displayName.onSkip !== undefined;
  return (
    <div className="h-full overflow-y-auto">
      <main className={`mx-auto flex max-w-[40rem] flex-col gap-6 p-4${compact ? " [@media(max-height:26rem)]:gap-2 [@media(max-height:26rem)]:pt-2" : ""}`}>
        <h1 className="text-3xl font-bold text-balance">{es.profile.title}</h1>
        <section className={`flex flex-col gap-2 ${compact ? "[@media(max-height:26rem)]:gap-1" : ""}`}>
          <h2 className="text-xl font-bold">{es.profile.account}</h2>
          <dl>
            <dt className="text-sm text-muted">{es.profile.email}</dt>
            <dd className="wrap-anywhere">
              <bdi>{email}</bdi>
            </dd>
          </dl>
          <DisplayNameField {...displayName} />
        </section>
        <section className="flex flex-col gap-2">
          <div ref={statusRef} tabIndex={-1} className="flex flex-col gap-2 outline-none!">
            <h2 id="profile-assets-title" className="text-xl font-bold">
              {es.profile.assets}
            </h2>
            <div role="status" aria-live="polite" className="text-muted">
              {ownAssetsStatusText(view)}
            </div>
            {view.kind === "error" && (
              <button type="button" onClick={onRetry} className="btn btn-primary self-start">
                {es.profile.retry}
              </button>
            )}
          </div>
          <AppLink to="/profile/assets/new" onNavigate={onOpenAsset} className="btn btn-secondary self-start">
            {es.profile.addAsset}
          </AppLink>
          {view.kind === "results" && (
            <ul aria-labelledby="profile-assets-title">
              {view.assets.map((asset) => (
                <OwnAssetCard key={asset.public_id} asset={asset} onOpen={onOpenAsset} />
              ))}
            </ul>
          )}
        </section>
      </main>
    </div>
  );
}
