import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { es } from "../i18n/es";
import { ProfileView } from "./ProfileView";

const view = (email: string) => renderToStaticMarkup(createElement(ProfileView, { email }));

describe("ProfileView", () => {
  it("tiene un solo título de nivel 1 y una región principal", () => {
    const html = view("ana@example.com");

    expect(html.match(/<h1\b/g)).toHaveLength(1);
    expect(html).toContain(`>${es.profile.title}</h1>`);
    expect(html.match(/<main\b/g)).toHaveLength(1);
  });

  it("enseña el email de la cuenta con su etiqueta", () => {
    const html = view("ana@example.com");

    expect(html).toContain(`<dt`);
    expect(html).toContain(es.profile.email);
    expect(html).toMatch(/<bdi>ana@example\.com<\/bdi>/);
  });

  it("pinta el email como texto: nunca como marcado", () => {
    const html = view('<b onclick="x()">a</b>@example.com');

    expect(html).not.toContain("<b ");
    expect(html).toContain("&lt;b onclick=");
  });
});
