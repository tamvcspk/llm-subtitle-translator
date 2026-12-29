import { Alert, Button, Group, Text } from "@mantine/core";
import { Link, useLocation } from "react-router";
import { usePreparation } from "../api/queries";

/** What the page of an episode says while it is reviewed before being translated (FR-23.5). */
export function PreparationBanner({ unitId, lang }: { unitId: number; lang: string }) {
  const preparation = usePreparation(unitId, lang);
  const { pathname } = useLocation();
  const state = preparation.data?.state;
  if (state === undefined || state === "none" || pathname.endsWith("/review")) return null;
  return (
    <Alert color={state === "ready" ? "green" : "blue"}>
      <Group justify="space-between" wrap="wrap" gap="xs">
        <Text size="sm" fw={600}>
          {state === "ready" ? "Ready for review" : "Preparing for review…"}
        </Text>
        <Button component={Link} to={`/unit/${unitId}/review?lang=${encodeURIComponent(lang)}`} variant="default" mih={44}>
          Review
        </Button>
      </Group>
    </Alert>
  );
}
