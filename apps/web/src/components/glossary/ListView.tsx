import { Badge, Button, Checkbox, Group, Stack, Text, TextInput, Title } from "@mantine/core";
import { IconPlus, IconSearch } from "@tabler/icons-react";
import { useMemo, useState } from "react";
import { useSearchParams } from "react-router";
import { people } from "../../lib/characters";
import { dedupeAddressRules, filterAddressGroups, filterTerms, groupAddressRules, patchAt, removeAt } from "../../lib/glossary";
import { entryIds } from "../../lib/glossaryMerge";
import { isOutside, scopeOfRule, scopeOfTerm } from "../../lib/scope";
import { SubTabs } from "../SubTabs";
import { CharactersSection } from "./CharactersSection";
import { AddressCard, Dimmed, TermCard, type WorkspaceView } from "./rows";

export type Section = "characters" | "terms" | "address";
export const SECTIONS: readonly Section[] = ["characters", "terms", "address"];

/**
 * The List view (UX §6.8, P20-GLOSSARY-WORKSPACE §4.1): Characters, Terms and Forms of address of the draft, one section at a time
 * (`?section=`). A row the episode chosen in Scope keeps out of the prompt is shown fainter, and `Only active in …` hides them;
 * a row the worker changed under the draft says `Updated`, one that clashes says `Conflict`, one the draft made says `New` or `Edited`.
 */
export function ListView({ ws }: { ws: WorkspaceView }) {
  const [params, setParams] = useSearchParams();
  const section: Section = SECTIONS.find((value) => value === params.get("section")) ?? "terms";
  const [filter, setFilter] = useState("");

  const terms = useMemo(() => ws.doc.terms ?? [], [ws.doc.terms]);
  const rules = useMemo(() => ws.doc.address_rules ?? [], [ws.doc.address_rules]);
  const termIds = useMemo(() => entryIds("terms", terms), [terms]);
  const ruleIds = useMemo(() => entryIds("address_rules", rules), [rules]);
  const visibleTerms = useMemo(() => filterTerms(terms, filter), [terms, filter]);
  const characters = ws.doc.characters;
  const groupedRules = useMemo(() => groupAddressRules(rules, characters), [rules, characters]);
  const visibleGroups = useMemo(() => filterAddressGroups(groupedRules, filter), [groupedRules, filter]);
  const deduped = useMemo(() => dedupeAddressRules(rules, characters), [rules, characters]);
  const peopleCount = people(ws.doc, ws.cards).length;

  const hide = (outside: boolean) => outside && ws.onlyActive;
  const outsideTerm = (index: number) => isOutside(scopeOfTerm(ws.scope, terms[index]!));
  const outsideRule = (index: number) => isOutside(scopeOfRule(ws.scope, rules[index]!));
  const shownTerms = visibleTerms.filter(({ index }) => !hide(outsideTerm(index)));
  const activeCount = ws.scope ? ws.scope.terms.filter((t) => t.active).length + ws.scope.address_rules.filter((r) => r.active).length : 0;

  const choose = (value: string) =>
    setParams(
      (previous) => {
        const next = new URLSearchParams(previous);
        next.set("section", value);
        return next;
      },
      { replace: true },
    );

  return (
    <Stack gap="lg">
      <Stack gap="sm">
        <SubTabs<Section>
          label="Glossary section"
          value={section}
          onChange={choose}
          tabs={[
            { value: "characters", label: `Characters (${peopleCount})` },
            { value: "terms", label: `Terms (${terms.length})` },
            { value: "address", label: `Forms of address (${rules.length})` },
          ]}
        />
        {section !== "characters" && (
          <TextInput
            aria-label="Filter glossary"
            placeholder={section === "terms" ? "Filter terms…" : "Filter forms of address…"}
            leftSection={<IconSearch size={18} />}
            value={filter}
            onChange={(event) => setFilter(event.currentTarget.value)}
          />
        )}
        {ws.scope && ws.scopeLabel && section !== "characters" && (
          <Checkbox
            label={`Only active in ${ws.scopeLabel} (${activeCount})`}
            description="Hides what is kept out of that episode's prompt."
            checked={ws.onlyActive}
            onChange={(event) => ws.setOnlyActive(event.currentTarget.checked)}
            styles={{ root: { minHeight: 44 } }}
          />
        )}
      </Stack>

      {section === "characters" && <CharactersSection ws={ws} />}

      {section === "terms" && (
        <Stack gap="sm">
          <Group justify="space-between" wrap="wrap" gap="xs">
            <Title order={4}>Terms</Title>
            <Button
              variant="light"
              mih={44}
              leftSection={<IconPlus size={16} />}
              onClick={() => {
                setFilter("");
                ws.setDoc({ ...ws.doc, terms: [...terms, { source: "", target: "" }] });
              }}
            >
              Add term
            </Button>
          </Group>
          {terms.length === 0 ? (
            <Text c="dimmed">No terms yet. A term makes a name or a word come out the same way every time.</Text>
          ) : visibleTerms.length === 0 ? (
            <Text c="dimmed">No terms match “{filter.trim()}”.</Text>
          ) : shownTerms.length === 0 ? (
            <Text c="dimmed">{`No term is active in ${ws.scopeLabel ?? "this episode"}.`}</Text>
          ) : (
            shownTerms.map(({ term, index }) => (
              <Dimmed key={index} outside={outsideTerm(index)} label={ws.scopeLabel}>
                <TermCard
                  index={index}
                  term={term}
                  window={ws.window}
                  episodes={ws.story}
                  mark={ws.mark(termIds[index])}
                  onChange={(patch) => ws.setDoc({ ...ws.doc, terms: patchAt(terms, index, patch) })}
                  onDelete={() => ws.setDoc({ ...ws.doc, terms: removeAt(terms, index) })}
                />
              </Dimmed>
            ))
          )}
        </Stack>
      )}

      {section === "address" && (
        <Stack gap="sm">
          <Group justify="space-between" wrap="wrap" gap="xs">
            <Title order={4}>Forms of address</Title>
            <Group gap="xs" wrap="wrap">
              {deduped.removed > 0 && (
                <Button variant="light" color="orange" mih={44} onClick={() => ws.setDoc({ ...ws.doc, address_rules: deduped.rules })}>
                  Clean up duplicates ({deduped.removed})
                </Button>
              )}
              <Button
                variant="light"
                mih={44}
                leftSection={<IconPlus size={16} />}
                onClick={() => {
                  setFilter("");
                  ws.setDoc({ ...ws.doc, address_rules: [...rules, { a: "", b: "" }] });
                }}
              >
                Add address rule
              </Button>
            </Group>
          </Group>
          {rules.length === 0 ? (
            <Text c="dimmed">No forms of address yet. They say who calls whom how, from which episode on.</Text>
          ) : visibleGroups.length === 0 ? (
            <Text c="dimmed">No forms of address match “{filter.trim()}”.</Text>
          ) : (
            visibleGroups.map((group) => {
              const items = group.items.filter(({ index }) => !hide(outsideRule(index)));
              if (items.length === 0) return null;
              return (
                <Stack key={group.key} gap="xs" component="section" aria-label={group.label}>
                  <Group justify="space-between" wrap="wrap" gap="xs">
                    <Text fw={600} size="sm">
                      {group.label}
                    </Text>
                    <Group gap={6}>
                      {group.conflicting && (
                        <Badge variant="light" color="orange" size="sm">
                          Conflicting stages
                        </Badge>
                      )}
                      {group.items.length > 1 && (
                        <Badge variant="light" color="gray" size="sm">
                          {group.items.length} stages
                        </Badge>
                      )}
                    </Group>
                  </Group>
                  {items.map(({ rule, index, via }) => (
                    <Dimmed key={index} outside={outsideRule(index)} label={ws.scopeLabel}>
                      <AddressCard
                        index={index}
                        rule={rule}
                        via={via}
                        merges={deduped.merging.has(index)}
                        window={ws.window}
                        episodes={ws.story}
                        mark={ws.mark(ruleIds[index])}
                        onChange={(patch) => ws.setDoc({ ...ws.doc, address_rules: patchAt(rules, index, patch) })}
                        onDelete={() => ws.setDoc({ ...ws.doc, address_rules: removeAt(rules, index) })}
                      />
                    </Dimmed>
                  ))}
                </Stack>
              );
            })
          )}
        </Stack>
      )}
    </Stack>
  );
}
