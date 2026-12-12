import type { ConversationListItem } from "../api/messaging";
import { photoPath } from "../api/photoPath";
import { AppLink } from "../app/AppLink";
import { conversationPath } from "../app/route";
import { es } from "../i18n/es";
import { categoryImage } from "../panel/categoryImage";
import { hideOnError, showOnLoad } from "../ui/imageVisibility";
import { assetStatusLabel } from "./conversationState";
import { previewText, unreadPill } from "./inboxState";
import { formatInboxTime } from "./time";

type InboxItemProps = {
  item: ConversationListItem;
  now: Date;
  current: boolean;
  onNavigate: (path: string) => void;
};

// Si falla la foto entra la imagen de la categoría; si falla esta, se oculta
function Thumbnail({ item }: { item: ConversationListItem }) {
  const categorySrc = categoryImage(item.asset.category_slug);
  const src = item.asset.photo_id === null ? categorySrc : photoPath(item.asset.id, item.asset.photo_id, "thumb");
  return (
    <img
      src={src}
      alt=""
      width={44}
      height={44}
      loading="lazy"
      decoding="async"
      onError={(event) => {
        const image = event.currentTarget;
        if (src !== categorySrc && !image.src.endsWith(categorySrc)) {
          image.src = categorySrc;
          return;
        }
        hideOnError(event);
      }}
      onLoad={showOnLoad}
      className="size-11 shrink-0 rounded-lg object-cover"
    />
  );
}

// La otra parte se nombra solo por su papel: la API no entrega nombres ni correos
export function InboxItem({ item, now, current, onNavigate }: InboxItemProps) {
  const unread = item.unread_count > 0;
  const pill = unreadPill(item.unread_count);
  const statusLabel = assetStatusLabel(item.asset.availability);
  const otherParty = item.role === "owner" ? es.messaging.party.interested : es.messaging.party.owner;
  return (
    <li className="border-b border-ink/10">
      {/* El anillo de foco va hacia dentro (el ! porque la regla global :focus-visible no va en una capa): la lista recorta por los lados */}
      <AppLink
        to={conversationPath(item.id)}
        onNavigate={onNavigate}
        ariaCurrent={current ? "page" : undefined}
        className={`flex min-h-11 items-start gap-3 px-4 py-3 focus-visible:outline-offset-[-2px]! hover:bg-ink/4 ${current ? "bg-sky" : ""}`}
      >
        <Thumbnail item={item} />
        <div className="grid min-w-0 flex-1 grid-cols-1 gap-0.5">
          <div className="flex items-baseline justify-between gap-2">
            <span className={`truncate ${unread ? "font-bold" : "font-medium"}`}>{otherParty}</span>
            <time dateTime={item.activity_at} className="shrink-0 text-xs text-muted tabular-nums">
              {formatInboxTime(item.activity_at, now)}
            </time>
          </div>
          <div className="flex items-center gap-2">
            <p className="min-w-0 truncate text-sm text-muted">
              <bdi>{item.asset.title}</bdi>
            </p>
            {statusLabel && (
              <span className="shrink-0 rounded-full border border-ink/20 px-2 text-xs font-semibold">{statusLabel}</span>
            )}
          </div>
          <div className="flex items-center gap-2">
            <p className={`min-w-0 flex-1 truncate text-sm ${unread ? "font-semibold" : "text-muted"}`}>
              {previewText(item.last_message)}
            </p>
            {pill && (
              <span className="inline-flex min-h-5 min-w-5 shrink-0 items-center justify-center rounded-full bg-accent px-1.5 text-xs leading-none font-bold text-white">
                <span aria-hidden="true">{pill}</span>
                <span className="sr-only">{es.messaging.inbox.unread.replace("{count}", String(item.unread_count))}</span>
              </span>
            )}
          </div>
        </div>
      </AppLink>
    </li>
  );
}
