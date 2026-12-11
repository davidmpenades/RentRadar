import type { ImgHTMLAttributes } from "react";

import { categoryImage } from "../panel/categoryImage";
import { hideOnError, showOnLoad } from "./imageVisibility";

type CategoryImageProps = {
  slug: string;
  className: string;
} & Pick<ImgHTMLAttributes<HTMLImageElement>, "width" | "height" | "loading" | "decoding">;

export function CategoryImage({ slug, className, ...size }: CategoryImageProps) {
  return <img src={categoryImage(slug)} alt="" onError={hideOnError} onLoad={showOnLoad} className={className} {...size} />;
}
