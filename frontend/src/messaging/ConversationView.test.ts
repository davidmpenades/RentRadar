import { createElement, createRef } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import type { Conversation, Message } from "../api/messaging";
import { es } from "../i18n/es";
import type { SendResult } from "./composer";
import { INITIAL_CONVERSATION, type ConversationState } from "./conversationState";
import { ConversationView } from "./ConversationView";

const uuid = (n: number) => `00000000-0000-4000-8000-${String(n).padStart(12, "0")}`;

const NOW = new Date("2026-12-12T11:00:00Z");

const conversation = (overrides: Partial<Conversation> = {}, availability: Conversation["asset"]["availability"] = "available"): Conversation => ({
  id: uuid(500),
  role: "interested",
  asset: { id: uuid(900), title: "Patinete eléctrico", category_slug: "kayak", photo_id: null, availability },
  ...overrides,
});

const message = (n: number, overrides: Partial<Message> = {}): Message => ({
  id: uuid(n),
  text: `mensaje ${n}`,
  created_at: "2026-12-12T08:05:00Z",
  from_me: false,
  ...overrides,
});

const ready = (extra: Partial<ConversationState> = {}, conv: Conversation = conversation()): ConversationState => ({
  ...INITIAL_CONVERSATION,
  status: "ready",
  conversation: conv,
  messages: [message(1), message(2, { from_me: true })],
  ...extra,
});

const render = (state: ConversationState, onBack: (() => void) | null = null) =>
  renderToStaticMarkup(
    createElement(ConversationView, {
      state,
      now: NOW,
      onBack,
      onRetry: () => {},
      onLoadOlder: () => {},
      onSend: () => Promise.resolve<SendResult>({ kind: "failed", error: "other" }),
      onMarkRead: () => {},
      headingRef: createRef<HTMLHeadingElement>(),
    }),
  );

const tagOf = (html: string, name: string) => html.match(new RegExp(`<${name}\\b[^>]*>`))?.[0] ?? "";

describe("ConversationView: la zona anunciada", () => {
  it("la sección se nombra por un h2 que recibe el foco por código", () => {
    const html = render(ready());

    expect(html.match(/<h2\b/g)).toHaveLength(1);
    expect(tagOf(html, "h2")).toContain('tabindex="-1"');
    expect(tagOf(html, "section")).toContain('aria-labelledby="conversation-title"');
    expect(tagOf(html, "h2")).toContain('id="conversation-title"');
  });

  it("el h2 nombra a la otra parte por su papel y debajo va el título del bien", () => {
    expect(render(ready())).toContain(`>${es.messaging.party.owner}</h2>`);
    expect(render(ready({}, conversation({ role: "owner" }, "active")))).toContain(`>${es.messaging.party.interested}</h2>`);
    expect(render(ready())).toContain("<bdi>Patinete eléctrico</bdi>");
  });

  it("una conversación no encontrada lo dice en el h2 y no pide ni pinta nada más", () => {
    const html = render({ ...INITIAL_CONVERSATION, status: "notFound" });

    expect(html).toContain(`>${es.messaging.conversation.notFound}</h2>`);
    expect(html).not.toContain("<textarea");
    expect(html).not.toContain("<ol");
  });

  it("la región de estado está siempre montada y es educada", () => {
    for (const state of [INITIAL_CONVERSATION, ready(), { ...INITIAL_CONVERSATION, status: "notFound" as const }]) {
      const html = render(state);
      expect(html).toContain('role="status"');
      expect(html).toContain('aria-live="polite"');
    }
  });
});

describe("ConversationView: cargando y error", () => {
  it("cargando dice que carga y no enseña el redactor", () => {
    const html = render(INITIAL_CONVERSATION);

    expect(html).toContain(es.messaging.conversation.loading);
    expect(html).not.toContain("<textarea");
  });

  it("un error de carga dice el motivo, ofrece «Reintentar» y no pinta datos parciales", () => {
    const html = render({ ...INITIAL_CONVERSATION, status: "error", failure: "network" });

    expect(html).toContain(es.messaging.conversation.errors.network);
    expect(html).toContain(`>${es.messaging.conversation.retry}</button>`);
    expect(html).not.toContain("<textarea");
    expect(html).not.toContain("<ol");
  });
});

describe("ConversationView: «Volver»", () => {
  it("solo está en una columna, como flecha con nombre accesible y de 44 px", () => {
    const html = render(ready(), () => {});
    const button = html.match(/<button\b[^>]*aria-label="Volver a los mensajes"[^>]*>/)?.[0] ?? "";

    expect(button).toContain("size-11");
    expect(render(ready(), null)).not.toContain(es.messaging.conversation.back);
  });

  it("está también si la conversación no se encuentra", () => {
    expect(render({ ...INITIAL_CONVERSATION, status: "notFound" }, () => {})).toContain(es.messaging.conversation.back);
  });
});

describe("ConversationView: estado del bien según el papel", () => {
  it("un bien activo o disponible no lleva etiqueta ni franja", () => {
    for (const conv of [conversation({ role: "owner" }, "active"), conversation({}, "available")]) {
      const html = render(ready({}, conv));
      expect(html).not.toContain(es.messaging.assetStatus.paused);
      expect(html).not.toContain(es.messaging.assetStatus.unavailable);
      expect(html).not.toContain(es.messaging.conversation.pausedStrip);
      expect(html).not.toContain(es.messaging.conversation.unavailableStrip);
    }
  });

  it("al propietario le dice «Pausado», con la franja de la maqueta", () => {
    const html = render(ready({}, conversation({ role: "owner" }, "paused")));

    expect(html).toContain(`>${es.messaging.assetStatus.paused}</span>`);
    expect(html).toContain("Este bien está en pausa. Podéis seguir escribiéndoos.");
  });

  it("al interesado le dice «No disponible» y no le revela que esté en pausa", () => {
    const html = render(ready({}, conversation({}, "unavailable")));

    expect(html).toContain(`>${es.messaging.assetStatus.unavailable}</span>`);
    expect(html).toContain(es.messaging.conversation.unavailableStrip);
    expect(html).not.toContain("en pausa");
    expect(html).not.toContain(es.messaging.assetStatus.paused);
  });
});

describe("ConversationView: mensajes", () => {
  it("los mensajes son texto plano: nada de HTML y se respetan los saltos de línea", () => {
    const html = render(ready({ messages: [message(1, { text: '<b onclick="x()">negrita</b>\n<script>alert(1)</script>' })] }));

    expect(html).toContain("&lt;b onclick=&quot;x()&quot;&gt;negrita&lt;/b&gt;");
    expect(html).not.toContain("<script");
    expect(html).not.toContain("<b ");
    const paragraph = html.match(/<p\b[^>]*dir="auto"[^>]*>/)?.[0] ?? "";
    expect(paragraph).toContain("whitespace-pre-wrap");
    expect(paragraph).toContain("wrap-anywhere");
  });

  it("un enlace escrito no se convierte en enlace", () => {
    const html = render(ready({ messages: [message(1, { text: "https://ejemplo.test/x" })] }));

    expect(html).toContain("https://ejemplo.test/x");
    expect(html).not.toContain("<a ");
  });

  it("los propios van a la derecha y los ajenos a la izquierda, con un máximo del 75 %", () => {
    const html = render(ready());
    const bubbles = html.match(/<li class="flex max-w-\[75%\][^"]*"/g) ?? [];

    expect(bubbles).toHaveLength(2);
    expect(bubbles[0]).toContain("self-start");
    expect(bubbles[1]).toContain("self-end");
  });

  it("cada mensaje dice en texto quién lo escribe para el lector de pantalla", () => {
    const html = render(ready());

    expect(html).toContain(`<span class="sr-only">${es.messaging.party.owner}: </span>`);
    expect(html).toContain(`<span class="sr-only">${es.messaging.conversation.you}: </span>`);
  });

  it("la hora va dentro de la burbuja, en la zona de Madrid", () => {
    const html = render(ready({ messages: [message(1, { created_at: "2026-12-12T08:05:00Z" })] }));

    expect(html).toContain('<time dateTime="2026-12-12T08:05:00Z"');
    expect(html).toContain(">09:05</time>");
  });

  it("hay un separador de día por cada día de Madrid, en un h3", () => {
    const html = render(
      ready({
        messages: [
          message(1, { created_at: "2026-12-10T10:00:00Z" }),
          message(2, { created_at: "2026-12-11T10:00:00Z" }),
          message(3, { created_at: "2026-12-12T08:00:00Z" }),
        ],
      }),
    );

    expect(html.match(/<h3\b/g)).toHaveLength(3);
    for (const label of ["jueves, 10 de diciembre", "Ayer", "Hoy"]) expect(html).toContain(`>${label}</h3>`);
  });

  it("la lista tiene nombre accesible y sin mensajes invita a escribir", () => {
    const html = render(ready({ messages: [] }));

    expect(tagOf(html, "ol")).toContain(`aria-label="${es.messaging.conversation.messages}"`);
    expect(html).toContain(es.messaging.conversation.empty);
  });
});

describe("ConversationView: historial", () => {
  it("«Cargar anteriores» solo se ofrece si hay más", () => {
    expect(render(ready({ hasOlder: true }))).toContain(`>${es.messaging.conversation.loadOlder}</button>`);
    expect(render(ready({ hasOlder: false }))).not.toContain(es.messaging.conversation.loadOlder);
  });

  it("mientras carga, el botón sigue en el árbol con aria-disabled y no con disabled", () => {
    const html = render(ready({ hasOlder: true, loadingOlder: true }));
    const button = html.match(/<button\b[^>]*>(?=Cargar anteriores)/)?.[0] ?? "";

    expect(button).toContain('aria-disabled="true"');
    expect(button).not.toContain(" disabled");
  });

  it("el historial es una región con nombre y alcanzable con el teclado", () => {
    const html = render(ready());
    const region = html.match(/<div\b[^>]*role="region"[^>]*>/)?.[0] ?? "";

    expect(region).toContain(`aria-label="${es.messaging.conversation.history}"`);
    expect(region).toContain('tabindex="0"');
    expect(region).toContain("overflow-y-auto");
  });
});

describe("ConversationView: redactor", () => {
  it("el campo tiene su etiqueta, el límite de 2000 y una línea de partida", () => {
    const html = render(ready());
    const textarea = tagOf(html, "textarea");

    expect(html).toContain(`<label for="composer-input" class="sr-only">${es.messaging.composer.label}</label>`);
    expect(textarea).toContain('maxLength="2000"');
    expect(textarea).toContain('rows="1"');
    expect(textarea).toContain(`placeholder="${es.messaging.composer.label}"`);
  });

  it("el botón «Enviar» solo lleva icono con aria-label y aria-disabled sin texto escrito, nunca disabled", () => {
    const html = render(ready());
    const button = html.match(/<button\b[^>]*aria-label="Enviar"[^>]*>/)?.[0] ?? "";

    expect(button).toContain('aria-disabled="true"');
    expect(button).not.toContain(" disabled");
    expect(button).toContain("size-12");
    expect(html).toMatch(/aria-label="Enviar"[^>]*><svg[^>]*aria-hidden="true"/);
  });

  it("el error del redactor tiene una región de estado siempre montada y vacía al empezar", () => {
    expect(render(ready())).toContain('<div role="status" id="composer-error"></div>');
  });
});
