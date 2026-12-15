import type { Conversation } from "../api/messaging";
import { es } from "../i18n/es";

export type PartyPresentation =
  | { kind: "deleted" }
  // Alias nulo: sin alias, o la otra parte aún no ha escrito en esta conversación
  | { kind: "party"; alias: string | null; role: string };

// El papel de la otra parte es el contrario al propio
export function otherPartyRole(role: Conversation["role"]): string {
  return role === "owner" ? es.messaging.party.interested : es.messaging.party.owner;
}

export function otherPartyPresentation(
  role: Conversation["role"],
  otherDisplayName: string | null,
  otherPartyDeleted: boolean,
): PartyPresentation {
  // Una cuenta eliminada no tiene alias ni papel que enseñar, llegue lo que llegue
  if (otherPartyDeleted) return { kind: "deleted" };
  return { kind: "party", alias: otherDisplayName, role: otherPartyRole(role) };
}
