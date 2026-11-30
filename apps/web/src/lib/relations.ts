import type { GlossaryAddress, GlossaryDoc } from "../api/types";
import { isGenericAddress } from "./address";
import { canonicalNames, comparePosition } from "./glossary";

/** The forms of address people reach for first (UX §4.2): `self–other`, said by the one who speaks. */
export const PRESETS = ["con–mẹ", "em–anh", "em–cô", "tớ–cậu", "tôi–ông", "anh–em"] as const;

const lower = (value: string | undefined) => (value ?? "").trim().toLowerCase();

/**
 * The other way round of a `self–other` form, as a suggestion only: `em–anh` → `anh–em`. That is right for a pair that is
 * symmetrical and wrong for one that is not (`ta–cậu` is not answered by `cậu–ta`), so the console says it is a guess and never
 * fills a box that already says something. Nothing is asked of a model. `null` when the text is not two words with a dash.
 */
export function mirror(form: string | undefined): string | null {
  const parts = (form ?? "").trim().split(/\s*[–-]\s*/);
  return parts.length === 2 && parts[0] !== "" && parts[1] !== "" ? `${parts[1]}–${parts[0]}` : null;
}

/** One rule of the glossary seen from one character: who the partner is and which of its two boxes is the focus character's own. */
export interface Pair {
  /** Position in `address_rules`. */
  index: number;
  rule: GlossaryAddress;
  partner: string;
  /** The rule's field that says what the focus character calls the partner; the other says what the partner calls them. */
  self: "a_to_b" | "b_to_a";
  other: "a_to_b" | "b_to_a";
  /** A name of the pair is a form of address ("Mom"), not a person (D-02): kept and shown, never decided for the admin. */
  generic: boolean;
}

/**
 * The rules that name `focus` (an alias counts as the character, P19b). Partners keep the order of the glossary (first rule seen
 * first); the stages of one partner follow the story, by `from`, not the order they were saved in (R2).
 */
export function pairsOf(doc: GlossaryDoc, focus: string): Pair[] {
  const canon = canonicalNames(doc.characters);
  const me = lower(canon(focus));
  const out: Pair[] = [];
  (doc.address_rules ?? []).forEach((rule, index) => {
    const isA = lower(canon(rule.a)) === me;
    const isB = lower(canon(rule.b)) === me;
    if (!isA && !isB) return;
    const partner = isA ? rule.b : rule.a;
    out.push({
      index,
      rule,
      partner: canon(partner) || partner,
      self: isA ? "a_to_b" : "b_to_a",
      other: isA ? "b_to_a" : "a_to_b",
      generic: isGenericAddress(partner),
    });
  });
  const firstSeen = new Map<string, number>();
  out.forEach((pair, i) => {
    const key = lower(pair.partner);
    if (!firstSeen.has(key)) firstSeen.set(key, i);
  });
  return out.sort(
    (x, y) =>
      firstSeen.get(lower(x.partner))! - firstSeen.get(lower(y.partner))! ||
      comparePosition(x.rule.from, y.rule.from) ||
      x.index - y.index,
  );
}

export interface Focus {
  name: string;
  pairs: number;
  /** A rule of this character names a form of address ("Mom"). */
  warning: boolean;
}

/** Who can be the focus: the characters of the glossary and everyone a rule names, those in the episode's `cast` first. */
export function focusChoices(doc: GlossaryDoc, cast: readonly string[] = []): Focus[] {
  const canon = canonicalNames(doc.characters);
  const seen = new Map<string, string>();
  const add = (name: string | undefined) => {
    const own = canon(name ?? "");
    if (own && !seen.has(lower(own))) seen.set(lower(own), own);
  };
  (doc.characters ?? []).forEach((character) => add(character.name));
  for (const rule of doc.address_rules ?? []) {
    add(rule.a);
    add(rule.b);
  }
  const inCast = new Set(cast.map(lower));
  const all = [...seen.values()].map((name) => {
    const pairs = pairsOf(doc, name);
    return { name, pairs: pairs.length, warning: pairs.some((pair) => pair.generic) || isGenericAddress(name) };
  });
  const rank = (focus: Focus) => (inCast.has(lower(focus.name)) ? 0 : 1);
  return all.map((focus, order) => ({ focus, order })).sort((x, y) => rank(x.focus) - rank(y.focus) || x.order - y.order).map(({ focus }) => focus);
}

/** The rule with the focus character's own box (`self`) or the partner's (`other`) set. */
export function withForm(rule: GlossaryAddress, field: "a_to_b" | "b_to_a", value: string): GlossaryAddress {
  return { ...rule, [field]: value };
}

/** A new rule for `focus` and `partner`, written with the focus character as `a`. */
export function newPair(focus: string, partner: string): GlossaryAddress {
  return { a: focus.trim(), b: partner.trim() };
}
