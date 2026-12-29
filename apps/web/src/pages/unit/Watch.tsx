import { Alert, Badge, Box, Button, Chip, Grid, Group, Loader, Stack, Text, TextInput, UnstyledButton } from "@mantine/core";
import { useEffect, useMemo, useRef, useState } from "react";
import { useOutletContext } from "react-router";
import { useFlag, useSaySpeaker, usePeaks, usePrepareMedia, useUnitMedia, useWatch, useWatchCues, type FlagReason } from "../../api/queries";
import type { CueRow } from "../../api/types";
import { clockText, currentIndex, downsample, speakerColor } from "../../lib/player";
import type { UnitContext } from "../Unit";
import { NoVideo } from "./Speakers";

const REASONS: Array<{ value: Exclude<FlagReason, "">; label: string }> = [
  { value: "address", label: "Address" },
  { value: "meaning", label: "Meaning" },
  { value: "name", label: "Name" },
  { value: "timing", label: "Timing" },
];
const WIDTH = 1000;

function Timeline({ rows, speakers, names, flagged, duration, time, peaks, seek }: {
  rows: readonly CueRow[];
  speakers: readonly string[];
  names: readonly string[];
  flagged: ReadonlySet<number>;
  duration: number;
  time: number;
  peaks: readonly number[];
  seek: (seconds: number) => void;
}) {
  const wave = useMemo(() => downsample(peaks, 500), [peaks]);
  if (duration <= 0) return null;
  const x = (ms: number) => (ms / 1000 / duration) * WIDTH;
  return (
    <svg
      role="img"
      aria-label="Timeline"
      viewBox={`0 0 ${WIDTH} 48`}
      preserveAspectRatio="none"
      style={{ width: "100%", height: 48, touchAction: "none", cursor: "pointer" }}
      onClick={(event) => {
        const box = event.currentTarget.getBoundingClientRect();
        if (box.width > 0) seek(((event.clientX - box.left) / box.width) * duration);
      }}
    >
      <rect width={WIDTH} height={48} fill="var(--mantine-color-default)" />
      {wave.map((value, i) => (
        <rect key={i} x={(i / wave.length) * WIDTH} y={24 - value * 22} width={WIDTH / wave.length} height={value * 44} fill="var(--mantine-color-dimmed)" opacity={0.35} />
      ))}
      {rows.map((row, i) => (
        <rect
          key={row.n}
          x={x(row.start_ms)}
          y={flagged.has(row.n) ? 0 : 30}
          width={Math.max(1, x(row.end_ms) - x(row.start_ms))}
          height={flagged.has(row.n) ? 48 : 18}
          fill={flagged.has(row.n) ? "var(--mantine-color-red-6)" : speakerColor(speakers[i] ?? "", names)}
        />
      ))}
      <rect x={(time / duration) * WIDTH} width={2} height={48} fill="var(--mantine-color-text)" />
    </svg>
  );
}

/** Who says line `n`: the names already heard in the episode as chips, or a typed one. */
function WhoSays({ unitId, lang, n, voice, names, said, onDone }: {
  unitId: number;
  lang: string;
  n: number;
  voice: string;
  names: readonly string[];
  said: string;
  onDone: () => void;
}) {
  const name = useSaySpeaker(unitId, lang);
  const [typed, setTyped] = useState("");
  const tell = (value: string) => name.mutate({ voice, n, name: value }, { onSuccess: onDone });
  return (
    <Group gap="xs" role="group" aria-label={`Who says line ${n}`}>
      <Text size="sm">Who says line {n}?</Text>
      {names.map((item) => (
        <Chip key={item} size="md" checked={said === item} onChange={() => tell(item)}>
          {item}
        </Chip>
      ))}
      <TextInput size="md" aria-label="Another name" placeholder="Another name" value={typed} onChange={(event) => setTyped(event.currentTarget.value)} />
      <Button variant="default" mih={44} disabled={typed.trim() === ""} loading={name.isPending} onClick={() => tell(typed.trim())}>
        Save name
      </Button>
      <Button variant="subtle" mih={44} onClick={onDone}>
        Cancel
      </Button>
      {name.isError && <Alert color="red">{name.error.message}</Alert>}
    </Group>
  );
}

/** Watch an episode with its subtitle and mark the lines that are wrong (FR-23.6). No model call, no file changes. */
export function Watch() {
  const { unit, target } = useOutletContext<UnitContext>();
  const lang = target?.lang ?? "";
  const media = useUnitMedia(unit.id, true);
  const prepare = usePrepareMedia(unit.id);
  const cues = useWatchCues(unit.id, lang);
  const watch = useWatch(unit.id, lang);
  const flag = useFlag(unit.id, lang);
  const ready = media.data?.state === "ready";
  const peaks = usePeaks(unit.id, ready);
  const video = useRef<HTMLVideoElement>(null);
  const list = useRef<HTMLDivElement>(null);
  const [time, setTime] = useState(0);
  const [length, setLength] = useState(0);
  const [playing, setPlaying] = useState(false);
  // The line that repeats, by its place in the list; null plays on.
  const [loop, setLoop] = useState<number | null>(null);
  const [marked, setMarked] = useState<number | null>(null);
  const [asking, setAsking] = useState<number | null>(null); // the line whose speaker is being told

  const rows = useMemo(() => cues.data?.rows ?? [], [cues.data]);
  const speakers = watch.data?.speakers ?? [];
  const names = useMemo(() => [...new Set(watch.data?.speakers ?? [])].sort(), [watch.data]);
  const voices = watch.data?.voices ?? [];
  const flags = new Map((watch.data?.flags ?? []).map((item) => [item.n, item.reason]));
  const at = currentIndex(rows, time * 1000);
  const current = at >= 0 ? rows[at] : undefined;
  const speaking = current && time * 1000 <= current.end_ms ? current : undefined;
  const duration = length || media.data?.duration || (rows.length > 0 ? rows[rows.length - 1]!.end_ms / 1000 : 0);

  // The list follows the player, inside its own box: the page itself does not jump.
  useEffect(() => {
    const box = list.current;
    const row = box?.querySelector<HTMLElement>(`[data-cue="${at}"]`);
    if (box && row) box.scrollTop = row.offsetTop - box.clientHeight / 3;
  }, [at]);

  if (cues.isPending || watch.isPending) return <Loader size="sm" aria-label="Loading player" />;
  if (cues.isError || watch.isError) return <Alert color="red">{(cues.error ?? watch.error)?.message}</Alert>;

  const seek = (seconds: number) => {
    const player = video.current;
    if (!player) return;
    player.currentTime = Math.max(0, seconds);
    setTime(player.currentTime);
  };
  const jump = (seconds: number) => {
    setLoop(null);
    seek(seconds);
  };
  const repeat = (index: number) => {
    setLoop(index);
    seek(rows[index]!.start_ms / 1000);
    // play() must stay inside the tap: iOS refuses it later.
    void video.current?.play()?.catch(() => undefined);
  };
  const toggle = () => {
    const player = video.current;
    if (!player) return;
    setLoop(null);
    if (player.paused) void player.play()?.catch(() => undefined);
    else player.pause();
  };
  const mark = () => {
    if (!current) return;
    setMarked(current.n);
    flag.mutate({ n: current.n, reason: (flags.get(current.n) as FlagReason | undefined) ?? "" });
  };

  return (
    <Stack gap="sm">
      {media.data && !ready && <NoVideo media={media.data} asking={prepare.isPending} ask={() => prepare.mutate()} />}
      {(media.isError || prepare.isError || flag.isError) && <Alert color="red">{(flag.error ?? prepare.error ?? media.error)?.message}</Alert>}
      <Grid gap="sm">
        <Grid.Col span={{ base: 12, md: 7 }}>
          <Stack gap="xs">
            {ready && (
              <Box pos="relative">
                <video
                  ref={video}
                  src={`/api/units/${unit.id}/media/review.mp4`}
                  preload="metadata"
                  playsInline
                  aria-label="Episode video"
                  style={{ display: "block", width: "100%", background: "#000" }}
                  onClick={toggle}
                  onPlay={() => setPlaying(true)}
                  onPause={() => setPlaying(false)}
                  onLoadedMetadata={(event) => setLength(event.currentTarget.duration || 0)}
                  onTimeUpdate={(event) => {
                    const player = event.currentTarget;
                    const line = loop === null ? undefined : rows[loop];
                    if (line && player.currentTime * 1000 >= line.end_ms) player.currentTime = line.start_ms / 1000;
                    setTime(player.currentTime);
                  }}
                />
                {speaking?.target && (
                  <Text
                    ta="center"
                    fw={600}
                    aria-label="Subtitle"
                    style={{ position: "absolute", left: 8, right: 8, bottom: 8, color: "#fff", textShadow: "0 0 4px #000, 0 0 4px #000", whiteSpace: "pre-line", pointerEvents: "none" }}
                  >
                    {speaking.target}
                  </Text>
                )}
              </Box>
            )}
            {ready && (
              <Group justify="space-between" wrap="nowrap">
                <Group gap="xs" wrap="nowrap">
                  <Button variant="default" mih={48} aria-label="Back 2 seconds" onClick={() => jump(time - 2)}>
                    −2s
                  </Button>
                  <Button variant="default" mih={48} onClick={toggle}>
                    {playing ? "Pause" : "Play"}
                  </Button>
                  <Button variant="default" mih={48} aria-label="Forward 2 seconds" onClick={() => jump(time + 2)}>
                    +2s
                  </Button>
                </Group>
                <Text size="sm" ff="monospace">
                  {clockText(time)} / {clockText(duration)}
                </Text>
                <Button variant="default" mih={48} disabled={!current || !voices[at]} onClick={() => current && setAsking(current.n)}>
                  Speaker
                </Button>
                <Button mih={48} disabled={!current} onClick={mark}>
                  Flag line
                </Button>
              </Group>
            )}
            {asking === null && marked !== null && flags.has(marked) && (
              <Group gap="xs" role="group" aria-label={`Why line ${marked}`}>
                <Text size="sm">Line {marked} flagged</Text>
                {REASONS.map((reason) => (
                  <Chip key={reason.value} size="md" checked={flags.get(marked) === reason.value} onChange={() => flag.mutate({ n: marked, reason: reason.value })}>
                    {reason.label}
                  </Chip>
                ))}
                <Button variant="subtle" mih={44} onClick={() => flag.mutate({ n: marked, reason: null })}>
                  Unflag
                </Button>
              </Group>
            )}
            {asking !== null && (
              <WhoSays
                key={asking}
                unitId={unit.id}
                lang={lang}
                n={asking}
                voice={voices[rows.findIndex((row) => row.n === asking)] ?? ""}
                names={names.filter((item) => item && !/^S\d+$/.test(item))}
                said={speakers[rows.findIndex((row) => row.n === asking)] ?? ""}
                onDone={() => setAsking(null)}
              />
            )}
            <Box visibleFrom="md">
              <Timeline rows={rows} speakers={speakers} names={names} flagged={new Set(flags.keys())} duration={duration} time={time} peaks={peaks.data?.peaks ?? []} seek={jump} />
            </Box>
            <Box hiddenFrom="md">
              <Timeline rows={rows} speakers={speakers} names={names} flagged={new Set(flags.keys())} duration={duration} time={time} peaks={[]} seek={jump} />
            </Box>
          </Stack>
        </Grid.Col>
        <Grid.Col span={{ base: 12, md: 5 }}>
          <Stack gap="xs">
            <Text size="sm" fw={600}>
              {flags.size} flagged
            </Text>
            <div ref={list} style={{ maxHeight: "50vh", overflowY: "auto", position: "relative" }}>
              {rows.map((row, i) => (
                <UnstyledButton
                  key={row.n}
                  data-cue={i}
                  aria-label={`Line ${row.n}`}
                  aria-current={i === at ? "true" : undefined}
                  onClick={() => repeat(i)}
                  style={{ display: "block", width: "100%", minHeight: 48, padding: 8, borderLeft: `4px solid ${i === at ? "var(--mantine-primary-color-filled)" : "transparent"}` }}
                >
                  <Group gap="xs" wrap="nowrap">
                    <Text size="xs" c="dimmed" ff="monospace">
                      {row.n} {clockText(row.start_ms / 1000)}
                    </Text>
                    {speakers[i] && (
                      <Badge variant="light" color="gray" style={{ borderLeft: `4px solid ${speakerColor(speakers[i], names)}` }}>
                        {/^S\d+$/.test(speakers[i]) ? "? voice" : speakers[i]}
                      </Badge>
                    )}
                    {flags.has(row.n) && (
                      <Badge color="red">{flags.get(row.n) || "flagged"}</Badge>
                    )}
                    {loop === i && <Badge variant="outline">repeating</Badge>}
                  </Group>
                  <Text size="sm" c="dimmed" style={{ whiteSpace: "pre-line" }}>
                    {row.source}
                  </Text>
                  <Text size="sm" style={{ whiteSpace: "pre-line" }}>
                    {row.target}
                  </Text>
                </UnstyledButton>
              ))}
            </div>
          </Stack>
        </Grid.Col>
      </Grid>
    </Stack>
  );
}
