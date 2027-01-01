import { Anchor, Stack, Text } from "@mantine/core";
import { Link } from "react-router";
import type { RowLine } from "../lib/progress";

/** One episode (or one series that waits as a whole) per line, each opening its page. */
export function ProgressLines({ lines, onOpen }: { lines: RowLine[]; onOpen?: () => void }) {
  return (
    <Stack component="ul" gap="xs" m={0} p={0} style={{ listStyle: "none" }}>
      {lines.map((line) => (
        <li key={line.key}>
          <Anchor component={Link} to={line.to} onClick={onOpen} c="inherit" style={{ display: "block", minHeight: 44 }}>
            <Text size="sm" fw={600}>
              {line.title}
            </Text>
            <Text size="sm" c="dimmed">
              {line.text}
            </Text>
          </Anchor>
        </li>
      ))}
    </Stack>
  );
}
