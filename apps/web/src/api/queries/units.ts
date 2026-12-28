import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../client";
import { apiGet } from "../route";
import type { AdoptAnswer, AnswerOf } from "../types";
import { keys } from "./keys";
import { useRefreshUnit } from "./refresh";

/** What adopting a variant with its style would flag stale in the other episodes (`dry_run`): the counts only. */
type AdoptImpact = Required<Pick<AdoptAnswer, "stale_now" | "stale_after" | "would_stale">>;

export function useUnit(id: number) {
  return useQuery({
    queryKey: keys.unit(id),
    queryFn: ({ signal }) => api<AnswerOf<"/api/units/{p1}", "get">>(`/api/units/${id}`, { signal }),
    refetchInterval: 15_000,
  });
}

export interface CueQuery {
  lang: string;
  q: string;
  offset: number;
  /** A player time (`00:23:10`): the page that holds it, with `focus` on the cue. */
  at: string;
  limit: number;
}

export function useCues(id: number, query: CueQuery, enabled: boolean) {
  const q = query.q.trim();
  const at = query.at.trim();
  return useQuery({
    queryKey: [...keys.unit(id), "cues", query] as const,
    queryFn: ({ signal }) =>
      apiGet(
        "/api/units/{p1}/cues",
        { path: { p1: id }, query: { lang: query.lang, offset: query.offset, limit: query.limit, q: q || undefined, at: at || undefined } },
        signal,
      ),
    enabled,
    placeholderData: (previous) => previous,
  });
}

export function useUnitContext(id: number, lang: string) {
  return useQuery({
    queryKey: [...keys.unit(id), "context", lang] as const,
    queryFn: ({ signal }) => apiGet("/api/units/{p1}/context", { path: { p1: id }, query: { lang } }, signal),
    enabled: lang !== "",
  });
}

export function useVersions(id: number, lang: string) {
  return useQuery({
    queryKey: [...keys.unit(id), "versions", lang] as const,
    queryFn: ({ signal }) => apiGet("/api/units/{p1}/versions", { path: { p1: id }, query: { lang } }, signal),
    enabled: lang !== "",
  });
}

/** What changed from `against` (default: the version before) to `version`. Read when asked for, never before. */
export function useDiff(id: number, lang: string, version: number | null) {
  return useQuery({
    queryKey: [...keys.unit(id), "diff", lang, version] as const,
    queryFn: ({ signal }) =>
      apiGet("/api/units/{p1}/versions/{p2}/diff", { path: { p1: id, p2: version! }, query: { lang } }, signal),
    enabled: version !== null,
  });
}

export function useCompare(id: number, lang: string, version: number) {
  return useQuery({
    queryKey: [...keys.unit(id), "compare", lang, version] as const,
    queryFn: ({ signal }) =>
      apiGet("/api/units/{p1}/versions/{p2}/compare", { path: { p1: id, p2: version }, query: { lang } }, signal),
    enabled: lang !== "",
    // While a judge job is open its verdicts arrive batch by batch: look again every few seconds, and stop when it ends.
    // A job parked on the day's quota can wait for hours and changes nothing meanwhile: look only once a minute.
    refetchInterval: (query) => {
      const job = query.state.data?.judge?.job;
      return job ? (job.state === "waiting" ? 60_000 : 4000) : false;
    },
  });
}

/** What keeping a variant's style as the series' own would flag stale: a dry run of "Use this version" (UX §4). */
export function useAdoptImpact(id: number, lang: string, version: number, enabled: boolean) {
  return useQuery({
    queryKey: ["adopt-impact", id, lang, version] as const,
    queryFn: ({ signal }) =>
      api<AdoptImpact>(`/api/units/${id}/versions/${version}/adopt`, {
        method: "POST",
        body: { lang, apply_style: true, dry_run: true },
        signal,
      }),
    enabled,
    gcTime: 0,
    staleTime: 0,
    retry: false,
  });
}

export type Winner = "variant" | "current" | "tie";

/**
 * The admin's verdict on a candidate. It is recorded as a quality signal; with `apply` it is acted on: the cues won by
 * the variant become cue edits, and a win of the whole episode adopts the candidate (and, with `apply_style`, its style).
 */
export function useChoose(id: number, version: number) {
  const refresh = useRefreshUnit(id);
  const client = useQueryClient();
  return useMutation({
    mutationFn: (verdict: { lang: string; picks?: Record<string, Winner>; whole?: Winner; apply: boolean; apply_style?: boolean }) =>
      api<AnswerOf<"/api/units/{p1}/versions/{p2}/choose", "post">>(`/api/units/${id}/versions/${version}/choose`, {
        method: "POST",
        body: verdict,
      }),
    onSettled: () => {
      void refresh();
      void client.invalidateQueries({ queryKey: ["style"] });
    },
  });
}

/** Restore an older version: it is written back as a new one, and what was on disk is kept first. No model call. */
export function useRevert(id: number) {
  const refresh = useRefreshUnit(id);
  return useMutation({
    mutationFn: (args: { version: number; lang: string }) =>
      api<AnswerOf<"/api/units/{p1}/versions/{p2}/revert", "post">>(`/api/units/${id}/versions/${args.version}/revert`, {
        method: "POST",
        body: { lang: args.lang },
      }),
    onSettled: () => void refresh(),
  });
}

/** "Use this version": a candidate (a result that was not allowed onto the disk) is written and becomes current. */
export function useAdopt(id: number) {
  const refresh = useRefreshUnit(id);
  return useMutation({
    mutationFn: (args: { version: number; lang: string }) =>
      api<AnswerOf<"/api/units/{p1}/versions/{p2}/adopt", "post">>(`/api/units/${id}/versions/${args.version}/adopt`, {
        method: "POST",
        body: { lang: args.lang },
      }),
    onSettled: () => void refresh(),
  });
}

/** How many cues the target has: one cheap read of the cue list, for a line that says what a range would overwrite. */
export function useCueTotal(id: number, lang: string) {
  return useCues(id, { lang, q: "", offset: 0, at: "", limit: 1 }, lang !== "");
}

/** The voices of an episode (FR-22.6): who speaks, what the faces voted, and what a translation calls each voice. */
export function useUnitSpeakers(id: number) {
  return useQuery({
    queryKey: [...keys.unit(id), "speakers"] as const,
    queryFn: ({ signal }) => apiGet("/api/units/{p1}/speakers", { path: { p1: id } }, signal),
  });
}

type Voices = AnswerOf<"/api/units/{p1}/speakers", "get">;

/** Name a voice (`""` is anonymous on purpose), say "Not sure" (`{ unsure: true }`) or give it back to the faces (`null`). The
 * answer is the page again. No model call. */
export function useNameVoice(id: number) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (args: { label: string; name: string | { unsure: true } | null }) => {
      const path = `/api/units/${id}/speakers/${encodeURIComponent(args.label)}`;
      if (args.name === null) return api<Voices>(path, { method: "DELETE" });
      return api<Voices>(path, { method: "PUT", body: typeof args.name === "string" ? { name: args.name } : args.name });
    },
    onSuccess: (answer) => client.setQueryData([...keys.unit(id), "speakers"], answer),
    onSettled: () => void client.invalidateQueries({ queryKey: [...keys.unit(id), "speakers"] }),
  });
}

type Lines = AnswerOf<"/api/units/{p1}/speakers/{p2}/cues", "get">;

const linesKey = (id: number, label: string) => [...keys.unit(id), "speakers", label, "cues"] as const;

/** Every cue of one voice, read only while the admin tells its people apart line by line (FR-23.4). */
export function useVoiceLines(id: number, label: string) {
  return useQuery({
    queryKey: linesKey(id, label),
    queryFn: ({ signal }) => apiGet("/api/units/{p1}/speakers/{p2}/cues", { path: { p1: id, p2: label } }, signal),
  });
}

/** Name one cue of a voice, or give it back to the voice (`null`). No model call. */
export function useNameLine(id: number, label: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (args: { n: number; name: string | null }) => {
      const path = `/api/units/${id}/speakers/${encodeURIComponent(label)}/cues/${args.n}`;
      if (args.name === null) return api<Lines>(path, { method: "DELETE" });
      return api<Lines>(path, { method: "PUT", body: { name: args.name } });
    },
    onSuccess: (answer) => client.setQueryData(linesKey(id, label), answer),
    // The page of voices says how many lines have a name of their own, and the match by voice counts from them.
    onSettled: () => {
      void client.invalidateQueries({ queryKey: [...keys.unit(id), "speakers"], exact: true });
      void client.invalidateQueries({ queryKey: matchKey(id) });
    },
  });
}

type MatchAnswer = AnswerOf<"/api/units/{p1}/voice-match", "get">;

const matchKey = (id: number) => [...keys.unit(id), "speakers", "voice-match"] as const;

/** What naming lines by voice would do, and what to ask first (FR-23.8). Reading it writes nothing. */
export function useVoiceMatch(id: number) {
  return useQuery({
    queryKey: matchKey(id),
    queryFn: ({ signal }) => apiGet("/api/units/{p1}/voice-match", { path: { p1: id } }, signal),
  });
}

/** Confirm one line from the match panel: the same route as "split by line", for any voice. */
export function useConfirmLine(id: number) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (args: { label: string; n: number; name: string }) =>
      api<Lines>(`/api/units/${id}/speakers/${encodeURIComponent(args.label)}/cues/${args.n}`, {
        method: "PUT",
        body: { name: args.name },
      }),
    onSettled: () => client.invalidateQueries({ queryKey: [...keys.unit(id), "speakers"] }),
  });
}

function useVoiceMatchWrite(id: number, method: "POST" | "DELETE") {
  const client = useQueryClient();
  return useMutation({
    mutationFn: () => api<MatchAnswer>(`/api/units/${id}/voice-match`, { method }),
    onSuccess: (answer) => client.setQueryData(matchKey(id), answer),
    onSettled: () => void client.invalidateQueries({ queryKey: [...keys.unit(id), "speakers"] }),
  });
}

/** Name the lines the match is sure of. No model call. */
export const useApplyVoiceMatch = (id: number) => useVoiceMatchWrite(id, "POST");
/** Take every name given by the match back. */
export const useUndoVoiceMatch = (id: number) => useVoiceMatchWrite(id, "DELETE");

/** One name for the lines of a voice that sound against the faces (FR-23.8). They are no samples. No model call. */
export function useNameGroup(id: number) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: { label: string; voice: string; name: string }) =>
      api<MatchAnswer>(`/api/units/${id}/voice-match/group`, { method: "POST", body }),
    onSuccess: (answer) => client.setQueryData(matchKey(id), answer),
    onSettled: () => void client.invalidateQueries({ queryKey: [...keys.unit(id), "speakers"] }),
  });
}

/** Take a confirmed line of another episode back: it gets no name of its own and stops being a sample. */
export function useRemoveSample(id: number) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (args: { unit_id: number; label: string; n: number }) =>
      api<Lines>(`/api/units/${args.unit_id}/speakers/${encodeURIComponent(args.label)}/cues/${args.n}`, { method: "DELETE" }),
    onSettled: () => client.invalidateQueries({ queryKey: [...keys.unit(id), "speakers"] }),
  });
}

/** Queue the speakers job again, for a track that has no voices of single lines (CPU, no model call). */
export function useFindVoices(id: number) {
  return useMutation({
    mutationFn: () => api<AnswerOf<"/api/units/{p1}/voice-match/detect", "post">>(`/api/units/${id}/voice-match/detect`, { method: "POST" }),
  });
}

type Media = AnswerOf<"/api/units/{unit_id}/media", "get">;

/** Whether the preview video of an episode is ready (P22b); asked again while it is being made. */
export function useUnitMedia(id: number, enabled: boolean) {
  return useQuery({
    queryKey: [...keys.unit(id), "media"] as const,
    queryFn: ({ signal }) => apiGet("/api/units/{unit_id}/media", { path: { unit_id: id } }, signal),
    enabled,
    refetchInterval: (query) => (["queued", "running"].includes(query.state.data?.state ?? "") ? 5000 : false),
  });
}

/** Ask for the preview video to be made: a job on the CPU lane, no model call. */
export function usePrepareMedia(id: number) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: () => api<Media>(`/api/units/${id}/media`, { method: "POST" }),
    onSuccess: (answer) => client.setQueryData([...keys.unit(id), "media"], answer),
  });
}
