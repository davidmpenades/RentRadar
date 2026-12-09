import credits from "../assets/landing/credits.json";
import { es } from "../i18n/es";
import { LegalSections, type LegalSection } from "../legal/LegalSections";
import { PhotoCredits } from "../legal/PhotoCredits";

const SECTIONS: readonly LegalSection[] = [
  { title: es.legal.owner, paragraphs: [es.legal.pending] },
  { title: es.legal.terms, paragraphs: [es.legal.pending] },
];

export function LegalPage() {
  return (
    <div className="h-full overflow-y-auto">
      <main className="mx-auto flex max-w-[40rem] flex-col gap-6 p-4">
        <h1 className="text-3xl font-bold text-balance">{es.legal.title}</h1>
        <LegalSections sections={SECTIONS} />
        <PhotoCredits credits={credits} />
      </main>
    </div>
  );
}
