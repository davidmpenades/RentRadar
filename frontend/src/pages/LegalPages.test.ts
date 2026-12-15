import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import credits from "../assets/landing/credits.json";
import demoCredits from "../legal/demoPhotoCredits.json";
import { es } from "../i18n/es";
import { LegalSections } from "../legal/LegalSections";
import { PhotoCredits } from "../legal/PhotoCredits";
import { classesOf } from "../testing/classesOf";
import { LegalPage } from "./LegalPage";
import { PrivacyPage } from "./PrivacyPage";

const legal = () => renderToStaticMarkup(createElement(LegalPage));
const privacy = () => renderToStaticMarkup(createElement(PrivacyPage));
const credited = (list: Parameters<typeof PhotoCredits>[0]["groups"][number]["credits"]) =>
  renderToStaticMarkup(createElement(PhotoCredits, { groups: [{ intro: es.legal.credits.intro, credits: list }] }));
const attributesOf = (tag: string) =>
  Object.fromEntries([...tag.matchAll(/\s([\w-]+)="([^"]*)"/g)].map((match): [string, string] => [match[1]!, match[2]!]));
const headings = (html: string, level: number) =>
  [...html.matchAll(new RegExp(`<h${level}\\b[^>]*>(.*?)</h${level}>`, "g"))].map((match) => match[1]);
const anchors = (html: string) => html.match(/<a\b[^>]*>.*?<\/a>/g) ?? [];
const textOf = (html: string) => html.replace(/<[^>]*>/g, "");
const sectionOf = (html: string, title: string) =>
  html.match(new RegExp(`<section\\b[^>]*><h2\\b[^>]*>${title}</h2>.*?</section>`))?.[0] ?? "";

const PENDING = es.legal.pending;

describe.each([
  ["/legal", legal, es.legal.title],
  ["/privacy", privacy, es.privacy.title],
])("%s: estructura común", (_path, render, title) => {
  it("tiene un solo h1 con su título y una sola región principal", () => {
    expect(headings(render(), 1)).toEqual([title]);
    expect(render().match(/<main\b/g)).toHaveLength(1);
  });

  it("se desplaza dentro de su contenedor, que ocupa toda la zona de contenido", () => {
    const root = render().match(/^<div\b[^>]*>/)?.[0] ?? "";
    expect(classesOf(root)).toEqual(expect.arrayContaining(["h-full", "overflow-y-auto"]));
  });

  it("no lleva pie", () => {
    expect(render()).not.toContain("<footer");
    expect(render()).not.toContain(es.footer.credit);
  });

  it("no cita LinkedIn", () => {
    expect(render().toLowerCase()).not.toContain("linkedin");
  });
});

describe("/legal", () => {
  it("lleva titular y condiciones de uso como secciones, pendientes del responsable", () => {
    expect(headings(legal(), 2)).toEqual([es.legal.owner, es.legal.terms, es.legal.credits.title]);
    for (const title of [es.legal.owner, es.legal.terms]) {
      expect(textOf(sectionOf(legal(), title))).toBe(title + PENDING);
    }
    expect(PENDING).toBe("Pendiente del responsable.");
  });

  it("acaba con los créditos de las fotos, con la presentación literal", () => {
    expect(headings(legal(), 2).at(-1)).toBe("Créditos de las fotos");
    expect(textOf(sectionOf(legal(), es.legal.credits.title))).toContain(
      "Las fotos del fondo de la página de inicio son de estas personas. Se citan por cortesía.",
    );
  });

  it("no inventa quién es el titular: no hay nombres propios ni datos de contacto", () => {
    const outside = legal().replace(sectionOf(legal(), es.legal.credits.title), "");
    expect(textOf(outside)).not.toMatch(/@|https?:|\d{4}/);
  });
});

describe("créditos de las fotos", () => {
  it("cada entrada de credits.json sale una vez, con el autor como enlace a su página", () => {
    const html = legal();
    const links = anchors(html);
    expect(links).toHaveLength(credits.length + demoCredits.length);
    for (const entry of credits) {
      const matching = links.filter((link) => attributesOf(link).href === entry.page);
      expect(matching, entry.file).toHaveLength(1);
      expect(textOf(matching[0] ?? "")).toBe(entry.author);
    }
  });

  it("cada enlace lleva rel con noreferrer, mide al menos 44 px y va seguido de su licencia entre paréntesis", () => {
    const html = legal();
    for (const entry of credits) {
      const link = anchors(html).find((tag) => attributesOf(tag).href === entry.page) ?? "";
      expect(attributesOf(link).rel).toContain("noreferrer");
      expect(classesOf(link)).toContain("min-h-11");
      expect(html).toContain(`${entry.author}</a> (${entry.license})`);
    }
  });

  it("una foto nueva solo exige su entrada: la sección la pinta sin editar nada más", () => {
    const html = credited([
      ...credits,
      { file: "nueva.webp", author: "Ana Nueva", page: "https://unsplash.com/photos/x", license: "Unsplash License" },
    ]);
    expect(anchors(html)).toHaveLength(credits.length + 1);
    expect(html).toContain("Ana Nueva</a> (Unsplash License)");
  });

  it("un autor con marcado sale escapado, como texto", () => {
    const html = credited([
      { file: "x.webp", author: "<b>Mala</b> & <img src=x>", page: "https://unsplash.com/photos/x", license: "<i>L</i>" },
    ]);
    expect(html).not.toContain("<b>");
    expect(html).not.toContain("<img");
    expect(html).not.toContain("<i>");
    expect(html).toContain("&lt;b&gt;Mala&lt;/b&gt; &amp; &lt;img src=x&gt;");
    expect(html).toContain("(&lt;i&gt;L&lt;/i&gt;)");
  });
});

describe("créditos de las fotos de demostración", () => {
  const section = () => sectionOf(legal(), es.legal.credits.title);

  it("llevan su propia presentación, después de la de la portada y de sus enlaces", () => {
    expect(es.legal.credits.demoIntro).toBe(
      "Las fotos de los bienes de demostración son de estos autores. Se citan por cortesía.",
    );
    const html = section();
    const landingIntro = html.indexOf(es.legal.credits.intro);
    const demoIntro = html.indexOf(es.legal.credits.demoIntro);
    expect(landingIntro).toBeGreaterThan(-1);
    expect(demoIntro).toBeGreaterThan(landingIntro);
    for (const entry of credits) expect(html.indexOf(entry.page)).toBeLessThan(demoIntro);
    for (const entry of demoCredits) expect(html.indexOf(entry.page)).toBeGreaterThan(demoIntro);
  });

  it("cada foto sale una vez, con su autor como enlace y su licencia, a 44 px y con noreferrer", () => {
    const html = legal();
    for (const entry of demoCredits) {
      const matching = anchors(html).filter((link) => attributesOf(link).href === entry.page);
      expect(matching, entry.file).toHaveLength(1);
      const link = matching[0] ?? "";
      expect(textOf(link)).toBe(entry.author);
      expect(attributesOf(link).rel).toContain("noreferrer");
      expect(classesOf(link)).toContain("min-h-11");
      expect(html).toContain(`${entry.author}</a> (${entry.license})`);
    }
  });

  it("son catorce enlaces en total y sigue habiendo tres h2 y el de los créditos va el último", () => {
    expect(anchors(legal())).toHaveLength(14);
    expect(headings(legal(), 2)).toEqual([es.legal.owner, es.legal.terms, es.legal.credits.title]);
  });

  it("cada grupo es una lista con su propia presentación y no hay más secciones", () => {
    expect(section().match(/<ul\b/g)).toHaveLength(2);
    expect(section().match(/<h2\b/g)).toHaveLength(1);
  });
});

describe("secciones de texto", () => {
  it("un párrafo o un punto con marcado sale escapado, como texto", () => {
    const html = renderToStaticMarkup(
      createElement(LegalSections, {
        sections: [{ title: "T", paragraphs: ["Hola <b>fuerte</b>"], items: ["<script>x</script>"] }],
      }),
    );
    expect(html).not.toContain("<b>");
    expect(html).not.toContain("<script>");
    expect(html).toContain("Hola &lt;b&gt;fuerte&lt;/b&gt;");
    expect(html).toContain("&lt;script&gt;x&lt;/script&gt;");
  });
});

describe("/privacy", () => {
  it("lleva las tres secciones del titular, los datos y los derechos, pendientes del responsable", () => {
    expect(headings(privacy(), 2)).toEqual([
      es.privacy.controller,
      es.privacy.data,
      es.privacy.messages.title,
      es.privacy.rights,
      es.privacy.thirdParties.title,
    ]);
    for (const title of [es.privacy.controller, es.privacy.data]) {
      expect(textOf(sectionOf(privacy(), title))).toBe(title + PENDING);
    }
  });

  it("los derechos explican el borrado de la cuenta y lo que queda, y acaban pendientes del responsable", () => {
    const html = sectionOf(privacy(), es.privacy.rights);
    const section = textOf(html);
    expect(section.startsWith(es.privacy.rights + "Puedes pedir que se elimine tu cuenta escribiendo a admin@rentradar.es desde el correo de la cuenta.")).toBe(true);
    expect(section).toMatch(/Te responderemos a ese correo para confirmar que la petición es tuya y, una vez confirmada, la eliminaremos en el plazo de un mes/);
    expect(section).toMatch(/Se borran tu cuenta, tu alias, tus bienes con sus fotos y los mensajes que has escrito/);
    expect(section).toMatch(/La otra persona de cada conversación conserva la conversación y sus propios mensajes y verá «Cuenta eliminada» en lugar de tu alias/);
    expect(section).toMatch(/una conversación que se queda sin mensajes se borra entera/);
    expect(section).toMatch(/tendrás que registrarte de nuevo como cuenta nueva, sin tu historial/);
    expect(section).toMatch(/Tras eliminarla se conserva el registro interno de que se eliminó \(la fecha y un número interno, sin tu correo ni tu alias\)/);
    expect(section).toMatch(/el correo de tu petición y de su confirmación durante 12 meses/);
    expect(section).toMatch(/pueden seguir viéndose en la memoria del navegador hasta 5 minutos/);
    expect(section.endsWith(PENDING)).toBe(true);
    // El correo va como texto: la página no lleva enlaces
    expect(html).not.toContain("<a ");
  });

  it("explica los mensajes entre usuarios tras los datos: qué se guarda, quién los ve, cuánto y para qué", () => {
    expect(headings(privacy(), 2).indexOf(es.privacy.messages.title)).toBe(
      headings(privacy(), 2).indexOf(es.privacy.data) + 1,
    );
    const section = textOf(sectionOf(privacy(), es.privacy.messages.title));
    expect(section).toMatch(/texto, quién lo envía, a qué conversación pertenece, cuándo se envió y cuándo lo ha leído la otra persona/);
    expect(section).toMatch(/Solo lo ven las dos personas de la conversación/);
    expect(section).toMatch(/con su alias si lo ha puesto y ya ha escrito \(se explica abajo\) y nunca con su correo/);
    expect(section).not.toMatch(/sin correo ni otros datos/);
    expect(section).toMatch(/solo desde el primer mensaje que esa persona escribe en la conversación; antes ve solo el papel/);
    expect(section).toMatch(/No es tu nombre real ni tu correo/);
    expect(section).toMatch(/cambiarlo o quitarlo cuando quieras, y la otra parte ve el alias vigente al cargar la conversación/);
    expect(section).toMatch(/Se conserva mientras exista la cuenta y no se usa para nada más: ni para publicidad, ni para estadísticas/);
    expect(section).toMatch(/personal técnico con acceso a la base de datos/);
    expect(section).toMatch(/No se envían por correo ni a terceros/);
    expect(section).toMatch(/Los mensajes se conservan mientras exista la cuenta de la persona que los escribió; no hay borrado automático/);
    expect(section).toMatch(/nadie puede editar ni borrar un mensaje suelto/);
    expect(section).not.toMatch(/sin límite de tiempo/);
    expect(section).not.toMatch(/aún no existe/);
    expect(section).not.toMatch(/aún no están definidas/);
    expect(section).toMatch(/ni para publicidad, ni para estadísticas/);
    expect(section.endsWith(PENDING)).toBe(true);
    expect(sectionOf(privacy(), es.privacy.messages.title)).not.toContain("<li");
  });

  it("nombra los tres terceros, cada uno con su momento", () => {
    const section = textOf(sectionOf(privacy(), es.privacy.thirdParties.title));
    expect(section).toMatch(/servidor de teselas del mapa, cuando abres el mapa/);
    expect(section).toMatch(/Unsplash y Pexels, cuando pulsas el crédito de una foto/);
    expect(section).toMatch(/servicio de correo \(Resend\), por el aviso de cada registro nuevo/);
    expect(sectionOf(privacy(), es.privacy.thirdParties.title).match(/<li\b/g)).toHaveLength(3);
  });

  it("no lleva la sección de créditos de las fotos ni sus enlaces", () => {
    expect(privacy()).not.toContain(es.legal.credits.title);
    expect(privacy()).not.toContain(es.legal.credits.intro);
    expect(anchors(privacy())).toEqual([]);
    for (const entry of credits) expect(privacy()).not.toContain(entry.author);
  });

  it("no cita normas ni artículos", () => {
    expect(privacy()).not.toMatch(/art[ií]culo|RGPD|LOPD|Reglamento|Ley\b/i);
  });
});
