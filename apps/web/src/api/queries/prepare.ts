import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../client";
import { apiGet } from "../route";
import type { AnswerOf } from "../types";
import { keys } from "./keys";

export type Preparation = AnswerOf<"/api/units/{p1}/prepare", "get">;

const prepareKey = (id: number, lang: string) => [...keys.unit(id), "prepare", lang] as const;

/** "Review first, then translate" (FR-23.5): where the episode stands. Asked again every few seconds while it is being prepared. */
export function usePreparation(id: number, lang: string) {
  return useQuery({
    queryKey: prepareKey(id, lang),
    queryFn: ({ signal }) => apiGet("/api/units/{p1}/prepare", { path: { p1: id }, query: { lang } }, signal),
    enabled: lang !== "",
    refetchInterval: (query) => (query.state.data?.state === "preparing" ? 5_000 : false),
  });
}

function useWrite<B>(id: number, lang: string, method: "PUT" | "POST", path: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: B) => api<Preparation>(`/api/units/${id}/${path}`, { method, body: { ...body, lang } }),
    onSuccess: (answer) => client.setQueryData(prepareKey(id, lang), answer),
  });
}

export const usePreparationStep = (id: number, lang: string) => useWrite<{ step: string }>(id, lang, "PUT", "prepare");

/** The admin's own address rule for a pair that has none. No model call. */
export const useSetAddress = (id: number, lang: string) =>
  useWrite<{ a: string; b: string; a_to_b: string; b_to_a: string }>(id, lang, "POST", "prepare/address");

export function useDismissPreparation(id: number, lang: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: () => api<{ ok: boolean }>(`/api/units/${id}/prepare?lang=${encodeURIComponent(lang)}`, { method: "DELETE" }),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: prepareKey(id, lang) });
      void client.invalidateQueries({ queryKey: ["progress"] });
    },
  });
}
