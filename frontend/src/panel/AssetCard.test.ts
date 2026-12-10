import { isValidElement, type ImgHTMLAttributes, type ReactElement, type ReactNode, type SyntheticEvent } from "react";
import { describe, expect, it } from "vitest";

import type { components } from "../api/schema.gen";
import { AssetCard } from "./AssetCard";

type PublicAsset = components["schemas"]["PublicAsset"];
type ImageProps = ImgHTMLAttributes<HTMLImageElement>;
type FakeImage = { src: string; style: { visibility: string } };

const ASSET: PublicAsset = {
  public_id: "3f0c1f2e-5b7a-4c1d-9e8f-0a1b2c3d4e01",
  title: "Bien 1",
  category_slug: "kayak",
  category_name: "Kayak",
  price: "12.50",
  currency: "EUR",
  price_unit: "day",
  privacy_radius: 500,
  latitude: 39.45,
  longitude: -0.37,
  photo_id: null,
};
const PHOTO_ID = "9a1b2c3d-4e5f-4a6b-8c7d-0e1f2a3b4c5d";
const WITH_PHOTO: PublicAsset = { ...ASSET, photo_id: PHOTO_ID };

function childrenOf(node: ReactNode): ReactNode[] {
  if (!isValidElement<{ children?: ReactNode }>(node)) return [];
  return [node.props.children].flat();
}

function imageElements(node: ReactNode): ReactElement<ImageProps>[] {
  if (!isValidElement<ImageProps>(node)) return [];
  const own = node.type === "img" ? [node] : [];
  return [...own, ...childrenOf(node).flatMap(imageElements)];
}

function cardImage(asset: PublicAsset = ASSET): ReactElement<ImageProps> {
  const images = imageElements(AssetCard({ asset, onOpen: () => {} }));
  expect(images).toHaveLength(1);
  return images[0]!;
}

// Sin DOM en los tests: el evento solo necesita la imagen como currentTarget
const eventOn = (image: FakeImage) => ({ currentTarget: image }) as unknown as SyntheticEvent<HTMLImageElement>;

// renderToStaticMarkup no pinta los manejadores: se llama al componente y se disparan sobre una imagen falsa
describe("AssetCard: imagen que no llega", () => {
  it("si la imagen falla, se oculta y conserva su hueco de 72 px", () => {
    const image = cardImage();
    const fake: FakeImage = { src: String(image.props.src), style: { visibility: "" } };

    expect(image.props.onError).toBeTypeOf("function");
    image.props.onError?.(eventOn(fake));

    expect(fake.style.visibility).toBe("hidden");
    expect(image.props.width).toBe(72);
    expect(image.props.height).toBe(72);
  });

  it("si después cambia el src y la imagen carga, vuelve a verse", () => {
    const image = cardImage();
    const fake: FakeImage = { src: String(image.props.src), style: { visibility: "" } };

    expect(image.props.onError).toBeTypeOf("function");
    expect(image.props.onLoad).toBeTypeOf("function");
    image.props.onError?.(eventOn(fake));
    fake.src = "/src/assets/categories/other.webp?no-inline";
    image.props.onLoad?.(eventOn(fake));

    expect(fake.style.visibility).toBe("visible");
  });
});

describe("AssetCard: abre su ficha", () => {
  function link(onOpen: (id: string) => void): ReactElement<{ to: string; onNavigate: (path: string) => void }> {
    const item = AssetCard({ asset: ASSET, onOpen }) as ReactElement<{ children: ReactElement }>;
    return item.props.children as ReactElement<{ to: string; onNavigate: (path: string) => void }>;
  }

  it("enlaza a la ficha del bien", () => {
    expect(link(() => {}).props.to).toBe(`/map/assets/${ASSET.public_id}`);
  });

  it("al seguir el enlace avisa con el id del bien, no con la dirección", () => {
    const opened: string[] = [];
    const element = link((id) => opened.push(id));

    element.props.onNavigate(element.props.to);

    expect(opened).toEqual([ASSET.public_id]);
  });
});

describe("AssetCard: miniatura de la primera foto", () => {
  const thumbnail = `/api/v1/public/assets/${ASSET.public_id}/photos/${PHOTO_ID}/thumb/`;

  it("con foto, enseña la miniatura de esa foto y no la imagen de la categoría", () => {
    expect(cardImage(WITH_PHOTO).props.src).toBe(thumbnail);
    expect(cardImage(ASSET).props.src).not.toBe(thumbnail);
    expect(cardImage(ASSET).props.src).toContain("kayak");
  });

  it("es decorativa, de tamaño fijo y de carga diferida, con foto o sin ella", () => {
    for (const asset of [ASSET, WITH_PHOTO]) {
      const { alt, width, height, loading } = cardImage(asset).props;
      expect({ alt, width, height, loading }).toEqual({ alt: "", width: 72, height: 72, loading: "lazy" });
    }
  });

  it("si la miniatura falla, pasa a la imagen de la categoría sin ocultarse", () => {
    const image = cardImage(WITH_PHOTO);
    const fake: FakeImage = { src: thumbnail, style: { visibility: "" } };

    image.props.onError?.(eventOn(fake));

    expect(fake.src).toContain("kayak");
    expect(fake.style.visibility).not.toBe("hidden");
  });

  it("si falla también la imagen de la categoría, se oculta y no entra en bucle", () => {
    const image = cardImage(WITH_PHOTO);
    const fake: FakeImage = { src: thumbnail, style: { visibility: "" } };

    image.props.onError?.(eventOn(fake));
    const categorySrc = fake.src;
    image.props.onError?.(eventOn(fake));

    expect(fake.src).toBe(categorySrc);
    expect(fake.style.visibility).toBe("hidden");
  });
});
