import { Fragment, useEffect, useRef, type ReactNode, type Ref } from "react";

import type { Conversation, Message } from "../api/messaging";
import { es } from "../i18n/es";
import { AssetThumbnail } from "./AssetThumbnail";
import type { SendResult } from "./composer";
import {
  assetStatusLabel,
  conversationStatusText,
  groupByDay,
  readTarget,
  type ConversationFailure,
  type ConversationState,
} from "./conversationState";
import { MessageComposer } from "./MessageComposer";
import { otherPartyRole } from "./party";
import { PartyName } from "./PartyName";
import { formatMessageTime } from "./time";
import { useMessageScroll, useTabVisible } from "./useMessageScroll";

const TITLE_ID = "conversation-title";

type ConversationViewProps = {
  state: ConversationState;
  now: Date;
  // Solo en una columna: en dos, la bandeja ya está a la vista
  onBack: (() => void) | null;
  onRetry: () => void;
  onLoadOlder: () => void;
  onSend: (attempt: { clientId: string; text: string }) => Promise<SendResult>;
  onMarkRead: (upTo: string) => void;
  // Destino del foco al abrir: la zona se anuncia por su título
  headingRef: Ref<HTMLHeadingElement>;
};

function BackButton({ onBack }: { onBack: () => void }) {
  return (
    <button
      type="button"
      onClick={onBack}
      aria-label={es.messaging.conversation.back}
      className="btn btn-secondary size-11 shrink-0 px-0"
    >
      <svg
        viewBox="0 0 24 24"
        aria-hidden="true"
        focusable="false"
        fill="none"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
        className="size-6"
      >
        <path d="M19 12H5" />
        <path d="m12 19-7-7 7-7" />
      </svg>
    </button>
  );
}

const stripText = (availability: NonNullable<Conversation["asset"]>["availability"]): string | null => {
  if (availability === "paused") return es.messaging.conversation.pausedStrip;
  if (availability === "unavailable") return es.messaging.conversation.unavailableStrip;
  return null;
};

function Header({
  conversation,
  title,
  onBack,
  headingRef,
}: {
  conversation: Conversation | null;
  title: ReactNode;
  onBack: (() => void) | null;
  headingRef: Ref<HTMLHeadingElement>;
}) {
  const statusLabel = conversation?.asset ? assetStatusLabel(conversation.asset.availability) : null;
  return (
    <header className="flex shrink-0 items-center gap-3 border-b border-line bg-surface px-3 py-2">
      {onBack && <BackButton onBack={onBack} />}
      {conversation && <AssetThumbnail asset={conversation.asset} />}
      <div className="grid min-w-0 flex-1 grid-cols-1">
        {/* Recibe el foco por código y no es un control; el ! es necesario porque la regla global :focus-visible no va en una capa */}
        <h2 ref={headingRef} id={TITLE_ID} tabIndex={-1} className="truncate font-bold outline-none!">
          {title}
        </h2>
        {conversation && (
          <div className="flex items-center gap-2">
            <p className="min-w-0 truncate text-sm text-muted">
              <bdi>{conversation.asset?.title ?? es.messaging.assetDeleted}</bdi>
            </p>
            {statusLabel && (
              <span className="shrink-0 rounded-full border border-ink/20 px-2 text-sm font-semibold">{statusLabel}</span>
            )}
          </div>
        )}
      </div>
    </header>
  );
}

function MessageBubble({ message, party }: { message: Message; party: string }) {
  const mine = message.from_me;
  return (
    <li
      className={`flex max-w-[75%] flex-col rounded-2xl px-3 py-2 ${
        mine ? "self-end rounded-br-md bg-accent text-accent-ink" : "self-start rounded-bl-md bg-ink/8"
      }`}
    >
      <span className="sr-only">{mine ? es.messaging.conversation.you : party}: </span>
      <p dir="auto" className="whitespace-pre-wrap wrap-anywhere">
        {message.text}
      </p>
      <time dateTime={message.created_at} className={`mt-0.5 self-end text-xs tabular-nums ${mine ? "text-accent-ink/85" : "text-muted"}`}>
        {formatMessageTime(message.created_at)}
      </time>
    </li>
  );
}

function History({
  state,
  conversation,
  now,
  onLoadOlder,
  onSend,
  onMarkRead,
}: Pick<ConversationViewProps, "state" | "now" | "onLoadOlder" | "onSend" | "onMarkRead"> & { conversation: Conversation }) {
  const { messages, hasOlder, loadingOlder, olderFailure, markedUpTo } = state;
  const { scrollerRef, atBottom, showJump, onScroll, jumpToEnd } = useMessageScroll(messages);
  const visible = useTabVisible();
  const party = otherPartyRole(conversation.role);
  const groups = groupByDay(messages, now);

  // Marca como leído hasta el último mostrado, solo con la pestaña visible y el final a la vista; sin cambios en el estado no se repite
  const target = readTarget({ visible, atBottom, messages, lastMarkedId: markedUpTo });
  useEffect(() => {
    if (target !== null) onMarkRead(target);
  }, [target, onMarkRead]);

  // Al agotarse los anteriores el botón desaparece: si tenía el foco, pasa al historial
  const hadOlder = useRef(hasOlder);
  useEffect(() => {
    if (hadOlder.current && !hasOlder && document.activeElement === document.body) scrollerRef.current?.focus();
    hadOlder.current = hasOlder;
  }, [hasOlder, scrollerRef]);

  return (
    <>
      <div className="relative min-h-0 flex-1">
        <div
          ref={scrollerRef}
          role="region"
          aria-label={es.messaging.conversation.history}
          tabIndex={0}
          onScroll={onScroll}
          // relative: los textos solo para lectores (sr-only, absolutos) se quedan dentro del desplazamiento y no alargan la página
          className="relative h-full overflow-y-auto overscroll-contain px-3 py-3 focus-visible:outline-offset-[-2px]!"
        >
          {hasOlder && (
            <div className="flex justify-center pb-3">
              <button
                type="button"
                // aria-disabled y no disabled: el foco no se pierde mientras carga
                aria-disabled={loadingOlder}
                onClick={loadingOlder ? undefined : onLoadOlder}
                className="btn btn-secondary"
              >
                {es.messaging.conversation.loadOlder}
              </button>
            </div>
          )}
          {olderFailure && (
            <p aria-hidden="true" className="pb-3 text-center text-sm text-danger">
              {es.messaging.conversation.errors[olderFailure]}
            </p>
          )}
          {messages.length === 0 && <p className="py-6 text-center text-muted">{es.messaging.conversation.empty}</p>}
          <ol aria-label={es.messaging.conversation.messages} className="flex flex-col gap-1.5">
            {groups.map((group) => (
              <Fragment key={group.key}>
                <li className="my-2 text-center">
                  <h3 className="inline-block rounded-full bg-ink/6 px-3 py-0.5 text-sm font-medium text-muted">{group.label}</h3>
                </li>
                {group.messages.map((message) => (
                  <MessageBubble key={message.id} message={message} party={party} />
                ))}
              </Fragment>
            ))}
          </ol>
        </div>
        {showJump && (
          <button type="button" onClick={jumpToEnd} className="btn btn-secondary absolute right-4 bottom-3">
            {es.messaging.conversation.jumpToEnd}
          </button>
        )}
      </div>
      {conversation.other_party_deleted ? (
        // Ocupa el sitio del cuadro de escribir; el relleno inferior respeta el área segura como él
        <p className="min-h-11 shrink-0 border-t border-line bg-ink/6 px-4 pt-3 pb-[max(0.75rem,env(safe-area-inset-bottom))] text-muted">
          {es.messaging.conversation.partyGone}
        </p>
      ) : (
        <MessageComposer onSend={onSend} />
      )}
    </>
  );
}

function ErrorBody({ failure, onRetry }: { failure: ConversationFailure | null; onRetry: () => void }) {
  return (
    <div className="flex flex-1 flex-col items-center justify-center gap-3 p-6 text-center">
      <p aria-hidden="true" className="text-muted">
        {es.messaging.conversation.errors[failure ?? "unexpected"]}
      </p>
      <button type="button" onClick={onRetry} className="btn btn-primary">
        {es.messaging.conversation.retry}
      </button>
    </div>
  );
}

// Solo marcado: la carga, el envío y el marcado como leído los decide quien lo monta
export function ConversationView({ state, now, onBack, onRetry, onLoadOlder, onSend, onMarkRead, headingRef }: ConversationViewProps) {
  const { status, conversation } = state;
  const ready = status === "ready" && conversation !== null;
  const title = ready ? (
    <PartyName
      role={conversation.role}
      otherDisplayName={conversation.other_display_name}
      otherPartyDeleted={conversation.other_party_deleted}
    />
  ) : status === "notFound" ? (
    es.messaging.conversation.notFound
  ) : (
    es.messaging.conversation.title
  );
  // Con la otra parte eliminada no se puede seguir escribiendo: la franja de «podéis seguir escribiéndoos» sobra
  const strip = ready && conversation.asset && !conversation.other_party_deleted ? stripText(conversation.asset.availability) : null;
  return (
    <section aria-labelledby={TITLE_ID} className="flex min-h-0 min-w-0 flex-1 flex-col bg-surface">
      <Header conversation={ready ? conversation : null} title={title} onBack={onBack} headingRef={headingRef} />
      {strip && <p className="shrink-0 border-b border-line bg-sky px-4 py-2 text-sm text-muted">{strip}</p>}
      {/* Siempre montada para que lo que cambie se anuncie; solo se ve mientras carga o si falla */}
      <div
        role="status"
        aria-live="polite"
        className={status === "loading" ? "flex flex-1 items-center justify-center p-6 text-center text-muted" : "sr-only"}
      >
        {conversationStatusText(state)}
      </div>
      {status === "error" && <ErrorBody failure={state.failure} onRetry={onRetry} />}
      {ready && (
        <History
          state={state}
          conversation={conversation}
          now={now}
          onLoadOlder={onLoadOlder}
          onSend={onSend}
          onMarkRead={onMarkRead}
        />
      )}
    </section>
  );
}
