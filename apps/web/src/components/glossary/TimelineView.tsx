import { Alert, Badge, Button, Card, Group, NativeSelect, SegmentedControl, Stack, Text, TextInput } from "@mantine/core";
import { IconPlus } from "@tabler/icons-react";
import { useMemo, useRef, useState, type KeyboardEvent } from "react";
import { useSeriesEvents } from "../../api/queries";
import type { SeriesEvent } from "../../api/types";
import { removeAt } from "../../lib/glossary";
import { entryIds } from "../../lib/glossaryMerge";
import {
  axisOf,
  beforeStory,
  lanesOf,
  moveBoundary,
  moveProblem,
  pinsOf,
  removeStage,
  seasonsOf,
  segmentsOf,
  episodesOf,
  flaggedByMove,
  splitProblem,
  splitStage,
  stageAt,
  withStageForm,
  type AxisEpisode,
  type Lane,
} from "../../lib/timeline";
import { RowBadge, type WorkspaceView } from "./rows";

/** An Alert's `×` is 20 px by default; the touch rule wants a 44 px target (the icon inside stays small). */
const CLOSE_44 = { closeButton: { width: 44, height: 44, minWidth: 44, minHeight: 44 } } as const;

const TINTS =["var(--mantine-color-blue-light)", "var(--mantine-color-teal-light)", "var(--mantine-color-grape-light)", "var(--mantine-color-orange-light)"];

/** What a pin opened says: where the cue is in the time of its episode (one source subtitle read, once), and the ways to cut the stage there. */
function PinPanel({ seriesId, pin, onSplit, onClose }: { seriesId: number; pin: SeriesEvent; onSplit: (position: string) => void; onClose: () => void }) {
  const one = useSeriesEvents(seriesId, pin.unit_id);
  const found = one.data?.events.find((event) => event.cue === pin.cue && event.a === pin.a && event.b === pin.b);
  return (
    <Alert color="blue" role="group" aria-label={`Pin ${pin.label} cue ${pin.cue}`} withCloseButton onClose={onClose} closeButtonLabel="Close pin" styles={CLOSE_44}>
      <Stack gap="xs">
        <Text size="sm">
          {`${pin.label} · cue ${pin.cue} · ${pin.relation}${pin.detail ? ` (${pin.detail})` : ""}`}
          {one.isPending
            ? " · reading the time…"
            : one.isError
              ? " · the time could not be read"
              : found?.timecode
                ? ` · at ${found.timecode}`
                : " · no time: the source subtitle is not there"}
        </Text>
        <Group gap="xs" wrap="wrap">
          {found?.position && (
            <Button mih={44} onClick={() => onSplit(found.position!)}>
              {`Split stage at ${found.position}`}
            </Button>
          )}
          <Button mih={44} variant="default" onClick={() => onSplit(pin.label)}>
            {`Split stage at the start of ${pin.label}`}
          </Button>
        </Group>
      </Stack>
    </Alert>
  );
}

/**
 * The episodes a moved boundary changes, said once, for that boundary. The axis is every episode the catalog lists, so this names the
 * range; only the ones already translated become Stale, and the bar below counts those for the whole draft.
 */
function movedNote(axis: readonly AxisEpisode[], stage: number, from: string, to: string): string {
  const flagged = flaggedByMove(axis, from, to);
  const what = `Moving the start of stage ${stage} from ${from || "the start"} to ${to}`;
  if (flagged.length === 0) return `${what} changes no episode.`;
  const list = flagged.length <= 4 ? flagged.join(", ") : `${flagged[0]} to ${flagged[flagged.length - 1]} (${flagged.length} episodes)`;
  return `${what} changes the forms in ${list}. Those already translated are flagged Stale when you save; nothing is retranslated.`;
}

function LaneCard({ ws, lane, axis, zoom, episode, pins }: { ws: WorkspaceView; lane: Lane; axis: readonly AxisEpisode[]; zoom: number | null; episode: number | null; pins: SeriesEvent[] }) {
  const rules = ws.doc.address_rules ?? [];
  const ids = entryIds("address_rules", rules);
  const mark = ws.mark(...lane.stages.map((stage) => ids[stage.index]));
  const [adding, setAdding] = useState<string | null>(null);
  const [moving, setMoving] = useState<{ at: number; value: string } | null>(null);
  const [pin, setPin] = useState<SeriesEvent | null>(null);
  const [error, setError] = useState<string | null>(null);
  /** Where keyboard focus rests after a split or a move: the button that was pressed is gone, and the next one in line would be `Remove stage`. */
  const title = useRef<HTMLParagraphElement>(null);
  /** What the last boundary move says, and where it put the boundary: once the draft is discarded the stage no longer starts there, and the note goes. */
  const [moved, setNote] = useState<{ text: string; at: number; to: string } | null>(null);
  const note = moved && lane.stages[moved.at]?.from === moved.to ? moved.text : null;
  const segments = segmentsOf(lane, axis, zoom, episode);

  const done = () => {
    setAdding(null);
    setMoving(null);
    setPin(null);
    setError(null);
    setNote(null);
  };
  const split = (position: string) => {
    const p = position.trim();
    const stage = stageAt(lane, p);
    const problem = stage ? (splitProblem(stage, p) ?? beforeStory(axis, p)) : "A stage already starts there, or no stage covers it.";
    if (!stage || problem) {
      setError(problem);
      return;
    }
    ws.setDoc({ ...ws.doc, address_rules: splitStage(rules, stage, p) });
    done();
    title.current?.focus();
  };
  const move = () => {
    if (!moving) return;
    const problem = moveProblem(lane, moving.at, moving.value) ?? beforeStory(axis, moving.value.trim());
    if (problem) {
      setError(problem);
      return;
    }
    const to = moving.value.trim();
    const was = lane.stages[moving.at]!.from;
    ws.setDoc({ ...ws.doc, address_rules: moveBoundary(rules, lane, moving.at, to) });
    done();
    setNote({ text: movedNote(axis, moving.at + 1, was, to), at: moving.at, to });
    title.current?.focus();
  };
  /** Enter in a position box does what its button does. */
  const enter = (event: KeyboardEvent<HTMLInputElement>) => event.key === "Enter" && (event.preventDefault(), true);

  return (
    <Card withBorder padding="md" radius="md" component="section" aria-label={`Timeline: ${lane.a} ⇄ ${lane.b}`} data-mark={mark ?? undefined}>
      <Stack gap="sm">
        <Group justify="space-between" wrap="wrap" gap="xs">
          <Text fw={600} ref={title} tabIndex={-1} style={{ outline: "none" }}>{`${lane.a} ⇄ ${lane.b}`}</Text>
          <Group gap="xs">
            <RowBadge mark={mark} />
            <Badge variant="light" color={lane.changed ? "blue" : "gray"}>{`${lane.stages.length} stage${lane.stages.length === 1 ? "" : "s"}`}</Badge>
          </Group>
        </Group>

        {axis.length > 0 &&
          (segments.length > 0 ? (
            <div role="img" aria-label={`${lane.a} and ${lane.b}: ${segments.map((s) => `${s.first} to ${s.last}`).join(", then ")}`} style={{ display: "flex", gap: 2, minHeight: 28 }}>
              {segments.map((segment, i) => (
                <div
                  key={segment.stage.index}
                  style={{ flex: segment.span, background: TINTS[i % TINTS.length], borderRadius: 4, display: "flex", alignItems: "center", justifyContent: "center", fontSize: 12, minWidth: 0 }}
                >
                  {lane.stages.indexOf(segment.stage) + 1}
                </div>
              ))}
            </div>
          ) : (
            <Text size="sm" c="dimmed">
              No stage of this pair falls in this season.
            </Text>
          ))}

        {pins.length > 0 && (
          <Group gap="xs" wrap="wrap" aria-label="Story pins">
            {pins.map((event) => (
              <Button
                key={`${event.unit_id}:${event.cue}:${event.a}:${event.b}`}
                variant={pin === event ? "filled" : "light"}
                size="compact-md"
                mih={44}
                // The name holds the words the button shows (the pushpin is decoration), then the relation.
                aria-label={`${event.label} · cue ${event.cue}: ${event.relation}`}
                onClick={() => {
                  setError(null);
                  setPin(pin === event ? null : event);
                }}
              >
                {`📍 ${event.label} · cue ${event.cue}`}
              </Button>
            ))}
          </Group>
        )}
        {pin && ws.seriesId !== null && <PinPanel seriesId={ws.seriesId} pin={pin} onSplit={split} onClose={() => setPin(null)} />}

        <Stack gap="sm" component="ol" aria-label="Stages" style={{ margin: 0, padding: 0, listStyle: "none" }}>
          {lane.stages.map((stage, at) => {
            const forms = (which: "aToB" | "bToA") => (value: string) => ws.setDoc({ ...ws.doc, address_rules: rules.map((rule, i) => (i === stage.index ? withStageForm(rule, stage, which, value) : rule)) });
            return (
              <Stack key={stage.index} gap="xs" component="li">
                <Text size="sm" fw={500}>{`${at + 1}. ${stage.from || "Start"} → ${stage.until || "End"}`}</Text>
                <Group grow align="flex-start" wrap="wrap">
                  <TextInput
                    label={`${lane.a} calls ${lane.b}, stage ${at + 1}`}
                    description="self–other"
                    value={stage.aToB}
                    onChange={(event) => forms("aToB")(event.currentTarget.value)}
                    style={{ flex: "1 1 12rem" }}
                  />
                  <TextInput
                    label={`${lane.b} calls ${lane.a}, stage ${at + 1}`}
                    description="self–other"
                    value={stage.bToA}
                    onChange={(event) => forms("bToA")(event.currentTarget.value)}
                    style={{ flex: "1 1 12rem" }}
                  />
                </Group>
                {moving?.at === at ? (
                  <Group align="flex-end" gap="xs" wrap="wrap">
                    <TextInput
                      label={`Stage ${at + 1} starts at`}
                      description="An episode or a time in it"
                      placeholder="S01E06 00:32:10"
                      value={moving.value}
                      onKeyDown={(event) => enter(event) && move()}
                      onChange={(event) => {
                        setError(null);
                        setMoving({ at, value: event.currentTarget.value });
                      }}
                      error={error}
                      style={{ flex: "1 1 14rem" }}
                    />
                    <Button mih={44} onClick={move} aria-label={`Apply the new start of stage ${at + 1}`}>
                      Apply
                    </Button>
                    <Button mih={44} variant="default" onClick={done}>
                      Cancel
                    </Button>
                  </Group>
                ) : (
                  <Group gap="xs" wrap="wrap">
                    {at > 0 && (
                      <Button
                        mih={44}
                        variant="default"
                        aria-label={`Move the boundary of stage ${at + 1}`}
                        onClick={() => {
                          setAdding(null);
                          setNote(null);
                          setError(null);
                          setMoving({ at, value: stage.from });
                        }}
                      >
                        Move boundary…
                      </Button>
                    )}
                    <Button
                      mih={44}
                      variant="subtle"
                      color="red"
                      aria-label={lane.stages.length > 1 ? `Remove stage ${at + 1} of ${lane.a} ⇄ ${lane.b}` : `Delete the only stage of ${lane.a} ⇄ ${lane.b}`}
                      onClick={() => {
                        ws.setDoc({ ...ws.doc, address_rules: lane.stages.length > 1 ? removeStage(rules, lane, at) : removeAt(rules, stage.index) });
                        done();
                      }}
                    >
                      {lane.stages.length > 1 ? "Remove stage" : "Delete"}
                    </Button>
                  </Group>
                )}
              </Stack>
            );
          })}
        </Stack>

        {note && (
          <Alert color="blue" role="status" withCloseButton onClose={() => setNote(null)} closeButtonLabel="Close note" styles={CLOSE_44}>
            {note}
          </Alert>
        )}

        {adding === null ? (
          <Group>
            <Button
              variant="light"
              mih={44}
              leftSection={<IconPlus size={16} />}
              aria-label={`Split a stage of ${lane.a} ⇄ ${lane.b}`}
              onClick={() => {
                setMoving(null);
                setNote(null);
                setError(null);
                setAdding("");
              }}
            >
              Split stage
            </Button>
          </Group>
        ) : (
          <Group align="flex-end" gap="xs" wrap="wrap">
            <TextInput
              label="New stage starts at"
              description="An episode or a time in it"
              placeholder="S01E06 00:32:10"
              value={adding}
              onKeyDown={(event) => enter(event) && split(adding)}
              onChange={(event) => {
                setError(null);
                setAdding(event.currentTarget.value);
              }}
              error={error}
              style={{ flex: "1 1 14rem" }}
            />
            <Button mih={44} onClick={() => split(adding)} aria-label="Split here">
              Split here
            </Button>
            <Button mih={44} variant="default" onClick={done}>
              Cancel
            </Button>
          </Group>
        )}
        {error && adding === null && moving === null && (
          <Text size="sm" c="red" role="alert">
            {error}
          </Text>
        )}
      </Stack>
    </Card>
  );
}

/**
 * The Timeline view (P20c, UX 6.8, P20-GLOSSARY-WORKSPACE §4.3): each pair of characters as a lane of stages over the story, with the
 * pins the stored facts show (cue numbers; the time of one is read only when it is opened). Splitting, moving a boundary and removing a
 * stage edit the same forms of address as the List, in the same draft: the bar below counts what the change would flag Stale, and
 * nothing is retranslated.
 */
export function TimelineView({ ws }: { ws: WorkspaceView }) {
  const events = useSeriesEvents(ws.seriesId);
  const axis = useMemo(() => axisOf(ws.story), [ws.story]);
  const seasons = useMemo(() => seasonsOf(axis), [axis]);
  const lanes = useMemo(() => lanesOf(ws.doc), [ws.doc]);
  const [asked, setAsked] = useState<"changed" | "all" | null>(null);
  const [zoom, setZoom] = useState<number | null>(null);
  const [episode, setEpisode] = useState<number | null>(null);

  if (ws.movie || ws.seriesId === null) {
    return <Text c="dimmed">A movie has one subtitle, so there is no story to move through. Forms of address are set in the List.</Text>;
  }
  const changed = lanes.filter((lane) => lane.changed);
  // With nothing that changes yet the filter would show an empty page: start on every pair then, until the admin chooses.
  const filter = asked ?? (changed.length > 0 ? "changed" : "all");
  const shown = (filter === "changed" ? changed : lanes).filter((lane) => zoom === null || segmentsOf(lane, axis, zoom, episode).length > 0 || axis.length === 0);
  const episodes = zoom === null ? [] : episodesOf(axis, zoom);
  const all = events.data?.events ?? [];

  return (
    <Stack gap="md">
      <Group justify="space-between" align="flex-end" wrap="wrap" gap="sm">
        <SegmentedControl
          aria-label="Pairs shown"
          value={filter}
          onChange={(value) => setAsked(value as "changed" | "all")}
          data={[
            { value: "changed", label: `Changed pairs (${changed.length})` },
            { value: "all", label: `All pairs (${lanes.length})` },
          ]}
        />
        {seasons.length > 0 && (
          <Group gap="xs" align="flex-end" wrap="wrap">
            <NativeSelect
              label="Zoom"
              value={zoom === null ? "" : String(zoom)}
              onChange={(event) => {
                setZoom(event.currentTarget.value === "" ? null : Number(event.currentTarget.value));
                setEpisode(null);
              }}
              data={[{ value: "", label: "All seasons" }, ...seasons.map((season) => ({ value: String(season), label: `Season ${season}` }))]}
              style={{ minWidth: "10rem" }}
            />
            {zoom !== null && (
              <NativeSelect
                label="Episode"
                value={episode === null ? "" : String(episode)}
                onChange={(event) => setEpisode(event.currentTarget.value === "" ? null : Number(event.currentTarget.value))}
                data={[{ value: "", label: "All episodes" }, ...episodes.map((e) => ({ value: String(e.episode), label: e.label }))]}
                style={{ minWidth: "10rem" }}
              />
            )}
          </Group>
        )}
      </Group>
      <Text size="sm" c="dimmed">
        Moving a boundary changes which episodes are flagged Stale; the bar below counts them. Nothing is retranslated.
      </Text>
      {events.isError && <Alert color="orange">The story pins could not be read ({events.error.message}). The stages still work.</Alert>}
      {lanes.length === 0 && <Text c="dimmed">No forms of address yet. Add a pair in Relations, then split it where the story changes how they speak.</Text>}
      {lanes.length > 0 && shown.length === 0 && (
        <Text c="dimmed">{filter === "changed" ? "No pair changes over the story yet. Open All pairs and split one where it changes." : "No pair has a stage in this season."}</Text>
      )}
      {shown.map((lane) => (
        <LaneCard key={lane.key} ws={ws} lane={lane} axis={axis} zoom={zoom} episode={episode} pins={pinsOf(lane, ws.doc, all).filter((event) => (zoom === null || event.season === zoom) && (episode === null || event.episode === episode))} />
      ))}
    </Stack>
  );
}
