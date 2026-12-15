import { describe, expect, it } from "vitest";

import { es } from "../i18n/es";
import { otherPartyPresentation, otherPartyRole } from "./party";

describe("otherPartyRole", () => {
  it("el papel de la otra parte es el contrario al propio", () => {
    expect(otherPartyRole("interested")).toBe(es.messaging.party.owner);
    expect(otherPartyRole("owner")).toBe(es.messaging.party.interested);
  });
});

describe("otherPartyPresentation", () => {
  it("con alias lo da junto al papel de la otra parte", () => {
    expect(otherPartyPresentation("interested", "Marta", false)).toEqual({ kind: "party", alias: "Marta", role: es.messaging.party.owner });
    expect(otherPartyPresentation("owner", "Luis", false)).toEqual({ kind: "party", alias: "Luis", role: es.messaging.party.interested });
  });

  it("sin alias (nulo) da solo el papel", () => {
    expect(otherPartyPresentation("interested", null, false)).toEqual({ kind: "party", alias: null, role: es.messaging.party.owner });
  });

  it("con la otra parte eliminada no da ni alias ni papel", () => {
    expect(otherPartyPresentation("interested", null, true)).toEqual({ kind: "deleted" });
    expect(otherPartyPresentation("owner", null, true)).toEqual({ kind: "deleted" });
  });

  it("con la otra parte eliminada ignora un alias que llegara", () => {
    expect(otherPartyPresentation("interested", "Marta", true)).toEqual({ kind: "deleted" });
  });
});
