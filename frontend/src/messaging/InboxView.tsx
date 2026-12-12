import type { Ref } from "react";

import { es } from "../i18n/es";
import { InboxItem } from "./InboxItem";
import { inboxStatusText, type InboxState } from "./inboxState";

const TITLE_ID = "inbox-title";

type InboxViewProps = {
  state: InboxState;
  now: Date;
  // Conversación abierta a la derecha, si la hay
  currentId: string | null;
  onRetry: () => void;
  onLoadMore: () => void;
  onNavigate: (path: string) => void;
  // Destino del foco al llegar y al reintentar: el botón desaparece y el foco no debe perderse
  headingRef: Ref<HTMLHeadingElement>;
  listRef: Ref<HTMLUListElement>;
};

// Solo marcado: el acceso y las peticiones los decide la página
export function InboxView({ state, now, currentId, onRetry, onLoadMore, onNavigate, headingRef, listRef }: InboxViewProps) {
  const failedFirstLoad = state.status === "error";
  return (
    <div className="flex flex-col pb-4">
      <div className="flex flex-col gap-1 border-b border-ink/10 px-4 py-4">
        {/* Recibe el foco por código y no es un control; el ! es necesario porque la regla global :focus-visible no va en una capa */}
        <h1 ref={headingRef} id={TITLE_ID} tabIndex={-1} className="text-2xl font-bold outline-none!">
          {es.messaging.title}
        </h1>
        <div role="status" aria-live="polite" className="text-sm text-muted">
          {inboxStatusText(state)}
        </div>
        {failedFirstLoad && (
          <button type="button" onClick={onRetry} className="btn btn-primary mt-2 self-start">
            {es.messaging.inbox.retry}
          </button>
        )}
      </div>
      {state.status === "ready" && state.items.length > 0 && (
        <ul ref={listRef} aria-labelledby={TITLE_ID}>
          {state.items.map((item) => (
            <InboxItem key={item.id} item={item} now={now} current={item.id === currentId} onNavigate={onNavigate} />
          ))}
        </ul>
      )}
      {/* Se repite junto al botón, que es donde mira quien pulsó; el lector ya lo oye en la región de estado */}
      {state.status === "ready" && state.failure && (
        <p aria-hidden="true" className="mx-4 mt-4 text-sm text-danger">
          {es.messaging.inbox.errors[state.failure]}
        </p>
      )}
      {state.status === "ready" && state.nextCursor !== null && (
        <button
          type="button"
          // aria-disabled y no disabled: el foco no se pierde mientras carga
          aria-disabled={state.loadingMore}
          onClick={state.loadingMore ? undefined : onLoadMore}
          className="btn btn-secondary mx-4 mt-4 self-start"
        >
          {es.messaging.inbox.loadMore}
        </button>
      )}
    </div>
  );
}
