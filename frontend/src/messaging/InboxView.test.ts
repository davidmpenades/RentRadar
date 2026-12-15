import { createElement, createRef } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import type { ConversationListItem } from "../api/messaging";
import { photoPath } from "../api/photoPath";
import { es } from "../i18n/es";
import { categoryImage } from "../panel/categoryImage";
import { INITIAL_INBOX, type InboxState } from "./inboxState";
import { InboxView } from "./InboxView";

const uuid = (n: number) => `00000000-0000-4000-8000-${String(n).padStart(12, "0")}`;

const NOW = new Date("2026-12-12T11:00:00Z");

const baseAsset = (n: number): NonNullable<ConversationListItem["asset"]> => ({
  id: uuid(900 + n),
  title: `Bien ${n}`,
  category_slug: "kayak",
  photo_id: null,
  availability: "available",
});

const item = (n: number, overrides: Partial<ConversationListItem> = {}): ConversationListItem => ({
  id: uuid(n),
  role: "interested",
  other_display_name: null,
  other_party_deleted: false,
  asset: baseAsset(n),
  activity_at: "2026-12-12T08:05:00Z",
  unread_count: 0,
  last_message: { preview: "Hola, ¿sigue libre?", created_at: "2026-12-12T08:05:00Z", from_me: false },
  ...overrides,
});

const ready = (items: ConversationListItem[], extra: Partial<InboxState> = {}): InboxState => ({
  status: "ready",
  items,
  nextCursor: null,
  loadingMore: false,
  failure: null,
  ...extra,
});

const render = (state: InboxState, currentId: string | null = null) =>
  renderToStaticMarkup(
    createElement(InboxView, {
      state,
      now: NOW,
      currentId,
      onRetry: () => {},
      onLoadMore: () => {},
      onNavigate: () => {},
      headingRef: createRef<HTMLHeadingElement>(),
      listRef: createRef<HTMLUListElement>(),
    }),
  );

const tagOf = (html: string, name: string) => html.match(new RegExp(`<${name}\\b[^>]*>`))?.[0] ?? "";

describe("InboxView: la zona anunciada", () => {
  it("tiene un h1 «Mensajes» que recibe el foco por código", () => {
    const html = render(INITIAL_INBOX);

    expect(html.match(/<h1\b/g)).toHaveLength(1);
    expect(html).toContain(`>${es.messaging.title}</h1>`);
    expect(tagOf(html, "h1")).toContain('tabindex="-1"');
  });

  it("la región de estado está siempre montada y es educada", () => {
    for (const state of [INITIAL_INBOX, ready([]), ready([item(1)])]) {
      expect(render(state)).toContain('role="status" aria-live="polite"');
    }
  });
});

describe("InboxView: los estados", () => {
  it("cargando anuncia la carga y no pinta lista", () => {
    const html = render(INITIAL_INBOX);

    expect(html).toContain(es.messaging.inbox.loading);
    expect(html).not.toContain("<ul");
    expect(html).not.toContain("<button");
  });

  it("vacía dice que no hay conversaciones y no es un error", () => {
    const html = render(ready([]));

    expect(html).toContain(es.messaging.inbox.empty);
    expect(html).not.toContain("<ul");
    expect(html).not.toContain("<button");
  });

  it("con error dice el motivo y ofrece reintentar, sin datos parciales", () => {
    const html = render({ ...INITIAL_INBOX, status: "error", failure: "network" });

    expect(html).toContain(es.messaging.inbox.errors.network);
    expect(html).toContain(`>${es.messaging.inbox.retry}</button>`);
    expect(html).not.toContain("<ul");
  });
});

describe("InboxView: la lista", () => {
  it("es una lista nombrada por el h1 con un elemento por conversación", () => {
    const html = render(ready([item(1), item(2)]));

    const headingId = tagOf(html, "h1").match(/id="([^"]+)"/)?.[1];
    expect(tagOf(html, "ul")).toContain(`aria-labelledby="${headingId}"`);
    expect(html.match(/<li\b/g)).toHaveLength(2);
  });

  it("cada conversación es un enlace a su dirección", () => {
    const html = render(ready([item(1)]));

    expect(html).toContain(`href="/messages/${uuid(1)}"`);
  });

  it("sin alias nombra a la otra parte solo por su papel", () => {
    const asInterested = render(ready([item(1, { role: "interested" })]));
    const asOwner = render(ready([item(2, { role: "owner", asset: { ...baseAsset(2), availability: "active" } })]));

    expect(asInterested).toContain(`>${es.messaging.party.owner}<`);
    expect(asOwner).toContain(`>${es.messaging.party.interested}<`);
  });

  it("con la otra parte eliminada dice «Cuenta eliminada» y no el papel", () => {
    const html = render(ready([item(1, { other_party_deleted: true, asset: null })]));

    expect(html).toContain(es.messaging.party.deleted);
    expect(html).not.toContain(es.messaging.party.owner);
    expect(html).not.toContain("Bien 1");
  });

  it("el bien eliminado se dice como «Bien eliminado», con la imagen de «Otros» y sin etiqueta", () => {
    const html = render(ready([item(1, { other_party_deleted: true, asset: null })]));

    expect(html).toContain(`<bdi>${es.messaging.assetDeleted}</bdi>`);
    expect(tagOf(html, "img")).toContain(`src="${categoryImage("other")}"`);
    expect(html).not.toContain(es.messaging.assetStatus.unavailable);
  });

  it("con la propietaria superviviente el bien se ve como hoy y la otra parte figura eliminada", () => {
    const html = render(ready([item(1, { role: "owner", other_party_deleted: true, asset: { ...baseAsset(1), availability: "active" } })]));

    expect(html).toContain("<bdi>Bien 1</bdi>");
    expect(html).toContain(es.messaging.party.deleted);
    expect(html).not.toContain(es.messaging.party.interested);
  });

  it("con alias lo pinta como texto, antes del papel y sin duplicarlo", () => {
    const html = render(ready([item(1, { role: "interested", other_display_name: "Ana <b>López</b>" })]));

    expect(html).toContain("<bdi");
    expect(html).toContain("Ana &lt;b&gt;López&lt;/b&gt;</bdi>");
    expect(html).not.toContain("<b>López");
    expect(html.indexOf("Ana &lt;b&gt;")).toBeLessThan(html.indexOf(es.messaging.party.owner));
    expect(html.split(es.messaging.party.owner)).toHaveLength(2);
  });

  it("pinta el título del bien como texto, nunca como HTML", () => {
    const html = render(ready([item(1, { asset: { ...baseAsset(1), title: "<b>Kayak</b>" } })]));

    expect(html).toContain("<bdi>&lt;b&gt;Kayak&lt;/b&gt;</bdi>");
    expect(html).not.toContain("<b>Kayak");
  });

  it("enseña la vista previa, con «Tú: » si es propia", () => {
    const html = render(
      ready([
        item(1),
        item(2, { last_message: { preview: "Vale", created_at: "2026-12-12T08:05:00Z", from_me: true } }),
      ]),
    );

    expect(html).toContain("Hola, ¿sigue libre?");
    expect(html).toContain("Tú: Vale");
  });

  it("la hora sale en un elemento time con la fecha completa", () => {
    const html = render(ready([item(1)]));

    expect(html).toContain('<time dateTime="2026-12-12T08:05:00Z"');
    expect(html).toContain(">09:05</time>");
  });

  it("la insignia de no leídos lleva texto para el lector y no se lee dos veces", () => {
    const html = render(ready([item(1, { unread_count: 3 }), item(2)]));

    expect(html).toContain("3 sin leer");
    expect(html.match(/sin leer/g)).toHaveLength(1);
    expect(html).toContain('aria-hidden="true">3</span>');
  });

  it("el estado del bien se dice en texto según el papel", () => {
    const paused = render(ready([item(1, { role: "owner", asset: { ...baseAsset(1), availability: "paused" } })]));
    const unavailable = render(ready([item(2, { asset: { ...baseAsset(2), availability: "unavailable" } })]));
    const normal = render(ready([item(3)]));

    expect(paused).toContain(es.messaging.assetStatus.paused);
    expect(unavailable).toContain(es.messaging.assetStatus.unavailable);
    expect(normal).not.toContain(es.messaging.assetStatus.paused);
    expect(normal).not.toContain(es.messaging.assetStatus.unavailable);
  });

  it("marca como actual solo la conversación abierta a la derecha", () => {
    const html = render(ready([item(1), item(2)]), uuid(2));

    expect(html.match(/aria-current="page"/g)).toHaveLength(1);
    expect(html.indexOf(`href="/messages/${uuid(2)}"`)).toBeLessThan(html.indexOf('aria-current="page"'));
    expect(render(ready([item(1)]))).not.toContain("aria-current");
  });

  it("la miniatura es la foto pública si hay y la imagen de la categoría si no", () => {
    const withPhoto = render(ready([item(1, { asset: { ...baseAsset(1), photo_id: uuid(77) } })]));
    const without = render(ready([item(2)]));

    expect(withPhoto).toContain(`src="${photoPath(uuid(901), uuid(77), "thumb")}"`);
    expect(without).toContain(`src="${categoryImage("kayak")}"`);
    expect(tagOf(without, "img")).toContain('alt=""');
  });
});

describe("InboxView: cargar más", () => {
  it("con cursor ofrece «Cargar más»", () => {
    const html = render(ready([item(1)], { nextCursor: "1.x" }));

    expect(html).toContain(`>${es.messaging.inbox.loadMore}</button>`);
  });

  it("sin cursor no hay botón", () => {
    expect(render(ready([item(1)]))).not.toContain(es.messaging.inbox.loadMore);
  });

  it("mientras carga, el botón sigue en su sitio y queda desactivado sin perder el foco", () => {
    const html = render(ready([item(1)], { nextCursor: "1.x", loadingMore: true }));

    expect(tagOf(html, "button")).toContain('aria-disabled="true"');
    expect(tagOf(html, "button")).not.toContain(" disabled");
  });

  it("con un fallo al cargar más conserva la lista y lo dice", () => {
    const html = render(ready([item(1)], { nextCursor: "1.x", failure: "timeout" }));

    expect(html.match(new RegExp(es.messaging.inbox.errors.timeout, "g"))).toHaveLength(2);
    expect(html).toContain('<p aria-hidden="true"');
    expect(html).toContain("<ul");
    expect(html).toContain(es.messaging.inbox.loadMore);
  });
});
