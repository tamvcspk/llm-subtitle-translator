import type { GlossaryAddress, GlossaryScope, GlossaryTerm } from "../api/types";

type ScopeTerm = GlossaryScope["terms"][number];
type ScopeRule = GlossaryScope["address_rules"][number];

const lower = (value: string | undefined | null) => (value ?? "").trim().toLowerCase();

/**
 * What the Scope X-ray said about a term of the draft, matched by its source. `undefined` when the saved glossary has no such
 * term (it was added or renamed here, so nothing was said about it yet: it counts as in force until it is saved).
 */
export function scopeOfTerm(scope: GlossaryScope | null, term: Pick<GlossaryTerm, "source">): ScopeTerm | undefined {
  return scope?.terms.find((entry) => lower(entry.source) === lower(term.source));
}

/** The same for a form of address: matched by its pair, whichever way round, and its start. */
export function scopeOfRule(scope: GlossaryScope | null, rule: Pick<GlossaryAddress, "a" | "b" | "from">): ScopeRule | undefined {
  const pair = [lower(rule.a), lower(rule.b)].sort().join("\0");
  return scope?.address_rules.find((entry) => [lower(entry.a), lower(entry.b)].sort().join("\0") === pair && lower(entry.start) === lower(rule.from));
}

/** Is this entry kept out of the prompt of the episode the Scope names? An entry nobody said anything about is not. */
export const isOutside = (entry: { active: boolean } | undefined): boolean => entry !== undefined && !entry.active;
