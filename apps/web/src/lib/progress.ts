import type { ProgressList, ProgressRow } from "../api/queries/progress";
import { clock } from "./format";

export type StepId = ProgressRow["steps"][number]["id"];
export type Group = ProgressRow["group"];

export const STEP_LABELS: Record<StepId, string> = {
  get_ready: "Get ready",
  find_voices: "Find voices",
  review: "Your review",
  translate: "Translate",
  watch: "Watch",
};

export const GROUP_LABELS: Record<Group, string> = {
  needs_you: "Needs you",
  working: "Working",
  waiting: "Waiting",
  finished: "Finished today",
};

const stateOf = (row: ProgressRow, step: StepId) => row.steps.find((item) => item.id === step)?.state;

function waitText(row: ProgressRow): string {
  const until = row.retry_at ? ` (${clock(row.retry_at)})` : "";
  switch (row.wait_reason) {
    case "quota":
      return `Waiting for the daily quota to reset${until}`;
    case "provider":
      return "Waiting for the model provider";
    case "context":
      return `Waiting for ${row.missing_units.join(", ") || "an earlier episode"} to be read`;
    case "speakers":
      return "Waiting for the voices";
    case "rate":
      return `The provider is busy, trying again shortly${until}`;
    case "settle":
      return "Waiting for the subtitle file to settle";
    default:
      return "In line";
  }
}

const percent = (row: ProgressRow) => (row.percent === null ? "" : ` · ${row.percent}%`);

/** One sentence: what is being done and what is asked of the person. Only numbers the server counted. */
export function describeRow(row: ProgressRow): string {
  if (row.group === "needs_you") {
    if (stateOf(row, "translate") === "failed") return `Translation failed${row.error ? `: ${row.error}` : ""}`;
    return row.error ? `Ready for review, but a step failed: ${row.error}` : "Ready for your review";
  }
  if (row.group === "finished") {
    return stateOf(row, "watch") === "failed" ? "Translated. The preview video could not be made" : "Ready to watch";
  }
  if (row.group === "waiting") return waitText(row);
  if (row.stopping) return "Stopping: the call that is running finishes first";
  if (stateOf(row, "translate") === "active") {
    const { progress_done: done, progress_total: total } = row;
    return done !== null && total ? `Translating · ${done.toLocaleString()} of ${total.toLocaleString()} lines` : "Translating";
  }
  if (stateOf(row, "watch") === "active") return `Making the preview video${percent(row)}`;
  if (stateOf(row, "find_voices") === "active") return `Finding the voices${percent(row)}`;
  if (stateOf(row, "get_ready") === "active") return `Getting ready for your review${percent(row)}`;
  return waitText(row);
}

/** What the button that opens the list says (UX 6.11). */
export function headline(counts: ProgressList["counts"] | undefined): string {
  if (!counts) return "In progress";
  const parts: string[] = [];
  if (counts.needs_you > 0) parts.push(`${counts.needs_you} need${counts.needs_you === 1 ? "s" : ""} you`);
  if (counts.working > 0) parts.push(`${counts.working} running`);
  if (parts.length === 0 && counts.waiting > 0) parts.push(`${counts.waiting} waiting`);
  return parts.join(" · ") || "No work running";
}

export const rowTitle = (row: ProgressRow) => (row.label ? `${row.title} · ${row.label}` : row.title);

export const unitPath = (row: Pick<ProgressRow, "unit_id" | "lang">, tab = "") =>
  `/unit/${row.unit_id}${tab ? `/${tab}` : ""}?lang=${encodeURIComponent(row.lang)}`;

export interface RowLine {
  key: string;
  to: string;
  title: string;
  text: string;
}

/** The lines of one group. Episodes of one series that wait for the same thing are one line. */
export function groupLines(rows: readonly ProgressRow[], group: Group): RowLine[] {
  const mine = rows.filter((row) => row.group === group);
  const single = (row: ProgressRow): RowLine => ({
    key: `${row.unit_id}:${row.lang}`,
    to: unitPath(row),
    title: rowTitle(row),
    text: describeRow(row),
  });
  if (group !== "waiting") return mine.map(single);
  const same = new Map<string, ProgressRow[]>();
  for (const row of mine) {
    const key = `${row.title}|${row.lang}|${describeRow(row)}`;
    same.set(key, [...(same.get(key) ?? []), row]);
  }
  return [...same.values()].map((found) => {
    const first = found[0] as ProgressRow;
    const line = single(first);
    return found.length === 1 ? line : { ...line, title: `${first.title} · ${found.length} episodes` };
  });
}

// "Finished, not looked at yet" is remembered in the browser: pressing play or closing the bar ends it.
const SEEN_KEY = "progress-seen";
const SEEN_LIMIT = 200;

const seenId = (row: ProgressRow) => `${row.unit_id}:${row.lang}:${row.version ?? ""}`;

function seenList(): string[] {
  try {
    const value: unknown = JSON.parse(localStorage.getItem(SEEN_KEY) ?? "[]");
    return Array.isArray(value) ? value.filter((item): item is string => typeof item === "string") : [];
  } catch {
    return [];
  }
}

export const isSeen = (row: ProgressRow) => row.group === "finished" && seenList().includes(seenId(row));

export function markSeen(row: ProgressRow): void {
  if (row.group !== "finished" || isSeen(row)) return;
  try {
    localStorage.setItem(SEEN_KEY, JSON.stringify([...seenList(), seenId(row)].slice(-SEEN_LIMIT)));
  } catch {
    // Storage that refuses (private mode) only means the bar shows again.
  }
}
