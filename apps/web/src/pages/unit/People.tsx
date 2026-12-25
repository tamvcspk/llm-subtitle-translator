import { Autocomplete, Avatar, Box, Button, Drawer, Group, SimpleGrid, Stack, Text, UnstyledButton } from "@mantine/core";
import { useState } from "react";
import { routeUrl } from "../../api/route";
import type { VoiceMatchPortrait } from "../../api/types";

/** A picture of a person of the episode: the face cut from it (`episode`) or the actor's (`cast`). */
function pictureUrl(unitId: number, name: string, source: "episode" | "cast"): string {
  return routeUrl("/api/units/{unit_id}/media/portrait", { path: { unit_id: unitId }, query: { name, source } });
}

/**
 * Who a name is. The face from the episode first (it is how the person looks here), else the actor's picture, else initials.
 * It only illustrates the name written beside it, so screen readers skip it.
 */
export function Face({ unitId, name, person, size }: { unitId: number; name: string; person: VoiceMatchPortrait | undefined; size: number }) {
  const source = person?.episode ? "episode" : person?.cast ? "cast" : null;
  return (
    <Avatar
      src={source === null ? undefined : pictureUrl(unitId, name, source)}
      alt=""
      aria-hidden
      name={name}
      color="initials"
      size={size}
      radius="md"
    />
  );
}

interface PickerProps {
  unitId: number;
  /** The line being asked about. */
  line: { n: number; timecode: string; text: string; start: number; end: number };
  portraits: VoiceMatchPortrait[];
  cast: string[];
  opened: boolean;
  listen: ((start: number, end: number) => void) | undefined;
  onPick: (name: string) => void;
  onClose: () => void;
}

/** Everyone of the episode with a big picture, for the line none of the three suggestions fits. A tap answers and closes. */
export function PersonPicker({ unitId, line, portraits, cast, opened, listen, onPick, onClose }: PickerProps) {
  const [draft, setDraft] = useState("");
  const typed = draft.trim();
  const pick = (name: string) => {
    setDraft("");
    onPick(name);
    onClose();
  };
  return (
    <Drawer
      opened={opened}
      onClose={onClose}
      position="bottom"
      // As tall as what is in it, so the lines behind stay in view; with many people it stops here and scrolls.
      size="auto"
      styles={{ content: { height: "auto", maxHeight: "85dvh" } }}
      title={`Who speaks line ${line.n}?`}
      padding="lg"
      radius="lg"
    >
      <Stack>
        <Group gap="xs" wrap="nowrap">
          <Button
            variant="light"
            size="compact-md"
            mih={44}
            miw={44}
            aria-label="Listen again"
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
          </Text>
        </Group>
        <SimpleGrid cols={{ base: 3, sm: 5 }} spacing="sm">
          {portraits.map((person) => (
            <UnstyledButton key={person.name} aria-label={person.name} onClick={() => pick(person.name)}>
              <Stack gap={4} align="center">
                <Box pos="relative">
                  <Face unitId={unitId} name={person.name} person={person} size={96} />
                  {person.episode && person.cast && (
                    // Both pictures side by side show when the face cut from the episode is not this character.
                    <Avatar
                      src={pictureUrl(unitId, person.name, "cast")}
                      alt={`${person.name}, cast picture`}
                      size={40}
                      radius="xl"
                      pos="absolute"
                      right={-10}
                      bottom={-6}
                    />
                  )}
                </Box>
                <Text size="sm" ta="center">
                  {person.name}
                </Text>
              </Stack>
            </UnstyledButton>
          ))}
        </SimpleGrid>
        <Group gap="xs" align="flex-end" wrap="wrap">
          <Autocomplete
            aria-label={`Name the speaker of line ${line.n}`}
            placeholder="Pick from the cast or type a name"
            data={cast}
            limit={8}
            value={draft}
            maxLength={60}
            onChange={setDraft}
            style={{ flex: "1 1 12rem" }}
            size="md"
          />
          <Button size="md" mih={44} disabled={typed === ""} onClick={() => pick(typed)}>
            Use
          </Button>
        </Group>
      </Stack>
    </Drawer>
  );
}
