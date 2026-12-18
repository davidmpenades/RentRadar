import { useLayoutEffect, useReducer, useRef, type KeyboardEvent } from "react";

import { es } from "../i18n/es";
import { composerKeyAction, composerReducer, INITIAL_COMPOSER, isSendable, prepareSend, type SendResult } from "./composer";

const MAX_LENGTH = 2000;
const ERROR_ID = "composer-error";

type MessageComposerProps = {
  onSend: (attempt: { clientId: string; text: string }) => Promise<SendResult>;
};

// El botón usa aria-disabled y no disabled: el foco no se pierde al pulsarlo ni mientras envía
export function MessageComposer({ onSend }: MessageComposerProps) {
  const [state, dispatch] = useReducer(composerReducer, INITIAL_COMPOSER);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  // Una segunda pulsación en el mismo instante llega antes de que el estado se repinte
  const sendingRef = useRef(false);

  // Crece con el texto hasta unas cinco líneas y vuelve a una al vaciarse
  useLayoutEffect(() => {
    const input = inputRef.current;
    if (!input) return;
    input.style.height = "auto";
    input.style.height = `${input.scrollHeight + input.offsetHeight - input.clientHeight}px`;
  }, [state.text]);

  async function submit() {
    if (sendingRef.current) return;
    const decision = prepareSend(state, crypto.randomUUID());
    if (decision.kind === "empty") dispatch({ type: "emptySubmitted" });
    if (decision.kind !== "send") return;
    sendingRef.current = true;
    dispatch({ type: "started", clientId: decision.clientId });
    const result = await onSend({ clientId: decision.clientId, text: decision.text });
    sendingRef.current = false;
    dispatch(result.kind === "sent" ? { type: "succeeded" } : { type: "failed", error: result.error });
    // Tras enviar se sigue escribiendo, venga el envío del botón o de Intro
    inputRef.current?.focus();
  }

  function onKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    // keyCode 229 cubre a Safari, que cierra la composición antes del Intro que la confirma
    const isComposing = event.nativeEvent.isComposing || event.keyCode === 229;
    if (composerKeyAction({ key: event.key, shiftKey: event.shiftKey, isComposing }) !== "send") return;
    event.preventDefault();
    void submit();
  }

  const unavailable = !isSendable(state.text) || state.sending;
  return (
    <div className="shrink-0 border-t border-line bg-surface px-3 pt-3 pb-[max(0.75rem,env(safe-area-inset-bottom))]">
      <div className="flex items-end gap-2">
        <label htmlFor="composer-input" className="sr-only">
          {es.messaging.composer.label}
        </label>
        <textarea
          ref={inputRef}
          id="composer-input"
          rows={1}
          maxLength={MAX_LENGTH}
          value={state.text}
          readOnly={state.sending}
          placeholder={es.messaging.composer.label}
          aria-describedby={state.error ? ERROR_ID : undefined}
          onChange={(event) => dispatch({ type: "edit", text: event.target.value })}
          onKeyDown={onKeyDown}
          className="field block max-h-[min(9rem,30dvh)] min-h-12 min-w-0 flex-1 resize-none py-2.5 leading-6 read-only:opacity-100"
        />
        <button
          type="button"
          aria-label={es.messaging.composer.send}
          aria-disabled={unavailable}
          // Pulsar el botón no le quita el foco al campo: el teclado del móvil no se cierra
          onMouseDown={(event) => event.preventDefault()}
          onClick={() => void submit()}
          className="btn btn-primary size-12 shrink-0 px-0"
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
            <path d="M22 2 11 13" />
            <path d="M22 2 15 22l-4-9-9-4 20-7Z" />
          </svg>
        </button>
      </div>
      <div role="status" id={ERROR_ID}>
        {state.error && <p className="pt-2 text-sm text-danger">{es.messaging.composer.errors[state.error]}</p>}
      </div>
    </div>
  );
}
