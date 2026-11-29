import { Alert, Button, Drawer, Group, Loader, SegmentedControl, Select, Stack, Text } from "@mantine/core";
import { useState } from "react";
import { useGlossary, useGlossaryScope } from "../api/queries";
import type { GlossaryScope } from "../api/types";

/** An episode the worker keeps, as the Scope picker lists it. */
export interface ScopeEpisode {
  unitId: number;
  /** `S02E04`: what `?scope=` carries and what the picker shows first. */
  label: string;
  title: string;
}

const WHOLE = "";

const RULE_REASON: Record<string, (missing: string[]) => string> = {
  outside_window: () => "outside its window",
  both_in_cast: () => "both are in the cast",
  no_cast_info: () => "no cast info, all rules apply",
  not_in_cast: (missing) => `${missing.join(" and ")} ${missing.length === 1 ? "is" : "are"} not in the cast`,
};

const TERM_REASON: Record<string, string> = { in_window: "in its window", outside_window: "outside its window" };
const CHARACTER_REASON: Record<string, string> = {
  in_cast: "in the cast",
  not_in_cast: "not in the cast, still listed",
  no_cast_info: "no cast info",
};

/** TMDB's cast is read from what a translation fetched; where that is missing a job may see a larger cast than this one. */
const TMDB_NOTE: Record<string, string> = {
  not_cached: "TMDB's cast has not been fetched for this series yet (a translation fetches it), so this cast comes from the story facts alone and a job may see more names.",
  partial: "TMDB's guest list for this episode has not been fetched yet, so only the main cast from TMDB is used here; a job may see more names.",
  no_id: "Bazarr lists neither a TVDB nor an IMDb id for this series, so TMDB cannot be asked for its cast; it comes from the story facts alone.",
};

function Row({ title, reason, active }: { title: string; reason: string; active: boolean }) {
  return (
    <Stack gap={0} component="li" mih={44} justify="center" style={{ opacity: active ? 1 : 0.7 }}>
      <Text size="sm" fw={500}>
        {title}
      </Text>
      <Text size="xs" c="dimmed">
        {reason}
      </Text>
    </Stack>
  );
}

/** What the sheet lists for one answer: every entry of the saved glossary with its reason, on the side the chip names. */
function Why({ scope, side }: { scope: GlossaryScope; side: "active" | "outside" }) {
  const want = side === "active";
  const rules = scope.address_rules.filter((rule) => rule.active === want);
  const terms = scope.terms.filter((term) => term.active === want);
  const characters = scope.characters.filter((character) => character.active === want);
  if (rules.length + terms.length + characters.length === 0) return <Text c="dimmed">Nothing here.</Text>;
  return (
    <Stack gap="md">
      {rules.length > 0 && (
        <Stack gap={2} component="ul" aria-label="Forms of address" style={{ listStyle: "none", margin: 0, padding: 0 }}>
          <Text size="sm" fw={600}>{`Forms of address (${rules.length})`}</Text>
          {rules.map((rule) => (
            <Row
              key={`${rule.a}|${rule.b}|${rule.start ?? ""}`}
              title={`${rule.a} ↔ ${rule.b}${rule.start ? ` from ${rule.start}` : ""}`}
              reason={RULE_REASON[rule.reason]?.(rule.missing) ?? rule.reason}
              active={rule.active}
            />
          ))}
        </Stack>
      )}
      {terms.length > 0 && (
        <Stack gap={2} component="ul" aria-label="Terms" style={{ listStyle: "none", margin: 0, padding: 0 }}>
          <Text size="sm" fw={600}>{`Terms (${terms.length})`}</Text>
          {terms.map((term, index) => (
            <Row key={`${term.source}|${index}`} title={term.source} reason={TERM_REASON[term.reason] ?? term.reason} active={term.active} />
          ))}
        </Stack>
      )}
      {characters.length > 0 && (
        <Stack gap={2} component="ul" aria-label="Characters" style={{ listStyle: "none", margin: 0, padding: 0 }}>
          <Text size="sm" fw={600}>{`Characters (${characters.length})`}</Text>
          {characters.map((character) => (
            <Row key={character.name} title={character.name} reason={CHARACTER_REASON[character.reason] ?? character.reason} active />
          ))}
        </Stack>
      )}
    </Stack>
  );
}

function XraySheet({ scope, label, opened, onClose }: { scope: GlossaryScope; label: string; opened: boolean; onClose: () => void }) {
  const [side, setSide] = useState<"active" | "outside">("active");
  const rules = scope.address_rules;
  const activeCount = rules.filter((r) => r.active).length + scope.terms.filter((t) => t.active).length + scope.characters.length;
  const outsideCount = rules.filter((r) => !r.active).length + scope.terms.filter((t) => !t.active).length;
  const cast = scope.cast.map((member) => `${member.name} (${member.source === "tmdb" ? "TMDB" : "story facts"})`).join(", ");
  return (
    <Drawer opened={opened} onClose={onClose} position="bottom" size="auto" title={`What reaches ${label}`} padding="lg" radius="lg">
      <Stack>
        <Text size="sm" c="dimmed">
          Reads the saved glossary, not your unsaved draft. An entry you added or renamed here counts as in force until you save it.
        </Text>
        {TMDB_NOTE[scope.tmdb_cast] && <Alert color="yellow">{TMDB_NOTE[scope.tmdb_cast]}</Alert>}
        {scope.scope_known ? (
          <Text size="sm">{`Cast (${scope.cast.length}): ${cast}`}</Text>
        ) : (
          <Alert color="blue">
            {scope.unknown_reason === "memory_off"
              ? "Story memory is off for this series, so a translation has no cast and every rule applies."
              : "No cast is known for this episode yet (no story facts, no remembered TMDB cast), so every rule applies."}
          </Alert>
        )}
        <SegmentedControl
          aria-label="Side"
          value={side}
          onChange={(value) => setSide(value as "active" | "outside")}
          data={[
            { value: "active", label: `Active (${activeCount})` },
            { value: "outside", label: `Outside (${outsideCount})` },
          ]}
        />
        <Why scope={scope} side={side} />
        <Group justify="flex-end">
          <Button variant="default" mih={44} onClick={onClose}>
            Close
          </Button>
        </Group>
      </Stack>
    </Drawer>
  );
}

/**
 * The Scope row and the X-ray line of the glossary workspace (UX §6.8.2): which episode to look at (`Whole series` or one the
 * worker keeps) and, for an episode, how many of the glossary's forms of address reach its prompt. `Why these?` opens the reason
 * of every entry. Reads only, so choosing an episode costs nothing.
 */
export function ScopeBar({
  seriesId,
  lang,
  episodes,
  scope,
  onScope,
}: {
  seriesId: number;
  lang: string;
  episodes: readonly ScopeEpisode[];
  /** The label in the address (`S02E04`), or `null` for the whole series. */
  scope: string | null;
  onScope: (label: string | null) => void;
}) {
  const [open, setOpen] = useState(false);
  const chosen = episodes.find((episode) => episode.label === scope) ?? null;
  const glossary = useGlossary({ kind: "series", id: seriesId }, lang);
  const x = useGlossaryScope(seriesId, lang, chosen?.unitId ?? null);
  const total = glossary.data?.doc.address_rules?.length ?? 0;

  return (
    <Stack gap="xs" aria-label="Scope">
      <Select
        label="Scope"
        data={[{ value: WHOLE, label: "Whole series" }, ...episodes.map((e) => ({ value: e.label, label: e.title ? `${e.label} · ${e.title}` : e.label }))]}
        value={chosen?.label ?? WHOLE}
        onChange={(value) => onScope(value ? value : null)}
        allowDeselect={false}
        comboboxProps={{ withinPortal: true }}
      />
      {chosen === null && glossary.data && (
        <Text size="sm" c="dimmed" role="status">{`All ${total} rule${total === 1 ? "" : "s"}`}</Text>
      )}
      {chosen !== null && x.isPending && <Loader size="xs" aria-label="Reading scope" />}
      {chosen !== null && x.isError && (
        <Text size="sm" c="red" role="status">
          {x.error.message}
        </Text>
      )}
      {chosen !== null && x.data && (
        <Group gap="sm" wrap="wrap" align="center">
          <Text size="sm" role="status">
            {x.data.scope_known
              ? `${x.data.address_rules.filter((rule) => rule.active).length} of ${x.data.address_rules.length} rules reach this episode · cast ${x.data.cast.length}${TMDB_NOTE[x.data.tmdb_cast] ? " · TMDB cast incomplete" : ""}`
              : "Scope unknown for this episode, all rules apply"}
          </Text>
          <Button variant="default" mih={44} onClick={() => setOpen(true)}>
            Why these?
          </Button>
          <XraySheet scope={x.data} label={chosen.label} opened={open} onClose={() => setOpen(false)} />
        </Group>
      )}
    </Stack>
  );
}
