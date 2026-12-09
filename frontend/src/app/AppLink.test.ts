import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";

import { AppLink, followAppLink } from "./AppLink";

const plain = { button: 0, metaKey: false, ctrlKey: false, shiftKey: false, altKey: false, defaultPrevented: false };

function click(change: Partial<typeof plain> = {}) {
  const preventDefault = vi.fn();
  const onNavigate = vi.fn();
  followAppLink({ ...plain, ...change, preventDefault }, "/legal", onNavigate);
  return { preventDefault, onNavigate };
}

describe("followAppLink", () => {
  it("con un clic simple navega al destino y evita la recarga", () => {
    const { preventDefault, onNavigate } = click();

    expect(onNavigate).toHaveBeenCalledExactlyOnceWith("/legal");
    expect(preventDefault).toHaveBeenCalledOnce();
  });

  it.each([
    ["Cmd", { metaKey: true }],
    ["Ctrl", { ctrlKey: true }],
    ["Mayúsculas", { shiftKey: true }],
    ["Alt", { altKey: true }],
    ["el botón central", { button: 1 }],
    ["el botón derecho", { button: 2 }],
    ["un evento ya cancelado", { defaultPrevented: true }],
  ])("con %s lo deja al navegador: ni navega ni cancela el clic", (_label, change) => {
    const { preventDefault, onNavigate } = click(change);

    expect(onNavigate).not.toHaveBeenCalled();
    expect(preventDefault).not.toHaveBeenCalled();
  });
});

describe("AppLink", () => {
  const html = (props: { className?: string } = {}) =>
    renderToStaticMarkup(
      createElement(AppLink, { to: "/privacy", onNavigate: () => {}, children: "Privacidad", ...props }),
    );

  it("es un enlace normal con href al destino y su texto, para abrirlo en otra pestaña", () => {
    expect(html()).toBe('<a href="/privacy">Privacidad</a>');
  });

  it("lleva las clases que recibe", () => {
    expect(html({ className: "btn" })).toBe('<a href="/privacy" class="btn">Privacidad</a>');
  });
});
