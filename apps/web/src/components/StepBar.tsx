import { ActionIcon, Alert, Button, Card, Group, Stack, Text } from "@mantine/core";
import { IconCheck, IconCircle, IconCircleDot, IconClock, IconExclamationMark, IconUser, IconX } from "@tabler/icons-react";
import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { Link, useLocation } from "react-router";
import { usePreparation } from "../api/queries";
import { keys } from "../api/queries/keys";
import { useStopRequest, type ProgressRow } from "../api/queries/progress";
import { describeRow, isSeen, markSeen, STEP_LABELS, unitPath } from "../lib/progress";
import { EstimateSheet, type EstimateRequest } from "./EstimateSheet";

const MARKS: Record<ProgressRow["steps"][number]["state"], { icon: ReactNode; color: string; word: string }> = {
  todo: { icon: <IconCircle size={14} />, color: "dimmed", word: "to do" },
  active: { icon: <IconCircleDot size={14} />, color: "blue", word: "running" },
  waiting: { icon: <IconClock size={14} />, color: "dimmed", word: "waiting" },
  needs_you: { icon: <IconUser size={14} />, color: "orange", word: "needs you" },
  failed: { icon: <IconExclamationMark size={14} />, color: "red", word: "failed" },
  done: { icon: <IconCheck size={14} />, color: "teal", word: "done" },
};

/** The steps of what was asked for one episode, what is happening now and what can be done about it (UX 6.11). */
export function StepBar({ unitId, row }: { unitId: number; row: ProgressRow | null }) {
  const client = useQueryClient();
  const { pathname } = useLocation();
  const stop = useStopRequest();
  const [estimating, setEstimating] = useState<EstimateRequest | null>(null);
  const [, setClosed] = useState(0);

  const needsReview = row?.group === "needs_you" && row.steps.some((step) => step.id === "review" && step.state === "needs_you");
  // Only "Skip and translate" needs the catalog item of the episode.
  const itemId = usePreparation(unitId, needsReview ? row.lang : "").data?.item_id ?? null;

  // A translation that has just landed changes the header and the tabs of the page under this bar.
  const landed = row ? `${row.version ?? ""}:${row.group}` : "";
  const before = useRef(landed);
  useEffect(() => {
    if (before.current === landed) return;
    before.current = landed;
    void client.invalidateQueries({ queryKey: keys.unit(unitId) });
  }, [client, landed, unitId]);

  if (!row || isSeen(row)) {
    return <EstimateSheet request={estimating} onClose={() => setEstimating(null)} />;
  }

  const failedTranslation = row.steps.some((step) => step.id === "translate" && step.state === "failed");
  const jobId = row.job_ids[0];
  const action = `${row.label || row.title}`;

  return (
    <Card withBorder padding="sm" aria-label="Progress">
      <Stack gap="xs">
        <Group component="ol" gap="md" wrap="wrap" m={0} p={0} style={{ listStyle: "none" }}>
          {row.steps.map((step) => (
            <Group component="li" key={step.id} gap={4} wrap="nowrap" c={MARKS[step.state].color} aria-label={`${STEP_LABELS[step.id]}: ${MARKS[step.state].word}`}>
              {MARKS[step.state].icon}
              <Text size="sm" fw={step.id === row.stage ? 700 : 400}>
                {STEP_LABELS[step.id]}
              </Text>
            </Group>
          ))}
        </Group>
        <Group justify="space-between" wrap="wrap" gap="xs">
          <Text size="sm" style={{ flex: "1 1 16rem" }}>
            {describeRow(row)}
          </Text>
          <Group gap="xs">
            {row.group === "working" && !row.stopping && (
              <Button variant="default" mih={44} loading={stop.isPending} onClick={() => stop.mutate({ unitId, lang: row.lang })}>
                Stop
              </Button>
            )}
            {row.group === "waiting" && (
              <>
                {row.wait_reason === "context" && jobId && (
                  <Button
                    mih={44}
                    onClick={() => setEstimating({ action: `Request ${row.missing_units.join(", ") || "the earlier episodes"}`, prerequisites: { job_id: jobId } })}
                  >
                    Request {row.missing_units.join(", ") || "the earlier episodes"}…
                  </Button>
                )}
                <Button variant="default" mih={44} loading={stop.isPending} onClick={() => stop.mutate({ unitId, lang: row.lang })}>
                  Cancel
                </Button>
              </>
            )}
            {needsReview && (
              <>
                {itemId !== null && (
                  <Button
                    variant="default"
                    mih={44}
                    onClick={() => setEstimating({ action: `Translate · ${action}`, selector: { items: [itemId], languages: [row.lang] } })}
                  >
                    Skip and translate…
                  </Button>
                )}
                {!pathname.endsWith("/review") && (
                  <Button component={Link} to={unitPath(row, "review")} mih={44}>
                    {row.error ? "Go on without" : "Review"}
                  </Button>
                )}
              </>
            )}
            {row.group === "needs_you" && row.error && jobId && (
              <Button
                variant={failedTranslation ? "filled" : "default"}
                mih={44}
                onClick={() => setEstimating({ action: `Retry · ${action}`, retry: { job_id: jobId } })}
              >
                Retry…
              </Button>
            )}
            {row.group === "finished" && (
              <>
                <Button component={Link} to={unitPath(row, "watch")} mih={44} onClick={() => markSeen(row)}>
                  Watch
                </Button>
                <ActionIcon
                  variant="subtle"
                  size={44}
                  aria-label="Close progress"
                  onClick={() => {
                    markSeen(row);
                    setClosed((count) => count + 1);
                  }}
                >
                  <IconX size={18} />
                </ActionIcon>
              </>
            )}
          </Group>
        </Group>
        {stop.isError && <Alert color="red">{stop.error.message}</Alert>}
      </Stack>
      <EstimateSheet request={estimating} onClose={() => setEstimating(null)} />
    </Card>
  );
}
