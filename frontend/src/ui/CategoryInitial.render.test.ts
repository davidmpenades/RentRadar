import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { CategoryInitial } from "./CategoryInitial";

const render = (slug: string | null) => renderToStaticMarkup(createElement(CategoryInitial, { slug, className: "size-12" }));

describe("CategoryInitial", () => {
  it("es decorativa para los lectores de pantalla y lleva la inicial de la categoría", () => {
    const html = render("kayak");

    expect(html).toMatch(/^<span\b[^>]*\saria-hidden="true"/);
    expect(html.replace(/<[^>]*>/g, "")).toBe("K");
  });

  it("deja la superficie sin letra con una categoría desconocida o ausente", () => {
    for (const slug of ["__proto__", null]) {
      expect(render(slug).replace(/<[^>]*>/g, "")).toBe("");
    }
  });
});
