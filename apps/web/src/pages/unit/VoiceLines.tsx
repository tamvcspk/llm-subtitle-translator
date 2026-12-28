import { Alert, Autocomplete, Button, Group, Loader, Stack, Text } from "@mantine/core";
import { useState } from "react";
import { useNameLine, useVoiceLines } from "../../api/queries";
import type { SpeakerVoice } from "../../api/types";

interface Props {
  unitId: number;
  voice: SpeakerVoice;
  cast: string[];
  /** Play one line of the preview video; undefined while there is no video. */
  listen: ((start: number, end: number) => void) | undefined;
}

/** "More than one person" (FR-23.4): every line of a voice with a button for each person it may be. Each tap is saved. */
export function VoiceLines({ unitId, voice, cast, listen }: Props) {
  const lines = useVoiceLines(unitId, voice.label);
  const save = useNameLine(unitId, voice.label);
  const [added, setAdded] = useState<string[]>([]);
  const [draft, setDraft] = useState("");

  if (lines.isPending) return <Loader size="sm" aria-label={`Loading lines of ${voice.label}`} />;
  if (lines.isError) return <Alert color="red">{lines.error.message}</Alert>;

  // The people the faces saw, then the names already given to a line, then what was added here.
  const own = lines.data.lines.flatMap((line) => (line.name === null ? [] : [line.name]));
  const people = [...new Set([...voice.votes.map((vote) => vote.name), ...own, ...added])];
  const typed = draft.trim();

  return (
    <Stack gap="xs" role="group" aria-label={`Lines of ${voice.label}, one by one`}>
      <Text size="sm" c="dimmed">
        {own.length} of {lines.data.lines.length} lines have their own name. The others follow the voice. Tap a chosen name again to clear it.
      </Text>
      <Group align="flex-end" gap="xs" wrap="wrap">
        <Autocomplete
          label="Add a person"
          aria-label={`Add a person for ${voice.label}`}
          placeholder={people.length < 2 ? "Who else speaks here" : "Someone else"}
          data={cast.filter((person) => !people.includes(person))}
          limit={8}
          value={draft}
          maxLength={60}
          onChange={setDraft}
          style={{ flex: "1 1 12rem" }}
          size="md"
        />
        <Button
          variant="default"
          size="md"
          mih={44}
          disabled={typed === ""}
          onClick={() => {
            setAdded([...added, typed]);
            setDraft("");
          }}
        >
          Add
        </Button>
      </Group>
      {save.isError && <Alert color="red">{save.error.message}</Alert>}
      {lines.data.lines.map((line) => (
        <Stack key={line.n} gap={4} role="group" aria-label={`Line ${line.n}`}>
          <Group gap="xs" wrap="nowrap" align="center">
            <Button
              variant="light"
              size="compact-md"
              mih={44}
              miw={44}
              aria-label={`Listen to line ${line.n}`}
              disabled={!listen}
              onClick={() => listen?.(line.start, line.end)}
            >
              ▶
            </Button>
            <Text size="sm">
              <Text span c="dimmed" ff="monospace">
                {line.timecode}
              </Text>{" "}
              {line.text}
              {line.name === null && line.by_voice !== null && (
                <Text span c="dimmed">
                  {" "}
                  · by voice: {line.by_voice}
                </Text>
              )}
            </Text>
          </Group>
          <Group gap="xs" wrap="wrap">
            {people.map((person) => (
              <Button
                key={person}
                variant={line.name === person ? "filled" : "default"}
                aria-pressed={line.name === person}
                size="compact-md"
                mih={44}
                disabled={save.isPending}
                onClick={() => save.mutate({ n: line.n, name: line.name === person ? null : person })}
              >
                {person}
              </Button>
            ))}
          </Group>
        </Stack>
      ))}
    </Stack>
  );
}
