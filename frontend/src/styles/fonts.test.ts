import { describe, expect, it } from "vitest";

import fontsCss from "./fonts.css?raw";

const FOLDER = "../assets/fonts/";
const licenses = import.meta.glob<string>("../assets/fonts/**/*", { eager: true, query: "?raw", import: "default" });
const names = Object.keys(licenses)
  .map((path) => path.slice(FOLDER.length))
  .sort();

const FAMILIES = [
  { folder: "unbounded", name: "Unbounded" },
  { folder: "manrope", name: "Manrope" },
];

describe("las licencias de las fuentes", () => {
  it("la carpeta solo tiene la licencia de cada familia", () => {
    expect(names).toEqual(FAMILIES.map(({ folder }) => `${folder}/OFL.txt`).sort());
  });

  it.each(FAMILIES)("la de $name es la SIL Open Font License y nombra a su familia", ({ folder, name }) => {
    const text = licenses[`${FOLDER}${folder}/OFL.txt`];
    expect(text).toContain("SIL Open Font License");
    expect(text).toContain(name);
  });
});

describe("fonts.css", () => {
  it("declara solo las dos familias, con font-display swap", () => {
    const blocks = fontsCss.match(/@font-face\s*{[^}]*}/g) ?? [];
    const families = blocks.map((block) => /font-family:\s*"([^"]+)"/.exec(block)?.[1]);
    expect(families).toEqual(["Unbounded Variable", "Manrope Variable"]);
    for (const block of blocks) expect(block).toMatch(/font-display:\s*swap/);
  });

  it("no carga nada de fuera del propio origen", () => {
    expect(fontsCss).not.toMatch(/https?:|\/\//);
  });
});
