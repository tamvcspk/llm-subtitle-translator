import { Group, NativeSelect, Stack, Text, TextInput } from "@mantine/core";
import type { CSSProperties } from "react";
import { minuteOptions } from "../../lib/unit";

// Longer than an episode: the picker is for where in it a change starts, and the catalog does not know how long one is.
const MINUTES = minuteOptions(120 * 60_000).slice(1);

/**
 * A place in the story (`S01E06`, or `S01E06 00:32:00`) picked, not typed: the episode, then the minute in it. A stored value
 * the lists do not hold (seconds, an episode the catalog lost) stays offered as it is. With no episode list (a catalog not
 * read yet) there is nothing to pick from and the box stays a text box.
 */
export function PositionPicker({
  label,
  value,
  episodes,
  onChange,
  error,
  description,
  style,
}: {
  label: string;
  value: string;
  episodes: readonly string[];
  onChange: (value: string) => void;
  error?: string | null;
  description?: string;
  style?: CSSProperties;
}) {
  if (episodes.length === 0) {
    return (
      <TextInput label={label} description={description} placeholder="S01E06" value={value} error={error} onChange={(event) => onChange(event.currentTarget.value)} style={style} />
    );
  }
  const [episode = "", time = ""] = value.trim().split(/\s+/, 2);
  const chosen = episode.toUpperCase();
  const listed = chosen === "" || episodes.includes(chosen) ? episodes : [chosen, ...episodes];
  const times = time === "" || MINUTES.some((minute) => minute.value === time) ? MINUTES : [{ value: time, label: time }, ...MINUTES];
  return (
    <Stack gap={4} style={style}>
      <Group gap="xs" align="flex-end" wrap="nowrap">
        <NativeSelect
          label={label}
          description={description}
          size="md"
          value={chosen}
          // Another episode starts at its beginning: a minute of the old one says nothing about it.
          onChange={(event) => onChange(event.currentTarget.value)}
          data={[{ value: "", label: "—" }, ...listed.map((name) => ({ value: name, label: name }))]}
          style={{ flex: "1 1 7rem" }}
        />
        <NativeSelect
          aria-label={`${label}, time`}
          size="md"
          disabled={chosen === ""}
          value={time}
          onChange={(event) => onChange(event.currentTarget.value ? `${chosen} ${event.currentTarget.value}` : chosen)}
          data={[{ value: "", label: "Its start" }, ...times]}
          style={{ flex: "1 1 6rem" }}
        />
      </Group>
      {error && (
        <Text size="xs" c="red" role="alert">
          {error}
        </Text>
      )}
    </Stack>
  );
}
