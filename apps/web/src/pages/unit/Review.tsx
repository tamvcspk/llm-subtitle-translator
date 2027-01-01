import { Alert, Button, Card, Group, Loader, Stack, Text, TextInput, Title } from "@mantine/core";
import { useRef, useState } from "react";
import { Link, useOutletContext } from "react-router";
import {
  useAcceptSuggestion, useDismissPreparation, usePreparation, usePreparationStep, useRejectSuggestion, useSetAddress, useUnitMedia,
  type Preparation,
} from "../../api/queries";
import { EstimateSheet, type EstimateRequest } from "../../components/EstimateSheet";
import { episodeCode } from "../../lib/episodes";
import type { UnitContext } from "../Unit";
import { Speakers } from "./Speakers";

type Step = "voices" | "address" | "names" | "translate";
type Pair = Preparation["pairs"][number];
type Line = Pair["samples"][number];
type Listen = ((line: Line) => void) | undefined;

const TITLES: Record<Step, string> = {
  voices: "Voices",
  address: "Who talks to whom",
  names: "New names and terms",
  translate: "Translate",
};

function PairCard({ unitId, lang, pair, listen }: { unitId: number; lang: string; pair: Pair; listen: Listen }) {
  const set = useSetAddress(unitId, lang);
  const accept = useAcceptSuggestion();
  const reject = useRejectSuggestion();
  const [forward, setForward] = useState("");
  const [back, setBack] = useState("");
  const [answered, setAnswered] = useState("");
  const { suggestion, rule } = pair;
  const error = set.error ?? accept.error ?? reject.error;
  const busy = set.isPending || accept.isPending || reject.isPending;

  return (
    <Card withBorder padding="md" radius="md" component="section" aria-label={`${pair.a} and ${pair.b}`}>
      <Stack gap="xs">
        <Text fw={600}>
          {pair.a} and {pair.b}
          <Text span size="sm" c="dimmed">
            {" · "}
            {pair.lines} {pair.lines === 1 ? "exchange" : "exchanges"}
          </Text>
        </Text>
        {pair.samples.map((line) => (
          <Group key={line.n} gap="xs" wrap="nowrap">
            <Button variant="light" mih={44} miw={44} aria-label={`Listen to line ${line.n}`} disabled={!listen} onClick={() => listen?.(line)}>
              ▶
            </Button>
            <Text size="sm">
              <Text span c="dimmed">
                {line.name}:
              </Text>{" "}
              {line.text}
            </Text>
          </Group>
        ))}
        {error && <Alert color="red">{error.message}</Alert>}
        {rule && (
          <Text size="sm" c="dimmed">
            Now: {pair.a} → {pair.b} “{rule.a_to_b}”, {pair.b} → {pair.a} “{rule.b_to_a}”
          </Text>
        )}
        {answered !== "" ? (
          <Text size="sm">✓ {answered}</Text>
        ) : suggestion ? (
          <>
            <Text size="sm">
              Suggested: {pair.a} → {pair.b} “{suggestion.a_to_b}”, {pair.b} → {pair.a} “{suggestion.b_to_a}”
            </Text>
            <Group gap="xs">
              <Button mih={44} disabled={busy} onClick={() => accept.mutate({ id: suggestion.id }, { onSuccess: () => setAnswered("Accepted") })}>
                Use it
              </Button>
              <Button variant="default" mih={44} disabled={busy} onClick={() => reject.mutate(suggestion.id, { onSuccess: () => setAnswered("Rejected") })}>
                Reject
              </Button>
            </Group>
          </>
        ) : (
          <>
            <Group grow align="flex-end">
              <TextInput size="md" label={`${pair.a} to ${pair.b}`} placeholder="e.g. em – anh" value={forward} onChange={(event) => setForward(event.currentTarget.value)} />
              <TextInput size="md" label={`${pair.b} to ${pair.a}`} value={back} onChange={(event) => setBack(event.currentTarget.value)} />
            </Group>
            <Group>
              <Button
                variant="default"
                mih={44}
                disabled={busy || (forward.trim() === "" && back.trim() === "")}
                onClick={() =>
                  set.mutate({ a: pair.a, b: pair.b, a_to_b: forward, b_to_a: back }, { onSuccess: () => setAnswered("Saved") })
                }
              >
                Save address
              </Button>
            </Group>
          </>
        )}
      </Stack>
    </Card>
  );
}

function Names({ names }: { names: Preparation["names"] }) {
  const accept = useAcceptSuggestion();
  const reject = useRejectSuggestion();
  const [answers, setAnswers] = useState<Record<number, string>>({});
  const busy = accept.isPending || reject.isPending;
  const answer = (id: number, text: string) => setAnswers((before) => ({ ...before, [id]: text }));
  if (names.length === 0) return <Text>This episode brought no new name or term.</Text>;
  return (
    <Stack gap="sm">
      {(accept.error ?? reject.error) && <Alert color="red">{(accept.error ?? reject.error)?.message}</Alert>}
      {names.map((item) => (
        <Card key={item.id} withBorder padding="sm" radius="md">
          <Group justify="space-between" wrap="wrap" gap="xs">
            <Stack gap={0}>
              <Text fw={600}>{item.title}</Text>
              <Text size="sm" c="dimmed">
                {[item.kind, item.detail].filter(Boolean).join(" · ")}
              </Text>
            </Stack>
            {answers[item.id] ? (
              <Text size="sm">✓ {answers[item.id]}</Text>
            ) : (
              <Group gap="xs">
                <Button mih={44} disabled={busy} aria-label={`Add ${item.title}`} onClick={() => accept.mutate({ id: item.id }, { onSuccess: () => answer(item.id, "Added") })}>
                  Add
                </Button>
                <Button variant="default" mih={44} disabled={busy} aria-label={`Reject ${item.title}`} onClick={() => reject.mutate(item.id, { onSuccess: () => answer(item.id, "Rejected") })}>
                  Reject
                </Button>
              </Group>
            )}
          </Group>
        </Card>
      ))}
    </Stack>
  );
}

/** The review before a translation (UX 6.10.3): voices, who talks to whom, new names, then the Estimate box. */
export function Review() {
  const { unit, target } = useOutletContext<UnitContext>();
  const lang = target?.lang ?? "";
  const preparation = usePreparation(unit.id, lang);
  const step = usePreparationStep(unit.id, lang);
  const dismiss = useDismissPreparation(unit.id, lang);
  const media = useUnitMedia(unit.id, true);
  const video = useRef<HTMLVideoElement>(null);
  const stopAt = useRef(0);
  const [playing, setPlaying] = useState(false);
  const [estimating, setEstimating] = useState<EstimateRequest | null>(null);
  // The pairs and names as first shown: an answered card stays where it is instead of vanishing.
  const [pairs, setPairs] = useState<Pair[] | null>(null);
  const [names, setNames] = useState<Preparation["names"] | null>(null);

  if (preparation.isPending) return <Loader size="sm" aria-label="Loading review" />;
  if (preparation.isError) return <Alert color="red">{preparation.error.message}</Alert>;
  const view = preparation.data;
  if (view.state === "none") {
    return (
      <Alert color="blue">
        Nothing is waiting for review. Choose “Review first, then translate” when you ask for a translation.
      </Alert>
    );
  }

  if (view.state === "ready" && pairs === null) setPairs(view.pairs);
  if (view.state === "ready" && names === null) setNames(view.names);

  const steps: Step[] = view.voices ? ["voices", "address", "names", "translate"] : ["address", "names", "translate"];
  const current = steps.includes(view.step as Step) ? (view.step as Step) : steps[0]!;
  const go = (to: Step) => step.mutate({ step: to });
  const next = () => go(steps[Math.min(steps.indexOf(current) + 1, steps.length - 1)]!);
  const code = unit.series ? episodeCode(unit.season, unit.episode) : unit.title;

  const listen: Listen =
    media.data?.state === "ready"
      ? (line) => {
          const player = video.current;
          if (!player) return;
          setPlaying(true);
          stopAt.current = line.end + 0.2;
          player.currentTime = Math.max(0, line.start - 0.2);
          void player.play()?.catch(() => undefined);
        }
      : undefined;

  return (
    <Stack gap="md">
      <Title order={3}>Review</Title>
      <Group gap="xs" aria-label="Review pages">
        {steps.map((item) => (
          <Button key={item} variant={item === current ? "light" : "subtle"} mih={44} aria-current={item === current ? "step" : undefined} onClick={() => go(item)}>
            {TITLES[item]}
          </Button>
        ))}
      </Group>
      {step.isError && <Alert color="red">{step.error.message}</Alert>}
      {view.state === "preparing" && (
        <Alert color="blue">
          {view.jobs_open} {view.jobs_open === 1 ? "job is" : "jobs are"} still running
          {view.waiting ? ` (waiting: ${view.waiting})` : ""}. This page fills in when they are done.
        </Alert>
      )}
      {view.failed.map((failure) => (
        <Alert key={failure} color="yellow">
          {failure} You can still go on without it.
        </Alert>
      ))}

      {current === "voices" && <Speakers onContinue={next} />}
      {current === "address" &&
        (pairs && pairs.length > 0 ? (
          <Stack gap="sm">
            {pairs.map((pair) => (
              <PairCard key={`${pair.a}|${pair.b}`} unitId={unit.id} lang={lang} pair={pair} listen={listen} />
            ))}
          </Stack>
        ) : (
          view.state === "ready" && <Text>Nobody here needs an address rule.</Text>
        ))}
      {current === "names" && names && <Names names={names} />}
      {current === "translate" && (
        <Stack gap="xs" align="flex-start">
          <Text size="sm">The facts and the voices read for this review are used as they are.</Text>
          <Button
            size="md"
            mih={44}
            disabled={view.item_id === null}
            onClick={() =>
              view.item_id !== null &&
              setEstimating({ action: `Translate · ${code}`, selector: { items: [view.item_id], languages: [lang], mode: "auto" } })
            }
          >
            Translate…
          </Button>
        </Stack>
      )}
      <Group justify="space-between">
        <Button variant="subtle" mih={44} loading={dismiss.isPending} onClick={() => dismiss.mutate()} component={Link} to={`/unit/${unit.id}/subtitles`}>
          Stop reviewing
        </Button>
        {current !== "translate" && current !== "voices" && (
          <Button size="md" mih={44} onClick={next}>
            Continue
          </Button>
        )}
      </Group>
      {media.data?.state === "ready" && (
        <video
          ref={video}
          src={`/api/units/${unit.id}/media/review.mp4`}
          preload="metadata"
          playsInline
          controls
          aria-label="Preview video"
          style={{ display: playing ? "block" : "none", position: "sticky", bottom: 0, width: "100%", maxHeight: "min(220px, 22vh)", background: "#000" }}
          onTimeUpdate={(event) => {
            if (stopAt.current > 0 && event.currentTarget.currentTime >= stopAt.current) {
              stopAt.current = 0;
              event.currentTarget.pause();
            }
          }}
        />
      )}
      <EstimateSheet follow request={estimating} onClose={() => setEstimating(null)} />
    </Stack>
  );
}
