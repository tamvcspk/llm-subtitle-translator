import { Badge, Button, Card, Group, SimpleGrid, Stack, Text } from "@mantine/core";
import { useEffect, useState } from "react";
import type { Suggestion } from "../../api/types";
import { describe, deckOrder, KIND_LABEL, SOURCE_LABEL } from "../../lib/suggestions";
import { SearchSuggestions } from "./SearchSuggestions";
import { Evidence } from "./SuggestionCard";

/** Keys are ignored while the admin types, so `A`, `E`, `R`, `Z` and Space stay plain text in a box. */
const TYPING = "input, textarea, select, [contenteditable='true']";

/** Controls that own Space themselves (press to activate), so the Skip shortcut stays off them. */
const CONTROL = "button, a, [role='button'], summary";

const THUMB ={ minHeight: 48 } as const;

export interface DeckProps {
  /** Pending suggestions of the series whose Triage view shows the deck (the Review page keeps its Pending list). */
  items: readonly Suggestion[];
  working: ReadonlySet<number>;
  /** False while a sheet is open, so the keys do not act behind it. */
  active: boolean;
  /** The last accept that Undo can still take back, for `Z`. */
  lastUndo: Suggestion | null;
  /** The worker's pending count per series (the summary), which is what "Accept all" will check; falls back to the loaded cards. */
  pendingBySeries?: ReadonlyMap<number, number>;
  onAccept: (suggestion: Suggestion) => void;
  onEdit: (suggestion: Suggestion) => void;
  onReject: (suggestion: Suggestion) => void;
  onUndo: (suggestion: Suggestion) => void;
  onAcceptAll: (suggestion: Suggestion, count: number) => void;
}

/**
 * Flashcard Deck of Triage (P20b, UX 6.8 and the P20 design §4.4): one card at a time in the order
 * Characters → Form of address → Term, four thumb buttons of at least 48 px, and the keys A/E/R/Space/Z.
 * Skip moves a card to the end of this visit only; it is not a decision and calls nothing on the server.
 */
export function Deck({ items, working, active, lastUndo, pendingBySeries, onAccept, onEdit, onReject, onUndo, onAcceptAll }: DeckProps) {
  const [skipped, setSkipped] = useState<ReadonlySet<number>>(new Set());
  const ordered = deckOrder(items);
  const live = ordered.filter((s) => !skipped.has(s.id));
  const current = live[0] ?? null;
  const skippedLeft = ordered.length - live.length;
  const busy = current ? working.has(current.id) : false;

  useEffect(() => {
    // Z must still work on the empty deck right after the last card was accepted, so the keys stay on while Undo is possible.
    if (!active || (!current && !lastUndo)) return;
    const onKey = (event: KeyboardEvent) => {
      // One press is one decision: a held key must not walk through the whole deck.
      if (event.repeat) return;
      if (event.metaKey || event.ctrlKey || event.altKey) return;
      if (event.target instanceof Element && event.target.closest(TYPING)) return;
      const key = event.key.toLowerCase();
      if (key === " " && current && !busy) {
        // On a focused button or link Space activates that control; it is not the Skip shortcut.
        if (event.target instanceof Element && event.target.closest(CONTROL)) return;
        event.preventDefault();
        setSkipped((previous) => new Set(previous).add(current.id));
      } else if (key === "a" && current && !busy) {
        event.preventDefault();
        onAccept(current);
      } else if (key === "e" && current && !busy) {
        event.preventDefault();
        onEdit(current);
      } else if (key === "r" && current && !busy) {
        event.preventDefault();
        onReject(current);
      } else if (key === "z" && lastUndo) {
        event.preventDefault();
        onUndo(lastUndo);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [active, current, busy, lastUndo, onAccept, onEdit, onReject, onUndo]);

  if (!current) {
    return (
      <Stack gap="sm">
        <Text c="dimmed">{skippedLeft > 0 ? `Only ${skippedLeft} skipped card${skippedLeft === 1 ? " is" : "s are"} left.` : "Nothing is waiting for review."}</Text>
        {(skippedLeft > 0 || lastUndo) && (
          <Group>
            {skippedLeft > 0 && (
              <Button variant="default" style={THUMB} onClick={() => setSkipped(new Set())}>
                Show skipped ({skippedLeft})
              </Button>
            )}
            {lastUndo && (
              <Button variant="subtle" style={THUMB} onClick={() => onUndo(lastUndo)}>
                ↶ Undo last (Z)
              </Button>
            )}
          </Group>
        )}
      </Stack>
    );
  }

  const { title, details } = describe(current);
  const seriesCount = pendingBySeries?.get(current.series_id) ?? ordered.filter((s) => s.series_id === current.series_id).length;

  return (
    <Stack gap="md">
      <Group justify="space-between" wrap="wrap" gap="xs">
        <Text size="sm" c="dimmed">
          Queue: Characters → Form of address → Terms · {ordered.length} waiting{skippedLeft > 0 ? ` · ${skippedLeft} skipped` : ""}
        </Text>
        <Button variant="light" style={{ minHeight: 44 }} onClick={() => onAcceptAll(current, seriesCount)} aria-label={`Accept all in ${current.series}`}>
          Accept all ({seriesCount})
        </Button>
      </Group>

      <Card withBorder padding="lg" radius="md" component="section" aria-label={`${KIND_LABEL[current.kind]}: ${title}`}>
        <Stack gap="sm">
          <Group gap="xs" wrap="wrap">
            <Badge variant="light">{KIND_LABEL[current.kind]}</Badge>
            <Badge variant="outline" color="gray">
              {SOURCE_LABEL[current.source]}
            </Badge>
            <Badge variant="outline" color="gray">
              {current.lang}
            </Badge>
          </Group>
          <Text fw={700} size="xl" ta="center" style={{ overflowWrap: "anywhere" }}>
            {title}
          </Text>
          {details.map((detail) => (
            <Text size="sm" c="dimmed" key={detail} ta="center">
              {detail}
            </Text>
          ))}
          <Evidence suggestion={current} />
          <SearchSuggestions id={current.search_display_id} />
          {busy && (
            <Text size="sm" c="dimmed" role="status">
              Applying…
            </Text>
          )}
        </Stack>
      </Card>

      <SimpleGrid cols={{ base: 2, sm: 4 }} spacing="sm">
        <Button color="red" variant="default" style={THUMB} disabled={busy} onClick={() => onReject(current)} aria-label={`Reject ${title}`}>
          ✕ Reject (R)
        </Button>
        <Button variant="light" style={THUMB} disabled={busy} onClick={() => onEdit(current)} aria-label={`Edit ${title}`}>
          ✎ Edit (E)
        </Button>
        <Button variant="default" style={THUMB} disabled={busy} onClick={() => setSkipped((previous) => new Set(previous).add(current.id))} aria-label={`Skip ${title}`}>
          → Skip (Space)
        </Button>
        <Button style={THUMB} loading={busy} onClick={() => onAccept(current)} aria-label={`Accept ${title}`}>
          ✓ Accept (A)
        </Button>
      </SimpleGrid>

      <Group justify="space-between" wrap="wrap" gap="xs">
        <Button variant="subtle" style={{ minHeight: 44 }} disabled={!lastUndo} onClick={() => lastUndo && onUndo(lastUndo)}>
          ↶ Undo last (Z)
        </Button>
        <Text size="xs" c="dimmed">
          A accept · E edit · R reject · Space skip · Z undo
        </Text>
      </Group>
    </Stack>
  );
}
