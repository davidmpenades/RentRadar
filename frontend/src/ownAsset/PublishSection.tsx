import type { Ref } from "react";

import type { OwnAsset } from "../api/ownAssets";
import { AppLink } from "../app/AppLink";
import { assetPath } from "../app/route";
import { es } from "../i18n/es";
import { ConfirmDialog } from "../ui/ConfirmDialog";
import { canPublish, type AssetTask } from "./ownAssetState";
import { publishConfirmation } from "./publishConfirmation";

type PublishSectionProps = {
  asset: OwnAsset;
  task: AssetTask;
  problem: string | null;
  headingRef: Ref<HTMLHeadingElement>;
  onNavigate: (path: string) => void;
  onAsk: () => void;
  onCancel: () => void;
  onConfirm: () => void;
};

const TITLE_ID = "own-asset-publish-title";
const NEEDS_PHOTO_ID = "own-asset-publish-needs-photo";

// Solo marcado: la petición y el estado los lleva la página
export function PublishSection({ asset, task, problem, headingRef, onNavigate, onAsk, onCancel, onConfirm }: PublishSectionProps) {
  const { publish } = es.ownAsset;
  const active = asset.status === "active";
  const confirmation = publishConfirmation(asset.location_is_municipality_center);
  const blocked = !canPublish(asset) || task.kind !== "idle";
  return (
    <section aria-labelledby={TITLE_ID} className="flex flex-col gap-3">
      {/* Recibe el foco por código tras publicar: el botón desaparece y el foco no debe perderse */}
      <h2 id={TITLE_ID} ref={headingRef} tabIndex={-1} className="text-xl font-bold outline-none!">
        {active ? publish.done : publish.title}
      </h2>
      {active ? (
        <>
          <p>{publish.active}</p>
          <AppLink to={assetPath(asset.public_id)} onNavigate={onNavigate} className="btn btn-secondary self-start">
            {publish.viewListing}
          </AppLink>
        </>
      ) : (
        <>
          <p>{publish.paused}</p>
          {asset.photos.length === 0 && (
            <p id={NEEDS_PHOTO_ID} className="text-muted">
              {publish.needsPhoto}
            </p>
          )}
          <button
            type="button"
            aria-disabled={blocked}
            aria-describedby={asset.photos.length === 0 ? NEEDS_PHOTO_ID : undefined}
            onClick={onAsk}
            className="btn btn-primary self-start"
          >
            {publish.action}
          </button>
          {problem !== null && (
            <p role="alert" className="text-danger">
              {problem}
            </p>
          )}
          <ConfirmDialog
            open={task.kind === "confirmingPublish"}
            title={publish.confirm.title}
            confirmLabel={publish.confirm.confirm}
            cancelLabel={publish.confirm.cancel}
            onConfirm={onConfirm}
            onCancel={onCancel}
          >
            <p>{confirmation.point}</p>
            <p className="font-semibold">{confirmation.warning}</p>
          </ConfirmDialog>
        </>
      )}
    </section>
  );
}
