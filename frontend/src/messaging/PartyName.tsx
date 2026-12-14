import type { Conversation } from "../api/messaging";
import { otherPartyPresentation } from "./party";

type PartyNameProps = {
  role: Conversation["role"];
  otherDisplayName: string | null;
};

// «Alias · Papel» con el alias como texto principal; sin alias, solo el papel
export function PartyName({ role, otherDisplayName }: PartyNameProps) {
  const party = otherPartyPresentation(role, otherDisplayName);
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
