import { categoryImage } from "../panel/categoryImage";

// Chrome pinta el icono de imagen rota aunque alt sea "" si la imagen tiene tamaño: se oculta sin perder el hueco
function hideOnError(event: { currentTarget: HTMLImageElement }) {
  event.currentTarget.style.visibility = "hidden";
}

function showOnLoad(event: { currentTarget: HTMLImageElement }) {
  event.currentTarget.style.visibility = "visible";
}

export function CategoryImage({ slug, className }: { slug: string; className: string }) {
  return <img src={categoryImage(slug)} alt="" onError={hideOnError} onLoad={showOnLoad} className={className} />;
}
