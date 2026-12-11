// Chrome pinta el icono de imagen rota aunque alt sea "" si la imagen tiene tamaño: se oculta sin perder el hueco
export function hideOnError(event: { currentTarget: HTMLImageElement }) {
  event.currentTarget.style.visibility = "hidden";
}

export function showOnLoad(event: { currentTarget: HTMLImageElement }) {
  event.currentTarget.style.visibility = "visible";
}
