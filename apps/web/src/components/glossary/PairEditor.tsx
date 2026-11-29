import { Alert, Button, Card, Group, Stack, Text, TextInput } from "@mantine/core";
import { IconArrowsExchange } from "@tabler/icons-react";
import { useState } from "react";
import { positionProblem, removeAt } from "../../lib/glossary";
import { entryIds } from "../../lib/glossaryMerge";
import { mirror, PRESETS, withForm, type Pair } from "../../lib/relations";
import { RowBadge, type WorkspaceView } from "./rows";

/** One pair of the focus character, with the two directions written `self–other` from the speaker's side (UX §4.2). */
function PairCard({
  focus,
  pair,
  window,
  suggested,
  mark,
  onForm,
  onMirror,
  onDelete,
}: {
  focus: string;
  pair: Pair;
  window: boolean;
  /** The other direction was filled by Auto-mirror and has not been looked at yet. */
  suggested: boolean;
  mark: ReturnType<WorkspaceView["mark"]>;
  onForm: (field: "a_to_b" | "b_to_a", value: string) => void;
  onMirror: () => void;
  onDelete: () => void;
}) {
  const { rule, partner, self, other } = pair;
  const mine = rule[self] ?? "";
  const theirs = rule[other] ?? "";
  const guess = theirs.trim() === "" ? mirror(mine) : null;
  const windowText = rule.from || rule.until ? [rule.from ? `from ${rule.from}` : "", rule.until ? `until ${rule.until}` : ""].filter(Boolean).join(" ") : "Whole series";
  return (
    <Card withBorder padding="md" radius="md" component="section" aria-label={`Relation: ${focus} ⇄ ${partner}`} data-mark={mark ?? undefined}>
      <Stack gap="sm">
        <Group justify="space-between" wrap="wrap" gap="xs">
          <Text fw={600}>{`${focus} ⇄ ${partner}`}</Text>
          <RowBadge mark={mark} />
        </Group>
        {pair.generic && (
          <Alert color="orange" role="note">
            {`"${partner}" is a generic form of address, not a character. Replace it with a proper name (for example the one who is called that here) or delete this rule.`}
          </Alert>
        )}
        <TextInput
          label={`${focus} calls ${partner}`}
          description="self–other, for example con–mẹ"
          value={mine}
          onChange={(event) => onForm(self, event.currentTarget.value)}
        />
        <Group gap="xs" wrap="wrap" aria-label="Presets">
          {PRESETS.map((preset) => (
            <Button key={preset} variant={mine === preset ? "filled" : "light"} size="compact-md" mih={36} onClick={() => onForm(self, preset)} aria-label={`${preset} for ${focus} calls ${partner}`}>
              {preset}
            </Button>
          ))}
        </Group>
        <TextInput
          label={`${partner} calls ${focus}`}
          description={suggested ? "Suggested by Auto-mirror: check it. The other way round is not always the same (ta–cậu is not answered by cậu–ta)." : "self–other"}
          value={theirs}
          onChange={(event) => onForm(other, event.currentTarget.value)}
        />
        <Group justify="space-between" wrap="wrap" gap="xs">
          <Text size="sm" c="dimmed">{`Window: ${windowText}`}</Text>
          <Group gap="xs">
            {guess !== null && (
              <Button variant="light" mih={44} leftSection={<IconArrowsExchange size={16} />} onClick={onMirror} aria-label={`Auto-mirror ${focus} ⇄ ${partner}`}>
                Auto-mirror
              </Button>
            )}
            <Button variant="subtle" color="red" mih={44} onClick={onDelete} aria-label={`Delete ${focus} ⇄ ${partner}`}>
              Delete
            </Button>
          </Group>
        </Group>
        {window && (rule.from || rule.until) && (positionProblem(rule.from) || positionProblem(rule.until)) && (
          <Text size="sm" c="red">
            {positionProblem(rule.from) ?? positionProblem(rule.until)}
          </Text>
        )}
      </Stack>
    </Card>
  );
}

/**
 * One pair of the focus character with its edits in the draft: the forms, the presets and Auto-mirror (which only suggests, once, into
 * an empty box) and Delete. The Relations view lists these, and the Matrix Grid opens them in a sheet.
 */
export function PairEditor({ ws, focus, pair, onDeleted }: { ws: WorkspaceView; focus: string; pair: Pair; onDeleted?: () => void }) {
  const rules = ws.doc.address_rules ?? [];
  // Auto-mirror filled the other direction and the admin has not touched it since.
  const [suggested, setSuggested] = useState(false);
  const edit = (rule: (typeof rules)[number]) => ws.setDoc({ ...ws.doc, address_rules: rules.map((item, i) => (i === pair.index ? rule : item)) });
  const mark = ws.mark(entryIds("address_rules", rules)[pair.index]);
  return (
    <PairCard
      focus={focus}
      pair={pair}
      window={ws.window}
      suggested={suggested && (pair.rule[pair.other] ?? "").trim() !== ""}
      mark={mark}
      onForm={(field, value) => {
        if (field === pair.other) setSuggested(false);
        edit(withForm(pair.rule, field, value));
      }}
      onMirror={() => {
        const guess = mirror(pair.rule[pair.self]);
        if (guess === null || (pair.rule[pair.other] ?? "").trim() !== "") return; // never over what is there
        setSuggested(true);
        edit(withForm(pair.rule, pair.other, guess));
      }}
      onDelete={() => {
        ws.setDoc({ ...ws.doc, address_rules: removeAt(rules, pair.index) });
        onDeleted?.();
      }}
    />
  );
}
