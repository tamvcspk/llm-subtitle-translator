import { useMutation, useQuery } from "@tanstack/react-query";
import { api } from "../client";
import { apiGet, ownerUrl } from "../route";
import type { AnswerOf, CharacterCard, GlossaryAnswer, GlossaryBulkSaved, GlossaryChange, GlossaryDoc, GlossaryHistory, GlossarySave, StyleImpact } from "../types";
import { useRefreshStyle } from "./refresh";
import type { StyleOwner } from "./style";

/** How often an open glossary is read again, so what Research, Triage or another tab wrote shows up while a draft is open (FR-10.6.3). */
const GLOSSARY_CHECK_MS = 60_000;

export function useGlossary(owner: StyleOwner | null, lang: string) {
  return useQuery({
    queryKey: ["glossary", owner, lang] as const,
    queryFn: ({ signal }) => api<GlossaryAnswer>(ownerUrl(owner!, "glossary", { lang }), { signal }),
    enabled: owner !== null && lang !== "",
    refetchInterval: GLOSSARY_CHECK_MS,
  });
}

/** Scope X-ray of one episode (FR-10.6.4): what of the SAVED glossary reaches its prompt, and why. Reads only; no call is made to the network or a model. */
export function useGlossaryScope(seriesId: number, lang: string, unitId: number | null) {
  return useQuery({
    queryKey: ["glossary", "scope", seriesId, lang, unitId] as const,
    queryFn: ({ signal }) => apiGet("/api/series/{p1}/glossary/scope", { path: { p1: seriesId }, query: { lang, unit_id: unitId! } }, signal),
    enabled: unitId !== null && lang !== "",
  });
}

/** The draft as the one Save sends it (FR-10.6.1): the glossary the draft was made on, and the whole document. */
export interface BulkGlossary {
  base_version: number;
  doc: GlossaryDoc;
  /** The cards written (new, or different from the ones the draft was made on) and the names to delete. */
  cards?: CharacterCard[];
  delete_cards?: string[];
}

/**
 * What the one Save would flag stale: a dry run of the route that saves, so the number and the save cannot differ. Refused with a
 * `409` when the glossary is at another version than `base_version` (also here, so a count is never made on an old base); the caller
 * reads the glossary again and merges.
 */
export function useBulkDryRun(owner: StyleOwner, lang: string, body: BulkGlossary | null, enabled: boolean) {
  return useQuery({
    queryKey: ["glossary-impact", owner, lang, body] as const,
    queryFn: ({ signal }) =>
      api<GlossaryBulkSaved>(ownerUrl<"glossary/bulk", "put">(owner, "glossary/bulk", { lang }), {
        method: "PUT",
        body: { ...body, dry_run: true },
        signal,
      }),
    enabled: enabled && body !== null,
    gcTime: 0,
    staleTime: 0,
    retry: false,
  });
}

/** The one Save of the glossary workspace; the worker writes it in one transaction or not at all. */
export function useBulkSaveGlossary(owner: StyleOwner, lang: string) {
  const refresh = useRefreshStyle();
  return useMutation({
    mutationFn: (body: BulkGlossary) =>
      api<GlossaryBulkSaved>(ownerUrl<"glossary/bulk", "put">(owner, "glossary/bulk", { lang }), { method: "PUT", body }),
    onSettled: () => void refresh(),
  });
}

/** A glossary as the form holds it, or as YAML text pasted into Import. */
export type GlossaryBody = { doc: GlossaryDoc } | { yaml: string };

/** What saving this glossary would flag stale: a dry run that counts, stores nothing and costs no model call (UX §6.2). A glossary the worker refuses is an error that names the path. */
export function useGlossaryDryRun(owner: StyleOwner, lang: string, body: GlossaryBody | null, enabled: boolean) {
  return useQuery({
    queryKey: ["glossary-impact", owner, lang, body] as const,
    queryFn: ({ signal }) =>
      api<GlossarySave>(ownerUrl<"glossary", "put">(owner, "glossary", { lang }), {
        method: "PUT",
        body: { ...body, dry_run: true },
        signal,
      }),
    enabled: enabled && body !== null,
    gcTime: 0,
    staleTime: 0,
    retry: false,
  });
}

export function useSaveGlossary(owner: StyleOwner, lang: string) {
  const refresh = useRefreshStyle();
  return useMutation({
    mutationFn: (body: GlossaryBody) =>
      api<GlossarySave>(ownerUrl<"glossary", "put">(owner, "glossary", { lang }), { method: "PUT", body }),
    onSettled: () => void refresh(),
  });
}

export function useGlossaryHistory(owner: StyleOwner, lang: string, enabled: boolean) {
  return useQuery({
    queryKey: ["glossary", owner, lang, "history"] as const,
    queryFn: ({ signal }) =>
      api<GlossaryHistory>(ownerUrl(owner, "glossary/history", { lang }), { signal }),
    enabled,
    gcTime: 0,
  });
}

/** What restoring a version would flag stale: a dry run that counts, restores nothing and costs no model call. */
export function useRestoreImpact(owner: StyleOwner, lang: string, version: number | null) {
  return useQuery({
    queryKey: ["glossary-restore-impact", owner, lang, version] as const,
    queryFn: ({ signal }) =>
      api<GlossaryChange>(ownerUrl<"glossary/restore", "post">(owner, "glossary/restore"), { method: "POST", body: { lang, version, dry_run: true }, signal }),
    enabled: version !== null,
    gcTime: 0,
    staleTime: 0,
    retry: false,
  });
}

/** Put an earlier state back as a new save; the one it replaces goes to the history, so this can be undone. */
export function useRestoreGlossary(owner: StyleOwner, lang: string) {
  const refresh = useRefreshStyle();
  return useMutation({
    mutationFn: (version: number) =>
      api<GlossaryChange & { restored: number }>(ownerUrl<"glossary/restore", "post">(owner, "glossary/restore"), { method: "POST", body: { lang, version } }),
    onSettled: () => void refresh(),
  });
}

export interface CopyArgs {
  from_series: number;
  merge: boolean;
}

/** What copying another series' glossary would flag stale: a dry run that counts, copies nothing and costs no model call. */
export function useCopyImpact(seriesId: number, lang: string, args: CopyArgs | null) {
  return useQuery({
    queryKey: ["glossary-copy-impact", seriesId, lang, args] as const,
    queryFn: ({ signal }) =>
      api<AnswerOf<"/api/series/{p1}/glossary/copy", "post">>(`/api/series/${seriesId}/glossary/copy`, {
        method: "POST",
        body: { lang, ...args, dry_run: true },
        signal,
      }),
    enabled: args !== null,
    gcTime: 0,
    staleTime: 0,
    retry: false,
  });
}

/** Copy another series' glossary into this one: a copy, not a link (series only; a movie has no copy). */
export function useCopyGlossary(seriesId: number, lang: string) {
  const refresh = useRefreshStyle();
  return useMutation({
    mutationFn: (args: CopyArgs) =>
      api<AnswerOf<"/api/series/{p1}/glossary/copy", "post">>(`/api/series/${seriesId}/glossary/copy`, { method: "POST", body: { lang, ...args } }),
    onSettled: () => void refresh(),
  });
}

/** What saving a card would flag stale; `replaces` is the name it had when it is renamed. */
export function useCardImpact(owner: StyleOwner, lang: string, request: { card: CharacterCard; replaces?: string } | null, enabled: boolean) {
  return useQuery({
    queryKey: ["card-impact", owner, lang, request] as const,
    queryFn: ({ signal }) =>
      api<StyleImpact>(ownerUrl<"cards", "put">(owner, "cards", { lang }), {
        method: "PUT",
        body: { ...request, dry_run: true },
        signal,
      }),
    enabled: enabled && request !== null,
    gcTime: 0,
    staleTime: 0,
    retry: false,
  });
}
