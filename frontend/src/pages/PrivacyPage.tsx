import { es } from "../i18n/es";
import { LegalSections, type LegalSection } from "../legal/LegalSections";

const { thirdParties, messages, deletion, controllerInfo, dataInfo, rightsInfo } = es.privacy;

const SECTIONS: readonly LegalSection[] = [
  {
    title: es.privacy.controller,
    paragraphs: [controllerInfo.owner, controllerInfo.hosting, controllerInfo.processors, es.legal.review],
  },
  {
    title: es.privacy.data,
    paragraphs: [dataInfo.account, dataInfo.session, dataInfo.assets, dataInfo.limits, dataInfo.logs, dataInfo.mail, es.legal.review],
  },
  {
    title: messages.title,
    paragraphs: [messages.stored, messages.seen, messages.alias, messages.kept, messages.deleted, messages.purpose, es.legal.review],
  },
  {
    title: es.privacy.rights,
    paragraphs: [rightsInfo.intro, deletion.request, deletion.remains, deletion.backups, rightsInfo.complaint, es.legal.review],
  },
  {
    title: thirdParties.title,
    paragraphs: [thirdParties.intro],
    items: [thirdParties.hosting, thirdParties.tiles, thirdParties.photos, thirdParties.mail, thirdParties.inbox],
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
