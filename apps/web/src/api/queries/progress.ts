import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../client";
import { apiGet } from "../route";
import type { AnswerOf } from "../types";
import { useRefreshJobs } from "./refresh";

export type ProgressList = AnswerOf<"/api/progress", "get">;
export type ProgressRow = ProgressList["rows"][number];

const BUSY_MS = 5_000;
const IDLE_MS = 20_000;

const busy = (rows: ReadonlyArray<ProgressRow | null>) => rows.some((row) => row !== null && row.group !== "finished");

/** Every episode with something going on (FR-24.1); asked often while there is open work, seldom otherwise. */
export function useProgress() {
  return useQuery({
    queryKey: ["progress"],
    queryFn: ({ signal }) => apiGet("/api/progress", {}, signal),
    refetchInterval: (query) => (busy(query.state.data?.rows ?? []) ? BUSY_MS : IDLE_MS),
  });
}

export function useUnitProgress(id: number, lang: string) {
  return useQuery({
    queryKey: ["progress", id, lang],
    queryFn: ({ signal }) => apiGet("/api/units/{p1}/progress", { path: { p1: id }, query: { lang } }, signal),
    enabled: lang !== "",
    refetchInterval: (query) => (busy([query.state.data?.row ?? null]) ? BUSY_MS : IDLE_MS),
  });
}

/** Stop everything asked for one episode and language (no model call). */
export function useStopRequest() {
  const refresh = useRefreshJobs();
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ unitId, lang }: { unitId: number; lang: string }) =>
      api<AnswerOf<"/api/units/{p1}/stop", "post">>(`/api/units/${unitId}/stop`, { method: "POST", body: { lang } }),
    onSettled: () => {
      void refresh();
      void client.invalidateQueries({ queryKey: ["unit"] });
    },
  });
}
