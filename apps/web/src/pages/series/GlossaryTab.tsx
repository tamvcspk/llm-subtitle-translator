import { Alert, Button, Drawer, Group, SegmentedControl, Stack, Text } from "@mantine/core";
import { useCallback, useMemo, useRef, useState } from "react";
import { Navigate, useOutletContext, useSearchParams } from "react-router";
import { useGlossaryScope, useSuggestionSummary } from "../../api/queries";
import { OwnerGlossary, type GlossaryGate } from "../../components/OwnerGlossary";
import { ResearchTerms } from "../../components/ResearchTerms";
import { ScopeBar, type ScopeEpisode } from "../../components/ScopeBar";
import type { SeriesContext } from "../Series";
import { ReviewInbox } from "../Review";

const KEEPS_NOTHING = "The worker keeps nothing for this series yet. Translate an episode first, then its glossary can be set here.";

type View = "list" | "relations" | "timeline" | "triage";
const VIEWS: readonly View[] = ["list", "relations", "timeline", "triage"];

const label = (season: number, episode: number) => `S${String(season).padStart(2, "0")}E${String(episode).padStart(2, "0")}`;

/** The episodes of the series the worker keeps, in story order, as the Scope picker lists them. */
function episodesOf(items: SeriesContext["page"]["items"]): ScopeEpisode[] {
  return items
    .filter((item) => item.kind === "episode" && item.unit_id !== null && item.season !== null && item.episode !== null)
    .sort((a, b) => a.season! - b.season! || a.episode! - b.episode!)
    .map((item) => ({ unitId: item.unit_id!, label: label(item.season!, item.episode!), title: item.title }));
}

/** Leaving a draft with unsaved changes for Triage (UX §6.8.3): Triage writes the database at once, so the draft is settled first. */
function LeaveSheet({
  gate,
  onStay,
  onGo,
}: {
  gate: GlossaryGate | null;
  onStay: () => void;
  onGo: () => void;
}) {
  const [failure, setFailure] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const unfinished = gate?.unfinished ?? 0;
  const blocked = (gate?.conflicts ?? 0) > 0 || unfinished > 0;
  return (
    <Drawer opened={gate !== null} onClose={onStay} position="bottom" size="auto" title="Unsaved changes" padding="lg" radius="lg">
      {gate && (
        <Stack>
          <Text size="sm">
            {gate.conflicts > 0
              ? `Resolve ${gate.conflicts} conflict${gate.conflicts === 1 ? "" : "s"} first.`
              : unfinished > 0
                ? `${unfinished} new pair${unfinished === 1 ? " says" : "s say"} nothing yet: fill in one way of addressing, or delete it, to save.`
                :`${gate.sentence} Triage changes the glossary at once, so your edits are settled before you go.`}
          </Text>
          {failure && <Alert color="red">{failure}</Alert>}
          <Group justify="flex-end" gap="xs" wrap="wrap">
            <Button variant="default" mih={44} onClick={onStay}>
              Stay
            </Button>
            <Button
              variant="default"
              color="red"
              mih={44}
              onClick={() => {
                gate.discard();
                onGo();
              }}
            >
              Discard & open Triage
            </Button>
            <Button
              mih={44}
              disabled={blocked || gate.counting}
              loading={saving}
              onClick={() => {
                setSaving(true);
                setFailure(null);
                gate
                  .save()
                  .then(onGo)
                  .catch((error: unknown) => setFailure(error instanceof Error ? error.message : "The glossary could not be saved."))
                  .finally(() => setSaving(false));
              }}
            >
              Save & open Triage
            </Button>
          </Group>
        </Stack>
      )}
    </Drawer>
  );
}

/**
 * The Glossary tab of a series (UX §6.8): one tab for what used to be three. A `View` switch (`?view=`) chooses between the List
 * (Characters, Terms and Forms of address, one section at a time, `?section=`), Relations, the Timeline of how a pair's forms change
 * over the story (P20c) and Triage (the Review inbox of this series). The List, Relations and Timeline edit one draft; `Scope` (`?scope=S02E04`) and its X-ray line stay above them. Leaving the draft
 * for Triage with unsaved changes asks first.
 */
export function SeriesGlossary() {
  const { page, lang } = useOutletContext<SeriesContext>();
  const [params, setParams] = useSearchParams();
  const summary = useSuggestionSummary();
  const gate = useRef<GlossaryGate | null>(null);
  const [leaving, setLeaving] = useState<GlossaryGate | null>(null);
  const onGate = useCallback((next: GlossaryGate | null) => {
    gate.current = next;
  }, []);
  const [onlyActive, setOnlyActive] = useState(false);
  const episodes = useMemo(() => episodesOf(page.items), [page.items]);
  // Every episode the catalog lists, kept by the worker or not: where a stage begins is a place in the story, not in the library.
  const story = useMemo(
    () => page.items.filter((item) => item.kind === "episode" && item.season !== null && item.episode !== null).map((item) => label(item.season!, item.episode!)),
    [page.items],
  );

  const storedId = page.series.series_id;
  const scope = params.get("scope");
  const chosen = episodes.find((episode) => episode.label === scope) ?? null;
  // The Scope X-ray, read once for the page: the bar above says it, and the rows below are shown fainter by it.
  const xray = useGlossaryScope(storedId ?? 0, lang, storedId === null ? null : (chosen?.unitId ?? null));
  if (storedId === null) return <Alert color="blue">{KEEPS_NOTHING}</Alert>;

  const asked = params.get("view");
  const view: View = VIEWS.find((v) => v === asked) ?? "list";
  const pending = summary.data?.series.find((row) => row.series_id === storedId)?.pending ?? 0;

  const set = (name: string, value: string | null) =>
    setParams(
      (previous) => {
        const next = new URLSearchParams(previous);
        if (value === null || value === "") next.delete(name);
        else next.set(name, value);
        return next;
      },
      { replace: name === "scope" },
    );
  const open = (next: View) => set("view", next === "list" ? null : next);
  const choose = (next: View) => {
    const draft = gate.current;
    if (next === "triage" && view !== "triage" && draft?.dirty) setLeaving(draft);
    else open(next);
  };

  return (
    <Stack gap="lg">
      <SegmentedControl
        aria-label="View"
        fullWidth
        value={view}
        onChange={(value) => choose(value as View)}
        data={[
          { value: "list", label: "List" },
          { value: "relations", label: "Relations" },
          { value: "timeline", label: "Timeline" },
          { value: "triage", label: pending > 0 ? `Triage (${pending})` : "Triage" },
        ]}
      />
      {view !== "triage" && lang !== "" && (
        <ScopeBar seriesId={storedId} lang={lang} episodes={episodes} scope={scope} onScope={(next) => set("scope", next)} />
      )}
      {view !== "triage" && (
        <Stack gap="lg">
          {view === "list" && lang !== "" && <ResearchTerms seriesId={storedId} lang={lang} />}
          <OwnerGlossary
            owner={{ kind: "series", id: storedId }}
            lang={lang}
            view={view}
            pending={pending}
            onTriage={() => choose("triage")}
            onGate={onGate}
            scope={xray.data ?? null}
            scopeLabel={chosen?.label ?? null}
            onlyActive={onlyActive}
            onOnlyActive={setOnlyActive}
            story={story}
          />
        </Stack>
      )}
      {view === "triage" && <ReviewInbox seriesId={storedId} embedded />}
      <LeaveSheet
        gate={leaving}
        onStay={() => setLeaving(null)}
        onGo={() => {
          setLeaving(null);
          open("triage");
        }}
      />
    </Stack>
  );
}

/** The old `#/series/:id/characters` and `#/series/:id/suggestions` addresses: a bookmark lands on the same thing in the one tab. */
export function GlossaryView({ view, section }: { view: View; section?: string }) {
  const [params] = useSearchParams();
  const next = new URLSearchParams(params);
  if (view === "list") next.delete("view");
  else next.set("view", view);
  if (section) next.set("section", section);
  return <Navigate to={{ pathname: "../glossary", search: `?${next.toString()}` }} replace relative="path" />;
}
