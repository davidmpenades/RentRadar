import credits from "../assets/landing/credits.json";
import { AppLink } from "../app/AppLink";
import { es } from "../i18n/es";
import demoCredits from "../legal/demoPhotoCredits.json";
import { LegalSections, type LegalSection } from "../legal/LegalSections";
import { PhotoCredits, type CreditGroup } from "../legal/PhotoCredits";

const CREDIT_GROUPS: readonly CreditGroup[] = [
  { intro: es.legal.credits.intro, credits },
  { intro: es.legal.credits.demoIntro, credits: demoCredits },
];

const SOURCES: readonly LegalSection[] = [
  { title: es.legal.sources.title, paragraphs: [es.legal.sources.municipalities] },
];

export function LegalPage({ onNavigate }: { onNavigate: (path: string) => void }) {
  return (
    <div className="h-full overflow-y-auto">
      <main className="mx-auto flex max-w-[40rem] flex-col gap-6 p-4">
        <h1 className="text-3xl font-bold text-balance">{es.legal.title}</h1>
        <section className="flex flex-col gap-2">
          <h2 className="text-xl font-bold">{es.legal.owner}</h2>
          <p>
            {es.legal.ownerBefore}
            <AppLink to="/privacy" onNavigate={onNavigate} className="inline-flex min-h-11 items-center font-semibold underline underline-offset-4">
              {es.privacy.controller}
            </AppLink>
            {es.legal.ownerAfter}
          </p>
        </section>
        <LegalSections sections={SOURCES} />
        <PhotoCredits groups={CREDIT_GROUPS} />
      </main>
    </div>
  );
}
