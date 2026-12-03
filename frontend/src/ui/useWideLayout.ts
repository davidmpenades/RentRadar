import { useSyncExternalStore } from "react";

import type { FoldButtonProps } from "./FoldButton";

const WIDE_QUERY = "(min-width: 900px)";

const subscribe = (notify: () => void) => {
  const query = window.matchMedia(WIDE_QUERY);
  query.addEventListener("change", notify);
  return () => query.removeEventListener("change", notify);
};

const isWide = () => window.matchMedia(WIDE_QUERY).matches;

// Es la misma disposición que cambia el CSS a 900 px: de ella depende el sentido del chevron del panel
export function useWideLayout(): NonNullable<FoldButtonProps["layout"]> {
  return useSyncExternalStore(subscribe, isWide) ? "wide" : "narrow";
}
