import { Alert, Badge, Button, Card, Group, Loader, Stack, Text, TextInput, Title } from "@mantine/core";
import { useState } from "react";
import { useNameVoice, useUnitSpeakers } from "../../api/queries";
import type { UnitSpeakers, SpeakerVoice } from "../../api/types";
import { useOutletContext } from "react-router";
import type { UnitContext } from "../Unit";

/** `12 cues · 1:05`, how much of the episode a voice speaks. */
function amount(voice: SpeakerVoice): string {
  const total = Math.round(voice.seconds);
  const clock = `${Math.floor(total / 60)}:${String(total % 60).padStart(2, "0")}`;
  return `${voice.cues} ${voice.cues === 1 ? "cue" : "cues"} · ${clock}`;
}

/** Why a voice has the name it has, in one line: the admin's word, the faces' vote, or nothing. */
function origin(voice: SpeakerVoice): string {
  if (voice.manual === "") return "Anonymous on purpose";
  if (voice.manual !== null) return "Set by you";
  if (voice.auto_name) return "Named by the faces";
  return voice.votes.length > 0 ? "The faces were not sure" : "No name yet";
}

function Voice({ voice, cast, busy, save }: { voice: SpeakerVoice; cast: string[]; busy: boolean; save: (name: string | null) => void }) {
  const [draft, setDraft] = useState("");
  const typed = draft.trim();
  return (
    <Card withBorder padding="md" radius="md" component="section" aria-label={`Voice ${voice.label}`}>
      <Stack gap="sm">
        <Group justify="space-between" wrap="wrap" gap="xs">
          <Group gap="xs">
            <Title order={4}>{voice.label}</Title>
            <Text fw={600}>{voice.named ? voice.name : "Not named"}</Text>
          </Group>
          <Badge variant="light" color={voice.manual !== null ? "blue" : voice.auto_name ? "teal" : "gray"}>
            {origin(voice)}
          </Badge>
        </Group>
        <Text size="sm" c="dimmed">
          {amount(voice)}
          {voice.votes.length > 0 && ` · Faces: ${voice.votes.map((vote) => `${vote.name} ×${vote.count}`).join(", ")}`}
        </Text>
        {voice.samples.length > 0 && (
          <Stack gap={2} aria-label={`Lines of ${voice.label}`}>
            {voice.samples.map((sample) => (
              <Text key={sample.n} size="sm">
                <Text span c="dimmed" ff="monospace">
                  {sample.timecode}
                </Text>{" "}
                {sample.text}
              </Text>
            ))}
          </Stack>
        )}
        <Group align="flex-end" wrap="wrap" gap="xs">
          <TextInput
            label="Name"
            placeholder={voice.auto_name || "Who speaks here"}
            value={draft}
            maxLength={60}
            onChange={(event) => setDraft(event.currentTarget.value)}
            style={{ flex: "1 1 12rem" }}
            size="md"
          />
          <Button
            size="md"
            miw={44}
            mih={44}
            disabled={typed === "" || busy}
            onClick={() => {
              save(typed);
              setDraft("");
            }}
          >
            Save name
          </Button>
        </Group>
        {cast.length > 0 && (
          <Group gap="xs" role="group" aria-label={`Cast for ${voice.label}`}>
            {cast.map((person) => (
              <Button key={person} variant="light" size="compact-md" mih={44} disabled={busy} onClick={() => save(person)}>
                {person}
              </Button>
            ))}
          </Group>
        )}
        <Group gap="xs">
          <Button variant="default" mih={44} disabled={busy || voice.manual === ""} onClick={() => save("")}>
            Anonymous
          </Button>
          {voice.manual !== null && (
            <Button variant="default" mih={44} disabled={busy} onClick={() => save(null)}>
              Back to automatic
            </Button>
          )}
        </Group>
      </Stack>
    </Card>
  );
}

function Body({ page, busy, save }: { page: UnitSpeakers; busy: boolean; save: (label: string, name: string | null) => void }) {
  if (!page.track) {
    return (
      <Alert color="blue">
        {page.enabled
          ? "No voices yet. They are found when the episode is translated with Detect speakers on."
          : "Detect speakers is off. Turn it on under Settings, then translate the episode to find who speaks."}
      </Alert>
    );
  }
  return (
    <>
      {!page.enabled && <Alert color="yellow">Detect speakers is off now, so these names are not given to a translation.</Alert>}
      {page.uncovered > 0.25 && (
        <Alert color="yellow">
          {Math.round(page.uncovered * 100)}% of the lines have no voice. The subtitle may not belong to this cut of the video.
        </Alert>
      )}
      {page.voices.length === 0 && <Alert color="blue">No voice was found in this episode.</Alert>}
      {page.voices.map((voice) => (
        <Voice key={voice.label} voice={voice} cast={page.cast} busy={busy} save={(name) => save(voice.label, name)} />
      ))}
    </>
  );
}

/** Speakers tab (wireframe 3f): who speaks in this episode, and what a translation calls each voice. */
export function Speakers() {
  const { unit } = useOutletContext<UnitContext>();
  const speakers = useUnitSpeakers(unit.id);
  const name = useNameVoice(unit.id);

  if (speakers.isPending) return <Loader size="sm" aria-label="Loading speakers" />;
  if (speakers.isError) return <Alert color="red">{speakers.error.message}</Alert>;

  return (
    <Stack gap="md">
      <Title order={3}>Speakers</Title>
      <Text size="sm" c="dimmed">
        A name given here is used the next time this episode is translated. A translation already made is not marked Stale; use Retranslate to
        apply it.
      </Text>
      {name.isError && <Alert color="red">{name.error.message}</Alert>}
      <Body page={speakers.data} busy={name.isPending} save={(label, value) => name.mutate({ label, name: value })} />
    </Stack>
  );
}
