/** The line being said at `ms`: the last one that has started. -1 before the first. */
export function currentIndex(rows: ReadonlyArray<{ start_ms: number }>, ms: number): number {
  let low = 0;
  let high = rows.length - 1;
  let found = -1;
  while (low <= high) {
    const middle = (low + high) >> 1;
    if (rows[middle]!.start_ms <= ms) {
      found = middle;
      low = middle + 1;
    } else high = middle - 1;
  }
  return found;
}

/** The loudest value of each of `buckets` equal stretches, from 0 to 1. */
export function downsample(peaks: readonly number[], buckets: number): number[] {
  if (peaks.length === 0 || buckets <= 0) return [];
  const top = peaks.reduce((max, value) => Math.max(max, Math.abs(value)), 0) || 1;
  const size = peaks.length / buckets;
  return Array.from({ length: Math.min(buckets, peaks.length) }, (_, i) => {
    let max = 0;
    for (let j = Math.floor(i * size); j < Math.max(Math.floor((i + 1) * size), Math.floor(i * size) + 1) && j < peaks.length; j++) {
      max = Math.max(max, Math.abs(peaks[j]!));
    }
    return max / top;
  });
}

/** `12:41`, or `1:02:03` past an hour. */
export function clockText(seconds: number): string {
  const whole = Math.max(0, Math.floor(seconds));
  const hours = Math.floor(whole / 3600);
  const minutes = Math.floor((whole % 3600) / 60);
  const rest = String(whole % 60).padStart(2, "0");
  return hours > 0 ? `${hours}:${String(minutes).padStart(2, "0")}:${rest}` : `${minutes}:${rest}`;
}

/** A colour per speaker that stays the same for the episode; grey for a voice nobody named. */
export function speakerColor(name: string, names: readonly string[]): string {
  if (name === "" || /^S\d+$/.test(name)) return "#868e96";
  const index = names.indexOf(name);
  return `hsl(${(index * 137) % 360} 60% 50%)`;
}

/** A cue counts as an answer to another when they are this close (as the server pairs speakers, FR-23.5). */
const TURN_MS = 3000;
type Turn = { n: number; start_ms: number; end_ms: number };

const named = (name: string | undefined): name is string => !!name && !/^S\d+$/.test(name);

function neighbours(rows: readonly Turn[], i: number): number[] {
  return [i - 1, i + 1].filter((j) => {
    const [a, b] = j < i ? [rows[j], rows[i]] : [rows[i], rows[j]];
    return !!a && !!b && b.start_ms - a.end_ms <= TURN_MS;
  });
}

/** Who line `i` is said to: the named speaker of the line before it, else of the one after; "" when neither is known. */
export function listenerOf(rows: readonly Turn[], speakers: readonly string[], i: number): string {
  const speaker = speakers[i];
  if (!named(speaker)) return "";
  for (const j of neighbours(rows, i)) {
    const other = speakers[j];
    if (named(other) && other !== speaker) return other;
  }
  return "";
}

/** The numbers of the lines `a` and `b` say to each other. */
export function linesBetween(rows: readonly Turn[], speakers: readonly string[], a: string, b: string): number[] {
  return rows.flatMap((row, i) => {
    const other = speakers[i] === a ? b : speakers[i] === b ? a : null;
    return other !== null && neighbours(rows, i).some((j) => speakers[j] === other) ? [row.n] : [];
  });
}

/** The line being said at `ms`, or the next one to be said; -1 after the last. */
export function lineAt(rows: ReadonlyArray<{ start_ms: number; end_ms: number }>, ms: number): number {
  const said = currentIndex(rows, ms);
  if (said >= 0 && ms < rows[said]!.end_ms) return said;
  return said + 1 < rows.length ? said + 1 : -1;
}
