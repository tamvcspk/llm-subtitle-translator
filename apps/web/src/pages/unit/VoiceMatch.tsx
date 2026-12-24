import { Alert, Autocomplete, Avatar, Button, Card, Group, Stack, Text, Title } from "@mantine/core";
import { useState } from "react";
import { useApplyVoiceMatch, useConfirmLine, useFindVoices, useUndoVoiceMatch, useVoiceMatch } from "../../api/queries";
import type { VoiceMatch as Match, VoiceMatchLine } from "../../api/types";

type Listen = ((start: number, end: number) => void) | undefined;

interface LinesProps {
  unitId: number;
  lines: VoiceMatchLine[];
  /** The people of the episode, offered with one tap; anyone else is typed under "Someone else". */
  people: string[];
  cast: string[];
  listen: Listen;
}

/** A line to hear and say who speaks it. A tap confirms it: it gets that name and becomes a sample of that person. */
function Line({ line, people, cast, listen, confirm, busy }: Omit<LinesProps, "unitId" | "lines"> & {
  line: VoiceMatchLine;
  confirm: (name: string) => void;
  busy: boolean;
}) {
  const [other, setOther] = useState(false);
  const [draft, setDraft] = useState("");
  const typed = draft.trim();
  return (
    <Stack gap={4} role="group" aria-label={`Ask about line ${line.n}`}>
      <Group gap="xs" wrap="nowrap">
        <Button
          variant="light"
          size="compact-md"
          mih={44}
          miw={44}
          aria-label={`Listen to line ${line.n}`}
          disabled={!listen}
          onClick={() => listen?.(line.start, line.end)}
        >
          ▶
        </Button>
        <Text size="sm">
          <Text span c="dimmed" ff="monospace">
            {line.timecode}
          </Text>{" "}
          {line.text}
        </Text>
      </Group>
      <Group gap="xs" wrap="wrap">
        {[...new Set([line.name, ...people])].map((person) => (
          <Button key={person} variant="default" size="compact-md" mih={44} disabled={busy} onClick={() => confirm(person)}>
            {person}
          </Button>
        ))}
        <Button variant="subtle" size="compact-md" mih={44} aria-expanded={other} onClick={() => setOther(!other)}>
          Someone else
        </Button>
      </Group>
      {other && (
        <Group gap="xs" align="flex-end" wrap="wrap">
          <Autocomplete
            aria-label={`Who speaks line ${line.n}`}
            placeholder="Pick from the cast or type a name"
            data={cast}
            limit={8}
            value={draft}
            maxLength={60}
            onChange={setDraft}
            style={{ flex: "1 1 12rem" }}
            size="md"
          />
          <Button size="md" mih={44} disabled={busy || typed === ""} onClick={() => confirm(typed)}>
            Use
          </Button>
        </Group>
      )}
    </Stack>
  );
}

function Lines({ unitId, lines, ...rest }: LinesProps) {
  const confirm = useConfirmLine(unitId);
  return (
    <Stack gap="sm">
      {confirm.isError && <Alert color="red">{confirm.error.message}</Alert>}
      {lines.map((line) => (
        <Line
          key={line.n}
          line={line}
          {...rest}
          busy={confirm.isPending}
          confirm={(name) => confirm.mutate({ label: line.label, n: line.n, name })}
        />
      ))}
    </Stack>
  );
}

/** "Is this all Malcolm?": a few lines of one person, confirmed one by one or all at once. */
function Ask({ unitId, person, cast, listen, people, skip }: {
  unitId: number;
  person: Match["ask"][number];
  cast: string[];
  listen: Listen;
  people: string[];
  skip: () => void;
}) {
  const confirm = useConfirmLine(unitId);
  return (
    <Card withBorder padding="md" radius="md" component="section" aria-label={`Is this ${person.name}?`}>
      <Stack gap="sm">
        <Group gap="sm" wrap="nowrap">
          {/* The picture the engine cut while this person spoke in the first line's voice; initials when it has none. */}
          <Avatar
            src={`/api/units/${unitId}/media/face/${encodeURIComponent(person.lines[0]?.label ?? "")}/${encodeURIComponent(person.name)}`}
            alt={person.name}
            name={person.name}
            size={72}
            radius="md"
          />
          <Title order={4}>Is this all {person.name}?</Title>
        </Group>
        {confirm.isError && <Alert color="red">{confirm.error.message}</Alert>}
        <Lines unitId={unitId} lines={person.lines} people={people} cast={cast} listen={listen} />
        <Group gap="xs" wrap="wrap">
          <Button
            size="md"
            mih={44}
            loading={confirm.isPending}
            onClick={async () => {
              // One at a time: each is a confirmed line of its own. A failure stops and shows above.
              try {
                for (const line of person.lines) await confirm.mutateAsync({ label: line.label, n: line.n, name: person.name });
              } catch {
                return;
              }
            }}
          >
            All correct
          </Button>
          <Button variant="default" size="md" mih={44} onClick={skip}>
            Skip
          </Button>
        </Group>
      </Stack>
    </Card>
  );
}

function counts(view: Match): string {
  // Confirmed lines leave the cards, so their number is said here: with it the line accounts for the whole episode.
  const own = view.confirmed > 0 ? `${view.confirmed} confirmed by you · ` : "";
  return `${own}${view.named} ${view.named === 1 ? "line" : "lines"} will be named · ${view.differs} differ from the faces · ${view.unclear} unclear`;
}

/** Name the other lines by voice (FR-23.8, UX 6.10.5): confirm a few lines per person, look at the counts, apply. */
export function VoiceMatch({ unitId, listen }: { unitId: number; listen: Listen }) {
  const query = useVoiceMatch(unitId);
  const apply = useApplyVoiceMatch(unitId);
  const undo = useUndoVoiceMatch(unitId);
  const find = useFindVoices(unitId);
  const [skipped, setSkipped] = useState<ReadonlySet<string>>(new Set());
  const [more, setMore] = useState(false);

  if (query.isError) return <Alert color="red">{query.error.message}</Alert>;
  const view = query.data;
  if (!view?.track) return null;

  if (!view.vectors) {
    return (
      <Alert color="blue">
        <Stack gap="xs" align="flex-start">
          <Text size="sm">
            To name lines by voice, the voices of this episode have to be found again. It takes a few minutes of CPU and no model call.
          </Text>
          {find.isSuccess ? (
            <Text size="sm">Queued. Come back when the job is done (see Activity).</Text>
          ) : (
            <Button mih={44} loading={find.isPending} onClick={() => find.mutate()}>
              Find voices again
            </Button>
          )}
          {find.isError && <Text size="sm">{find.error.message}</Text>}
        </Stack>
      </Alert>
    );
  }

  const asked = view.ask.filter((person) => !skipped.has(person.name));
  // A line on a card is not offered a second time below it.
  const onCards = new Set(asked.flatMap((person) => person.lines.map((line) => line.n)));
  const check = view.check.filter((line) => !onCards.has(line.n));
  const extra = [...view.review, ...view.doubts].filter((line) => !onCards.has(line.n));
  return (
    <Stack gap="md" role="region" aria-label="Name lines by voice">
      <Title order={4}>Name lines by voice</Title>
      {view.recognised.length > 0 && <Text size="sm">Recognized from earlier episodes: {view.recognised.join(", ")}.</Text>}
      {asked.map((person) => (
        <Ask
          key={person.name}
          unitId={unitId}
          person={person}
          cast={view.cast}
          listen={listen}
          people={view.people}
          skip={() => setSkipped(new Set(skipped).add(person.name))}
        />
      ))}
      {check.length > 0 && view.changed && (
        <Stack gap="xs">
          <Text size="sm" fw={600}>
            Check the least certain before applying
          </Text>
          <Lines unitId={unitId} lines={check} people={view.people} cast={view.cast} listen={listen} />
        </Stack>
      )}
      {extra.length > 0 && (
        <Stack gap="xs">
          <Group>
            <Button variant="default" mih={44} aria-expanded={more} onClick={() => setMore(!more)}>
              Some lines may be someone else
            </Button>
          </Group>
          {more && <Lines unitId={unitId} lines={extra} people={view.people} cast={view.cast} listen={listen} />}
        </Stack>
      )}
      {(apply.isError || undo.isError) && <Alert color="red">{(apply.error ?? undo.error)?.message}</Alert>}
      <Text size="sm">{view.available ? counts(view) : "Name at least one line first."}</Text>
      {view.applied > 0 && (
        <Text size="sm">
          {view.applied} {view.applied === 1 ? "line is" : "lines are"} named by voice. The next translation uses the names.
        </Text>
      )}
      <Group gap="xs">
        <Button size="md" mih={44} disabled={!view.available || !view.changed} loading={apply.isPending} onClick={() => apply.mutate()}>
          Apply
        </Button>
        {view.applied > 0 && (
          <Button variant="default" size="md" mih={44} loading={undo.isPending} onClick={() => undo.mutate()}>
            Undo matching
          </Button>
        )}
      </Group>
    </Stack>
  );
}
