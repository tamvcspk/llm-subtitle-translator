import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../client";
import { apiGet } from "../route";
import type { AnswerOf } from "../types";
import { keys } from "./keys";

export type WatchAnswer = AnswerOf<"/api/units/{p1}/watch", "get">;
export type FlagReason = "" | "address" | "meaning" | "name" | "timing";

const watchKey = (id: number, lang: string) => [...keys.unit(id), "watch", lang] as const;

/** Every line of the episode at once: the player needs the one for any moment. */
export function useWatchCues(id: number, lang: string) {
  return useQuery({
    queryKey: [...keys.unit(id), "cues", "watch", lang] as const,
    queryFn: ({ signal }) => apiGet("/api/units/{p1}/cues", { path: { p1: id }, query: { lang, offset: 0, limit: 5000 } }, signal),
    enabled: lang !== "",
  });
}

export function useWatch(id: number, lang: string) {
  return useQuery({
    queryKey: watchKey(id, lang),
    queryFn: ({ signal }) => apiGet("/api/units/{p1}/watch", { path: { p1: id }, query: { lang } }, signal),
    enabled: lang !== "",
  });
}

/** Mark a line, or take the mark off (`reason: null`). No model call; no file changes. */
export function useFlag(id: number, lang: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ n, reason }: { n: number; reason: FlagReason | null }) =>
      reason === null
        ? api<WatchAnswer>(`/api/units/${id}/flags/${n}?lang=${encodeURIComponent(lang)}`, { method: "DELETE" })
        : api<WatchAnswer>(`/api/units/${id}/flags/${n}`, { method: "PUT", body: { lang, reason } }),
    onSuccess: (answer) => client.setQueryData(watchKey(id, lang), answer),
  });
}

/** Who says one line, told on the player: a confirmed sample of that person (P22c2). Nothing is matched again. */
export function useSaySpeaker(id: number, lang: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ voice, n, name }: { voice: string; n: number; name: string }) =>
      api<unknown>(`/api/units/${id}/speakers/${encodeURIComponent(voice)}/cues/${n}`, { method: "PUT", body: { name } }),
    onSettled: () =>
      Promise.all([
        client.invalidateQueries({ queryKey: watchKey(id, lang) }),
        client.invalidateQueries({ queryKey: [...keys.unit(id), "speakers"] }),
      ]),
  });
}

export interface Peaks {
  per_second: number;
  peaks: number[];
}

export function usePeaks(id: number, enabled: boolean) {
  return useQuery({
    queryKey: [...keys.unit(id), "peaks"] as const,
    queryFn: ({ signal }) => api<Peaks>(`/api/units/${id}/media/peaks`, { signal }),
    enabled,
    retry: false,
  });
}
