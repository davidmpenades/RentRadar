import { describe, expect, it } from "vitest";

import { dayKey, formatDayLabel, formatInboxTime, formatMessageTime } from "./time";

// 12-12-2026, mediodía en Madrid (UTC+1)
const NOW = new Date("2026-12-12T11:00:00Z");

describe("dayKey", () => {
  it("usa el día de Madrid y no el de UTC", () => {
    expect(dayKey("2026-12-31T23:30:00Z")).toBe("2027-01-01");
    expect(dayKey("2026-12-31T22:59:00Z")).toBe("2026-12-31");
  });

  it("acepta una fecha además de un texto", () => {
    expect(dayKey(new Date("2026-06-30T22:30:00Z"))).toBe("2026-07-01");
  });
});

describe("formatMessageTime", () => {
  it("da la hora de Madrid con dos dígitos", () => {
    expect(formatMessageTime("2026-12-12T08:05:00Z")).toBe("09:05");
    expect(formatMessageTime("2026-07-12T08:05:00Z")).toBe("10:05");
  });

  it("respeta el cambio de hora de octubre", () => {
    expect(formatMessageTime("2026-10-25T00:30:00Z")).toBe("02:30");
    expect(formatMessageTime("2026-10-25T01:30:00Z")).toBe("02:30");
  });

  it("usa la medianoche como 00:00 y no como 24:00", () => {
    expect(formatMessageTime("2026-12-11T23:00:00Z")).toBe("00:00");
  });
});

describe("formatInboxTime", () => {
  it("de hoy da solo la hora", () => {
    expect(formatInboxTime("2026-12-12T08:05:00Z", NOW)).toBe("09:05");
  });

  it("de otro día da el día y no la hora", () => {
    expect(formatInboxTime("2026-12-11T08:05:00Z", NOW)).toBe("11 dic");
    expect(formatInboxTime("2026-11-02T08:05:00Z", NOW)).toBe("2 nov");
  });

  it("compara los días de Madrid, no los de UTC", () => {
    // Las 23:30 UTC del 11-12 ya son las 00:30 del 12-12 en Madrid
    expect(formatInboxTime("2026-12-11T23:30:00Z", NOW)).toBe("00:30");
    // Las 23:30 UTC del 12-12 ya son el 13-12: con un ahora anterior es del futuro, pero no es «hoy»
    expect(formatInboxTime("2026-12-12T23:30:00Z", NOW)).toBe("13 dic");
  });

  it("añade el año si no es el actual", () => {
    expect(formatInboxTime("2025-12-11T08:05:00Z", NOW)).toBe("11 dic 2025");
  });
});

describe("formatDayLabel", () => {
  it("dice «Hoy» y «Ayer»", () => {
    expect(formatDayLabel("2026-12-12T08:05:00Z", NOW)).toBe("Hoy");
    expect(formatDayLabel("2026-12-11T08:05:00Z", NOW)).toBe("Ayer");
  });

  it("ayer se cuenta por días de calendario, también con el cambio de hora", () => {
    // 26-10-2026 es el día siguiente a un día de 25 horas
    const monday = new Date("2026-10-26T10:00:00Z");
    expect(formatDayLabel("2026-10-25T10:00:00Z", monday)).toBe("Ayer");
    expect(formatDayLabel("2026-10-24T10:00:00Z", monday)).toBe("sábado, 24 de octubre");
  });

  it("de antes de ayer da el día de la semana y la fecha en castellano", () => {
    expect(formatDayLabel("2026-12-07T09:00:00Z", NOW)).toBe("lunes, 7 de diciembre");
  });

  it("añade el año si no es el actual", () => {
    expect(formatDayLabel("2025-12-08T09:00:00Z", NOW)).toBe("lunes, 8 de diciembre de 2025");
  });
});
