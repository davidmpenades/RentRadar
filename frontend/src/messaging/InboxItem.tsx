import type { ConversationListItem } from "../api/messaging";
import { AppLink } from "../app/AppLink";
import { conversationPath } from "../app/route";
import { es } from "../i18n/es";
import { AssetThumbnail } from "./AssetThumbnail";
import { assetStatusLabel } from "./conversationState";
import { previewText, unreadPill } from "./inboxState";
import { PartyName } from "./PartyName";
import { formatInboxTime } from "./time";

type InboxItemProps = {
  item: ConversationListItem;
  now: Date;
  current: boolean;
  onNavigate: (path: string) => void;
};

export function InboxItem({ item, now, current, onNavigate }: InboxItemProps) {
  const unread = item.unread_count > 0;
  const pill = unreadPill(item.unread_count);
  const statusLabel = item.asset && assetStatusLabel(item.asset.availability);
  return (
    <li className="border-b border-line">
      {/* El anillo de foco va hacia dentro (el ! porque la regla global :focus-visible no va en una capa): la lista recorta por los lados */}
      <AppLink
        to={conversationPath(item.id)}
        onNavigate={onNavigate}
        ariaCurrent={current ? "page" : undefined}
        className={`flex min-h-11 items-start gap-3 px-4 py-3 focus-visible:outline-offset-[-2px]! hover:bg-ink/4 ${current ? "bg-neutral" : ""}`}
      >
        <AssetThumbnail asset={item.asset} />
        <div className="grid min-w-0 flex-1 grid-cols-1 gap-0.5">
          <div className="flex items-baseline justify-between gap-2">
            <span className={`min-w-0 truncate ${unread ? "font-bold" : "font-medium"}`}>
              <PartyName role={item.role} otherDisplayName={item.other_display_name} otherPartyDeleted={item.other_party_deleted} />
            </span>
            <time dateTime={item.activity_at} className="shrink-0 text-xs text-muted tabular-nums">
              {formatInboxTime(item.activity_at, now)}
            </time>
          </div>
          <div className="flex items-center gap-2">
            <p className="min-w-0 truncate text-sm text-muted">
              <bdi>{item.asset?.title ?? es.messaging.assetDeleted}</bdi>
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
              <span className="inline-flex min-h-5 min-w-5 shrink-0 items-center justify-center rounded-full bg-accent px-1.5 text-xs leading-none font-bold text-accent-ink">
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
