import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { es } from "../i18n/es";
import { classesOf } from "../testing/classesOf";
import { HomePage } from "./HomePage";

const page = () => renderToStaticMarkup(createElement(HomePage, { onNavigate: () => {} }));
const attributesOf = (tag: string) =>
  Object.fromEntries([...tag.matchAll(/\s([\w-]+)="([^"]*)"/g)].map((match): [string, string] => [match[1]!, match[2]!]));

describe("HomePage", () => {
  it("tiene un solo título de nivel 1 con el texto aprobado", () => {
    expect(page().match(/<h1\b[^>]*>.*?<\/h1>/g)).toEqual([expect.stringContaining(es.home.title)]);
    expect(es.home.title).toBe("Busca bienes en alquiler");
  });

  it("tiene una sola región principal", () => {
    expect(page().match(/<main\b/g)).toHaveLength(1);
  });

  it("se desplaza dentro de su contenedor, que ocupa toda la zona de contenido", () => {
    const root = page().match(/^<div\b[^>]*>/)?.[0] ?? "";
    expect(classesOf(root)).toEqual(expect.arrayContaining(["h-full", "overflow-y-auto"]));
  });

  it("ofrece «Ver el mapa» como enlace a /map de al menos 44 px", () => {
    const link = page().match(/<a\b[^>]*>[^<]*<\/a>/g)?.find((tag) => tag.includes(es.home.goToMap)) ?? "";
    expect(attributesOf(link).href).toBe("/map");
    expect(classesOf(link)).toEqual(expect.arrayContaining(["btn", "btn-secondary"]));
  });
});
