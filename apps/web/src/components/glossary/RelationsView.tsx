import { Alert, Button, Card, Group, Stack, Text, TextInput, Title } from "@mantine/core";
import { IconArrowsExchange, IconPlus } from "@tabler/icons-react";
import { useMemo, useState } from "react";
import { positionProblem, removeAt } from "../../lib/glossary";
import { entryIds } from "../../lib/glossaryMerge";
import { focusChoices, mirror, newPair, pairsOf, PRESETS, withForm, type Pair } from "../../lib/relations";
import { isOutside, scopeOfRule } from "../../lib/scope";
import { Dimmed, RowBadge, type WorkspaceView } from "./rows";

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
 * The Relations view (UX §6.8, P20-GLOSSARY-WORKSPACE §4.2): pick one character and see every pair of theirs, both directions side by
 * side, with the usual forms one tap away and Auto-mirror to suggest the way back. It edits the same forms of address the List does, in
 * the same draft.
 */
export function RelationsView({ ws }: { ws: WorkspaceView }) {
  const rules = useMemo(() => ws.doc.address_rules ?? [], [ws.doc.address_rules]);
  const known = ws.scope?.scope_known ? ws.scope : null;
  const choices = useMemo(() => focusChoices(ws.doc, known ? known.cast.map((member) => member.name) : []), [ws.doc, known]);
  const [picked, setPicked] = useState<string | null>(null);
  const [partner, setPartner] = useState("");
  // The rules (by position) whose other direction Auto-mirror filled and the admin has not touched since.
  const [suggested, setSuggested] = useState<ReadonlySet<number>>(new Set());
  const ids = entryIds("address_rules", rules);

  const focus = choices.find((choice) => choice.name === picked)?.name ?? choices[0]?.name ?? null;
  const pairs = focus === null ? [] : pairsOf(ws.doc, focus);
  const edit = (index: number, rule: (typeof rules)[number]) => ws.setDoc({ ...ws.doc, address_rules: rules.map((item, i) => (i === index ? rule : item)) });

  if (choices.length === 0) {
    return (
      <Stack gap="sm" align="flex-start">
        <Text c="dimmed">No characters and no forms of address yet. Add a character in the List, then say how they address each other here.</Text>
      </Stack>
    );
  }

  return (
    <Stack gap="lg">
      <Stack gap="xs" component="section" aria-label="Focus character">
        <Text size="sm" fw={500}>
          Focus character{ws.scope?.scope_known && ws.scopeLabel ? ` (cast of ${ws.scopeLabel} first)` : ""}
        </Text>
        <Group gap="xs" wrap="wrap">
          {choices.map((choice) => (
            <Button
              key={choice.name}
              variant={choice.name === focus ? "filled" : "default"}
              mih={44}
              aria-pressed={choice.name === focus}
              onClick={() => {
                setPicked(choice.name);
                setPartner("");
              }}
            >
              {`${choice.name} · ${choice.pairs}${choice.warning ? " ⚠" : ""}`}
            </Button>
          ))}
        </Group>
      </Stack>

      {focus !== null && (
        <Stack gap="sm">
          <Title order={4}>{`${focus}'s relationships${ws.scopeLabel ? ` in ${ws.scopeLabel}` : ""}`}</Title>
          {pairs.length === 0 && <Text c="dimmed">{`${focus} has no forms of address yet. Add a partner below.`}</Text>}
          {pairs
            .filter((pair) => !(ws.onlyActive && isOutside(scopeOfRule(ws.scope, pair.rule))))
            .map((pair) => (
              <Dimmed key={pair.index} outside={isOutside(scopeOfRule(ws.scope, pair.rule))} label={ws.scopeLabel}>
                <PairCard
                  focus={focus}
                  pair={pair}
                  window={ws.window}
                  suggested={suggested.has(pair.index) && (pair.rule[pair.other] ?? "").trim() !== ""}
                  mark={ws.mark(ids[pair.index])}
                  onForm={(field, value) => {
                    setSuggested((before) => {
                      if (field !== pair.other || !before.has(pair.index)) return before;
                      const next = new Set(before);
                      next.delete(pair.index);
                      return next;
                    });
                    edit(pair.index, withForm(pair.rule, field, value));
                  }}
                  onMirror={() => {
                    const guess = mirror(pair.rule[pair.self]);
                    if (guess === null || (pair.rule[pair.other] ?? "").trim() !== "") return; // never over what is there
                    setSuggested((before) => new Set(before).add(pair.index));
                    edit(pair.index, withForm(pair.rule, pair.other, guess));
                  }}
                  onDelete={() => {
                    setSuggested(new Set());
                    ws.setDoc({ ...ws.doc, address_rules: removeAt(rules, pair.index) });
                  }}
                />
              </Dimmed>
            ))}
          <Group align="flex-end" gap="xs" wrap="wrap">
            <TextInput label="Add partner" placeholder="Name" value={partner} onChange={(event) => setPartner(event.currentTarget.value)} style={{ flex: "1 1 12rem" }} />
            <Button
              variant="light"
              mih={44}
              leftSection={<IconPlus size={16} />}
              disabled={partner.trim() === "" || partner.trim().toLowerCase() === focus.toLowerCase()}
              onClick={() => {
                ws.setDoc({ ...ws.doc, address_rules: [...rules, newPair(focus, partner)] });
                setPartner("");
              }}
            >
              Add partner
            </Button>
          </Group>
        </Stack>
      )}
    </Stack>
  );
}
