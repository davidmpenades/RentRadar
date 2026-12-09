import { es } from "../i18n/es";

export function SiteFooter() {
  return (
    <footer className="mx-auto max-w-[40rem] p-4 text-sm text-muted">
      <p>{es.footer.credit}</p>
    </footer>
  );
}
