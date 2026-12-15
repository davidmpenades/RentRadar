import { es } from "../i18n/es";
import { LegalSections, type LegalSection } from "../legal/LegalSections";

const { thirdParties, messages, deletion } = es.privacy;

const SECTIONS: readonly LegalSection[] = [
  { title: es.privacy.controller, paragraphs: [es.legal.pending] },
  { title: es.privacy.data, paragraphs: [es.legal.pending] },
  {
    title: messages.title,
    paragraphs: [messages.stored, messages.seen, messages.alias, messages.kept, messages.purpose, es.legal.pending],
  },
  { title: es.privacy.rights, paragraphs: [deletion.request, deletion.remains, es.legal.pending] },
  {
    title: thirdParties.title,
    paragraphs: [thirdParties.intro],
    items: [thirdParties.tiles, thirdParties.photos, thirdParties.mail],
  },
];

export function PrivacyPage() {
  return (
    <div className="h-full overflow-y-auto">
      <main className="mx-auto flex max-w-[40rem] flex-col gap-6 p-4">
        <h1 className="text-3xl font-bold text-balance">{es.privacy.title}</h1>
        <LegalSections sections={SECTIONS} />
      </main>
    </div>
  );
}
