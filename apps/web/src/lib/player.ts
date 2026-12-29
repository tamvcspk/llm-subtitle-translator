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
