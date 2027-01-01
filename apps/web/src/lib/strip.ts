import type { CatalogStatus, StatusResponse } from "../api/types";
import { ago, clock } from "./format";

export interface StripItem {
  id: string;
  text: string;
  /** Something a person should look at, but not an alarm (alarms are banners). */
  notable?: boolean;
}

/** The foot of the `In progress` sheet: how old the catalog is and a provider that is out (UX 6.11). */
export function deriveStrip(
  status: StatusResponse | undefined,
  catalog: CatalogStatus | undefined,
  nowMs: number = Date.now(),
): StripItem[] {
  const items: StripItem[] = [];
  if (catalog) items.push({ id: "synced", text: `Synced ${ago(catalog.synced_at, nowMs)}` });
  for (const provider of status?.providers ?? []) {
    if (provider.state === "exhausted" || provider.state === "open") {
      const until = provider.until ? ` until ${clock(provider.until)}` : "";
      const what = provider.state === "exhausted" ? "quota spent" : "paused after errors";
      items.push({ id: `provider:${provider.model}`, text: `${provider.model} ${what}${until}`, notable: true });
    }
  }
  return items;
}
