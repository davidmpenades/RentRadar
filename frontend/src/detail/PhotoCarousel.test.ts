import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { classesOf } from "../testing/classesOf";
import { PhotoCarouselView } from "./PhotoCarousel";

const ASSET = "87508ffc-8a25-4c3f-8bb2-fecb7bab8957";
const photo = (n: number, width = 1600, height = 1200) => ({
  public_id: `4cd546e8-bde9-47e5-afc7-1d11b148c7${String(n).padStart(2, "0")}`,
  width,
  height,
});
const FOUR = [photo(1), photo(2), photo(3, 900, 1200), photo(4)];

type Overrides = Partial<Parameters<typeof PhotoCarouselView>[0]>;

function render(overrides: Overrides = {}): string {
  return renderToStaticMarkup(
    createElement(PhotoCarouselView, {
      assetId: ASSET,
      title: "Piscina con zona de césped",
      categorySlug: "pool",
      photos: FOUR,
      visible: 0,
      toLoad: new Set([0, 1]),
      failed: new Set<number>(),
      scrollerId: "photos",
      ...overrides,
    }),
  );
}
const tagsOf = (html: string, tag: string) => html.match(new RegExp(`<${tag}\\b[^>]*>`, "g")) ?? [];
const buttons = (html: string) => tagsOf(html, "button");

describe("PhotoCarousel: la región", () => {
  it("es un carrusel con nombre que no repite la palabra", () => {
    const region = tagsOf(render(), "div").find((tag) => tag.includes('role="region"')) ?? "";
    expect(region).toContain('aria-roledescription="carrusel"');
    expect(region).toContain('aria-label="Fotos del bien"');
    expect(region).not.toMatch(/aria-label="[^"]*carrusel/i);
  });

  it("cada foto es una diapositiva «n de m»", () => {
    const slides = tagsOf(render(), "div").filter((tag) => tag.includes('role="group"'));
    expect(slides).toHaveLength(4);
    slides.forEach((slide, index) => {
      expect(slide).toContain('aria-roledescription="diapositiva"');
      expect(slide).toContain(`aria-label="${index + 1} de 4"`);
      expect(classesOf(slide)).toEqual(
        expect.arrayContaining(["aspect-[4/3]", "w-full", "shrink-0", "snap-center", "bg-white"]),
      );
    });
  });

  it("el desplazamiento no entra en el orden de tabulación y ajusta cada foto", () => {
    const scroller = tagsOf(render(), "div").find((tag) => tag.includes('id="photos"')) ?? "";
    expect(scroller).toContain('tabindex="-1"');
    expect(classesOf(scroller)).toEqual(
      expect.arrayContaining(["flex", "snap-x", "snap-mandatory", "overflow-x-auto", "overscroll-x-contain"]),
    );
  });
});

describe("PhotoCarousel: los controles", () => {
  it("con varias fotos hay dos botones nativos de 44 px con nombre y relación con el desplazamiento", () => {
    const [previous, next, ...others] = buttons(render());
    expect(others).toEqual([]);
    expect(previous).toContain('aria-label="Foto anterior"');
    expect(next).toContain('aria-label="Foto siguiente"');
    for (const button of [previous!, next!]) {
      expect(button).toContain('type="button"');
      expect(button).toContain('aria-controls="photos"');
      expect(classesOf(button)).toEqual(expect.arrayContaining(["size-11", "btn", "btn-secondary"]));
    }
  });

  it("el indicador dice la foto visible y se anuncia con cortesía", () => {
    const html = render({ visible: 2 });
    const live = tagsOf(html, "p").find((tag) => tag.includes('aria-live="polite"')) ?? "";
    expect(live).toContain('aria-atomic="true"');
    expect(html).toContain(">Foto 3 de 4</p>");
  });

  it("en la primera foto «anterior» queda inactivo sin dejar de ser un botón", () => {
    const [previous, next] = buttons(render({ visible: 0 }));
    expect(previous).toContain('aria-disabled="true"');
    expect(previous).not.toMatch(/\sdisabled(=|\s|>)/);
    expect(next).not.toContain("aria-disabled");
  });

  it("en la última foto «siguiente» queda inactivo y «anterior» no", () => {
    const [previous, next] = buttons(render({ visible: 3, toLoad: new Set([2, 3]) }));
    expect(next).toContain('aria-disabled="true"');
    expect(next).not.toMatch(/\sdisabled(=|\s|>)/);
    expect(previous).not.toContain("aria-disabled");
  });

  it("con una sola foto no hay botones ni indicador, pero sí la diapositiva «1 de 1»", () => {
    const html = render({ photos: [photo(1)] });
    expect(buttons(html)).toEqual([]);
    expect(html).not.toContain("aria-live");
    expect(html).not.toContain("Foto 1 de 1</p>");
    expect(html).toContain('aria-label="1 de 1"');
  });
});

describe("PhotoCarousel: las imágenes", () => {
  it("solo se pintan las de la lista de carga; el resto es una caja vacía", () => {
    const html = render({ toLoad: new Set([0, 1]) });
    expect(tagsOf(html, "img")).toHaveLength(2);
    expect(tagsOf(html, "div").filter((tag) => tag.includes('role="group"'))).toHaveLength(4);
  });

  it("la foto va entera sobre blanco, con su tamaño, srcset y el texto alternativo con título y posición", () => {
    const [first] = tagsOf(render(), "img");
    expect(first).toContain(`src="/api/v1/public/assets/${ASSET}/photos/${FOUR[0]!.public_id}/large/"`);
    expect(first).toContain("/thumb/ 400w");
    expect(first).toContain('sizes="(min-width: 640px) min(50vw, 32rem), calc(100vw - 2rem)"');
    expect(first).toContain('width="1600"');
    expect(first).toContain('height="1200"');
    expect(first).toContain('alt="Foto 1 de 4: Piscina con zona de césped"');
    expect(classesOf(first!)).toEqual(expect.arrayContaining(["size-full", "object-contain"]));
  });

  it("el texto del título entra escapado en el texto alternativo", () => {
    const html = render({ title: '"><img src=x onerror=alert(1)>' });
    expect(html).not.toContain("<img src=x");
    expect(html).toContain("&quot;&gt;&lt;img src=x onerror=alert(1)&gt;");
  });

  it("una foto fallida pinta la imagen de la categoría y dice que no está disponible; las demás siguen", () => {
    const html = render({ failed: new Set([0]) });
    const images = tagsOf(html, "img");
    expect(images).toHaveLength(2);
    expect(images[0]).toContain('alt=""');
    expect(images[0]).toContain("pool");
    expect(images[0]).not.toContain("/photos/");
    expect(images[1]).toContain("/photos/");
    expect(html).toContain("Foto 1 de 4 no disponible</span>");
    expect(html).not.toContain("Foto 2 de 4 no disponible");
  });
});
