import { Alert, Badge, Button, Card, Group, Loader, Paper, Stack, Text, Title } from "@mantine/core";
import { useDebouncedValue } from "@mantine/hooks";
import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useMemo, useRef, useState } from "react";
import { ApiError } from "../api/client";
import { useBulkDryRun, useBulkSaveGlossary, useGlossary, useGlossaryHistory, useOwnerStyle, type BulkGlossary, type StyleOwner } from "../api/queries";
import type { CharacterCard, GlossaryAnswer, GlossaryDoc, GlossaryScope, Style } from "../api/types";
import { cleanDoc, glossaryImpact, sameDoc, sendableDoc, SOURCE_LABEL, unfinishedAddresses } from "../lib/glossary";
import {
  cardChanges,
  chooseMine,
  chooseTheirs,
  differences,
  mergeWorkspace,
  sameCards,
  type Change,
  type Conflict,
  type Workspace,
} from "../lib/glossaryMerge";
import { ConfirmSheet } from "./ConfirmSheet";
import { CopySheet, ExportSheet, HistorySheet, ImportSheet } from "./GlossarySheets";
import { ListView } from "./glossary/ListView";
import { RelationsView } from "./glossary/RelationsView";
import type { Mark, WorkspaceView } from "./glossary/rows";
import { TimelineView } from "./glossary/TimelineView";

type Sheet = "history" | "copy" | "import" | "export" | "details" | "discard" | null;

/**
 * What the page around the editor needs to know about the draft (UX §6.8.3): whether leaving would lose something, and the two ways
 * to settle it first. The editor hands it up whenever it changes; `save` resolves once the worker has written it.
 */
export interface GlossaryGate {
  dirty: boolean;
  conflicts: number;
  /** New pairs of Relations that say nothing yet: they cannot be saved, so neither can the draft. */
  unfinished: number;
  /** The line "Saving flags N episodes stale." (or why there is none yet). */
  sentence: string;
  counting: boolean;
  discard: () => void;
  save: () => Promise<unknown>;
}

/** The views of the draft this component draws; Triage is the page's (it has no draft). */
export type DraftView = "list" | "relations" | "timeline";

const NO_STORY: readonly string[] = [];

/** One entry as a line of words: the fields it says, in the order the form shows them. */
function describe(item: Record<string, unknown> | undefined): string {
  if (item === undefined) return "not there";
  const parts = Object.entries(item)
    .filter(([, value]) => value !== undefined && value !== "" && value !== false && !(Array.isArray(value) && value.length === 0))
    .map(([key, value]) => `${key.replace(/_/g, " ")}: ${Array.isArray(value) ? value.join(", ") : value === true ? "yes" : typeof value === "object" && value !== null ? JSON.stringify(value) : String(value)}`);
  return parts.length > 0 ? parts.join(" · ") : "empty";
}

const SECTION_NAME: Record<Conflict["section"], string> = {
  style: "Style",
  terms: "Term",
  characters: "Character",
  address_rules: "Forms of address",
  cards: "Voice",
};

/** What each choice does, in a line under its button (UX §6.8.6). */
function outcome(conflict: Conflict, side: "mine" | "theirs"): string {
  const own = conflict.mine === undefined;
  const their = conflict.theirs === undefined;
  if (side === "mine") return own ? "Keeps it removed" : their ? "Keeps your edit, and the entry" : "Keeps your edit";
  return their ? "Removes it" : own ? "Brings it back as they have it" : "Uses their value";
}

/** An entry the draft and the worker both changed, each their own way: the admin keeps one (FR-10.6.3). */
function ConflictCard({ conflict, source, onKeepMine, onTakeTheirs }: { conflict: Conflict; source: string; onKeepMine: () => void; onTakeTheirs: () => void }) {
  const states: Array<[string, string]> = [
    ["Base", describe(conflict.base)],
    [`Theirs · ${source}`, describe(conflict.theirs)],
    ["Mine", describe(conflict.mine)],
  ];
  return (
    <Card withBorder padding="md" radius="md" component="section" aria-label={`Conflict: ${conflict.label}`}>
      <Stack gap="sm">
        <Text fw={600}>{`${SECTION_NAME[conflict.section]} “${conflict.label}”`}</Text>
        {states.map(([label, text]) => (
          <Stack key={label} gap={0}>
            <Text size="xs" c="dimmed">
              {label}
            </Text>
            <Text size="sm">{text}</Text>
          </Stack>
        ))}
        <Group gap="md" wrap="wrap" align="flex-start">
          <Stack gap={2}>
            <Button variant="default" mih={44} onClick={onKeepMine} aria-label={`Keep mine: ${conflict.label}`}>
              Keep mine
            </Button>
            <Text size="xs" c="dimmed">
              {outcome(conflict, "mine")}
            </Text>
          </Stack>
          <Stack gap={2}>
            <Button variant="default" mih={44} onClick={onTakeTheirs} aria-label={`Take theirs: ${conflict.label}`}>
              Take theirs
            </Button>
            <Text size="xs" c="dimmed">
              {outcome(conflict, "theirs")}
            </Text>
          </Stack>
        </Group>
      </Stack>
    </Card>
  );
}

/** A `409`: the glossary is at another version than the draft was made on. */
const isStale = (error: unknown) => error instanceof ApiError && error.status === 409;

const RANK: Record<Mark, number> = { conflict: 4, updated: 3, new: 2, edited: 1 };

function Editor({
  owner,
  lang,
  answer,
  serverCards,
  effective,
  view,
  pending,
  onTriage,
  onGate,
  scope,
  scopeLabel,
  onlyActive,
  onOnlyActive,
  story,
}: {
  owner: StyleOwner;
  lang: string;
  story: readonly string[];
  answer: GlossaryAnswer;
  serverCards: CharacterCard[];
  effective: Style;
  view: DraftView;
  pending: number;
  onTriage?: () => void;
  onGate?: (gate: GlossaryGate | null) => void;
  scope: GlossaryScope | null;
  scopeLabel: string | null;
  onlyActive: boolean;
  onOnlyActive: (on: boolean) => void;
}) {
  const movie = owner.kind === "movie";
  const noun = movie ? "movie" : "episode";
  const client = useQueryClient();
  const [draft, setDraft] = useState<Workspace>({ doc: answer.doc, cards: serverCards });
  // What the draft was made on: what a change is measured against, and what Save says it was based on (FR-10.6.2).
  const [base, setBase] = useState<{ version: number } & Workspace>({ version: answer.version, doc: answer.doc, cards: serverCards });
  const [conflicts, setConflicts] = useState<Conflict[]>([]);
  const [settled, setSettled] = useState<Array<{ conflict: Conflict; choice: "mine" | "theirs" }>>([]);
  const [changes, setChanges] = useState<Change[]>([]);
  const [sheet, setSheet] = useState<Sheet>(null);
  const [asking, setAsking] = useState(false);
  const conflictsAt = useRef<HTMLDivElement | null>(null);
  const save = useBulkSaveGlossary(owner, lang);

  const diff = useMemo(() => differences(base, draft), [base, draft]);
  const edits = Math.max(diff.length, !sameDoc(draft.doc, base.doc) || !sameCards(draft.cards, base.cards) ? 1 : 0);
  const dirty = edits > 0 || conflicts.length > 0;
  const clean = cleanDoc(draft.doc);
  const unfinished = unfinishedAddresses(draft.doc);

  // The worker's glossary or cards moved on while the draft was open (Research, Triage, another tab, a restore): put its changes under
  // the draft instead of throwing the draft away or saving over them (FR-10.6.3). What clashes waits for a choice. This is state
  // that follows a prop, so it is set while rendering (React renders again at once), not in an effect.
  if (answer.version !== base.version || !sameCards(serverCards, base.cards)) {
    const theirs = { doc: answer.doc, cards: serverCards };
    if (!dirty) {
      setDraft(theirs);
      setSettled([]);
    } else {
      const result = mergeWorkspace(base, theirs, draft, conflicts);
      setDraft(result.merged);
      setConflicts(result.conflicts);
      setChanges((before) => [...before, ...result.changed]);
    }
    setBase({ version: answer.version, ...theirs });
  }

  // What the one Save sends for a draft: the glossary, and the cards that are new or different or gone.
  const bodyOf = (doc: GlossaryDoc, cards: CharacterCard[]): BulkGlossary => {
    const delta = cardChanges(base.cards, cards);
    return {
      base_version: base.version,
      doc: sendableDoc(doc), // a pair with no form yet is the draft's own: the worker would refuse it
      ...(delta.cards.length > 0 ? { cards: delta.cards } : {}),
      ...(delta.delete_cards.length > 0 ? { delete_cards: delta.delete_cards } : {}),
    };
  };

  // Debounce the text of the draft, which only changes when the draft does.
  const json = JSON.stringify({ doc: clean, cards: draft.cards });
  const [settledJson] = useDebouncedValue(json, 400);
  const counted = useMemo(() => JSON.parse(settledJson) as { doc: GlossaryDoc; cards: CharacterCard[] }, [settledJson]);
  const waiting = dirty && settledJson !== json;
  const blocked = conflicts.length > 0;
  const impact = useBulkDryRun(owner, lang, bodyOf(counted.doc, counted.cards), dirty && !waiting && !blocked);
  // A `409` (from the count or from Save) says the same as the check: read the glossary again, and the merge above takes it in.
  useEffect(() => {
    if (isStale(impact.error) || isStale(save.error)) {
      void client.invalidateQueries({ queryKey: ["glossary"] });
      void client.invalidateQueries({ queryKey: ["style"] });
    }
  }, [impact.error, save.error, client]);
  // Who wrote what the draft took over: the newest line of the history names the latest save.
  const history = useGlossaryHistory(owner, lang, changes.length > 0 || blocked);
  const newest = history.data?.items[0];
  const who = newest ? (SOURCE_LABEL[newest.source] ?? "another source") : "another source";
  const affected = impact.data?.would_stale ?? 0;
  const sentence = glossaryImpact(impact.data, "Saving", noun);

  // A Save the worker refused because the glossary moved on is read again and merged; when that leaves no conflict and the count the
  // admin saw has not changed, it is sent once more by itself (FR-10.6.7). Never twice: a second refusal is shown.
  const retry = useRef<{ version: number; affected: number } | null>(null);
  const doSave = (auto = false) =>
    save.mutate(bodyOf(clean, draft.cards), {
      onSuccess: () => setAsking(false),
      onError: (error) => {
        if (!isStale(error)) return;
        setAsking(false); // the question was about a count that is out of date now; the line below says what happened
        if (!auto) retry.current = { version: base.version, affected };
      },
    });
  useEffect(() => {
    const waitingRetry = retry.current;
    if (!waitingRetry || base.version === waitingRetry.version) return;
    if (blocked || unfinished.length > 0) {
      retry.current = null; // a clash is the admin's to decide: no Save of ours once it is, they press Save again (FR-10.6.2)
      return;
    }
    if (waiting || !impact.data || impact.isFetching) return;
    retry.current = null;
    if (impact.data.would_stale === waitingRetry.affected) doSave(true);
  });
  const discard = () => {
    setDraft({ doc: base.doc, cards: base.cards });
    setConflicts([]);
    setSettled([]);
    setChanges([]);
    setSheet(null);
  };
  // The page may ask before it leaves for Triage: it needs the state and the two ways out.
  useEffect(() => {
    onGate?.({
      dirty,
      conflicts: conflicts.length,
      unfinished: unfinished.length,
      sentence: sentence ?? (waiting || impact.isFetching ? "Checking…" : ""),
      counting: waiting || impact.isFetching,
      discard,
      save: () => save.mutateAsync(bodyOf(clean, draft.cards)),
    });
  });
  useEffect(() => () => onGate?.(null), [onGate]);

  const keep = (conflict: Conflict, choice: "mine" | "theirs") => {
    if (choice === "theirs") setDraft(chooseTheirs(draft, conflict));
    setConflicts((all) => all.filter((c) => c.id !== conflict.id));
    setSettled((all) => [...all, { conflict, choice }]);
  };
  const undo = (entry: { conflict: Conflict; choice: "mine" | "theirs" }) => {
    if (entry.choice === "theirs") setDraft(chooseMine(draft, entry.conflict));
    setSettled((all) => all.filter((item) => item.conflict.id !== entry.conflict.id));
    setConflicts((all) => [...all, entry.conflict]);
  };

  // The mark of a row: clashing, taken from the worker, or the draft's own. A row that the draft only removed has no row to mark.
  const marks = useMemo(() => {
    const out = new Map<string, Mark>();
    const put = (id: string, mark: Mark) => {
      if ((RANK[out.get(id) ?? "edited"] ?? 0) < RANK[mark] || !out.has(id)) out.set(id, mark);
    };
    for (const item of diff) if (item.state !== "removed") put(item.id, item.state);
    for (const change of changes) put(change.id, "updated");
    for (const conflict of conflicts) put(conflict.id, "conflict");
    return out;
  }, [diff, changes, conflicts]);
  const mark = (...ids: Array<string | null | undefined>): Mark | null => {
    let best: Mark | null = null;
    for (const id of ids) {
      const found = id ? marks.get(id) : undefined;
      if (found && (best === null || RANK[found] > RANK[best])) best = found;
    }
    return best;
  };

  const ws: WorkspaceView = {
    movie,
    window: !movie,
    doc: draft.doc,
    cards: draft.cards,
    setDoc: (doc) => setDraft((before) => ({ ...before, doc })),
    setCards: (cards) => setDraft((before) => ({ ...before, cards })),
    effective,
    scope,
    scopeLabel,
    onlyActive,
    setOnlyActive: onOnlyActive,
    seriesId: movie ? null : owner.id,
    story,
    mark,
  };
  const close = () => setSheet(null);
  const left = conflicts.length;

  return (
    <Stack gap="lg">
      <Stack gap="sm">
        <Group justify="space-between" wrap="wrap" gap="sm">
          <Text fw={600}>{answer.exists || base.version > 0 ? `Version v${base.version}` : "No glossary yet"}</Text>
          <Group gap="xs" wrap="wrap">
            <Button variant="default" onClick={() => setSheet("history")}>
              History
            </Button>
            {!movie && (
              <Button variant="default" onClick={() => setSheet("copy")}>
                Copy from another series
              </Button>
            )}
            <Button variant="default" onClick={() => setSheet("import")}>
              Import YAML
            </Button>
            <Button variant="default" onClick={() => setSheet("export")}>
              Export YAML
            </Button>
          </Group>
        </Group>
        <Text size="sm" c="dimmed">
          The glossary is a hard rule: it wins over every style. Saving flags translations made without it stale; nothing is retranslated.
        </Text>
      </Stack>

      {changes.length > 0 && (
        <Alert color="blue" title="Glossary updated" role="status">
          <Stack gap="xs">
            <Text size="sm">
              {`${who} changed ${changes.length === 1 ? "an entry" : `${changes.length} entries`} while you were editing. Your changes were kept.`}
            </Text>
            <Group gap="xs">
              <Button variant="default" mih={44} onClick={() => setSheet("details")}>
                Details
              </Button>
              <Button variant="default" mih={44} onClick={() => setChanges([])}>
                Dismiss
              </Button>
            </Group>
          </Stack>
        </Alert>
      )}

      {(left > 0 || settled.length > 0) && (
        <Stack gap="sm" component="section" aria-label="Conflicts" ref={conflictsAt}>
          {left > 0 && (
            <>
              <Title order={4}>{`Conflicts (${left})`}</Title>
              <Text size="sm" c="dimmed">
                {`You and ${who} both changed these. Choose one for each; Save stays off until you have.`}
              </Text>
            </>
          )}
          {conflicts.map((conflict) => (
            <ConflictCard
              key={conflict.id}
              conflict={conflict}
              source={who}
              onKeepMine={() => keep(conflict, "mine")}
              onTakeTheirs={() => keep(conflict, "theirs")}
            />
          ))}
          {settled.map((entry) => (
            <Group key={entry.conflict.id} justify="space-between" gap="xs" wrap="nowrap" mih={44}>
              <Text size="sm">{`✓ ${entry.conflict.label}: ${entry.choice === "mine" ? "kept mine" : "took theirs"}`}</Text>
              <Button variant="subtle" mih={44} onClick={() => undo(entry)} aria-label={`Undo: ${entry.conflict.label}`}>
                Undo
              </Button>
            </Group>
          ))}
        </Stack>
      )}

      {view === "relations" ? <RelationsView ws={ws} /> : view === "timeline" ? <TimelineView ws={ws} /> : <ListView ws={ws} />}

      <Paper
        withBorder={dirty}
        shadow={dirty ? "md" : undefined}
        p={dirty ? "sm" : 0}
        radius={dirty ? "md" : 0}
        style={dirty ? { position: "sticky", bottom: 0, zIndex: 20, paddingBottom: "max(0.75rem, env(safe-area-inset-bottom))" } : undefined}
      >
        <Stack gap="xs">
          {dirty && (
            <Group gap="xs" wrap="wrap" aria-label="Draft">
              <Badge color="yellow" variant="light" size="lg">
                {`● Unsaved · ${edits} change${edits === 1 ? "" : "s"}`}
              </Badge>
              {left > 0 && (
                <Button variant="light" color="red" mih={44} onClick={() => conflictsAt.current?.scrollIntoView?.({ behavior: "smooth", block: "start" })}>
                  {`⚠ ${left} conflict${left === 1 ? "" : "s"} left`}
                </Button>
              )}
              {onTriage && pending > 0 && (
                <Button variant="subtle" mih={44} onClick={onTriage}>
                  {`${pending} pending suggestion${pending === 1 ? "" : "s"} →`}
                </Button>
              )}
            </Group>
          )}
          <Group justify="space-between" wrap="wrap" gap="sm">
            <Text role="status" size="sm" c={impact.isError ? "red" : "dimmed"}>
              {!dirty
                ? "No changes."
                : blocked
                  ? `Impact is counted once conflicts are resolved. Resolve ${left} conflict${left === 1 ? "" : "s"} to save.`
                  : unfinished.length > 0
                    ? `Say how ${unfinished[0]!.a || "?"} and ${unfinished[0]!.b || "?"} address each other to save (one way is enough).${unfinished.length > 1 ? ` ${unfinished.length - 1} more pair${unfinished.length === 2 ? "" : "s"} to finish.` : ""}`
                    : waiting || impact.isFetching || isStale(impact.error)
                      ? "Checking…"
                      : impact.isError
                        ? impact.error.message
                        : sentence}
            </Text>
            <Group gap="xs">
              <Button variant="default" mih={44} disabled={!dirty} onClick={() => setSheet("discard")}>
                Discard
              </Button>
              <Button
                mih={44}
                disabled={!dirty || blocked || unfinished.length > 0 || waiting || impact.isFetching || impact.isError}
                loading={save.isPending && !asking}
                onClick={() => (affected > 0 ? setAsking(true) : doSave())}
              >
                Save
              </Button>
            </Group>
          </Group>
          {save.isError && !asking && !isStale(save.error) && <Alert color="red">{save.error.message}</Alert>}
          {isStale(save.error) && !asking && (
            <Alert color="yellow">The glossary changed while you were saving. Your changes were merged with it: read the line above, then save again.</Alert>
          )}
          {save.isSuccess && !dirty && (
            <Text size="sm" c="teal.7">
              Saved. Nothing was retranslated.
            </Text>
          )}
        </Stack>
      </Paper>

      <ConfirmSheet
        opened={asking}
        title="Save glossary?"
        confirm="Confirm"
        pending={save.isPending}
        error={save.isError && !isStale(save.error) ? save.error.message : null}
        onClose={() => {
          setAsking(false);
          save.reset();
        }}
        onConfirm={() => doSave()}
      >
        {`${sentence} Nothing is retranslated.`}
      </ConfirmSheet>
      <ConfirmSheet
        opened={sheet === "discard"}
        title={`Discard ${edits} change${edits === 1 ? "" : "s"}?`}
        confirm="Discard"
        cancel="Keep editing"
        pending={false}
        error={null}
        onClose={close}
        onConfirm={discard}
      >
        Your draft goes back to the glossary as it was when you opened it. Nothing is written.
      </ConfirmSheet>

      <HistorySheet owner={owner} lang={lang} opened={sheet === "history"} onClose={close} current={base.version} />
      {!movie && <CopySheet owner={owner} lang={lang} opened={sheet === "copy"} onClose={close} />}
      <ImportSheet owner={owner} lang={lang} opened={sheet === "import"} onClose={close} />
      <ExportSheet owner={owner} lang={lang} opened={sheet === "export"} onClose={close} yaml={answer.yaml} unsaved={dirty} />
      <DetailsSheet changes={changes} who={who} edits={edits} opened={sheet === "details"} onClose={close} />
    </Stack>
  );
}

function DetailsSheet({ changes, who, edits, opened, onClose }: { changes: Change[]; who: string; edits: number; opened: boolean; onClose: () => void }) {
  const sign = { added: "+", edited: "~", removed: "−" } as const;
  return (
    <ConfirmSheet opened={opened} title="Glossary updated" confirm="Close" cancel="Dismiss notice" pending={false} error={null} onClose={onClose} onConfirm={onClose}>
      {`${who} changed: ${changes.map((change) => `${sign[change.kind]} ${SECTION_NAME[change.section]} ${change.label}`).join("; ")}. Your ${edits} edit${edits === 1 ? " is" : "s are"} untouched.`}
    </ConfirmSheet>
  );
}

/**
 * The draft of a series' or a movie's glossary and its characters' cards, and the chrome around it (UX §6.8): the notice when the
 * worker changed something meanwhile, the conflicts, the sticky bar with the count and the one Save. `view` chooses what is drawn
 * above the bar: the List (Characters, Terms, Forms of address), Relations or the Timeline. The form starts again from what the worker says after
 * every save, restore, copy or import.
 */
export function OwnerGlossary({
  owner,
  lang,
  view = "list",
  pending = 0,
  onTriage,
  onGate,
  scope = null,
  scopeLabel = null,
  onlyActive = false,
  onOnlyActive = () => undefined,
  story = NO_STORY,
}: {
  owner: StyleOwner;
  lang: string;
  /** The labels of every episode the catalog lists for a series (the Timeline's axis). */
  story?: readonly string[];
  view?: DraftView;
  /** Suggestions waiting in Triage: told on the bar while the draft is dirty (series only). */
  pending?: number;
  onTriage?: () => void;
  onGate?: (gate: GlossaryGate | null) => void;
  /** What the Scope X-ray says of the episode chosen (series only), to show what is kept out of its prompt. */
  scope?: GlossaryScope | null;
  scopeLabel?: string | null;
  onlyActive?: boolean;
  onOnlyActive?: (on: boolean) => void;
}) {
  const glossary = useGlossary(owner, lang);
  const style = useOwnerStyle(owner, lang);
  // A query without a language is disabled and stays pending for good: say so instead of spinning.
  if (lang === "") return <Alert color="blue">There is no target language to work in: add one in Settings, Translation, then come back.</Alert>;
  if (glossary.isPending || style.isPending) return <Loader size="sm" aria-label="Loading glossary" />;
  if (glossary.isError) return <Alert color="red">{glossary.error.message}</Alert>;
  if (style.isError) return <Alert color="red">{style.error.message}</Alert>;
  // One Editor for the whole visit: when the worker's glossary changes it is merged under the draft, not mounted again over it.
  return (
    <Editor
      key={`${owner.kind}:${owner.id}:${lang}`}
      owner={owner}
      lang={lang}
      answer={glossary.data}
      serverCards={style.data.cards}
      effective={style.data.effective}
      view={view}
      pending={pending}
      onTriage={onTriage}
      onGate={onGate}
      scope={scope}
      scopeLabel={scopeLabel}
      onlyActive={onlyActive}
      onOnlyActive={onOnlyActive}
      story={story}
    />
  );
}
