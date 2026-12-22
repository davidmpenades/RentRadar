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

const legal = () => renderToStaticMarkup(createElement(LegalPage, { onNavigate: () => {} }));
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

const PENDING = "Pendiente del responsable.";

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
  });

  it("no cita LinkedIn", () => {
    expect(render().toLowerCase()).not.toContain("linkedin");
  });
});

describe("/legal", () => {
  it("lleva la sección del titular, que remite a /privacy, y no dice nada pendiente", () => {
    expect(headings(legal(), 2)).toEqual([es.legal.owner, "Fuentes de datos", es.legal.credits.title]);
    expect(legal()).not.toContain(PENDING);
    expect(textOf(sectionOf(legal(), es.legal.owner))).toBe(
      es.legal.owner + es.legal.ownerBefore + es.privacy.controller + es.legal.ownerAfter,
    );
  });

  it("cita la fuente de los municipios, literal, en su propia sección", () => {
    expect(textOf(sectionOf(legal(), "Fuentes de datos"))).toBe(
      "Fuentes de datosLos municipios proceden del Nomenclátor Geográfico de Municipios y Entidades de Población (NGMEP) del Instituto Geográfico Nacional. Obra derivada de NGMEP CC-BY 4.0 ign.es.",
    );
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
    // Los créditos, los enlaces a licencias y el de «Titular» a /privacy
    const licenseLinks = demoCredits.filter((entry) => "licenseUrl" in entry).length;
    expect(links).toHaveLength(credits.length + demoCredits.length + licenseLinks + 1);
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

  it("una CC BY lleva además el título de la obra y el enlace a su licencia, a 44 px y con noreferrer", () => {
    const licenseUrl = "https://creativecommons.org/licenses/by/2.0";
    const html = credited([
      { file: "x.jpg", title: "Una obra", author: "Ana", page: "https://commons.wikimedia.org/wiki/File:X.jpg", license: "CC BY 2.0", licenseUrl },
    ]);
    expect(textOf(html)).toContain("«Una obra», Ana (CC BY 2.0)");
    const link = anchors(html).find((tag) => attributesOf(tag).href === licenseUrl) ?? "";
    expect(textOf(link)).toBe("CC BY 2.0");
    expect(attributesOf(link).rel).toContain("noreferrer");
    expect(classesOf(link)).toContain("min-h-11");
  });

  it("un autor con marcado sale escapado, como texto", () => {
    const html = credited([
      { file: "x.webp", title: "<u>Obra</u>", author: "<b>Mala</b> & <img src=x>", page: "https://unsplash.com/photos/x", license: "<i>L</i>" },
    ]);
    expect(html).not.toContain("<b>");
    expect(html).not.toContain("<img");
    expect(html).not.toContain("<i>");
    expect(html).toContain("&lt;b&gt;Mala&lt;/b&gt; &amp; &lt;img src=x&gt;");
    expect(html).toContain("(&lt;i&gt;L&lt;/i&gt;)");
    expect(html).not.toContain("<u>");
    expect(html).toContain("«&lt;u&gt;Obra&lt;/u&gt;», ");
  });
});

describe("créditos de las fotos de demostración", () => {
  const section = () => sectionOf(legal(), es.legal.credits.title);

  it("llevan su propia presentación, después de la de la portada y de sus enlaces", () => {
    expect(es.legal.credits.demoIntro).toBe(
      "Las fotos de los bienes de demostración son de estos autores, salvo las propias. Están recortadas y reducidas.",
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
      expect(textOf(html)).toContain(`${entry.author} (${entry.license})`);
      if ("title" in entry) expect(textOf(html)).toContain(`«${entry.title}», ${entry.author}`);
    }
  });

  it("son treinta y siete enlaces en total, hay tres h2 y el de los créditos va el último", () => {
    expect(anchors(legal())).toHaveLength(37);
    expect(headings(legal(), 2)).toEqual([es.legal.owner, es.legal.sources.title, es.legal.credits.title]);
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
  it("lleva las secciones del titular, los datos, los mensajes, los derechos y los terceros", () => {
    expect(headings(privacy(), 2)).toEqual([
      es.privacy.controller,
      es.privacy.data,
      es.privacy.messages.title,
      es.privacy.rights,
      es.privacy.thirdParties.title,
    ]);
  });

  it("el titular lleva su nombre y su contacto, y el resto de la sección dice dónde están los datos", () => {
    const html = sectionOf(privacy(), es.privacy.controller);
    const section = textOf(html);
    expect(section.startsWith(es.privacy.controller + "Titular: David Moreno. Contacto: admin@rentradar.es.")).toBe(true);
    expect(section).not.toContain(PENDING);
    expect(section).toMatch(/servidor virtual de OVHcloud situado en el Reino Unido/);
    // La fuente de la decisión de adecuación va citada como texto, sin enlace
    expect(section).toMatch(/Decisión de Ejecución C\(2025\) 8771 final, de 19 de diciembre de 2025/);
    expect(section).toMatch(/vigente hasta el 27 de diciembre de 2031/);
    expect(section).toMatch(/OVHcloud \(alojamiento\), Resend \(envío de correo\) y el servidor de teselas del mapa/);
    expect(html).not.toContain("<a ");
  });

  it("explica qué datos se tratan y para qué, solo los que el código guarda o cuenta", () => {
    const section = textOf(sectionOf(privacy(), es.privacy.data));
    expect(section).toMatch(/tu correo, la huella de tu contraseña \(nunca la contraseña\), si la cuenta está aprobada, la fecha de alta, la del último acceso y, si lo pones, tu alias/);
    expect(section).toMatch(/sesión que se guarda en la base de datos y dura 14 días/);
    expect(section).toMatch(/dos cookies técnicas/);
    expect(section).toMatch(/ni cookies ni almacenamiento propios de analítica ni de publicidad/);
    expect(section).toMatch(/Se guarda la ubicación exacta que indicas, pero la web solo muestra una zona aproximada/);
    expect(section).toMatch(/sin metadatos/);
    expect(section).toMatch(/se cuentan las peticiones por dirección IP/);
    expect(section).toMatch(/de minutos a un día/);
    expect(section).toMatch(/El servidor web anota la fecha, tu dirección IP, la ruta pedida sin los parámetros de búsqueda y el resultado, y los guarda 7 días/);
    expect(section).toMatch(/aviso con el correo de la cuenta nueva/);
    expect(section).toMatch(/La plataforma no envía ningún otro correo/);
  });

  it("dice cuánto pueden seguir los datos en las copias tras borrar la cuenta", () => {
    const section = textOf(sectionOf(privacy(), es.privacy.rights));
    expect(section).toMatch(/copias propias de la base de datos hasta 28 días/);
    expect(section).toMatch(/copia automática del proveedor del servidor hasta 7 días/);
    expect(section).toMatch(/en el peor caso, unos 35 días en total/);
    expect(section).toMatch(/se vuelven a aplicar los borrados posteriores a la copia/);
  });

  it("los derechos explican cómo ejercerlos, el borrado de la cuenta y lo que queda, y la reclamación ante la AEPD", () => {
    const html = sectionOf(privacy(), es.privacy.rights);
    const section = textOf(html);
    expect(section.startsWith(es.privacy.rights + "Tienes los derechos de acceso, rectificación, supresión, oposición, limitación del tratamiento y portabilidad")).toBe(true);
    expect(section).toMatch(/escribe a admin@rentradar.es desde el correo de tu cuenta y te responderemos en el plazo de un mes/);
    expect(section).toMatch(/reclamación ante la Agencia Española de Protección de Datos \(aepd.es\)/);
    expect(section).toMatch(/Puedes pedir que se elimine tu cuenta escribiendo a admin@rentradar.es desde el correo de la cuenta\./);
    expect(section).toMatch(/Te responderemos a ese correo para confirmar que la petición es tuya y, una vez confirmada, la eliminaremos en el plazo de un mes/);
    expect(section).toMatch(/Se borran tu cuenta, tu alias, tus bienes con sus fotos y los mensajes que has escrito/);
    expect(section).toMatch(/La otra persona de cada conversación conserva la conversación y sus propios mensajes y verá «Cuenta eliminada» en lugar de tu alias/);
    expect(section).toMatch(/una conversación que se queda sin mensajes se borra entera/);
    expect(section).toMatch(/tendrás que registrarte de nuevo como cuenta nueva, sin tu historial/);
    expect(section).toMatch(/Tras eliminarla se conserva el registro interno de que se eliminó \(la fecha y un número interno, sin tu correo ni tu alias\)/);
    expect(section).toMatch(/el correo de tu petición y de su confirmación durante 12 meses/);
    expect(section).toMatch(/pueden seguir viéndose en la memoria del navegador hasta 5 minutos/);
    expect(section).not.toContain(PENDING);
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
    expect(section).toMatch(/Si una persona elimina su cuenta, se borran los mensajes que escribió; la otra persona conserva la conversación y sus propios mensajes y verá «Cuenta eliminada»/);
    expect(section).not.toMatch(/sin límite de tiempo/);
    expect(section).not.toMatch(/aún no existe/);
    expect(section).not.toMatch(/aún no están definidas/);
    expect(section).toMatch(/ni para publicidad, ni para estadísticas/);
    expect(section).not.toContain(PENDING);
    expect(sectionOf(privacy(), es.privacy.messages.title)).not.toContain("<li");
  });

  it("nombra los cinco terceros, cada uno con su momento", () => {
    const section = textOf(sectionOf(privacy(), es.privacy.thirdParties.title));
    expect(section).toMatch(/OVHcloud, que aloja el servidor en el Reino Unido: guarda todos los datos de la plataforma, también las copias/);
    expect(section).toMatch(/servidor de teselas del mapa \(OpenFreeMap\), cuando abres el mapa: recibe tu dirección IP y la zona que miras/);
    expect(section).toMatch(/Unsplash, Pexels, Pixabay, Wikimedia Commons, StockSnap y Creative Commons, cuando pulsas el crédito de una foto o el enlace a su licencia/);
    expect(section).toMatch(/servicio de correo \(Resend\), que envía desde su región de Irlanda, por el aviso de cada registro nuevo/);
    expect(section).toMatch(/proveedor de correo donde el titular recibe los avisos y las peticiones enviadas a admin@rentradar.es/);
    expect(sectionOf(privacy(), es.privacy.thirdParties.title).match(/<li\b/g)).toHaveLength(5);
  });

  it("no lleva la sección de créditos de las fotos ni sus enlaces", () => {
    expect(privacy()).not.toContain(es.legal.credits.title);
    expect(privacy()).not.toContain(es.legal.credits.intro);
    expect(anchors(privacy())).toEqual([]);
    for (const entry of credits) expect(privacy()).not.toContain(entry.author);
  });

  it("no cita artículos ni leyes concretas; solo nombra el RGPD al hablar de los derechos", () => {
    expect(privacy()).not.toMatch(/art[ií]culo|LOPD|Ley\b/i);
    expect(textOf(sectionOf(privacy(), es.privacy.rights))).toContain("(RGPD)");
  });

  it("ninguna página legal dice «Pendiente del responsable»", () => {
    expect(privacy()).not.toContain(PENDING);
    expect(legal()).not.toContain(PENDING);
  });
});
