import type { CueRow } from "../api/types";

/** One line not saved yet: what was typed, the row it was typed over, and whether the file changed under it since. */
export interface CueChange {
  text: string;
  row: CueRow;
  moved?: boolean;
  /** New times in milliseconds, where the line was retimed (P22f). */
  start?: number;
  end?: number;
}

/** The lines of one Edit session. `base` is the target file (sha256) the first of them was typed over. */
export type CueDraft = { base: string; edits: Record<string, CueChange> };

export const NO_EDITS: CueDraft = { base: "", edits: {} };

export const sameDraft = (a: CueDraft, b: CueDraft) => JSON.stringify(a) === JSON.stringify(b);

/** The draft with one line set; a line typed back to what the file says is no change, and `undefined` drops it. */
export function withChange(draft: CueDraft, n: number, change: CueChange | undefined, base: string): CueDraft {
  const edits = { ...draft.edits };
  if (change === undefined || (change.text === (change.row.target ?? "") && !retimed(change))) delete edits[n];
  else edits[n] = change;
  if (Object.keys(edits).length === 0) return NO_EDITS;
  return { base: draft.base || base, edits };
}

export const retimed = (change: CueChange): boolean =>
  (change.start ?? change.row.start_ms) !== change.row.start_ms || (change.end ?? change.row.end_ms) !== change.row.end_ms;

/** The times of a line as the draft has them. */
export const timesOf = (change: CueChange | undefined, row: CueRow) => ({ start: change?.start ?? row.start_ms, end: change?.end ?? row.end_ms });

/** What is sent for one changed line: the times only when they moved. */
export function editOf(n: number, change: CueChange) {
  const times = timesOf(change, change.row);
  return { cue: n, text: change.text, ...(retimed(change) ? { start_ms: times.start, end_ms: times.end } : {}) };
}

export const changedNumbers = (draft: CueDraft): number[] => Object.keys(draft.edits).map(Number).sort((a, b) => a - b);

/** The first line that cannot be saved: an empty translation of a line that says something. */
export function emptyLine(draft: CueDraft): number | null {
  return changedNumbers(draft).find((n) => draft.edits[n]!.text.trim() === "" && draft.edits[n]!.row.source.trim() !== "") ?? null;
}

/** After a refused save: every typed line is kept, laid over the file as it is now, and marked where that line differs. */
export function rebase(draft: CueDraft, rows: readonly CueRow[], sha256: string): CueDraft {
  const fresh = new Map(rows.map((row) => [row.n, row]));
  let next: CueDraft = { base: sha256, edits: {} };
  for (const n of changedNumbers(draft)) {
    const change = draft.edits[n]!;
    const row = fresh.get(n);
    if (!row) continue; // the cue is gone with the file it was in
    const elsewhere = row.target !== change.row.target || row.start_ms !== change.row.start_ms || row.end_ms !== change.row.end_ms;
    next = withChange(next, n, { text: change.text, start: change.start, end: change.end, row, moved: change.moved === true || elsewhere }, sha256);
  }
  return Object.keys(next.edits).length === 0 ? NO_EDITS : next;
}
