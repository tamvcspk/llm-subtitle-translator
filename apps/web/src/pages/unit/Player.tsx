import { Box, Button, Group, Text, UnstyledButton } from "@mantine/core";
import { IconFlag, IconFlagFilled, IconList, IconPlayerSkipBack, IconPlayerSkipForward } from "@tabler/icons-react";
import {
  MediaControlBar, MediaController, MediaFullscreenButton, MediaMuteButton, MediaPlayButton, MediaPlaybackRateButton,
  MediaSeekBackwardButton, MediaSeekForwardButton, MediaTimeDisplay, MediaTimeRange,
} from "media-chrome/react";
import { useEffect, useRef, useState, type CSSProperties, type ReactNode, type RefObject } from "react";
import type { FlagReason } from "../../api/queries";
import type { CueRow } from "../../api/types";
import { clockText, speakerColor } from "../../lib/player";

export const REASONS: Array<{ value: Exclude<FlagReason, "">; label: string }> = [
  { value: "address", label: "Address" },
  { value: "meaning", label: "Meaning" },
  { value: "name", label: "Name" },
  { value: "timing", label: "Timing" },
];

/** How Play behaves: one line and stop, one line over and over, or the whole episode. */
export type PlayMode = "line" | "repeat" | "all";
const MODES: Array<{ value: PlayMode; label: string }> = [
  { value: "line", label: "Line" },
  { value: "repeat", label: "Repeat" },
  { value: "all", label: "All" },
];

const STEP = 2;
const TOAST_MS = 8000;
const STAYS = { noautohide: "" }; // media-chrome hides its children while playing; these stay
const AROUND = 3; // lines shown before and after the current one in the transcript

// One background per edge: the parts of media-chrome paint none of their own.
const LOOK = {
  "--media-control-background": "transparent",
  "--media-control-hover-background": "rgba(255,255,255,0.18)",
  "--media-primary-color": "#fff",
} as CSSProperties;
const SHADE = "rgba(0,0,0,0.75)";
// The subtitle sits above the bottom controls, and drops to the edge when they hide themselves while playing.
const SUBTITLE_CSS = `.gst-player .gst-subtitle { bottom: 100px; }
.gst-player[userinactive]:not([mediapaused]) .gst-subtitle { bottom: 4%; }`;

/** A button of this app among the player's own: white on the shade, 44 px. */
function Control({ label, pressed, fill, disabled, onClick, children }: {
  label: string;
  pressed?: boolean;
  fill?: string;
  disabled?: boolean;
  onClick: () => void;
  children: ReactNode;
}) {
  return (
    <UnstyledButton
      aria-label={label}
      aria-pressed={pressed}
      disabled={disabled}
      onClick={onClick}
      style={{ display: "inline-flex", alignItems: "center", justifyContent: "center", minWidth: 44, height: 44, padding: "0 10px", color: "#fff", background: pressed ? (fill ?? "rgba(255,255,255,0.28)") : "transparent", borderRadius: 6, opacity: disabled ? 0.4 : 1 }}
    >
      {children}
    </UnstyledButton>
  );
}

/** A page inside a frame that does not allow full screen (Organizr may be one) gets a player that fills the frame instead. */
const canFullscreen = () => {
  const doc = document as Document & { webkitFullscreenEnabled?: boolean };
  return doc.fullscreenEnabled !== false && doc.webkitFullscreenEnabled !== false;
};

interface Props {
  src: string;
  video: RefObject<HTMLVideoElement | null>;
  rows: readonly CueRow[];
  speakers: readonly string[];
  names: readonly string[];
  flags: ReadonlyMap<number, string>;
  /** The line at the player or the last one said; -1 before the first. */
  at: number;
  time: number;
  flag: (n: number, reason: FlagReason | null) => void;
  mode: PlayMode;
  setMode: (mode: PlayMode) => void;
  /** Plays the line at this place in the list. */
  playLine: (index: number) => void;
  /** Moves to the line before or after; outside the "all" mode it waits there for Play. */
  step: (by: -1 | 1) => void;
  seek: (seconds: number) => void;
  onPlay: (player: HTMLVideoElement) => void;
  onSeeking: (player: HTMLVideoElement) => void;
  onTime: (player: HTMLVideoElement) => void;
  onLength: (seconds: number) => void;
}

/**
 * The episode with its translation over it (FR-23.6). Everything needed to judge and flag a line is inside the element that
 * goes full screen, so nothing here may open outside it (no Mantine overlay or portal).
 */
export function Player({ src, video, rows, speakers, names, flags, at, time, flag, mode, setMode, playLine, step, seek, onPlay, onSeeking, onTime, onLength }: Props) {
  const fullscreen = useRef<HTMLElement>(null);
  const [theater, setTheater] = useState(false);
  const [lines, setLines] = useState(false);
  // The flag just set, while its reason can still be told. `mine`: this press set it, so moving to another line takes it along.
  const [toast, setToast] = useState<{ index: number; mine: boolean } | null>(null);

  const current = at >= 0 ? rows[at] : undefined;
  const speaking = current && Math.round(time * 1000) <= current.end_ms ? current : undefined;
  const flagged = current !== undefined && flags.has(current.n);
  const told = toast ? rows[toast.index] : undefined;

  const press = () => {
    if (!current) return;
    if (flags.has(current.n)) {
      flag(current.n, null);
      setToast(null);
      return;
    }
    flag(current.n, "");
    setToast({ index: at, mine: true });
  };

  const move = (by: -1 | 1) => {
    if (!toast) return;
    const index = toast.index + by;
    const from = rows[toast.index];
    const to = rows[index];
    if (!from || !to) return;
    if (toast.mine) flag(from.n, null);
    const mine = !flags.has(to.n);
    if (mine) flag(to.n, "");
    setToast({ index, mine });
  };

  const reason = told ? (flags.get(told.n) ?? "") : "";
  useEffect(() => {
    if (toast === null) return;
    const timer = setTimeout(() => setToast(null), TOAST_MS);
    return () => clearTimeout(timer);
  }, [toast, reason]);

  const keys = useRef<(event: KeyboardEvent) => void>(() => undefined);
  const onKey = (event: KeyboardEvent) => {
    const target = event.target as Element | null;
    if (event.ctrlKey || event.metaKey || event.altKey || target?.closest?.("input, textarea, select")) return;
    const player = video.current;
    if (!player) return;
    const key = event.key.toLowerCase();
    if (key === " ") {
      if (target?.closest?.("button, [role=button], [role=slider]")) return; // the control under the focus acts
      if (player.paused) void player.play()?.catch(() => undefined);
      else player.pause();
    } else if (key === "arrowleft") seek(player.currentTime - STEP);
    else if (key === "arrowright") seek(player.currentTime + STEP);
    else if (key === "arrowup") step(-1);
    else if (key === "arrowdown") step(1);
    else if (key === "m") press();
    else if (key === "f") {
      if (canFullscreen()) fullscreen.current?.click();
      else setTheater((value) => !value);
    } else if (key === "escape" && theater) setTheater(false);
    else return;
    event.preventDefault();
  };
  useEffect(() => {
    keys.current = onKey; // the newest closure, for the one listener below
  });
  useEffect(() => {
    const listen = (event: KeyboardEvent) => keys.current(event);
    window.addEventListener("keydown", listen);
    return () => window.removeEventListener("keydown", listen);
  }, []);

  const around = rows.slice(Math.max(0, at - AROUND), Math.max(0, at) + AROUND + 1);
  const shadow = { color: "#fff", textShadow: "0 0 4px #000, 0 0 4px #000" };

  return (
    <Box style={theater ? { position: "fixed", inset: 0, zIndex: 400, background: "#000", display: "flex" } : undefined}>
      <style>{SUBTITLE_CSS}</style>
      <MediaController className="gst-player" noHotkeys style={{ ...LOOK, containerType: "inline-size", display: "block", width: "100%", aspectRatio: theater ? undefined : "16 / 9", height: theater ? "100%" : undefined }}>
        <video
          slot="media"
          ref={video}
          // A moment of the first line, so that the player shows a picture before Play is pressed.
          src={`${src}#t=${((rows[0]?.start_ms ?? 0) / 1000 + 0.1).toFixed(1)}`}
          preload="metadata"
          playsInline
          aria-label="Episode video"
          onLoadedMetadata={(event) => onLength(event.currentTarget.duration || 0)}
          onTimeUpdate={(event) => onTime(event.currentTarget)}
          onPlay={(event) => onPlay(event.currentTarget)}
          onSeeking={(event) => onSeeking(event.currentTarget)}
        />
        {speaking?.target && (
          <div {...STAYS} className="gst-subtitle" aria-label="Subtitle" style={{ position: "absolute", left: "4%", right: lines ? "44%" : "4%", textAlign: "center", fontWeight: 600, fontSize: "clamp(14px, 3cqw, 44px)", lineHeight: 1.35, whiteSpace: "pre-line", pointerEvents: "none", ...shadow }}>
            {speaking.target}
          </div>
        )}
        {told && (
          <div {...STAYS} role="group" aria-label={`Why line ${told.n}`} style={{ position: "absolute", left: 8, right: lines ? "42%" : 8, top: 56, padding: 8, borderRadius: 8, background: "rgba(0,0,0,0.82)", lineHeight: 1.4 }}>
            <Group gap="xs" wrap="nowrap" align="center">
              <Button variant="default" size="sm" mih={44} miw={44} aria-label="Previous line instead" onClick={() => move(-1)}>
                ‹
              </Button>
              <Text size="sm" c="white" lineClamp={2} style={{ flex: 1 }}>
                Line {told.n} flagged: {told.target}
              </Text>
              <Button variant="default" size="sm" mih={44} miw={44} aria-label="Next line instead" onClick={() => move(1)}>
                ›
              </Button>
            </Group>
            <Group gap="xs" mt={6} justify="center">
              {REASONS.map((item) => (
                <Button key={item.value} size="sm" mih={44} variant={reason === item.value ? "filled" : "default"} aria-pressed={reason === item.value} onClick={() => flag(told.n, item.value)}>
                  {item.label}
                </Button>
              ))}
            </Group>
          </div>
        )}
        {lines && (
          <div {...STAYS} role="group" aria-label="Lines around" style={{ position: "absolute", top: 52, right: 0, bottom: 96, width: "40%", overflowY: "auto", background: "rgba(0,0,0,0.82)", lineHeight: 1.4 }}>
            {around.map((row) => {
              const i = rows.indexOf(row);
              return (
                <UnstyledButton key={row.n} aria-current={i === at ? "true" : undefined} onClick={() => playLine(i)} style={{ display: "block", width: "100%", minHeight: 44, padding: 8, borderLeft: `4px solid ${i === at ? "var(--mantine-primary-color-filled)" : "transparent"}` }}>
                  <Text size="xs" c="gray.5">
                    {row.n} {clockText(row.start_ms / 1000)}
                    {speakers[i] && !/^S\d+$/.test(speakers[i]) && (
                      <Text span ml={8} c={speakerColor(speakers[i], names)}>
                        {speakers[i]}
                      </Text>
                    )}
                    {flags.has(row.n) && " ⚑"}
                  </Text>
                  <Text size="sm" c="white" style={{ whiteSpace: "pre-line" }}>
                    {row.target}
                  </Text>
                </UnstyledButton>
              );
            })}
          </div>
        )}
        <div slot="top-chrome" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", width: "100%", padding: 4, background: `linear-gradient(${SHADE}, transparent)` }}>
          <div role="group" aria-label="Playback" style={{ display: "flex", alignItems: "center", gap: 4 }}>
            {MODES.map((item) => (
              <Control key={item.value} label={item.label} pressed={mode === item.value} onClick={() => setMode(item.value)}>
                <Text size="sm" fw={600}>
                  {item.label}
                </Text>
              </Control>
            ))}
            {current && (
              <Text size="sm" c="white" ml={8} style={shadow}>
                {at + 1} / {rows.length}
              </Text>
            )}
          </div>
          <div style={{ display: "flex", gap: 4 }}>
            <Control label={flagged ? "Unflag line" : "Flag line"} pressed={flagged} fill="var(--mantine-color-red-filled)" disabled={!current} onClick={press}>
              {flagged ? <IconFlagFilled size={22} /> : <IconFlag size={22} />}
            </Control>
            <Control label="Lines" pressed={lines} onClick={() => setLines((value) => !value)}>
              <IconList size={22} />
            </Control>
          </div>
        </div>
        <div style={{ width: "100%", background: `linear-gradient(transparent, ${SHADE} 45%)` }}>
          <MediaControlBar style={{ width: "100%" }}>
            <MediaTimeRange style={{ width: "100%" }} />
          </MediaControlBar>
          <MediaControlBar style={{ width: "100%", alignItems: "center" }}>
            <Control label="Previous line" disabled={rows.length === 0 || at <= 0} onClick={() => step(-1)}>
              <IconPlayerSkipBack size={22} />
            </Control>
            <MediaPlayButton />
            <Control label="Next line" disabled={at >= rows.length - 1} onClick={() => step(1)}>
              <IconPlayerSkipForward size={22} />
            </Control>
            <MediaSeekBackwardButton seekOffset={STEP} />
            <MediaSeekForwardButton seekOffset={STEP} />
            <MediaTimeDisplay showDuration />
            <span style={{ flex: 1 }} />
            <MediaMuteButton />
            <MediaPlaybackRateButton />
            {canFullscreen() ? (
              <MediaFullscreenButton ref={fullscreen as never} />
            ) : (
              <Control label={theater ? "Exit" : "Theater"} pressed={theater} onClick={() => setTheater((value) => !value)}>
                <Text size="sm">{theater ? "Exit" : "Theater"}</Text>
              </Control>
            )}
          </MediaControlBar>
        </div>
      </MediaController>
    </Box>
  );
}
