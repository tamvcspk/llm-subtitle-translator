import { Alert, Box, Button, Group, Stack, Text, TextInput } from "@mantine/core";
import { useEffect, useMemo, useRef, useState } from "react";
import { usePeaks, useSetAddress, useUnitMedia, useWatch, useWatchCues } from "../../api/queries";
import type { CueRow } from "../../api/types";
import { EstimateSheet, type EstimateRequest } from "../../components/EstimateSheet";
import { clockText, linesBetween, listenerOf } from "../../lib/player";
import { formatMs } from "../../lib/unit";

export type Times = { start: number; end: number };

const SHORTEST = 100;

/** One end moved; the other gives way so that the line still ends after it starts. */
export function moved(times: Times, edge: keyof Times, to: number): Times {
  const ms = Math.max(0, Math.round(to));
  return edge === "start" ? { start: ms, end: Math.max(times.end, ms + SHORTEST) } : { start: Math.min(times.start, Math.max(0, ms - SHORTEST)), end: Math.max(ms, SHORTEST) };
}

const PAD = 3000;
const WIDTH = 600;

/** The sound around the line, with its two ends to drag (wide screens). */
function Wave({ peaks, perSecond, around, times, onTimes }: { peaks: readonly number[]; perSecond: number; around: Times; times: Times; onTimes: (times: Times) => void }) {
  const from = Math.max(0, around.start - PAD);
  const to = around.end + PAD;
  const slice = peaks.slice(Math.floor((from / 1000) * perSecond), Math.ceil((to / 1000) * perSecond));
  const edge = useRef<keyof Times | null>(null);
  const x = (ms: number) => ((ms - from) / (to - from)) * WIDTH;
  const at = (event: React.PointerEvent<SVGSVGElement>) => {
    const box = event.currentTarget.getBoundingClientRect();
    return box.width > 0 ? from + ((event.clientX - box.left) / box.width) * (to - from) : from;
  };
  return (
    <svg
      role="img"
      aria-label="Drag the ends of the line"
      viewBox={`0 0 ${WIDTH} 48`}
      preserveAspectRatio="none"
      style={{ width: "100%", height: 48, touchAction: "none", cursor: "ew-resize" }}
      onPointerDown={(event) => {
        const ms = at(event);
        edge.current = Math.abs(ms - times.start) <= Math.abs(ms - times.end) ? "start" : "end";
        event.currentTarget.setPointerCapture?.(event.pointerId);
      }}
      onPointerMove={(event) => {
        if (edge.current) onTimes(moved(times, edge.current, at(event)));
      }}
      onPointerUp={() => (edge.current = null)}
      onPointerCancel={() => (edge.current = null)}
    >
      <rect width={WIDTH} height={48} fill="var(--mantine-color-default)" />
      <rect x={x(times.start)} width={Math.max(2, x(times.end) - x(times.start))} height={48} fill="var(--mantine-primary-color-light)" />
      {slice.map((value, i) => (
        <rect key={i} x={(i / slice.length) * WIDTH} y={24 - value * 22} width={WIDTH / slice.length} height={value * 44} fill="var(--mantine-color-dimmed)" />
      ))}
      {[times.start, times.end].map((ms, i) => (
        <rect key={i} x={x(ms) - 2} width={4} height={48} fill="var(--mantine-primary-color-filled)" />
      ))}
    </svg>
  );
}

function RuleOffer({ unitId, lang, n, unsaved, code }: { unitId: number; lang: string; n: number; unsaved: boolean; code: string }) {
  const cues = useWatchCues(unitId, lang);
  const watch = useWatch(unitId, lang);
  const set = useSetAddress(unitId, lang);
  const [forward, setForward] = useState("");
  const [back, setBack] = useState("");
  const [open, setOpen] = useState(false);
  const [estimating, setEstimating] = useState<EstimateRequest | null>(null);
  const rows = useMemo(() => cues.data?.rows ?? [], [cues.data]);
  const speakers = watch.data?.speakers ?? [];
  const i = rows.findIndex((row) => row.n === n);
  const a = speakers[i] ?? "";
  const b = i < 0 ? "" : listenerOf(rows, speakers, i);
  if (!b) return null;
  const lines = linesBetween(rows, speakers, a, b);
  const first = lines[0]!;
  const last = lines[lines.length - 1]!;
  return (
    <Stack gap="xs">
      <Group gap="xs" justify="space-between">
        <Button variant="light" mih={44} aria-expanded={open} onClick={() => setOpen((value) => !value)}>
          Make this a rule: {a} → {b}
        </Button>
        <Text size="sm" c="dimmed">
          applies to {lines.length} {lines.length === 1 ? "line" : "lines"} in this episode
        </Text>
      </Group>
      {open && (
        <>
          <Group grow align="flex-end">
            <TextInput size="md" label={`${a} to ${b}`} placeholder="e.g. tao – mày" value={forward} onChange={(event) => setForward(event.currentTarget.value)} />
            <TextInput size="md" label={`${b} to ${a}`} value={back} onChange={(event) => setBack(event.currentTarget.value)} />
          </Group>
          <Text size="sm" c="dimmed">
            Saves the rule for the whole series (it replaces the rule of this pair), then shows the price of translating lines {first}–{last} again.
            Lines you edited stay as they are.
          </Text>
          {unsaved && <Text size="sm">Save your changed lines first.</Text>}
          {set.isError && <Alert color="red">{set.error.message}</Alert>}
          <Button
            mih={44}
            disabled={unsaved || forward.trim() === "" || back.trim() === ""}
            loading={set.isPending}
            onClick={() =>
              set.mutate(
                { a, b, a_to_b: forward.trim(), b_to_a: back.trim() },
                {
                  onSuccess: () =>
                    setEstimating({ action: `Translate lines ${first}–${last} · ${code}`, retranslate: { unit_id: unitId, body: { lang, range: { cues: [first, last] } } } }),
                },
              )
            }
          >
            Save rule and retranslate…
          </Button>
        </>
      )}
      <EstimateSheet request={estimating} onClose={() => setEstimating(null)} />
    </Stack>
  );
}

/** What fixing one line needs beside its text (FR-23.6, P22f): the video repeating it, its times and the address rule. */
export function FixTools({
  unitId,
  lang,
  row,
  text,
  times,
  onTimes,
  unsaved,
  rule,
}: {
  unitId: number;
  lang: string;
  row: CueRow;
  text: string;
  times: Times;
  onTimes: (times: Times) => void;
  unsaved: boolean;
  /** `code` names the episode in the price box; `null` when an address rule makes no sense here. */
  rule: { code: string } | null;
}) {
  const media = useUnitMedia(unitId, true);
  const ready = media.data?.state === "ready";
  const [timing, setTiming] = useState(false);
  const peaks = usePeaks(unitId, ready && timing);
  const video = useRef<HTMLVideoElement>(null);
  const before = useRef(0); // where the player was: it repeats on crossing the end, not after a jump past it

  // Another line: show its first moment. It plays on a tap (iOS refuses play() outside one).
  useEffect(() => {
    if (video.current) video.current.currentTime = row.start_ms / 1000;
  }, [row.n, row.start_ms, ready]);

  const repeat = () => {
    const player = video.current;
    if (!player) return;
    player.currentTime = times.start / 1000;
    before.current = times.start;
    void player.play()?.catch(() => undefined);
  };
  const here = () => (video.current?.currentTime ?? 0) * 1000;

  return (
    <Stack gap="xs">
      {ready ? (
        <Box pos="relative">
          <video
            ref={video}
            src={`/api/units/${unitId}/media/review.mp4`}
            preload="metadata"
            playsInline
            controls
            aria-label="Line video"
            style={{ display: "block", width: "100%", height: 120, background: "#000" }}
            onTimeUpdate={(event) => {
              const player = event.currentTarget;
              const now = player.currentTime * 1000;
              if (!player.paused && before.current < times.end && now >= times.end) player.currentTime = times.start / 1000;
              before.current = player.currentTime * 1000;
            }}
          />
          <Text
            ta="center"
            size="sm"
            fw={600}
            style={{ position: "absolute", left: 8, right: 8, top: 4, color: "#fff", textShadow: "0 0 4px #000, 0 0 4px #000", whiteSpace: "pre-line", pointerEvents: "none" }}
          >
            {text}
          </Text>
        </Box>
      ) : (
        media.data && (
          <Text size="sm" c="dimmed">
            No video yet. The Watch tab can make it.
          </Text>
        )
      )}
      <Group gap="xs">
        {ready && (
          <Button variant="light" mih={44} onClick={repeat}>
            Repeat line
          </Button>
        )}
        <Button variant="default" mih={44} aria-expanded={timing} onClick={() => setTiming((value) => !value)}>
          Timing
        </Button>
      </Group>
      {timing && (
        <Stack gap="xs">
          {(["start", "end"] as const).map((edge) => {
            const label = edge === "start" ? "Start" : "End";
            return (
              <Group key={edge} gap={6} wrap="wrap" role="group" aria-label={label}>
                <Text size="sm" w={110} ff="monospace">
                  {label} {formatMs(times[edge])}.{String(times[edge] % 1000).padStart(3, "0").slice(0, 1)}
                </Text>
                {[-1000, -100, 100, 1000].map((by) => (
                  <Button key={by} variant="default" size="sm" mih={44} aria-label={`${label} ${by > 0 ? "+" : "−"}${Math.abs(by) / 1000}s`} onClick={() => onTimes(moved(times, edge, times[edge] + by))}>
                    {by > 0 ? "+" : "−"}
                    {Math.abs(by) / 1000}s
                  </Button>
                ))}
                {ready && (
                  <Button variant="light" size="sm" mih={44} aria-label={`Set ${label.toLowerCase()} from player`} onClick={() => onTimes(moved(times, edge, here()))}>
                    Set from player
                  </Button>
                )}
              </Group>
            );
          })}
          {ready && (
            <Box visibleFrom="md">
              <Wave peaks={peaks.data?.peaks ?? []} perSecond={peaks.data?.per_second ?? 1} around={{ start: row.start_ms, end: row.end_ms }} times={times} onTimes={onTimes} />
              <Text size="xs" c="dimmed">
                {clockText(times.start / 1000)} – {clockText(times.end / 1000)}
              </Text>
            </Box>
          )}
        </Stack>
      )}
      {rule && <RuleOffer key={row.n} unitId={unitId} lang={lang} n={row.n} unsaved={unsaved} code={rule.code} />}
    </Stack>
  );
}
