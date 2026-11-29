import type { CharacterCard, GlossaryAddress, GlossaryCharacter, GlossaryDoc, GlossaryTerm } from "../api/types";
import { cleanDoc } from "./glossary";

/**
 * The three-way merge of a glossary draft (P20a, FR-10.6.3, D-09): `base` is the glossary the draft was made on, `theirs` the
 * one the worker has now (Research, Triage or another tab wrote it) and `mine` the draft. Pure and with no idea of where the
 * three came from, so a table of cases tests all of it.
 *
 * Items are keyed, never matched by position: a term by its `source`, a character by its `name`, a form of address by its
 * unordered pair and `from`; the style is one text. An item one side changed is taken as that side has it; one both sides
 * changed in different fields is combined; one both sides changed in the same field to different values (or one side removed
 * and the other changed, or both added with different content) is a **conflict**, listed once with its three states. A conflict
 * is not decided here: `merged` carries the draft's own state for it until the admin chooses (`takeTheirs` applies the other).
 */

export type Section = "style" | "terms" | "characters" | "address_rules" | "cards";

type Item = Record<string, unknown>;

/** What the admin sees of one entry: where it lives, what it is called and how each of the three says it. */
export interface Conflict {
  /** `section:key`, stable while the conflict stays. */
  id: string;
  section: Section;
  key: string;
  label: string;
  /** `undefined` where that side has no such entry (it was added, or it was removed). */
  base: Item | undefined;
  theirs: Item | undefined;
  mine: Item | undefined;
}

/** An entry the worker's glossary changed that the draft took over without a clash. */
export interface Change {
  id: string;
  section: Section;
  key: string;
  label: string;
  kind: "added" | "edited" | "removed";
}

export interface MergeResult {
  merged: GlossaryDoc;
  /** What the other side changed and the draft now has (for the "Glossary updated" notice). */
  changed: Change[];
  conflicts: Conflict[];
}

interface Kind<T> {
  section: Exclude<Section, "style">;
  /** The fields compared one by one; an entry is the sum of them. */
  fields: readonly (keyof T & string)[];
  keyOf: (item: T) => string;
  label: (item: T) => string;
  /** The entry turned to say the same thing the way `like` writes it (a pair written the other way round), when that differs. */
  orient?: (item: T, like: T) => T;
}

const norm = (value: string | undefined): string => (value ?? "").trim().toLowerCase();

const TERMS: Kind<GlossaryTerm> = {
  section: "terms",
  fields: ["source", "target", "aliases", "locked", "note", "from", "until"],
  keyOf: (term) => norm(term.source),
  label: (term) => term.source,
};
const CHARACTERS: Kind<GlossaryCharacter> = {
  section: "characters",
  fields: ["name", "target", "gender", "description", "aliases"],
  keyOf: (character) => norm(character.name),
  label: (character) => character.name,
};
const ADDRESS: Kind<GlossaryAddress> = {
  section: "address_rules",
  fields: ["a", "b", "a_to_b", "b_to_a", "from", "until", "note"],
  // (A, B) and (B, A) are one pair, as the worker and the page treat them; `from` tells the stages of a pair apart.
  keyOf: (rule) => `${[norm(rule.a), norm(rule.b)].sort().join("\0")}\0${norm(rule.from)}`,
  label: (rule) => `${rule.a} ↔ ${rule.b}${rule.from ? ` from ${rule.from}` : ""}`,
  // "A calls B" and "B calls A" swap with the names: a pair only written the other way round is the same rule, not a change.
  orient: (rule, like) =>
    norm(rule.a) === norm(like.b) && norm(rule.b) === norm(like.a) && norm(rule.a) !== norm(rule.b)
      ? { ...rule, a: rule.b, b: rule.a, a_to_b: rule.b_to_a, b_to_a: rule.a_to_b }
      : rule,
};

/** A character's Voice (P12, FR-18): the card a name has next to its entry in the glossary. Keyed by the name, like the entry. */
const CARDS: Kind<CharacterCard> = {
  section: "cards",
  fields: ["name", "aliases", "speech", "address", "catchphrases", "samples", "style", "always"],
  keyOf: (card) => norm(card.name),
  label: (card) => card.name,
};

/** A field as it is compared: nothing, an empty list, `false` and blank text are the same "not said". */
function said(value: unknown): unknown {
  if (value === undefined || value === null || value === false || value === "") return null;
  if (typeof value === "string") return value.trim() || null;
  if (Array.isArray(value)) return value.length === 0 ? null : value;
  return value;
}

/** JSON with the keys of every object in order, so two objects that say the same thing compare equal (a style written in another order). */
function stable(value: unknown): string {
  return JSON.stringify(value, (_key, v: unknown) =>
    v && typeof v === "object" && !Array.isArray(v)
      ? Object.fromEntries(Object.entries(v as Record<string, unknown>).sort(([x], [y]) => (x < y ? -1 : x > y ? 1 : 0)))
      : v,
  );
}

const same = (a: unknown, b: unknown): boolean => stable(said(a)) === stable(said(b));

function sameItem<T extends object>(kind: Kind<T>, a: T | undefined, b: T | undefined): boolean {
  if (a === undefined || b === undefined) return a === b;
  return kind.fields.every((field) => same(a[field], b[field]));
}

/** The key of each entry of a list, in order (`null` for an entry nobody named yet). Two entries with one key (a term written for two windows) are told apart by their order: `kyber`, `kyber#2`. */
function keysOf<T extends object>(kind: Kind<T>, list: readonly T[] | undefined): Array<string | null> {
  const seen = new Map<string, number>();
  return (list ?? []).map((item) => {
    const base = kind.keyOf(item);
    if (base.replaceAll("\0", "") === "") return null; // an entry the admin added and has not named: nobody else can have the same one
    const n = (seen.get(base) ?? 0) + 1;
    seen.set(base, n);
    return n === 1 ? base : `${base}#${n}`;
  });
}

function keyed<T extends object>(kind: Kind<T>, list: readonly T[] | undefined): { map: Map<string, T>; order: string[]; blank: T[] } {
  const map = new Map<string, T>();
  const order: string[] = [];
  const blank: T[] = [];
  keysOf(kind, list).forEach((key, index) => {
    const item = list![index]!;
    if (key === null) blank.push(item);
    else {
      map.set(key, item);
      order.push(key);
    }
  });
  return { map, order, blank };
}

function mergeEntries<T extends object>(
  kind: Kind<T>,
  base: readonly T[] | undefined,
  theirs: readonly T[] | undefined,
  mine: readonly T[] | undefined,
  skip: ReadonlySet<string>,
): { list: T[]; changed: Change[]; conflicts: Conflict[] } {
  const b = keyed(kind, base);
  const t = keyed(kind, theirs);
  const m = keyed(kind, mine);
  const changed: Change[] = [];
  const conflicts: Conflict[] = [];
  const out: T[] = [];

  const id = (key: string) => `${kind.section}:${key}`;
  const take = (key: string, item: T | undefined, from: "theirs" | "mine", before: T | undefined) => {
    if (item !== undefined) out.push(item);
    if (from === "theirs" && !sameItem(kind, before, item)) {
      const label = kind.label((item ?? before)!);
      changed.push({ id: id(key), section: kind.section, key, label, kind: item === undefined ? "removed" : before === undefined ? "added" : "edited" });
    }
  };

  const keys = [...m.order, ...t.order.filter((key) => !m.map.has(key))];
  // An entry the draft removed that the worker still has, unchanged, is simply gone; one the worker changed is a conflict (below).
  for (const key of [...keys, ...b.order.filter((key) => !keys.includes(key) && !t.map.has(key) && !m.map.has(key))]) {
    // The three are compared written the way the draft writes the entry (the other side's own text is what is taken).
    const rawMine = m.map.get(key);
    const like = rawMine ?? t.map.get(key) ?? b.map.get(key);
    const turn = (item: T | undefined) => (item !== undefined && like !== undefined && kind.orient ? kind.orient(item, like) : item);
    const bi = turn(b.map.get(key));
    const ti = turn(t.map.get(key));
    const mi = rawMine;
    if (skip.has(id(key))) {
      if (mi !== undefined) out.push(mi); // a conflict not decided yet: the draft's own state stays until the admin chooses
      continue;
    }
    if (sameItem(kind, bi, ti)) {
      if (mi !== undefined) out.push(mi); // the worker did not touch it: whatever the draft says (also "removed")
      continue;
    }
    if (sameItem(kind, bi, mi)) {
      take(key, ti, "theirs", bi); // the draft did not touch it: the worker's state, also "removed" and "added"
      continue;
    }
    if (sameItem(kind, ti, mi)) {
      if (mi !== undefined) out.push(mi); // both said the same thing (also both removed it)
      continue;
    }
    if (bi !== undefined && ti !== undefined && mi !== undefined) {
      // Both changed an entry that was there: fields they did not both change go through; the same field two ways is a clash.
      const merged = { ...mi } as Record<string, unknown>;
      let clash = false;
      for (const field of kind.fields) {
        const bf = bi[field];
        const tf = ti[field];
        const mf = mi[field];
        if (same(tf, bf) || same(tf, mf)) continue; // they left it, or both made the same change: the draft's value stands
        if (same(mf, bf)) {
          if (tf === undefined) delete merged[field];
          else merged[field] = tf;
          continue;
        }
        clash = true;
        break;
      }
      if (!clash) {
        out.push(merged as T);
        changed.push({ id: id(key), section: kind.section, key, label: kind.label(mi), kind: "edited" });
        continue;
      }
    }
    // Removed on one side and changed on the other, added twice with different content, or one field changed two ways.
    if (mi !== undefined) out.push(mi);
    conflicts.push({
      id: id(key), section: kind.section, key, label: kind.label((mi ?? ti ?? bi)!),
      base: bi as Item | undefined, theirs: ti as Item | undefined, mine: mi as Item | undefined,
    });
  }
  return { list: [...out, ...m.blank], changed, conflicts };
}

/**
 * `mine` laid over what changed between `base` and `theirs`. `pending` are the conflicts the admin has not decided yet: they stay
 * as they are (the draft's state) with `theirs` brought up to date, and a conflict where the worker now agrees with the draft ends.
 */
export function mergeGlossary(base: GlossaryDoc, theirs: GlossaryDoc, mine: GlossaryDoc, pending: readonly Conflict[] = []): MergeResult {
  const b = cleanDoc(base);
  const t = cleanDoc(theirs);
  const m = cleanDoc(mine);
  const skip = new Set(pending.map((conflict) => conflict.id));

  const merged: GlossaryDoc = { ...t, ...m };
  const changed: Change[] = [];
  const conflicts: Conflict[] = [];

  // The style is one text.
  const styleId = "style:style";
  const styleConflict = (bs: string | undefined, ts: string | undefined, ms: string | undefined): Conflict => ({
    id: styleId, section: "style", key: "style", label: "Style",
    base: bs === undefined ? undefined : { style: bs }, theirs: ts === undefined ? undefined : { style: ts }, mine: ms === undefined ? undefined : { style: ms },
  });
  if (skip.has(styleId)) {
    if (!same(t.style, m.style)) conflicts.push(styleConflict(pending.find((c) => c.id === styleId)?.base?.style as string | undefined, t.style, m.style));
  } else if (same(b.style, t.style) || same(t.style, m.style)) {
    // the worker left it, or agrees: the draft's
  } else if (same(b.style, m.style)) {
    if (t.style === undefined) delete merged.style;
    else merged.style = t.style;
    changed.push({ id: styleId, section: "style", key: "style", label: "Style", kind: "edited" });
  } else {
    conflicts.push(styleConflict(b.style, t.style, m.style));
  }

  // A conflict still pending keeps the `base` it had; every other entry is merged against the worker's last state.
  const carried = (section: Section) => pending.filter((conflict) => conflict.section === section);
  const entries = <T extends object>(kind: Kind<T>) => {
    const rows = (doc: GlossaryDoc) => (doc as Record<string, unknown>)[kind.section] as T[] | undefined;
    const done = mergeEntries(kind, rows(b), rows(t), rows(m), skip);
    const list = done.list;
    if (list.length > 0) (merged as Record<string, unknown>)[kind.section] = list;
    else delete (merged as Record<string, unknown>)[kind.section];
    changed.push(...done.changed);
    conflicts.push(...done.conflicts);
    for (const old of carried(kind.section)) {
      const now = keyed(kind, rows(t)).map.get(old.key);
      const mine = keyed(kind, list).map.get(old.key);
      if (sameItem(kind, now, mine)) continue; // the worker came round to the draft's state: nothing left to decide
      conflicts.push({ ...old, theirs: now as Item | undefined, mine: mine as Item | undefined });
    }
  };
  entries(TERMS);
  entries(CHARACTERS);
  entries(ADDRESS);
  return { merged, changed, conflicts };
}

/** The draft with one conflicting entry taken from the worker's side (`Take theirs`); `Keep mine` needs no change to the draft. */
export function takeTheirs(draft: GlossaryDoc, conflict: Conflict): GlossaryDoc {
  const doc = cleanDoc(draft);
  if (conflict.section === "style") {
    const style = conflict.theirs?.style as string | undefined;
    const out = { ...doc };
    if (style === undefined) delete out.style;
    else out.style = style;
    return out;
  }
  const kind = (conflict.section === "terms" ? TERMS : conflict.section === "characters" ? CHARACTERS : ADDRESS) as unknown as Kind<Item>;
  const list = ((doc as Record<string, unknown>)[conflict.section] as Item[] | undefined) ?? [];
  const next = [...list];
  const index = keysOf(kind, list).indexOf(conflict.key);
  const theirs = conflict.theirs;
  if (index < 0) {
    if (theirs !== undefined) next.push(theirs);
  } else if (theirs === undefined) next.splice(index, 1);
  else next[index] = theirs;
  const out = { ...doc } as Record<string, unknown>;
  if (next.length > 0) out[conflict.section] = next;
  else delete out[conflict.section];
  return out as GlossaryDoc;
}

// -- the whole workspace: the glossary and the character cards ----------------------------------------------------------------

/** What one draft holds: the glossary document and the Voice cards of the series or movie (the worker saves both in one request). */
export interface Workspace {
  doc: GlossaryDoc;
  cards: CharacterCard[];
}

export interface WorkspaceMerge {
  merged: Workspace;
  changed: Change[];
  conflicts: Conflict[];
}

/**
 * `mergeGlossary` for the glossary and the cards together (FR-10.6.3: a card is keyed by its `name`). A card has no version of its
 * own, so what the worker has now is compared with the cards the draft was made on, as an entry of the glossary is.
 */
export function mergeWorkspace(base: Workspace, theirs: Workspace, mine: Workspace, pending: readonly Conflict[] = []): WorkspaceMerge {
  const doc = mergeGlossary(base.doc, theirs.doc, mine.doc, pending.filter((conflict) => conflict.section !== "cards"));
  const waiting = pending.filter((conflict) => conflict.section === "cards");
  const cards = mergeEntries(CARDS, base.cards, theirs.cards, mine.cards, new Set(waiting.map((conflict) => conflict.id)));
  const conflicts = [...doc.conflicts, ...cards.conflicts];
  for (const old of waiting) {
    const now = keyed(CARDS, theirs.cards).map.get(old.key);
    const own = keyed(CARDS, cards.list).map.get(old.key);
    if (sameItem(CARDS, now, own)) continue;
    conflicts.push({ ...old, theirs: now as Item | undefined, mine: own as Item | undefined });
  }
  return { merged: { doc: doc.merged, cards: cards.list }, changed: [...doc.changed, ...cards.changed], conflicts };
}

/** The workspace with one conflicting entry taken from the worker's side (`Take theirs`). `Keep mine` changes nothing. */
export function chooseTheirs(workspace: Workspace, conflict: Conflict): Workspace {
  if (conflict.section !== "cards") return { doc: takeTheirs(workspace.doc, conflict), cards: workspace.cards };
  const list = [...workspace.cards] as unknown as Item[];
  const index = keysOf(CARDS as unknown as Kind<Item>, list).indexOf(conflict.key);
  if (index < 0) {
    if (conflict.theirs !== undefined) list.push(conflict.theirs);
  } else if (conflict.theirs === undefined) list.splice(index, 1);
  else list[index] = conflict.theirs;
  return { doc: workspace.doc, cards: list as unknown as CharacterCard[] };
}

/** Put the draft's own side back after `chooseTheirs` (the `Undo` of a decided conflict). */
export function chooseMine(workspace: Workspace, conflict: Conflict): Workspace {
  return chooseTheirs(workspace, { ...conflict, theirs: conflict.mine });
}

/** The ids (`section:key`) the entries of one list have, in order, `null` for an entry nobody named yet: what a row looks its badge up by. */
export function entryIds(section: Exclude<Section, "style">, list: readonly object[] | undefined): Array<string | null> {
  const kind = kindOf(section);
  return keysOf(kind, list as readonly Item[] | undefined).map((key) => (key === null ? null : `${section}:${key}`));
}

function kindOf(section: Exclude<Section, "style">): Kind<Item> {
  const kinds = { terms: TERMS, characters: CHARACTERS, address_rules: ADDRESS, cards: CARDS };
  return kinds[section] as unknown as Kind<Item>;
}

/** What the draft changed against the glossary it was made on, entry by entry: `new`, `edited` or `removed` (the count on the bar, and the badge on a row). */
export interface Difference {
  id: string;
  section: Section;
  label: string;
  state: "new" | "edited" | "removed";
}

export function differences(base: Workspace, mine: Workspace): Difference[] {
  const b = cleanDoc(base.doc);
  const m = cleanDoc(mine.doc);
  const out: Difference[] = [];
  if (!same(b.style, m.style)) out.push({ id: "style:style", section: "style", label: "Style", state: "edited" });
  const sections: Array<[Exclude<Section, "style">, readonly object[] | undefined, readonly object[] | undefined]> = [
    ["terms", b.terms, m.terms],
    ["characters", b.characters, m.characters],
    ["address_rules", b.address_rules, m.address_rules],
    ["cards", base.cards, mine.cards],
  ];
  for (const [section, was, now] of sections) {
    const kind = kindOf(section);
    const before = keyed(kind, was as Item[] | undefined);
    const after = keyed(kind, now as Item[] | undefined);
    for (const key of after.order) {
      const item = after.map.get(key)!;
      const old = before.map.get(key);
      const turned = old !== undefined && kind.orient ? kind.orient(old, item) : old;
      if (old === undefined) out.push({ id: `${section}:${key}`, section, label: kind.label(item), state: "new" });
      else if (!sameItem(kind, turned, item)) out.push({ id: `${section}:${key}`, section, label: kind.label(item), state: "edited" });
    }
    for (const key of before.order) {
      if (!after.map.has(key)) out.push({ id: `${section}:${key}`, section, label: kind.label(before.map.get(key)!), state: "removed" });
    }
  }
  return out;
}

/** The cards the one Save sends: those written (new, or different from the ones the draft was made on) and the names to delete. */
export function cardChanges(base: readonly CharacterCard[], mine: readonly CharacterCard[]): { cards: CharacterCard[]; delete_cards: string[] } {
  const was = keyed(CARDS, base);
  const now = keyed(CARDS, mine);
  const cards = now.order.filter((key) => !sameItem(CARDS, was.map.get(key), now.map.get(key))).map((key) => now.map.get(key)!);
  const delete_cards = was.order.filter((key) => !now.map.has(key)).map((key) => was.map.get(key)!.name);
  return { cards, delete_cards };
}

/** Do two lists of cards say the same, entry by entry? */
export function sameCards(a: readonly CharacterCard[], b: readonly CharacterCard[]): boolean {
  const { cards, delete_cards } = cardChanges(a, b);
  return cards.length === 0 && delete_cards.length === 0;
}

/** Same glossary, same cards. */
export function sameWorkspace(a: Workspace, b: Workspace): boolean {
  return differences(a, b).length === 0 && stable(cleanDoc(a.doc)) === stable(cleanDoc(b.doc));
}
