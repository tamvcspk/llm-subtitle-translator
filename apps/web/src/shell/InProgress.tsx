import { Anchor, Button, Drawer, Indicator, Stack, Text, Title } from "@mantine/core";
import { Link } from "react-router";
import { useCatalogStatus, useStatus } from "../api/queries";
import { useProgress } from "../api/queries/progress";
import { ProgressLines } from "../components/ProgressLines";
import { GROUP_LABELS, groupLines, headline, type Group } from "../lib/progress";
import { deriveStrip } from "../lib/strip";

const GROUPS: Group[] = ["needs_you", "working", "waiting", "finished"];

/** The button on every page and the sheet behind it: one line per episode (FR-24.2, UX 6.11). */
export function InProgress({ opened, onOpen, onClose }: { opened: boolean; onOpen: () => void; onClose: () => void }) {
  const progress = useProgress();
  const status = useStatus();
  const catalog = useCatalogStatus();
  const rows = progress.data?.rows ?? [];
  const needsYou = (progress.data?.counts.needs_you ?? 0) > 0;
  return (
    <>
      <Indicator color="orange" disabled={!needsYou} ml="auto">
        <Button variant="default" mih={44} onClick={onOpen} aria-haspopup="dialog">
          {headline(progress.data?.counts)}
        </Button>
      </Indicator>
      <Drawer opened={opened} onClose={onClose} position="right" title="In progress" padding="lg">
        <Stack gap="lg">
          {progress.isError && <Text c="red.7">{progress.error.message}</Text>}
          {rows.length === 0 && !progress.isError && <Text c="dimmed">No work running.</Text>}
          {GROUPS.map((group) => {
            const lines = groupLines(rows, group);
            if (lines.length === 0) return null;
            return (
              <Stack key={group} gap="xs" component="section" aria-label={GROUP_LABELS[group]}>
                <Title order={4}>{GROUP_LABELS[group]}</Title>
                <ProgressLines lines={lines} onOpen={onClose} />
              </Stack>
            );
          })}
          <Stack gap={2} aria-label="Status">
            {deriveStrip(status.data, catalog.data).map((item) => (
              <Text key={item.id} size="sm" c={item.notable ? "orange" : "dimmed"}>
                {item.text}
              </Text>
            ))}
            <Anchor component={Link} to="/activity" onClick={onClose} style={{ display: "inline-flex", alignItems: "center", minHeight: 44 }}>
              Open Activity
            </Anchor>
          </Stack>
        </Stack>
      </Drawer>
    </>
  );
}
