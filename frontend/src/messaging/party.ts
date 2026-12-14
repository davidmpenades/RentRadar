import type { Conversation } from "../api/messaging";
import { es } from "../i18n/es";

export type PartyPresentation = {
  // Nulo: sin alias, o la otra parte aún no ha escrito en esta conversación
  alias: string | null;
  role: string;
};

// El papel de la otra parte es el contrario al propio
export function otherPartyRole(role: Conversation["role"]): string {
  return role === "owner" ? es.messaging.party.interested : es.messaging.party.owner;
}

export function otherPartyPresentation(role: Conversation["role"], otherDisplayName: string | null): PartyPresentation {
  return { alias: otherDisplayName, role: otherPartyRole(role) };
}
