import { Avatar, Badge, Button, Card, Group, Stack, Text, TextInput, Title } from "@mantine/core";
import { useState } from "react";
import type { SpeakerVoice, VoiceMatch } from "../../api/types";
import { VoiceLines } from "./VoiceLines";

/** How many cast names are shown before the admin searches. */
const CAST_SHOWN = 8;
/** How many sample lines have a Listen button. */
const LISTEN = 3;

/** `12 lines · 1:05`, how much of the episode a voice speaks. */
function amount(voice: SpeakerVoice): string {
  const total = Math.round(voice.seconds);
  const clock = `${Math.floor(total / 60)}:${String(total % 60).padStart(2, "0")}`;
  return `${voice.cues} ${voice.cues === 1 ? "line" : "lines"} · ${clock}`;
}

/** Why a voice has the name it has, in a few words: the admin's or the faces'. Empty when nobody named it. */
function origin(voice: SpeakerVoice): string {
  if (voice.unsure) return "Left unnamed";
  if (voice.manual === "") return "Anonymous on purpose";
  if (voice.manual !== null) return "Set by you";
  if (voice.auto_name) return "Named by the faces";
  return "";
}

/** The first, the middle and the last of the samples: spread over the episode, three taps to know a voice. */
function spread<T>(items: T[]): T[] {
  if (items.length <= LISTEN) return items;
  return [items[0]!, items[Math.floor(items.length / 2)]!, items[items.length - 1]!];
}

interface Props {
  unitId: number;
  voice: SpeakerVoice;
  /** What the match says about a voice the flow could not name. */
  unplaced?: VoiceMatch["unplaced"][number] | undefined;
  cast: string[];
  busy: boolean;
  save: (name: string | { unsure: true } | null) => void;
  /** The admin started to work on this voice: its card stays where it is. */
  keep: () => void;
  listen: ((start: number, end: number) => void) | undefined;
}

/** "Who is this voice?" (FR-23.4, wireframe P22 5.5): the faces that may be speaking, a few lines to hear, and one tap to answer. */
export function VoiceCard({ unitId, voice, unplaced, cast, busy, save, keep, listen }: Props) {
  const [split, setSplit] = useState(false);
  const [other, setOther] = useState(false);
  const [find, setFind] = useState("");
  // The faces' people, then who the lines of this voice sound like.
  const voted = [...new Set([...voice.votes.map((vote) => vote.name), ...(unplaced?.likely ?? [])])];
  const typed = find.trim();
  const needle = typed.toLocaleLowerCase();
  const rest = cast.filter((person) => !voted.includes(person));
  const found = needle ? rest.filter((person) => person.toLocaleLowerCase().includes(needle)) : rest.slice(0, CAST_SHOWN);
  const known = [...voted, ...cast].some((person) => person.toLocaleLowerCase() === needle);
  // A name picked from "Other cast" (or typed) still has to show as the answer.
  const answers = voice.manual && !voted.includes(voice.manual) ? [...voted, voice.manual] : voted;

  // A name taken from "Other cast…" closes the panel: the next time it opens empty.
  const choose = (name: string) => {
    save(name);
    setOther(false);
    setFind("");
  };

  const answer = (person: string) => (
    <Button
      key={person}
      variant={voice.named && voice.name === person && !voice.unsure ? "filled" : "default"}
      aria-pressed={voice.named && voice.name === person && !voice.unsure}
      size="md"
      mih={44}
      disabled={busy}
      onClick={() => save(person)}
    >
      {unplaced && unplaced.matched > 0 ? `Name all ${voice.cues} lines ${person} (replaces ${unplaced.matched} matched)` : person}
    </Button>
  );

  return (
    <Card withBorder padding="md" radius="md" component="section" aria-label={`Voice ${voice.label}`}>
      <Stack gap="sm">
        <Group justify="space-between" wrap="wrap" gap="xs">
          <Title order={4}>Who is this voice?</Title>
          <Text size="sm" c="dimmed">
            {unplaced ? `${unplaced.unnamed} of ${unplaced.lines} lines have no name` : amount(voice)}
          </Text>
        </Group>
        {origin(voice) !== "" && (
          <Group gap="xs">
            {voice.named && <Text fw={600}>{voice.name}</Text>}
            <Badge variant="light" color={voice.unsure ? "yellow" : voice.manual !== null ? "blue" : "teal"}>
              {origin(voice)}
            </Badge>
          </Group>
        )}
        {voice.votes.length >= 2 && !voice.auto_name && voice.manual === null && !voice.unsure && (
          <Text size="sm">This voice may be two people.</Text>
        )}
        {voice.votes.length === 0 ? (
          <Text size="sm" c="dimmed">
            No face was seen with this voice.{unplaced && unplaced.likely.length > 0 ? ` Sounds most like ${unplaced.likely.join(" or ")}.` : ""}
          </Text>
        ) : (
          <Group gap="lg" wrap="wrap">
            {voice.votes.map((vote) => (
              <Group key={vote.name} gap="xs" wrap="nowrap">
                {/* The picture the engine cut while this person spoke; initials when it has none. */}
                <Avatar
                  src={`/api/units/${unitId}/media/face/${encodeURIComponent(voice.label)}/${encodeURIComponent(vote.name)}`}
                  alt={vote.name}
                  name={vote.name}
                  size={72}
                  radius="md"
                />
                <Stack gap={0}>
                  <Text size="sm" fw={600}>
                    {vote.name}
                  </Text>
                  <Text size="sm" c="dimmed">
                    {vote.count} {vote.count === 1 ? "time" : "times"}
                  </Text>
                </Stack>
              </Group>
            ))}
          </Group>
        )}
        {voice.samples.length > 0 && (
          <Stack gap="xs">
            {spread(voice.samples).map((sample, at) => (
              <Group key={sample.n} gap="xs" wrap="nowrap">
                <Button
                  variant="light"
                  size="compact-md"
                  mih={44}
                  style={{ flexShrink: 0 }}
                  disabled={!listen}
                  onClick={() => listen?.(sample.start, sample.end)}
                >
                  ▶ Listen {at + 1}
                </Button>
                <Text size="sm">
                  <Text span c="dimmed" ff="monospace">
                    {sample.timecode}
                  </Text>{" "}
                  {sample.text}
                </Text>
              </Group>
            ))}
          </Stack>
        )}
        <Group gap="xs" wrap="wrap" role="group" aria-label={`Answer for ${voice.label}`}>
          {answers.map(answer)}
          {voice.cues > 1 && (
            <Button
              variant={split || voice.split > 0 ? "light" : "default"}
              aria-expanded={split}
              size="md"
              mih={44}
              onClick={() => {
                keep();
                setSplit(!split);
              }}
            >
              More than one person
            </Button>
          )}
          <Button
            variant={voice.unsure ? "filled" : "default"}
            aria-pressed={voice.unsure}
            size="md"
            mih={44}
            disabled={busy}
            onClick={() => save({ unsure: true })}
          >
            Leave unnamed
          </Button>
          <Button variant="subtle" aria-expanded={other} size="md" mih={44} onClick={() => setOther(!other)}>
            Other cast…
          </Button>
        </Group>
        {voice.split > 0 && !split && (
          <Text size="sm" c="dimmed">
            {voice.split} {voice.split === 1 ? "line has its" : "lines have their"} own name.
          </Text>
        )}
        {voice.by_voice > 0 && (
          <Text size="sm" c="dimmed">
            {voice.by_voice} {voice.by_voice === 1 ? "line" : "lines"} named by voice.
          </Text>
        )}
        {other && (
          <Stack gap="xs">
            <TextInput
              aria-label={`Find a name for ${voice.label}`}
              placeholder={cast.length > 0 ? `Find among ${cast.length} cast names, or type one` : "Type a name"}
              value={find}
              maxLength={60}
              onChange={(event) => setFind(event.currentTarget.value)}
              size="md"
            />
            <Group gap="xs" wrap="wrap" role="group" aria-label={`Cast for ${voice.label}`}>
              {found.map((person) => (
                <Button key={person} variant="light" size="compact-md" mih={44} disabled={busy} onClick={() => choose(person)}>
                  {person}
                </Button>
              ))}
              {typed !== "" && !known && (
                <Button size="compact-md" mih={44} disabled={busy} onClick={() => choose(typed)}>
                  Use “{typed}”
                </Button>
              )}
              <Button variant="default" size="compact-md" mih={44} disabled={busy || voice.manual === ""} onClick={() => choose("")}>
                Same person, no name
              </Button>
            </Group>
          </Stack>
        )}
        {(voice.manual !== null || voice.unsure) && (
          <Group>
            <Button variant="default" mih={44} disabled={busy} onClick={() => save(null)}>
              Back to automatic
            </Button>
          </Group>
        )}
        {split && <VoiceLines unitId={unitId} voice={voice} cast={cast} listen={listen} />}
      </Stack>
    </Card>
  );
}
