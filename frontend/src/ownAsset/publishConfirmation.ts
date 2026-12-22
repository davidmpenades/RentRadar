import { es } from "../i18n/es";

// Qué se avisa antes de publicar: el bloqueo de ubicación y radio y de dónde sale el punto
export function publishConfirmation(isMunicipalityCenter: boolean): { warning: string; point: string } {
  const { confirm } = es.ownAsset.publish;
  return { warning: confirm.warning, point: isMunicipalityCenter ? confirm.pointCenter : confirm.pointRefined };
}
