import { es } from "../i18n/es";
import { AppLink } from "./AppLink";

const LINK_CLASSES = "inline-flex min-h-11 items-center underline underline-offset-4";

export function SiteFooter({ onNavigate }: { onNavigate: (path: string) => void }) {
  return (
    <footer className="mx-auto max-w-[40rem] p-4 text-sm text-muted">
      <p>{es.footer.credit}</p>
      <div className="flex gap-4">
        <AppLink to="/legal" onNavigate={onNavigate} className={LINK_CLASSES}>
          {es.footer.legal}
        </AppLink>
        <AppLink to="/privacy" onNavigate={onNavigate} className={LINK_CLASSES}>
          {es.footer.privacy}
        </AppLink>
      </div>
    </footer>
  );
}
