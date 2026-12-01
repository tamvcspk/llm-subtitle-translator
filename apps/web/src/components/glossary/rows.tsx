import { Alert, Badge, Button, Card, Checkbox, Group, Stack, Text, TextInput } from "@mantine/core";
import type { ReactNode } from "react";
import type { CharacterCard, GlossaryAddress, GlossaryDoc, GlossaryScope, GlossaryTerm, Style } from "../../api/types";
import { isGenericAddress } from "../../lib/address";
import { positionProblem } from "../../lib/glossary";

/** What a row says about itself next to the glossary it was made on (UX §6.8.5, §6.8.6): clashing, taken from the worker, or the draft's own. */
export type Mark = "conflict" | "updated" | "new" | "edited";

/**
 * What a view of the workspace works on: the draft (the glossary and the cards), how to change it, and what the page knows about each
 * row (its mark, and whether the episode the Scope names keeps it out of the prompt). The views draw; the draft lives in `OwnerGlossary`.
 */
export interface WorkspaceView {
  movie: boolean;
  /** A movie has one subtitle: a window in story order means nothing there. */
  window: boolean;
  doc: GlossaryDoc;
  cards: CharacterCard[];
  setDoc: (doc: GlossaryDoc) => void;
  setCards: (cards: CharacterCard[]) => void;
  /** The style in force, which the Voice form shows its axes against. */
  effective: Style;
  /** What the Scope X-ray says of the episode chosen, or `null` (the whole series, or not read yet). */
  scope: GlossaryScope | null;
  scopeLabel: string | null;
  onlyActive: boolean;
  setOnlyActive: (on: boolean) => void;
  /** The stored id of the series (`null` for a movie), which the Timeline reads its pins by. */
  seriesId: number | null;
  /** The labels (`S02E04`) of every episode the catalog lists for the series: the axis of the Timeline. Empty for a movie. */
  story: readonly string[];
  /** The mark of a row by the ids (`section:key`) its entries have; the strongest one wins. */
  mark: (...ids: Array<string | null | undefined>) => Mark | null;
}

const COLOR: Record<Mark, string> = { conflict: "red", updated: "blue", new: "teal", edited: "yellow" };
const TEXT: Record<Mark, string> = { conflict: "Conflict", updated: "Updated", new: "New", edited: "Edited" };

export function RowBadge({ mark }: { mark: Mark | null }) {
  if (mark === null) return null;
  return (
    <Badge variant="light" color={COLOR[mark]} size="sm" style={{ alignSelf: "flex-start" }}>
      {TEXT[mark]}
    </Badge>
  );
}

/** A row the episode chosen in Scope keeps out of the prompt is shown fainter and says so. */
export function Dimmed({ outside, label, children }: { outside: boolean; label: string | null; children: ReactNode }) {
  if (!outside) return <>{children}</>;
  return (
    <Stack gap={4} style={{ opacity: 0.6 }} data-outside="true">
      <Text size="xs" c="dimmed">{`Outside ${label ?? "this episode"}: not in its prompt`}</Text>
      {children}
    </Stack>
  );
}

export function TermCard({
  index,
  term,
  window,
  mark,
  onChange,
  onDelete,
}: {
  index: number;
  term: GlossaryTerm;
  window: boolean;
  mark: Mark | null;
  onChange: (patch: Partial<GlossaryTerm>) => void;
  onDelete: () => void;
}) {
  return (
    <Card withBorder padding="md" radius="md" component="section" aria-label={`Term ${index + 1}`} data-mark={mark ?? undefined}>
      <Stack gap="sm">
        <RowBadge mark={mark} />
        <Group grow align="flex-start" wrap="wrap">
          <TextInput label="Source" value={term.source} onChange={(event) => onChange({ source: event.currentTarget.value })} style={{ flex: "1 1 14rem" }} />
          <TextInput label="Target" value={term.target} onChange={(event) => onChange({ target: event.currentTarget.value })} style={{ flex: "1 1 14rem" }} />
        </Group>
        {term.aliases && term.aliases.length > 0 && (
          <Text size="sm" c="dimmed">
            Also matches: {term.aliases.join(", ")}
          </Text>
        )}
        <Checkbox
          label="Locked"
          description="The subtitle must contain the target wherever the source appears."
          checked={term.locked ?? false}
          onChange={(event) => onChange({ locked: event.currentTarget.checked })}
        />
        <TextInput label="Note" value={term.note ?? ""} onChange={(event) => onChange({ note: event.currentTarget.value })} />
        {window && (
          <Group grow align="flex-start" wrap="wrap">
            <TextInput
              label="From episode"
              placeholder="S01E01"
              value={term.from ?? ""}
              error={positionProblem(term.from)}
              onChange={(event) => onChange({ from: event.currentTarget.value })}
              style={{ flex: "1 1 10rem" }}
            />
            <TextInput
              label="Until"
              placeholder="S02E01"
              value={term.until ?? ""}
              error={positionProblem(term.until)}
              onChange={(event) => onChange({ until: event.currentTarget.value })}
              style={{ flex: "1 1 10rem" }}
            />
          </Group>
        )}
        <Group justify="flex-end">
          <Button variant="subtle" color="red" onClick={onDelete} aria-label={`Delete term ${index + 1}`}>
            Delete
          </Button>
        </Group>
      </Stack>
    </Card>
  );
}

export function AddressCard({
  index,
  rule,
  via,
  merges,
  window,
  mark,
  onChange,
  onDelete,
}: {
  index: number;
  rule: GlossaryAddress;
  /** The names of this rule that are aliases of a character. */
  via: string[];
  /** Clean up duplicates would fold this rule into another (R19-7): the note says so only then. */
  merges: boolean;
  window: boolean;
  mark: Mark | null;
  onChange: (patch: Partial<GlossaryAddress>) => void;
  onDelete: () => void;
}) {
  // A rule an older glossary holds for "Mom" or "Dad" is shown and kept: the admin decides what it was (D-02), nothing is deleted for them.
  const generic = [rule.a, rule.b].filter((name) => isGenericAddress(name));
  return (
    <Card withBorder padding="md" radius="md" component="section" aria-label={`Form of address ${index + 1}`} data-mark={mark ?? undefined}>
      <Stack gap="sm">
        <RowBadge mark={mark} />
        {generic.length > 0 && (
          <Alert color="orange" role="note">
            {`"${generic[0]}" is a generic form of address, not a character. Replace it with a proper name (for example the one who is called that here) or delete this rule.`}
          </Alert>
        )}
        {via.length > 0 && (
          <Text size="sm" c="dimmed">
            {`Written via alias: ${via.join(", ")}${merges ? " (merges on Clean up duplicates)" : ""}`}
          </Text>
        )}
        <Group grow align="flex-start" wrap="wrap">
          <TextInput label="Person A" value={rule.a} onChange={(event) => onChange({ a: event.currentTarget.value })} style={{ flex: "1 1 12rem" }} />
          <TextInput label="Person B" value={rule.b} onChange={(event) => onChange({ b: event.currentTarget.value })} style={{ flex: "1 1 12rem" }} />
        </Group>
        <Group grow align="flex-start" wrap="wrap">
          <TextInput
            label="A calls B"
            description="self–other, for example chị–em"
            value={rule.a_to_b ?? ""}
            onChange={(event) => onChange({ a_to_b: event.currentTarget.value })}
            style={{ flex: "1 1 12rem" }}
          />
          <TextInput
            label="B calls A"
            description="self–other"
            value={rule.b_to_a ?? ""}
            onChange={(event) => onChange({ b_to_a: event.currentTarget.value })}
            style={{ flex: "1 1 12rem" }}
          />
        </Group>
        {window && (
          <Group grow align="flex-start" wrap="wrap">
            <TextInput
              label="From"
              description="An episode or a time in it"
              placeholder="S01E01"
              value={rule.from ?? ""}
              error={positionProblem(rule.from)}
              onChange={(event) => onChange({ from: event.currentTarget.value })}
              style={{ flex: "1 1 12rem" }}
            />
            <TextInput
              label="Until"
              placeholder="S02E01"
              value={rule.until ?? ""}
              error={positionProblem(rule.until)}
              onChange={(event) => onChange({ until: event.currentTarget.value })}
              style={{ flex: "1 1 12rem" }}
            />
          </Group>
        )}
        <Group justify="flex-end">
          <Button variant="subtle" color="red" onClick={onDelete} aria-label={`Delete form of address ${index + 1}`}>
            Delete
          </Button>
        </Group>
      </Stack>
    </Card>
  );
}
