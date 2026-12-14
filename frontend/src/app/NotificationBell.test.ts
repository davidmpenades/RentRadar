import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { NotificationBell } from "./NotificationBell";

const render = (count: number | null, announcement = "") =>
  renderToStaticMarkup(createElement(NotificationBell, { count, announcement, onNavigate: () => {} }));

const statusOf = (html: string) => html.match(/<div\b[^>]*role="status"[^>]*>(.*?)<\/div>/)?.[1] ?? null;

const badgeOf = (html: string) => html.match(/<span\b[^>]*>(.*?)<\/span>/)?.[0] ?? "";

describe("NotificationBell", () => {
  it.each([null, 0])("con %s no pinta insignia", (count) => {
    expect(badgeOf(render(count))).toBe("");
  });

  it.each([
    [1, "1"],
    [9, "9"],
    [10, "9+"],
    [40, "9+"],
  ])("con %i la insignia dice %s y no se lee, porque el nombre del enlace ya lleva la cifra", (count, text) => {
    const badge = badgeOf(render(count));
    expect(badge).toContain(`>${text}</span>`);
    expect(badge).toContain('aria-hidden="true"');
  });

  it("la región de anuncios está siempre montada y lleva el texto recibido", () => {
    expect(statusOf(render(null))).toBe("");
    expect(statusOf(render(2, "Tienes mensajes sin leer en 2 conversaciones."))).toBe(
      "Tienes mensajes sin leer en 2 conversaciones.",
    );
  });
});
