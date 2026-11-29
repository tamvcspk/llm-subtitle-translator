import { Alert, Anchor, Badge, Button, Card, Checkbox, Drawer, Group, SimpleGrid, Stack, Text, Textarea, TextInput, Title } from "@mantine/core";
import { IconPlus } from "@tabler/icons-react";
import { useMemo, useState, type ReactNode } from "react";
import { Link, useSearchParams } from "react-router";
import type { GlossaryDoc, Style } from "../../api/types";
import {
  addressFor,
  aliasesOf,
  draftOf,
  formatAddressWindow,
  nameProblems,
  people,
  plan,
  sameDraft,
  styleSummary,
  withEntry,
  withoutEntry,
  type Address,
  type Person,
  type PersonDraft,
} from "../../lib/characters";
import { entryIds } from "../../lib/glossaryMerge";
import { AXES } from "../../lib/style";
import { AxisControl } from "../StyleForm";
import { RowBadge, type WorkspaceView } from "./rows";

const lower = (value: string) => value.trim().toLowerCase();

function Fact({ label, children }: { label: string; children: string | undefined | null }) {
  if (!children) return null;
  return (
    <Text size="sm">
      <Text span fw={600}>
        {label}
      </Text>{" "}
      {children}
    </Text>
  );
}

function AddressSummary({ form }: { form: Address }) {
  if (form.stages.length === 1) {
    const stage = form.stages[0]!;
    const win = formatAddressWindow(stage);
    const pair = [stage.says, stage.hears].filter(Boolean).join(" / ");
    return (
      <Text size="sm">
        with {form.with}: {pair}
        {win ? ` (${win})` : ""}
      </Text>
    );
  }
  return (
    <Stack gap={2}>
      <Text size="sm" fw={500}>
        with {form.with}:
      </Text>
      {form.stages.map((stage, idx) => {
        const win = formatAddressWindow(stage) || "base";
        const pair = [stage.says, stage.hears].filter(Boolean).join(" / ");
        return (
          <Text size="sm" pl="sm" key={`${form.with}-${idx}`}>
            {win}: {pair}
          </Text>
        );
      })}
    </Stack>
  );
}

function PersonCard({ person, doc, mark, onEdit, onDelete }: { person: Person; doc: GlossaryDoc; mark: ReturnType<WorkspaceView["mark"]>; onEdit: () => void; onDelete: () => void }) {
  const { entry, card } = person;
  const forms = addressFor(doc, person.name);
  const style = card?.style ? styleSummary(card.style) : "";
  return (
    <Card withBorder padding="md" radius="md" component="section" aria-label={person.name} data-mark={mark ?? undefined}>
      <Stack gap="sm">
        <RowBadge mark={mark} />
        <Stack gap={2}>
          <Text size="xs" fw={700} c="dimmed" tt="uppercase">
            Name
          </Text>
          <Title order={4}>{person.name}</Title>
          <Fact label="Translated">{entry?.target}</Fact>
          <Fact label="Aliases">{aliasesOf(person).join(", ")}</Fact>
          <Fact label="Gender">{entry?.gender}</Fact>
          <Fact label="Description">{entry?.description}</Fact>
        </Stack>

        <Stack gap={2}>
          <Text size="xs" fw={700} c="dimmed" tt="uppercase">
            Voice
          </Text>
          {card ? (
            <>
              <Fact label="Speech">{card.speech}</Fact>
              <Fact label="Catchphrases">{card.catchphrases?.map((line) => `“${line}”`).join(" ")}</Fact>
              <Fact label="Samples">{card.samples && card.samples.length > 0 ? `${card.samples.length} line${card.samples.length === 1 ? "" : "s"}` : ""}</Fact>
              <Fact label="Style">{style}</Fact>
              {card.always && <Badge variant="light" style={{ alignSelf: "flex-start" }}>Always in the prompt</Badge>}
            </>
          ) : (
            <Text size="sm" c="dimmed">
              No voice yet. Edit to say how they speak.
            </Text>
          )}
        </Stack>

        <Stack gap={2}>
          <Text size="xs" fw={700} c="dimmed" tt="uppercase">
            Forms of address (read only)
          </Text>
          {forms.length === 0 && !card?.address?.length && (
            <Text size="sm" c="dimmed">
              None set.
            </Text>
          )}
          {forms.map((form) => (
            <AddressSummary key={form.with} form={form} />
          ))}
          {(card?.address ?? []).map((item) => (
            <Text size="sm" key={`card-${item.to}`}>
              on the card, to {item.to}: {item.form}
            </Text>
          ))}
        </Stack>

        <Group justify="space-between">
          <Button variant="default" mih={44} onClick={onEdit} aria-label={`Edit ${person.name}`}>
            Edit
          </Button>
          <Button variant="subtle" color="red" mih={44} onClick={onDelete} aria-label={`Delete ${person.name}`}>
            Delete
          </Button>
        </Group>
      </Stack>
    </Card>
  );
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <Stack gap="sm">
      <Text size="xs" fw={700} c="dimmed" tt="uppercase">
        {title}
      </Text>
      {children}
    </Stack>
  );
}

/**
 * Add or Edit one character: the Name half goes into the glossary of the draft, the Voice half into its card. Nothing is written
 * to the worker here; the count is the bar's, and the one Save writes everything (UX §6.8).
 */
function PersonSheet({ ws, all, person, onClose }: { ws: WorkspaceView; all: Person[]; person: Person | null; onClose: () => void }) {
  const initial = useMemo(() => draftOf(person), [person]);
  const [draft, setDraft] = useState<PersonDraft>(initial);
  const [params] = useSearchParams();

  const name = draft.name.trim();
  const clash = name !== "" && all.some((other) => lower(other.name) === lower(name) && lower(other.name) !== lower(initial.name));
  const problems = nameProblems(draft, all);
  // The glossary of an older version may hold "Mom": that is shown, never blocked; only typing one is refused (P19b).
  const wrongNames = clash || problems.name !== null || problems.aliases !== null;
  const changed = !sameDraft(draft, initial);

  const forms = addressFor(ws.doc, name);
  const patch = (next: Partial<PersonDraft>) => setDraft({ ...draft, ...next });
  const text = (key: "name" | "target" | "gender" | "description" | "speech", label: string, extra: { required?: boolean; error?: string | null } = {}) => (
    <TextInput label={label} required={extra.required} error={extra.error ?? undefined} value={draft[key]} onChange={(event) => patch({ [key]: event.currentTarget.value })} />
  );
  const apply = () => {
    const parts = plan(draft, person);
    if (parts.entry) ws.setDoc(withEntry(ws.doc, parts.entry, person?.name ?? null));
    if (parts.card) {
      const before = person?.card?.name ?? person?.name ?? null;
      const at = before === null ? -1 : ws.cards.findIndex((card) => lower(card.name) === lower(before));
      ws.setCards(at >= 0 ? ws.cards.map((card, i) => (i === at ? parts.card! : card)) : [...ws.cards, parts.card]);
    }
    onClose();
  };
  // The same page, on its Forms of address section (the language, the Scope and the view the address already names stay).
  const toAddress = new URLSearchParams(params);
  toAddress.set("section", "address");
  toAddress.delete("view");
  const glossaryTab = `?${toAddress.toString()}`;

  return (
    <Drawer opened onClose={onClose} position="bottom" size="90%" title={person ? `Edit ${person.name}` : "Add character"} padding="lg" radius="lg">
      <Stack gap="lg">
        <Section title="Name">
          {text("name", "Source name", { required: true, error: problems.name })}
          {clash && <Alert color="red">There is already a character called {name}.</Alert>}
          {text("target", "Translated name")}
          <TextInput
            label="Aliases"
            description="Other names for the same person, separated by commas. Not forms of address like Mom."
            value={draft.aliases}
            error={problems.aliases ?? undefined}
            onChange={(event) => patch({ aliases: event.currentTarget.value })}
          />
          {text("gender", "Gender")}
          {text("description", "Description")}
        </Section>

        <Section title="Voice">
          {text("speech", "Speech")}
          <Textarea label="Catchphrases" description="One per line" autosize minRows={2} value={draft.catchphrases} onChange={(event) => patch({ catchphrases: event.currentTarget.value })} />
          <Textarea label="Samples" description="Lines that sound like them, one per line" autosize minRows={2} value={draft.samples} onChange={(event) => patch({ samples: event.currentTarget.value })} />
          <Stack gap="sm">
            <Text size="sm" fw={500}>
              Style
            </Text>
            {AXES.filter((axis) => !axis.more).map((axis) => (
              <AxisControl key={axis.key} axis={axis} style={draft.style} effective={ws.effective} onChange={(style: Style) => patch({ style })} />
            ))}
          </Stack>
          <Checkbox label="Always include in the prompt" checked={draft.always} onChange={(event) => patch({ always: event.currentTarget.checked })} />
        </Section>

        <Section title="Forms of address (read only)">
          {forms.length === 0 && draft.address.length === 0 && (
            <Text size="sm" c="dimmed">
              None set.
            </Text>
          )}
          {forms.map((form) => (
            <AddressSummary key={form.with} form={form} />
          ))}
          {draft.address.map((item) => (
            <Text size="sm" key={`card-${item.to}`}>
              on the card, to {item.to}: {item.form}
            </Text>
          ))}
          <Anchor component={Link} to={glossaryTab} onClick={onClose} size="sm" style={{ display: "inline-flex", alignItems: "center", minHeight: 44 }}>
            Manage in Forms of address →
          </Anchor>
        </Section>

        <Stack gap="xs">
          <Text role="status" size="sm" c="dimmed">
            {!changed ? "No changes." : name === "" ? "Give the character a name." : wrongNames ? "" : "This changes your draft. Nothing is saved until you press Save below the list."}
          </Text>
          <Group justify="space-between">
            <Button variant="default" mih={44} onClick={onClose}>
              Cancel
            </Button>
            <Button mih={44} disabled={!changed || name === "" || wrongNames} onClick={apply}>
              Apply to draft
            </Button>
          </Group>
        </Stack>
      </Stack>
    </Drawer>
  );
}

/**
 * The Characters of a series or a movie (wireframe 2d, UX §6.8): one card per character with its Name (an entry of the glossary)
 * and its Voice (the character card). Edit and Delete change the draft, as every other row does; Forms of address are shown
 * here and edited in their own section or in Relations.
 */
export function CharactersSection({ ws }: { ws: WorkspaceView }) {
  const [editing, setEditing] = useState<{ person: Person | null } | null>(null);
  const all = people(ws.doc, ws.cards);
  const entryIdAt = entryIds("characters", ws.doc.characters);
  const cardIdAt = entryIds("cards", ws.cards);

  const idsOf = (person: Person) => {
    const entry = person.entry ? entryIdAt[(ws.doc.characters ?? []).indexOf(person.entry)] : null;
    const card = person.card ? cardIdAt[ws.cards.indexOf(person.card)] : null;
    return [entry, card];
  };
  const remove = (person: Person) => {
    if (person.entry) ws.setDoc(withoutEntry(ws.doc, person.name));
    if (person.card) ws.setCards(ws.cards.filter((card) => lower(card.name) !== lower(person.name)));
  };

  return (
    <Stack gap="md">
      <Group justify="space-between" wrap="wrap" gap="sm">
        <Text size="sm" c="dimmed">
          A character is a name and a voice. Saving flags translations made without them stale; nothing is retranslated.
        </Text>
        <Button leftSection={<IconPlus size={16} />} mih={44} onClick={() => setEditing({ person: null })}>
          Add character
        </Button>
      </Group>

      {all.length === 0 ? (
        <Card withBorder padding="md" radius="md">
          <Stack gap="sm" align="flex-start">
            <Text>No character cards yet. Add characters to define their names and voices.</Text>
            <Button variant="light" mih={44} leftSection={<IconPlus size={16} />} onClick={() => setEditing({ person: null })}>
              Add character
            </Button>
          </Stack>
        </Card>
      ) : (
        <SimpleGrid cols={{ base: 1, lg: 2 }} spacing="md">
          {all.map((person) => (
            <PersonCard key={person.name} person={person} doc={ws.doc} mark={ws.mark(...idsOf(person))} onEdit={() => setEditing({ person })} onDelete={() => remove(person)} />
          ))}
        </SimpleGrid>
      )}

      {editing && <PersonSheet key={editing.person?.name ?? "new"} ws={ws} all={all} person={editing.person} onClose={() => setEditing(null)} />}
    </Stack>
  );
}
