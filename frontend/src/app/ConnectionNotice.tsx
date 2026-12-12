import { es } from "../i18n/es";

type ConnectionNoticeProps = { visible: boolean };

// La región está siempre montada para que la franja se anuncie al aparecer; en el flujo bajo la barra, así que no tapa nada
export function ConnectionNotice({ visible }: ConnectionNoticeProps) {
  return (
    <div role="status">
      {visible && (
        <p className="min-h-7 border-b border-ink/10 bg-sky px-4 py-1 text-sm leading-5 text-muted">
          {es.messaging.reconnecting}
        </p>
      )}
    </div>
  );
}
