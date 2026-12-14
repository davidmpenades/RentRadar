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
    expect(otherPartyPresentation("interested", "Marta")).toEqual({ alias: "Marta", role: es.messaging.party.owner });
    expect(otherPartyPresentation("owner", "Luis")).toEqual({ alias: "Luis", role: es.messaging.party.interested });
  });

  it("sin alias (nulo) da solo el papel", () => {
    expect(otherPartyPresentation("interested", null)).toEqual({ alias: null, role: es.messaging.party.owner });
  });
});
