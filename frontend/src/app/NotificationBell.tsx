import { bellBadge, bellLabel } from "../messaging/unread";
import { AppLink } from "./AppLink";

type NotificationBellProps = {
  count: number | null;
  announcement: string;
  onNavigate: (path: string) => void;
};

// La región está siempre montada para que cada cambio se anuncie; la insignia es solo visual porque el nombre del enlace ya lleva la cifra
export function NotificationBell({ count, announcement, onNavigate }: NotificationBellProps) {
  const badge = bellBadge(count);
  return (
    <>
      <AppLink
        to="/messages"
        onNavigate={onNavigate}
        ariaLabel={bellLabel(count)}
        className="btn btn-secondary relative size-11 px-0"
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
          <path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9" />
          <path d="M10.3 21a1.94 1.94 0 0 0 3.4 0" />
        </svg>
        {badge && (
          <span
            aria-hidden="true"
            className="absolute -top-1 -right-1 inline-flex min-h-[18px] min-w-[18px] items-center justify-center rounded-full bg-danger px-1 text-[11px] leading-none font-bold text-night"
          >
            {badge}
          </span>
        )}
      </AppLink>
      <div role="status" className="sr-only">
        {announcement}
      </div>
    </>
  );
}
