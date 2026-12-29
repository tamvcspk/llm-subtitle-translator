import { Alert, Badge, Button, Card, Container, Grid, Group, NativeSelect, Paper, SegmentedControl, Stack, Text, Textarea, TextInput, UnstyledButton } from "@mantine/core";
import { useDebouncedValue, useElementSize } from "@mantine/hooks";
import { IconLock, IconSearch } from "@tabler/icons-react";
import { useEffect, useState } from "react";
import { useBlocker, useOutletContext } from "react-router";
import { useCorrections, useCues, useRemoveCorrection, useSaveCues, useWatch, useWatchCues } from "../../api/queries";
import { ApiError } from "../../api/client";
import { apiGet } from "../../api/route";
import type { CueRow } from "../../api/types";
import { ConfirmSheet } from "../../components/ConfirmSheet";
import { NO_EDITS, changedNumbers, editOf, emptyLine, rebase, sameDraft, timesOf, withChange, type CueChange, type CueDraft } from "../../lib/cueEdits";
import { useDraft } from "../../lib/draft";
import { useKeyboardInset } from "../../lib/keyboard";
import { formatMs, minuteOptions } from "../../lib/unit";
import { episodeCode } from "../../lib/episodes";
import type { UnitContext } from "../Unit";
import { FixTools, type Times } from "./FixTools";

const PAGE = 50;
const ALL_CUES = 5000; // the worker's largest page: every line, to lay a refused save over the file as it is now

/** The composer of the line being edited: it sits on the keyboard, source above, translation below. */
function Composer({
  unitId,
  lang,
  row,
  text,
  times,
  unsaved,
  rule,
  onType,
  onTimes,
  onPrev,
  onNext,
  onDone,
}: {
  unitId: number;
  lang: string;
  row: CueRow;
  text: string;
  times: Times;
  unsaved: boolean;
  rule: { code: string } | null;
  onType: (text: string) => void;
  onTimes: (times: Times) => void;
  onPrev?: () => void;
  onNext?: () => void;
  onDone: () => void;
}) {
  const corrections = useCorrections(unitId, lang);
  const unlock = useRemoveCorrection(unitId);
  const lock = corrections.data?.items.find((item) => item.kind === "cue_edit" && Number(item.payload.cue) === row.n);
  return (
    <Stack gap="xs" role="group" aria-label={`Editing cue ${row.n}`}>
      <Group justify="space-between" wrap="nowrap">
        <Text size="sm" c="dimmed">
          Cue #{row.n} · {formatMs(times.start)} → {formatMs(times.end)}
        </Text>
        {row.locked && (
          <Button variant="default" size="sm" disabled={!lock || unlock.isSuccess} loading={unlock.isPending} onClick={() => lock && unlock.mutate(lock.id)}>
            Unlock
          </Button>
        )}
      </Group>
      {/* Side by side on a wide screen: stacked, a landscape iPad has no room left for the list. */}
      <Grid gap="sm">
        <Grid.Col span={{ base: 12, md: 6 }}>
          <Stack gap="xs">
          <Text style={{ whiteSpace: "pre-wrap", maxHeight: "6rem", overflowY: "auto" }}>{row.source}</Text>
          {/* Keyed by cue: moving to another line focuses it again, so the keyboard stays up. */}
          <Textarea key={row.n} aria-label="Target" autoFocus autosize minRows={2} maxRows={4} size="md" value={text} onChange={(event) => onType(event.currentTarget.value)} />
          {unlock.isError && <Alert color="red">{unlock.error.message}</Alert>}
          </Stack>
        </Grid.Col>
        <Grid.Col span={{ base: 12, md: 6 }} style={{ maxHeight: "50vh", overflowY: "auto" }}>
          <FixTools unitId={unitId} lang={lang} row={row} text={text} times={times} onTimes={onTimes} unsaved={unsaved} rule={row.locked || text !== (row.target ?? "") ? rule : null} />
        </Grid.Col>
      </Grid>
      <Group justify="space-between" wrap="nowrap">
        <Group gap="xs" wrap="nowrap">
          <Button variant="default" disabled={!onPrev} onClick={onPrev}>
            Prev
          </Button>
          <Button variant="default" disabled={!onNext} onClick={onNext}>
            Next
          </Button>
        </Group>
        <Button variant="light" onClick={onDone}>
          Done
        </Button>
      </Group>
    </Stack>
  );
}

/**
 * Subtitles tab (wireframe 3a, UX 6.10): source and target side by side. `Edit` turns the list into one editor: any number
 * of lines, one Save that makes one version. The page starts again when the target language changes: an offset, a search
 * or a jump of one language says nothing about another's cues.
 */
export function Subtitles() {
  const { unit, target } = useOutletContext<UnitContext>();
  return <SubtitlesOf key={target?.lang ?? ""} unit={unit} target={target} />;
}

function SubtitlesOf({ unit, target }: UnitContext) {
  const lang = target?.lang ?? "";
  const [text, setText] = useState("");
  const [q] = useDebouncedValue(text, 300);
  const [at, setAt] = useState("");
  const [offset, setOffset] = useState(0);
  const [warnings, setWarnings] = useState<string[]>([]);

  const { draft, set, reset } = useDraft<CueDraft>(`cues:${unit.id}:${lang}`, NO_EDITS, sameDraft);
  const changed = changedNumbers(draft);
  const [wanted, setEditMode] = useState(false);
  const [selected, setSelected] = useState<CueRow | null>(null);
  const [filter, setFilter] = useState<"all" | "flagged" | "edited">("all");
  const [undo, setUndo] = useState<Array<{ n: number; change: CueChange | undefined }>>([]);
  const [arrive, setArrive] = useState<"first" | "last" | null>(null);
  const [discarding, setDiscarding] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [saved, setSaved] = useState<string | null>(null);
  const [conflict, setConflict] = useState(false);
  const save = useSaveCues(unit.id);
  const inset = useKeyboardInset();
  const { ref: dockRef, height: dockHeight } = useElementSize();
  /** The line the last undo step belongs to: typing on in it is the same step. */
  const [touched, setTouched] = useState<number | null>(null);

  const cues = useCues(unit.id, { lang, q, offset, at, limit: PAGE }, lang !== "");
  const page = cues.data;
  const rows = page?.rows ?? [];
  // A search or a jump starts from its own answer: `offset` follows what the worker says, `at` is used once.
  const shown = rows.slice(0, PAGE);
  const from = page ? page.offset + 1 : 0;
  const to = page ? page.offset + shown.length : 0;
  const canEdit = target?.exists === true && page?.has_target === true && page.aligned;
  const editing = canEdit && (wanted || changed.length > 0); // lines not saved yet reopen the editor
  // The flags of the Watch tab, and every line so that the flagged ones can be listed whatever page they are on.
  const watch = useWatch(unit.id, editing ? lang : "");
  const flagged = new Set((watch.data?.flags ?? []).map((item) => item.n));
  const all = useWatchCues(unit.id, editing && filter === "flagged" ? lang : "");
  const narrowed = editing && filter !== "all";
  const visible = !narrowed
    ? shown
    : filter === "edited"
      ? changed.map((n) => draft.edits[n]!.row)
      : (all.data?.rows ?? []).filter((row) => flagged.has(row.n));
  const morePages = !narrowed && page !== undefined;

  const go = (next: number) => {
    setAt("");
    setOffset(Math.max(0, next));
  };

  const select = (row: CueRow | null) => {
    setTouched(null);
    setSelected(row);
  };

  // Prev or Next past the edge of a page: select its first or last line once it has arrived (state adjusted while rendering).
  if (arrive && page && !cues.isPlaceholderData && page.rows.length > 0) {
    setArrive(null);
    select(arrive === "first" ? page.rows[0]! : page.rows[Math.min(page.rows.length, PAGE) - 1]!);
  }

  const selectedN = selected?.n;
  useEffect(() => {
    if (selectedN !== undefined) document.getElementById(`cue-${selectedN}`)?.scrollIntoView?.({ block: "nearest" });
  }, [selectedN]);

  // The line as the list has it now: `selected` is the copy taken when it was tapped, which a Save makes old.
  const fresh = (row: CueRow) => rows.find((other) => other.n === row.n) ?? all.data?.rows.find((other) => other.n === row.n) ?? row;

  // Leaving with lines not saved asks first (the draft stays in this browser tab either way).
  const unsaved = changed.length > 0;
  const leaving = useBlocker(({ currentLocation, nextLocation }) => unsaved && currentLocation.pathname !== nextLocation.pathname);
  useEffect(() => {
    if (!unsaved) return;
    const warn = (event: BeforeUnloadEvent) => event.preventDefault(); // the browser's own question, for a reload or a close
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [unsaved]);

  const index = selected ? visible.findIndex((row) => row.n === selected.n) : -1;
  const step = (by: 1 | -1) => {
    const next = visible[index + by];
    if (next) return () => select(next);
    if (!morePages || index < 0 || arrive) return undefined;
    if (by === 1 && to < page.total) return () => (setArrive("first"), go(page.offset + PAGE));
    if (by === -1 && page.offset > 0) return () => (setArrive("last"), go(page.offset - PAGE));
    return undefined;
  };

  const change = (row: CueRow, patch: Partial<CueChange>) => {
    const before = draft.edits[row.n];
    if (touched !== row.n) {
      setTouched(row.n);
      setUndo((stack) => [...stack, { n: row.n, change: before }]);
    }
    setSaved(null);
    const next = { ...(before ?? { text: row.target ?? "", row }), ...patch };
    set(withChange(draft, row.n, next, page?.target_sha256 ?? ""));
  };

  const undoLast = () => {
    const last = undo[undo.length - 1];
    if (!last) return;
    setTouched(null);
    set(withChange(draft, last.n, last.change, draft.base || (page?.target_sha256 ?? "")));
    setUndo(undo.slice(0, -1));
  };

  const clear = () => {
    reset();
    setUndo([]);
    setConflict(false);
    setFilter("all");
    setTouched(null);
  };

  const submit = () => {
    setSaved(null);
    save.mutate(
      { lang, base: draft.base, edits: changed.map((n) => editOf(n, draft.edits[n]!)) },
      {
        onSuccess: (answer) => {
          setSaved(`${changed.length} ${changed.length === 1 ? "line" : "lines"} saved as version ${answer.version}. ${changed.length === 1 ? "It is" : "They are"} locked.`);
          setWarnings(answer.warnings ?? []);
          clear();
          select(null); // the composer closes: the line it held is the one from before the save
        },
        onError: async (error) => {
          if (!(error instanceof ApiError) || error.status !== 409) return;
          const now = await apiGet("/api/units/{p1}/cues", { path: { p1: unit.id }, query: { lang, offset: 0, limit: ALL_CUES } });
          const next = rebase(draft, now.rows, now.target_sha256);
          set(next);
          if (selected) select(now.rows.find((row) => row.n === selected.n) ?? null);
          setUndo([]);
          setConflict(true);
        },
      },
    );
  };

  if (!target) return <Alert color="yellow">There is no target language to show.</Alert>;

  const empty = emptyLine(draft);
  const textOf = (row: CueRow) => draft.edits[row.n]?.text ?? row.target ?? "";

  return (
    <Stack gap="md">
      <Group align="flex-end" wrap="wrap" gap="sm">
        <TextInput
          style={{ flex: "1 1 14rem" }}
          aria-label="Search text"
          placeholder="Search text…"
          leftSection={<IconSearch size={18} />}
          value={text}
          onChange={(event) => {
            setText(event.currentTarget.value);
            go(0);
          }}
        />
        <NativeSelect
          aria-label="Jump to minute"
          size="md"
          value={at}
          onChange={(event) => {
            setText("");
            setFilter("all");
            setAt(event.currentTarget.value);
          }}
          data={[{ value: "", label: "Jump to…" }, ...minuteOptions(page?.duration_ms ?? 0)]}
          style={{ width: 150 }}
        />
        {canEdit && !editing && <Button onClick={() => setEditMode(true)}>Edit</Button>}
        {editing && changed.length === 0 && (
          <Button
            variant="default"
            onClick={() => {
              setEditMode(false);
              select(null);
              setFilter("all");
            }}
          >
            Stop editing
          </Button>
        )}
      </Group>

      {editing && (
        <SegmentedControl
          aria-label="Lines shown"
          value={filter}
          onChange={(value) => {
            setFilter(value as "all" | "flagged" | "edited");
            select(null);
          }}
          data={[
            { value: "all", label: "All" },
            { value: "flagged", label: `Flagged (${flagged.size})` },
            { value: "edited", label: `Edited (${changed.length})` },
          ]}
        />
      )}
      {saved && (
        <Alert color="teal" withCloseButton onClose={() => setSaved(null)}>
          {saved}
        </Alert>
      )}
      {conflict && (
        <Alert color="yellow" title="The subtitle changed while you were editing" withCloseButton onClose={() => setConflict(false)}>
          Nothing was saved and your lines are still here. Lines that changed underneath show what the file says now. Check them, then Save
          again.
        </Alert>
      )}

      {warnings.length > 0 && (
        <Alert color="yellow" withCloseButton onClose={() => setWarnings([])} title="Saved, with a warning">
          {warnings.map((warning) => (
            <Text key={warning} size="sm">
              {warning}
            </Text>
          ))}
        </Alert>
      )}
      {!canEdit && page && !page.has_target && (
        <Alert color="blue">There is no target subtitle yet, so there is nothing to edit.</Alert>
      )}
      {page && !page.aligned && page.has_target && (
        <Alert color="yellow">
          The target has a different number of cues than the source: lines may not match. Retranslate the episode to edit it.
        </Alert>
      )}
      {cues.isError && <Alert color="red">{cues.error.message}</Alert>}

      {cues.isPending && cues.fetchStatus !== "idle" ? (
        <Text c="dimmed" aria-label="Loading">
          Loading cues…
        </Text>
      ) : page && page.total === 0 ? (
        <Card withBorder padding="md">
          <Text>{q.trim() ? `No cue contains "${q.trim()}".` : "This subtitle has no cues."}</Text>
        </Card>
      ) : (
        <Stack component="ul" gap="xs" m={0} p={0} aria-label="Cues">
          {visible.map((cue) => {
            const change = draft.edits[cue.n];
            const times = timesOf(change, cue);
            const active = editing ? cue.n === selected?.n : cue.n === page?.focus;
            const translation = (
              <Text style={{ whiteSpace: "pre-wrap" }}>
                <Text span c="dimmed">
                  Target{" "}
                </Text>
                {editing ? textOf(cue) : (cue.target ?? "—")}
              </Text>
            );
            return (
              <Card
                key={cue.n}
                id={`cue-${cue.n}`}
                withBorder
                padding="sm"
                radius="md"
                component="li"
                style={{ listStyle: "none", borderColor: active ? "var(--mantine-color-teal-6)" : undefined }}
              >
                <Stack gap={4}>
                  <Group justify="space-between" wrap="nowrap">
                    <Text size="sm" c="dimmed">
                      Cue #{cue.n} · {formatMs(times.start)} → {formatMs(times.end)}
                    </Text>
                    <Group gap="xs" wrap="nowrap">
                      {change && <Badge color="orange">Edited</Badge>}
                      {cue.locked && (
                        <Badge leftSection={<IconLock size={12} />} variant="light">
                          Locked
                        </Badge>
                      )}
                    </Group>
                  </Group>
                  <Text style={{ whiteSpace: "pre-wrap" }}>
                    <Text span c="dimmed">
                      Source{" "}
                    </Text>
                    {cue.source}
                  </Text>
                  {editing ? (
                    <UnstyledButton aria-label={`Edit cue ${cue.n}`} mih={44} onClick={() => select(change?.row ?? cue)}>
                      {translation}
                    </UnstyledButton>
                  ) : (
                    translation
                  )}
                  {change?.moved && (
                    <Text size="sm" c="orange">
                      Changed underneath. In the file now: {change.row.target}
                    </Text>
                  )}
                </Stack>
              </Card>
            );
          })}
        </Stack>
      )}

      {!narrowed && page && page.total > PAGE && (
        <Group justify="space-between">
          <Button variant="default" disabled={page.offset === 0} onClick={() => go(page.offset - PAGE)}>
            Previous
          </Button>
          <Text size="sm" c="dimmed">
            {from}–{to} of {page.total.toLocaleString()}
          </Text>
          <Button variant="default" disabled={to >= page.total} onClick={() => go(page.offset + PAGE)}>
            Next
          </Button>
        </Group>
      )}

      {editing && (
        <>
          {/* Room under the list, so the last line can be scrolled clear of the dock. */}
          <div style={{ height: dockHeight + 32 }} />
          <Paper withBorder shadow="md" radius={0} style={{ position: "fixed", left: 0, right: 0, bottom: inset, zIndex: 150 }}>
            <div ref={dockRef}>
              <Container size="lg" py="xs" style={{ paddingBottom: "max(var(--mantine-spacing-xs), env(safe-area-inset-bottom))" }}>
                <Stack gap="xs">
                  {selected && (
                    <Composer
                      unitId={unit.id}
                      lang={lang}
                      row={fresh(selected)}
                      text={textOf(fresh(selected))}
                      times={timesOf(draft.edits[selected.n], fresh(selected))}
                      unsaved={changed.length > 0}
                      rule={unit.series ? { code: episodeCode(unit.season, unit.episode) } : null}
                      onType={(value) => change(fresh(selected), { text: value })}
                      onTimes={(times) => change(fresh(selected), times)}
                      onPrev={step(-1)}
                      onNext={step(1)}
                      onDone={() => select(null)}
                    />
                  )}
                  {empty !== null && <Text size="sm" c="red">Cue #{empty}: the translation cannot be empty.</Text>}
                  {save.isError && !conflict && <Alert color="red">{save.error.message}</Alert>}
                  <Group justify="space-between" wrap="wrap" gap="xs">
                    <Text fw={600}>
                      {changed.length} {changed.length === 1 ? "change" : "changes"}
                    </Text>
                    <Group gap="xs" wrap="nowrap">
                      <Button variant="default" disabled={undo.length === 0} onClick={undoLast}>
                        Undo
                      </Button>
                      <Button variant="default" disabled={changed.length === 0} onClick={() => setDiscarding(true)}>
                        Discard
                      </Button>
                      <Button disabled={changed.length === 0 || empty !== null} loading={save.isPending} onClick={() => setConfirming(true)}>
                        Save
                      </Button>
                    </Group>
                  </Group>
                </Stack>
              </Container>
            </div>
          </Paper>
        </>
      )}
      <ConfirmSheet
        opened={confirming}
        onClose={() => setConfirming(false)}
        title="Save as a new version?"
        confirm="Save new version"
        cancel="Cancel"
        pending={false}
        error={null}
        onConfirm={() => {
          setConfirming(false);
          submit();
        }}
      >
        {changed.length} {changed.length === 1 ? "line" : "lines"} you changed will be written to the subtitle as a new version and locked. The
        version you have now stays in History.
      </ConfirmSheet>
      <ConfirmSheet
        opened={leaving.state === "blocked"}
        onClose={() => leaving.reset?.()}
        title="Leave without saving?"
        confirm="Leave"
        cancel="Stay"
        pending={false}
        error={null}
        onConfirm={() => leaving.proceed?.()}
      >
        {changed.length} {changed.length === 1 ? "line is" : "lines are"} not saved. The draft stays in this browser tab until you Save or Discard
        it, but the subtitle file is not changed.
      </ConfirmSheet>
      <ConfirmSheet
        opened={discarding}
        onClose={() => setDiscarding(false)}
        title="Discard your changes?"
        confirm="Discard"
        cancel="Keep editing"
        pending={false}
        error={null}
        onConfirm={() => {
          clear();
          select(null);
          setDiscarding(false);
        }}
      >
        {changed.length} {changed.length === 1 ? "line" : "lines"} you changed will be lost. The subtitle file is not touched.
      </ConfirmSheet>
    </Stack>
  );
}
