import { useMutation, useQuery } from "@tanstack/react-query";
import { api } from "../client";
import { apiGet } from "../route";
import type { AnswerOf } from "../types";
import { keys } from "./keys";
import { useRefreshUnit } from "./refresh";

export function useCorrections(id: number, lang: string) {
  return useQuery({
    queryKey: [...keys.unit(id), "corrections", lang] as const,
    queryFn: ({ signal }) => apiGet("/api/units/{p1}/corrections", { path: { p1: id }, query: { lang } }, signal),
    enabled: lang !== "",
  });
}

/** Every line changed in Edit mode, saved as one version (P22a). Refused with 409 when the file is no longer `base`. */
export function useSaveCues(id: number) {
  const refresh = useRefreshUnit(id);
  return useMutation({
    mutationFn: (save: { lang: string; base: string; edits: Array<{ cue: number; text: string; start_ms?: number; end_ms?: number }> }) =>
      api<AnswerOf<"/api/units/{p1}/corrections", "post">>(`/api/units/${id}/corrections`, {
        method: "POST",
        body: { lang: save.lang, kind: "cue_edit", scope: "episode", base_sha256: save.base, payload: { edits: save.edits } },
      }),
    // Awaited: the list shows the new file before the next line can be typed over the old one.
    onSettled: () => refresh(),
  });
}

export type CorrectionScope = "episode" | "forward" | "series";

export interface NewCorrection {
  lang: string;
  kind: "term" | "address" | "note" | "cue_edit";
  scope: CorrectionScope;
  payload: Record<string, unknown>;
}

/** Add a correction. It costs nothing now: it acts on the next retranslation (a cue edit writes a version at once). */
export function useAddCorrection(id: number) {
  const refresh = useRefreshUnit(id);
  return useMutation({
    mutationFn: (correction: NewCorrection) =>
      api<AnswerOf<"/api/units/{p1}/corrections", "post">>(`/api/units/${id}/corrections`, { method: "POST", body: correction }),
    onSettled: () => void refresh(),
  });
}

/** Take a correction off; for a cue edit that unlocks the cue and leaves the file as it is. */
export function useRemoveCorrection(id: number) {
  const refresh = useRefreshUnit(id);
  return useMutation({
    mutationFn: (correctionId: number) =>
      api<AnswerOf<"/api/units/{p1}/corrections/{p2}/remove", "post">>(`/api/units/${id}/corrections/${correctionId}/remove`, { method: "POST", body: {} }),
    onSettled: () => void refresh(),
  });
}

/** Delete the target file; the version stays in History and can be restored. */
export function useRemoveOutput(id: number) {
  const refresh = useRefreshUnit(id);
  return useMutation({
    mutationFn: (lang: string) => api<AnswerOf<"/api/units/{p1}/output/remove", "post">>(`/api/units/${id}/output/remove`, { method: "POST", body: { lang } }),
    onSettled: () => void refresh(),
  });
}
