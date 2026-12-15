import type { Conversation } from "../api/messaging";
import { es } from "../i18n/es";
import { otherPartyPresentation } from "./party";

type PartyNameProps = {
  role: Conversation["role"];
  otherDisplayName: string | null;
  otherPartyDeleted: boolean;
};

// «Alias · Papel» con el alias como texto principal; sin alias, solo el papel; con la cuenta eliminada, solo eso
export function PartyName({ role, otherDisplayName, otherPartyDeleted }: PartyNameProps) {
  const party = otherPartyPresentation(role, otherDisplayName, otherPartyDeleted);
  if (party.kind === "deleted") return <span className="font-normal text-muted">{es.messaging.party.deleted}</span>;
  if (party.alias === null) return <>{party.role}</>;
  return (
    <span className="flex min-w-0 items-baseline gap-1">
      <bdi className="min-w-0 truncate">{party.alias}</bdi>
      <span aria-hidden="true">·</span>
      <span className="sr-only">, </span>
      <span className="shrink-0 font-normal text-muted">{party.role}</span>
    </span>
  );
}
