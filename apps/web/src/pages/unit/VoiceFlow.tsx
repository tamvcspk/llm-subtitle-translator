import { Alert, Button, Card, Group, Stack, Text, Title } from "@mantine/core";
import { useState } from "react";
import {
  useApplyVoiceMatch, useConfirmLine, useFindVoices, useNameGroup, useRemoveSample, useUndoVoiceMatch, useUnitMedia,
} from "../../api/queries";
import type { VoiceMatch, VoiceMatchLine } from "../../api/types";
import { EstimateSheet, type EstimateRequest } from "../../components/EstimateSheet";
import {
  lineKey, loadFlow, personDone, pickQuestions, saveFlow, startFlow, type Flow, type Person, type Question,
} from "../../lib/voiceFlow";
import { Face, PersonPicker } from "./People";

type Listen = ((start: number, end: number, episode?: number) => void) | undefined;

interface Shared {
  unitId: number;
  view: VoiceMatch;
  listen: Listen;
}

const portrait = (view: VoiceMatch, name: string) => view.portraits.find((person) => person.name === name);

function Sentence({ line, listen }: { line: VoiceMatchLine; listen: Listen }) {
  return (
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
  );
}

/** Up to three people with a picture, and everyone else behind `Someone else…`. */
function Names({ unitId, view, listen, line, chosen, busy, pick }: Shared & {
  line: VoiceMatchLine;
  chosen?: string | undefined;
  busy: boolean;
  pick: (name: string) => void;
}) {
  const [other, setOther] = useState(false);
  return (
    <>
      <Group gap="xs" wrap="wrap">
        {line.suggestions.map((name) => (
          <Button
            key={name}
            variant={chosen === name ? "filled" : "default"}
            aria-pressed={chosen === name}
            size="compact-md"
            mih={44}
            disabled={busy}
            leftSection={<Face unitId={unitId} name={name} person={portrait(view, name)} size={32} />}
            onClick={() => pick(name)}
          >
            {name}
          </Button>
        ))}
        <Button variant="subtle" size="compact-md" mih={44} disabled={busy} aria-haspopup="dialog" onClick={() => setOther(true)}>
          Someone else…
        </Button>
      </Group>
      <PersonPicker
        unitId={unitId}
        line={line}
        portraits={view.portraits}
        cast={view.cast}
        opened={other}
        listen={listen}
        onPick={pick}
        onClose={() => setOther(false)}
      />
    </>
  );
}

/** One person at a time: "Is this all Hal?". An answered person folds into one row where the card was. */
function People({ unitId, view, listen, flow, update }: Shared & { flow: Flow; update: (next: Partial<Flow>) => void }) {
  const confirm = useConfirmLine(unitId);
  const [reopened, setReopened] = useState<string | null>(null);
  const done = flow.people.filter((person) => personDone(person, flow)).length;
  const open = reopened ?? flow.people.find((person) => !personDone(person, flow))?.name ?? null;
  const more = view.ask.filter((person) => !flow.people.some((asked) => asked.name === person.name));

  const answer = async (lines: VoiceMatchLine[], name: string) => {
    const answers = { ...flow.answers };
    // One at a time: each is a confirmed line of its own. A failure stops and shows on the card.
    try {
      for (const line of lines) {
        await confirm.mutateAsync({ label: line.label, n: line.n, name });
        answers[lineKey(line.n)] = name;
        update({ answers: { ...answers } });
      }
    } catch {
      return;
    }
  };

  const card = (person: Person) => (
    <Card key={person.name} withBorder padding="md" radius="md" component="section" aria-label={`Is this ${person.name}?`}>
      <Stack gap="sm">
        <Group gap="sm" wrap="nowrap">
          <Face unitId={unitId} name={person.name} person={portrait(view, person.name)} size={72} />
          <Title order={4}>Is this all {person.name}?</Title>
        </Group>
        {confirm.isError && <Alert color="red">{confirm.error.message}</Alert>}
        {person.lines.map((line) => (
          <Stack key={line.n} gap={4} role="group" aria-label={`Ask about line ${line.n}`}>
            <Sentence line={line} listen={listen} />
            <Names
              unitId={unitId}
              view={view}
              listen={listen}
              line={line}
              chosen={flow.answers[lineKey(line.n)]}
              busy={confirm.isPending}
              pick={(name) => void answer([line], name)}
            />
          </Stack>
        ))}
        <Group gap="xs" wrap="wrap">
          <Button
            size="md"
            mih={44}
            loading={confirm.isPending}
            onClick={async () => {
              setReopened(null);
              await answer(person.lines.filter((line) => !(lineKey(line.n) in flow.answers)), person.name);
            }}
          >
            All correct
          </Button>
          <Button
            variant="default"
            size="md"
            mih={44}
            onClick={() => {
              setReopened(null);
              if (!personDone(person, flow)) update({ skipped: [...flow.skipped, person.name] });
            }}
          >
            {personDone(person, flow) ? "Close" : "Skip"}
          </Button>
        </Group>
      </Stack>
    </Card>
  );

  const row = (person: Person) => {
    const confirmed = person.lines.filter((line) => lineKey(line.n) in flow.answers).length;
    const answered = personDone(person, flow);
    return (
      <Group key={person.name} justify="space-between" wrap="nowrap">
        <Group gap="xs" wrap="nowrap">
          <Face unitId={unitId} name={person.name} person={portrait(view, person.name)} size={32} />
          <Text size="sm">
            {person.name}
            <Text span c="dimmed">
              {" · "}
              {!answered ? "next" : confirmed === 0 ? "skipped" : `${confirmed} ${confirmed === 1 ? "line" : "lines"} confirmed`}
            </Text>
          </Text>
        </Group>
        {answered && (
          <Button variant="default" mih={44} aria-label={`Change ${person.name}`} onClick={() => setReopened(person.name)}>
            Change
          </Button>
        )}
      </Group>
    );
  };

  return (
    <Stack gap="sm">
      <Text size="sm" fw={600}>
        {done} of {flow.people.length} people
      </Text>
      {flow.people.map((person) => (person.name === open ? card(person) : row(person)))}
      {done === flow.people.length && more.length > 0 && (
        <Group>
          <Button variant="default" mih={44} onClick={() => update({ people: [...flow.people, ...more] })}>
            Ask about {more.length} more {more.length === 1 ? "person" : "people"}
          </Button>
        </Group>
      )}
    </Stack>
  );
}

/** One question of the round: what the app thinks, and one tap to agree or not. */
function Asked({ unitId, view, listen, question, answered, answer, busy }: Shared & {
  question: Question;
  answered: string | undefined;
  answer: (name: string) => void;
  busy: boolean;
}) {
  const [change, setChange] = useState(false);
  const pick = (name: string) => {
    setChange(false);
    answer(name);
  };

  if (question.kind === "group") {
    const { group } = question;
    return (
      <Card withBorder padding="md" radius="md" component="section" aria-label={`${group.picture} or ${group.voice}?`}>
        <Stack gap="xs">
          <Text fw={600}>
            {group.count} {group.count === 1 ? "line" : "lines"}: the picture says {group.picture}, the voice sounds like {group.voice}
          </Text>
          {group.lines.map((line) => (
            <Sentence key={line.n} line={line} listen={listen} />
          ))}
          {answered !== undefined ? (
            <Text size="sm">✓ {answered}</Text>
          ) : (
            <Group gap="xs" wrap="wrap">
              {[group.picture, group.voice].map((name) => (
                <Button
                  key={name}
                  variant="default"
                  size="md"
                  mih={44}
                  disabled={busy}
                  leftSection={<Face unitId={unitId} name={name} person={portrait(view, name)} size={32} />}
                  onClick={() => pick(name)}
                >
                  {name}
                </Button>
              ))}
            </Group>
          )}
        </Stack>
      </Card>
    );
  }

  const { line } = question;
  return (
    <Card withBorder padding="md" radius="md" component="section" aria-label={`Check line ${line.n}`}>
      <Stack gap="xs">
        <Sentence line={line} listen={listen} />
        <Group gap="xs" wrap="wrap">
          <Face unitId={unitId} name={answered ?? line.name} person={portrait(view, answered ?? line.name)} size={32} />
          <Text size="sm">{answered !== undefined ? `✓ ${answered}` : `We think this is ${line.name}`}</Text>
          {answered === undefined && (
            <Button size="md" mih={44} disabled={busy} onClick={() => pick(line.name)}>
              Correct
            </Button>
          )}
          <Button variant="default" size="md" mih={44} aria-expanded={change} onClick={() => setChange(!change)}>
            Change…
          </Button>
        </Group>
        {change && <Names unitId={unitId} view={view} listen={listen} line={line} chosen={answered} busy={busy} pick={pick} />}
      </Stack>
    </Card>
  );
}

function Check({ unitId, view, listen, flow, update }: Shared & { flow: Flow; update: (next: Partial<Flow>) => void }) {
  const confirm = useConfirmLine(unitId);
  const group = useNameGroup(unitId);
  const done = flow.questions.filter((question) => question.key in flow.answers).length;
  const next = pickQuestions(view, flow.answers);

  const answer = async (question: Question, name: string) => {
    try {
      if (question.kind === "line") {
        await confirm.mutateAsync({ label: question.line.label, n: question.line.n, name });
      } else {
        await group.mutateAsync({ label: question.group.label, voice: question.group.voice, name });
      }
    } catch {
      return;
    }
    update({ answers: { ...flow.answers, [question.key]: name } });
  };

  return (
    <Stack gap="sm">
      <Text size="sm" fw={600}>
        Check {Math.min(done + 1, flow.questions.length)} of {flow.questions.length}
      </Text>
      {(confirm.isError || group.isError) && <Alert color="red">{(confirm.error ?? group.error)?.message}</Alert>}
      {flow.questions.map((question) => (
        <Asked
          key={question.key}
          unitId={unitId}
          view={view}
          listen={listen}
          question={question}
          answered={flow.answers[question.key]}
          answer={(name) => void answer(question, name)}
          busy={confirm.isPending || group.isPending}
        />
      ))}
      {done === flow.questions.length && (
        <Group gap="xs">
          <Text size="sm" fw={600}>
            Check done
          </Text>
          {next.length > 0 && (
            <Button variant="default" mih={44} onClick={() => update({ questions: next })}>
              Check {next.length} more
            </Button>
          )}
        </Group>
      )}
    </Stack>
  );
}

/** Who is named how, and the way on: retranslate what changed speaker, or keep the translation. */
function Result({ unitId, view, lang, code, restart, itemId, onContinue }: {
  unitId: number;
  view: VoiceMatch;
  lang: string;
  code: string;
  restart: (() => void) | undefined;
  /** The catalog item a translation is asked of; null while it is not known. */
  itemId: number | null;
  /** In "Review first" the way on is the next page, not a translation. */
  onContinue: (() => void) | undefined;
}) {
  const apply = useApplyVoiceMatch(unitId);
  const undo = useUndoVoiceMatch(unitId);
  const [kept, setKept] = useState(false);
  const [estimating, setEstimating] = useState<EstimateRequest | null>(null);
  const pending = view.changed && (view.available || view.applied > 0);
  const { version, changed_lines: changed } = view;
  const lines = (count: number) => `${count} ${count === 1 ? "line" : "lines"}`;

  return (
    <Stack gap="sm">
      {(apply.isError || undo.isError) && <Alert color="red">{(apply.error ?? undo.error)?.message}</Alert>}
      {pending && (
        <Alert color="yellow">
          <Stack gap="xs" align="flex-start">
            <Text size="sm">The names by voice are not used yet.</Text>
            <Button mih={44} loading={apply.isPending} onClick={() => apply.mutate()}>
              Use these names
            </Button>
          </Stack>
        </Alert>
      )}
      {version !== null && (
        <Title order={4}>
          {changed === null
            ? `Can't compare with v${version}`
            : changed === 0
              ? `Nothing changed since v${version}`
              : `${lines(changed)} changed speaker since v${version}`}
        </Title>
      )}
      <Stack gap={0}>
        <Text size="sm">{view.by_you} named by you or by voice</Text>
        <Text size="sm">{view.by_picture} named from the pictures</Text>
        <Text size="sm">{view.unnamed} without a name (translated without a speaker hint)</Text>
      </Stack>
      {onContinue ? (
        <Group>
          <Button size="md" mih={44} disabled={pending} onClick={onContinue}>
            Continue
          </Button>
        </Group>
      ) : !pending && (changed === 0 || kept) ? (
        <Text size="sm">Done. The names are used the next time this episode is translated.</Text>
      ) : (
        <Group gap="xs" wrap="wrap">
          {lang !== "" && (version !== null || itemId !== null) && (
            <Button
              size="md"
              mih={44}
              disabled={pending}
              onClick={() =>
                setEstimating(
                  version === null && itemId !== null
                    ? { action: `Translate · ${code}`, selector: { items: [itemId], languages: [lang] } }
                    : { action: `Retranslate · ${code}`, retranslate: { unit_id: unitId, body: { lang } } },
                )
              }
            >
              {version === null ? "Translate…" : "Retranslate episode…"}
            </Button>
          )}
          {version !== null && (
            <Button variant="default" size="md" mih={44} onClick={() => setKept(true)}>
              Keep current translation
            </Button>
          )}
        </Group>
      )}
      {version !== null && (
        <Text size="sm" c="dimmed">
          The current translation is kept in History.
        </Text>
      )}
      <Group gap="xs">
        {restart && (
          <Button variant="subtle" mih={44} onClick={restart}>
            Back to the questions
          </Button>
        )}
        {view.applied > 0 && (
          <Button variant="default" mih={44} loading={undo.isPending} onClick={() => undo.mutate(undefined, { onSuccess: () => setKept(false) })}>
            Undo matching
          </Button>
        )}
      </Group>
      <EstimateSheet request={estimating} onClose={() => setEstimating(null)} />
    </Stack>
  );
}

/** Listen to a sample from the episode it was confirmed in; nothing while that episode has no preview video. */
function SampleListen({ sample, listen }: {
  sample: VoiceMatch["recognised"][number]["samples"][number];
  listen: Listen;
}) {
  const media = useUnitMedia(sample.unit_id, listen !== undefined);
  if (!listen || media.data?.state !== "ready") return null;
  return (
    <Button
      variant="light"
      size="compact-md"
      mih={44}
      miw={44}
      style={{ flexShrink: 0 }}
      aria-label={`Listen to sample ${sample.n} of ${sample.episode}`}
      onClick={() => listen(sample.start, sample.end, sample.unit_id)}
    >
      ▶
    </Button>
  );
}

/** The people known from earlier episodes, with their confirmed lines so that a wrong one can be heard and taken back. */
function Recognised({ unitId, view, listen }: { unitId: number; view: VoiceMatch; listen: Listen }) {
  const remove = useRemoveSample(unitId);
  const [open, setOpen] = useState(false);
  const count = view.recognised.length;
  if (count === 0) return null;
  return (
    <Stack gap="xs">
      <Group justify="space-between" wrap="wrap">
        <Text size="sm">
          {count} {count === 1 ? "person" : "people"} recognized from earlier episodes
        </Text>
        <Button variant="default" mih={44} aria-expanded={open} onClick={() => setOpen(!open)}>
          {open ? "Hide" : "Review"}
        </Button>
      </Group>
      {remove.isError && <Alert color="red">{remove.error.message}</Alert>}
      {open &&
        view.recognised.map((person) => (
          <Stack key={person.name} gap={4} role="group" aria-label={`Samples of ${person.name}`}>
            <Text size="sm" fw={600}>
              {person.name}
            </Text>
            {person.samples.map((sample) => (
              <Group key={`${sample.unit_id}-${sample.n}`} gap="xs" wrap="nowrap" justify="space-between">
                <SampleListen sample={sample} listen={listen} />
                {/* A file name has no spaces to break at: without this the button leaves a phone screen. */}
                <Text size="sm" style={{ flex: 1, minWidth: 0, overflowWrap: "anywhere" }}>
                  <Text span c="dimmed">
                    {sample.episode} · {sample.timecode}
                  </Text>{" "}
                  {sample.text}
                </Text>
                <Button
                  variant="default"
                  mih={44}
                  style={{ flexShrink: 0 }}
                  disabled={remove.isPending}
                  aria-label={`Remove sample ${sample.n} of ${person.name}`}
                  onClick={() => remove.mutate(sample)}
                >
                  Remove sample
                </Button>
              </Group>
            ))}
          </Stack>
        ))}
    </Stack>
  );
}

const STEPS = [
  { value: "people", label: "People" },
  { value: "check", label: "Check" },
  { value: "result", label: "Result" },
] as const;

interface Props {
  unitId: number;
  view: VoiceMatch;
  listen: Listen;
  /** The preview video is showing at the bottom: the bar of the flow then stays in the page. */
  playing: boolean;
  lang: string;
  code: string;
  /** Changes when the episode is analyzed again: a saved round belongs to one track. */
  trackKey: string;
  itemId: number | null;
  onContinue?: (() => void) | undefined;
}

/** People, then Check, then Result (FR-23.8, FR-23.9, UX 6.10.5): the review of the voices has a beginning and an end. */
export function VoiceFlow({ unitId, view, listen, playing, lang, code, trackKey, itemId, onContinue }: Props) {
  const key = `voices:${unitId}:${trackKey}`;
  const [flow, setFlow] = useState<Flow>(() => loadFlow(key) ?? startFlow(view));
  const apply = useApplyVoiceMatch(unitId);
  const find = useFindVoices(unitId);

  const update = (next: Partial<Flow>) =>
    setFlow((before) => {
      const after = { ...before, ...next };
      saveFlow(key, after);
      return after;
    });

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

  // The names are applied on the way into the result: there is no separate button for it.
  const finish = async () => {
    if (view.changed && (view.available || view.applied > 0)) {
      try {
        await apply.mutateAsync();
      } catch {
        return;
      }
    }
    update({ step: "result" });
  };
  const next = async () => {
    const questions = flow.step === "people" ? pickQuestions(view, flow.answers) : [];
    if (questions.length > 0) update({ step: "check", questions });
    else await finish();
  };
  const first = startFlow(view);

  return (
    <Stack gap="md" role="region" aria-label="Who speaks">
      <Group gap="xs" aria-label="Steps">
        {STEPS.map((step) => (
          <Text key={step.value} size="sm" fw={flow.step === step.value ? 700 : 400} c={flow.step === step.value ? undefined : "dimmed"} aria-current={flow.step === step.value ? "step" : undefined}>
            {step.label}
          </Text>
        ))}
      </Group>
      <Recognised unitId={unitId} view={view} listen={listen} />
      {flow.step === "people" && <People unitId={unitId} view={view} listen={listen} flow={flow} update={update} />}
      {flow.step === "check" && <Check unitId={unitId} view={view} listen={listen} flow={flow} update={update} />}
      {flow.step === "result" && (
        <Result
          unitId={unitId}
          view={view}
          lang={lang}
          code={code}
          itemId={itemId}
          onContinue={onContinue}
          restart={first.step === "result" ? undefined : () => update({ ...first, answers: flow.answers })}
        />
      )}
      {flow.step !== "result" && (
        <Group
          justify="space-between"
          wrap="nowrap"
          py="xs"
          style={playing ? undefined : { position: "sticky", bottom: 0, zIndex: 10, background: "var(--mantine-color-body)" }}
        >
          <Text size="sm">
            {view.total - view.unnamed} of {view.total} lines named
          </Text>
          <Button size="md" mih={44} loading={apply.isPending} onClick={() => void next()}>
            Continue
          </Button>
        </Group>
      )}
      {apply.isError && <Alert color="red">{apply.error.message}</Alert>}
    </Stack>
  );
}
