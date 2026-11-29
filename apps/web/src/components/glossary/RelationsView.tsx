import { Button, Group, SegmentedControl, Stack, Text, TextInput, Title } from "@mantine/core";
import { useMediaQuery } from "@mantine/hooks";
import { IconPlus } from "@tabler/icons-react";
import { useMemo, useState } from "react";
import { focusChoices, newPair, pairsOf } from "../../lib/relations";
import { isOutside, scopeOfRule } from "../../lib/scope";
import { MatrixGrid } from "./MatrixGrid";
import { PairEditor } from "./PairEditor";
import { Dimmed, type WorkspaceView } from "./rows";

/**
 * The Relations view (UX §6.8, P20-GLOSSARY-WORKSPACE §4.2): pick one character and see every pair of theirs, both directions side by
 * side, with the usual forms one tap away and Auto-mirror to suggest the way back. It edits the same forms of address the List does, in
 * the same draft. From 1024 px a second switch shows the Matrix Grid of the main cast instead of the cards (P20c).
 */
export function RelationsView({ ws }: { ws: WorkspaceView }) {
  const rules = useMemo(() => ws.doc.address_rules ?? [], [ws.doc.address_rules]);
  const known = ws.scope?.scope_known ? ws.scope : null;
  const choices = useMemo(() => focusChoices(ws.doc, known ? known.cast.map((member) => member.name) : []), [ws.doc, known]);
  const [picked, setPicked] = useState<string | null>(null);
  const [partner, setPartner] = useState("");
  const [layout, setLayout] = useState<"cards" | "matrix">("cards");
  const wide = useMediaQuery("(min-width: 1024px)") ?? false;

  const focus = choices.find((choice) => choice.name === picked)?.name ?? choices[0]?.name ?? null;
  const pairs = focus === null ? [] : pairsOf(ws.doc, focus);

  if (choices.length === 0) {
    return (
      <Stack gap="sm" align="flex-start">
        <Text c="dimmed">No characters and no forms of address yet. Add a character in the List, then say how they address each other here.</Text>
      </Stack>
    );
  }

  const matrix = wide && layout === "matrix";

  return (
    <Stack gap="lg">
      {wide && (
        <SegmentedControl
          aria-label="Relations layout"
          value={layout}
          onChange={(value) => setLayout(value as "cards" | "matrix")}
          data={[
            { value: "cards", label: "Cards" },
            { value: "matrix", label: "Matrix Grid" },
          ]}
        />
      )}
      {matrix && <MatrixGrid ws={ws} choices={choices} />}
      {!matrix && (
        <>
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
                    <PairEditor ws={ws} focus={focus} pair={pair} />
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
        </>
      )}
    </Stack>
  );
}
