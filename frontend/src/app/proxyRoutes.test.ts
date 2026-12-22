import { describe, expect, it } from "vitest";
import template from "../../../deploy/proxy/templates/rentradar.conf.template?raw";
import { resolveRoute } from "./route";

// Las ubicaciones del servidor público que devuelven el documento de la aplicación
const pageLocations = [...template.matchAll(/location\s+(=|~)\s+(\S+)\s*\{\s*include\s+\/etc\/nginx\/snippets\/spa\.conf;\s*\}/g)].map(
  (match) => ({ exact: match[1] === "=", pattern: match[2]! }),
);

function servedByProxy(path: string): boolean {
  return pageLocations.some(({ exact, pattern }) => (exact ? pattern === path : new RegExp(pattern).test(path)));
}

const ID = "0b8f3d1e-4a2c-4c3e-9d5f-6a7b8c9d0e1f";
const PATHS = [
  "/",
  "/map",
  "/map/",
  `/map/assets/${ID}`,
  `/map/assets/${ID}/`,
  "/map/assets/no-es-un-id",
  "/map/assets/",
  "/map/assets",
  `/map/assets/${ID}/mas`,
  "/register",
  "/register/",
  "/login",
  "/login/",
  "/legal",
  "/legal/",
  "/privacy",
  "/privacy/",
  "/profile",
  "/profile/",
  "/profile/otra",
  `/profile/assets/${ID}`,
  `/profile/assets/${ID}/`,
  `/profile/assets/${ID}/mas`,
  "/profile/assets/algo",
  "/profile/assets/new",
  "/profile/assets/new/",
  "/profile/assets/",
  "/profile/assets",
  `/assets/${ID}`,
  "/messages",
  "/messages/",
  `/messages/${ID}`,
  `/messages/${ID}/`,
  `/messages/${ID}/mas`,
  "/messages/algo",
  "/no-existe",
  "/Map",
  "/map/otra",
  "/index.html",
  "/api/v1/assets/",
  "/ws/messaging/",
  "/backoffice/",
];

describe("rutas del proxy", () => {
  it("lee las ubicaciones de la plantilla: las 17 exactas y las 3 con identificador", () => {
    expect(pageLocations.filter((location) => location.exact)).toHaveLength(17);
    expect(pageLocations.filter((location) => !location.exact)).toHaveLength(3);
  });

  it.each(PATHS)("%s: el proxy da la aplicación solo si resolveRoute la conoce", (path) => {
    expect(servedByProxy(path)).toBe(resolveRoute(path) !== "notFound");
  });
});
