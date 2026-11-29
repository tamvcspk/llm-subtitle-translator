import { describe, expect, it } from "vitest";
import type { GlossaryDoc } from "../api/types";
import { cardChanges, chooseMine, chooseTheirs, differences, entryIds, mergeGlossary, mergeWorkspace, sameWorkspace, takeTheirs } from "./glossaryMerge";

const term = (source: string, target: string, extra: object = {}) => ({ source, target, ...extra });
const doc = (parts: Partial<GlossaryDoc>): GlossaryDoc => ({ version: 1, ...parts });

describe("mergeGlossary: one side changed (criterion 28c)", () => {
  const base = doc({ terms: [term("Kyber", "Kyber"), term("Jedi", "Jedi")] });

  it("takes an entry only the worker added, and says so", () => {
    const theirs = doc({ terms: [...base.terms!, term("Sith", "Sith")] });
    const result = mergeGlossary(base, theirs, base);
    expect(result.merged.terms?.map((t) => t.source)).toEqual(["Kyber", "Jedi", "Sith"]);
    expect(result.changed).toEqual([{ id: "terms:sith", section: "terms", key: "sith", label: "Sith", kind: "added" }]);
    expect(result.conflicts).toEqual([]);
  });

  it("keeps what only the draft changed, without a notice", () => {
    const mine = doc({ terms: [term("Kyber", "Tinh thể"), base.terms![1]!] });
    const result = mergeGlossary(base, base, mine);
    expect(result.merged.terms).toEqual(mine.terms);
    expect(result.changed).toEqual([]);
    expect(result.conflicts).toEqual([]);
  });

  it("takes the worker's edit and removal of an entry the draft did not touch", () => {
    const theirs = doc({ terms: [term("Kyber", "Pha lê")] }); // Kyber edited, Jedi removed
    const result = mergeGlossary(base, theirs, base);
    expect(result.merged.terms).toEqual([term("Kyber", "Pha lê")]);
    expect(result.changed.map((c) => [c.label, c.kind])).toEqual([["Kyber", "edited"], ["Jedi", "removed"]]);
  });

  it("drops an entry the draft removed when the worker left it alone", () => {
    const mine = doc({ terms: [term("Kyber", "Kyber")] });
    const result = mergeGlossary(base, base, mine);
    expect(result.merged.terms).toEqual([term("Kyber", "Kyber")]);
    expect(result.changed).toEqual([]);
    expect(result.conflicts).toEqual([]);
  });

  it("is the draft itself when nothing changed on the worker's side", () => {
    const mine = doc({ style: "dry", terms: [term("Kyber", "Pha lê")], characters: [{ name: "Vi", target: "Vi" }] });
    const result = mergeGlossary(base, base, mine);
    expect(result.merged).toEqual(mine);
    expect(result.conflicts).toEqual([]);
  });
});

describe("mergeGlossary: both sides changed (criterion 28d)", () => {
  const base = doc({ terms: [term("Kyber", "Kyber", { note: "old" })] });

  it("combines changes to different fields of one entry", () => {
    const theirs = doc({ terms: [term("Kyber", "Pha lê", { note: "old" })] });
    const mine = doc({ terms: [term("Kyber", "Kyber", { note: "mine" })] });
    const result = mergeGlossary(base, theirs, mine);
    expect(result.merged.terms).toEqual([term("Kyber", "Pha lê", { note: "mine" })]);
    expect(result.changed.map((c) => c.kind)).toEqual(["edited"]);
    expect(result.conflicts).toEqual([]);
  });

  it("is no clash when both made the same change", () => {
    const edited = doc({ terms: [term("Kyber", "Pha lê", { note: "old" })] });
    const result = mergeGlossary(base, edited, edited);
    expect(result.conflicts).toEqual([]);
    expect(result.merged.terms).toEqual(edited.terms);
  });

  it("is one clash, with all three states, when the same field went two ways", () => {
    const theirs = doc({ terms: [term("Kyber", "Pha lê", { note: "old" })] });
    const mine = doc({ terms: [term("Kyber", "Tinh thể", { note: "old" })] });
    const result = mergeGlossary(base, theirs, mine);
    expect(result.conflicts).toHaveLength(1);
    const [clash] = result.conflicts;
    expect(clash).toMatchObject({ id: "terms:kyber", section: "terms", label: "Kyber" });
    expect(clash!.base).toMatchObject({ target: "Kyber" });
    expect(clash!.theirs).toMatchObject({ target: "Pha lê" });
    expect(clash!.mine).toMatchObject({ target: "Tinh thể" });
    expect(result.merged.terms).toEqual(mine.terms); // the draft's own state stays until the admin chooses
  });

  it("is a clash when one side removed an entry the other changed, either way round", () => {
    const changed = doc({ terms: [term("Kyber", "Pha lê", { note: "old" })] });
    const removed = doc({});
    const theirsRemoved = mergeGlossary(base, removed, changed);
    expect(theirsRemoved.conflicts.map((c) => [c.theirs === undefined, c.mine !== undefined])).toEqual([[true, true]]);
    expect(theirsRemoved.merged.terms).toEqual(changed.terms);
    const mineRemoved = mergeGlossary(base, changed, removed);
    expect(mineRemoved.conflicts.map((c) => [c.theirs !== undefined, c.mine === undefined])).toEqual([[true, true]]);
    expect(mineRemoved.merged.terms).toBeUndefined();
  });

  it("is no clash when both removed it", () => {
    const result = mergeGlossary(base, doc({}), doc({}));
    expect(result.conflicts).toEqual([]);
    expect(result.merged.terms).toBeUndefined();
  });

  it("is a clash only when two entries added under one key differ", () => {
    const empty = doc({});
    const alike = mergeGlossary(empty, doc({ terms: [term("Sith", "Sith")] }), doc({ terms: [term("Sith", "Sith")] }));
    expect(alike.conflicts).toEqual([]); // the same entry added twice
    expect(alike.merged.terms).toHaveLength(1);
    const apart = mergeGlossary(empty, doc({ terms: [term("Sith", "Sith")] }), doc({ terms: [term("Sith", "Xích")] }));
    expect(apart.conflicts).toHaveLength(1);
    expect(apart.conflicts[0]!.base).toBeUndefined();
  });

  it("merges the style as one text", () => {
    const withStyle = (style: string) => doc({ style });
    expect(mergeGlossary(withStyle("a"), withStyle("b"), withStyle("a")).merged.style).toBe("b"); // only they changed it
    expect(mergeGlossary(withStyle("a"), withStyle("a"), withStyle("c")).merged.style).toBe("c"); // only the draft did
    const clash = mergeGlossary(withStyle("a"), withStyle("b"), withStyle("c"));
    expect(clash.conflicts.map((c) => [c.section, c.theirs?.style, c.mine?.style])).toEqual([["style", "b", "c"]]);
    expect(clash.merged.style).toBe("c");
  });
});

describe("mergeGlossary: how entries are told apart", () => {
  it("keys a character by name and ignores case", () => {
    const base = doc({ characters: [{ name: "Lois", target: "Lois" }] });
    const theirs = doc({ characters: [{ name: "Lois", target: "Lois", gender: "f" }] });
    const mine = doc({ characters: [{ name: "lois", target: "Lois", description: "mother" }] });
    const result = mergeGlossary(base, theirs, mine);
    expect(result.conflicts).toEqual([]);
    expect(result.merged.characters).toEqual([{ name: "lois", target: "Lois", description: "mother", gender: "f" }]);
  });

  it("keys a form of address by its pair, whichever way round, and its start", () => {
    const rule = (a: string, b: string, a_to_b: string, from?: string, b_to_a?: string) => ({ a, b, a_to_b, ...(b_to_a ? { b_to_a } : {}), ...(from ? { from } : {}) });
    const base = doc({ address_rules: [rule("Hal", "Lois", "anh"), rule("Hal", "Lois", "ông", "S02E01")] });
    const theirs = doc({ address_rules: [rule("Hal", "Lois", "chồng"), rule("Hal", "Lois", "ông", "S02E01")] });
    // the draft wrote the first pair the other way round (the same rule: Lois calls Hal nothing, Hal calls Lois "anh") and edited the second stage
    const mine = doc({ address_rules: [rule("Lois", "Hal", "", undefined, "anh"), rule("Hal", "Lois", "bố", "S02E01")] });
    const result = mergeGlossary(base, theirs, mine);
    expect(result.conflicts).toEqual([]);
    expect(result.merged.address_rules?.[0]).toMatchObject({ a: "Lois", b: "Hal", b_to_a: "chồng" }); // theirs, written the draft's way round
    expect(result.merged.address_rules?.[1]).toMatchObject({ a_to_b: "bố", from: "S02E01" });
  });

  it("is a clash when a pair written the other way round says something else than theirs", () => {
    const base = doc({ address_rules: [{ a: "Hal", b: "Lois", a_to_b: "anh" }] });
    const theirs = doc({ address_rules: [{ a: "Hal", b: "Lois", a_to_b: "chồng" }] });
    const mine = doc({ address_rules: [{ a: "Lois", b: "Hal", b_to_a: "bố" }] });
    const result = mergeGlossary(base, theirs, mine);
    expect(result.conflicts.map((c) => c.id)).toEqual(["address_rules:hal\0lois\0"]);
  });

  it("tells two terms written for two windows apart by their order", () => {
    const base = doc({ terms: [term("Kyber", "A", { until: "S02E01" }), term("Kyber", "B", { from: "S02E01" })] });
    const theirs = doc({ terms: [term("Kyber", "A", { until: "S02E01" }), term("Kyber", "C", { from: "S02E01" })] });
    const result = mergeGlossary(base, theirs, base);
    expect(result.merged.terms?.map((t) => t.target)).toEqual(["A", "C"]);
    expect(result.changed.map((c) => c.id)).toEqual(["terms:kyber#2"]);
  });

  it("keeps a row the admin added and has not filled in", () => {
    const base = doc({ terms: [term("Kyber", "Kyber")] });
    const mine = { ...base, terms: [...base.terms!, term("", "")] };
    const theirs = doc({ terms: [...base.terms!, term("Sith", "Sith")] });
    const result = mergeGlossary(base, theirs, mine);
    expect(result.merged.terms?.map((t) => t.source)).toEqual(["Kyber", "Sith"]);
  });
});

describe("mergeGlossary: conflicts that wait for a choice", () => {
  const base = doc({ terms: [term("Kyber", "Kyber")] });
  const theirs1 = doc({ terms: [term("Kyber", "Pha lê")] });
  const mine = doc({ terms: [term("Kyber", "Tinh thể")] });

  it("stays when the worker changes again, with the newest of their states", () => {
    const first = mergeGlossary(base, theirs1, mine);
    const theirs2 = doc({ terms: [term("Kyber", "Ngọc")], style: "added meanwhile" });
    const second = mergeGlossary(theirs1, theirs2, first.merged, first.conflicts);
    expect(second.conflicts).toHaveLength(1);
    expect(second.conflicts[0]).toMatchObject({ id: "terms:kyber", base: { target: "Kyber" }, theirs: { target: "Ngọc" }, mine: { target: "Tinh thể" } });
    expect(second.merged.style).toBe("added meanwhile"); // everything else still merges
  });

  it("ends when the worker comes round to the draft's state", () => {
    const first = mergeGlossary(base, theirs1, mine);
    const second = mergeGlossary(theirs1, mine, first.merged, first.conflicts);
    expect(second.conflicts).toEqual([]);
  });
});

describe("takeTheirs", () => {
  const base = doc({ terms: [term("A", "1"), term("Kyber", "Kyber"), term("Z", "9")] });

  it("puts the worker's state of the entry where the draft had it", () => {
    const result = mergeGlossary(base, doc({ terms: [term("A", "1"), term("Kyber", "Pha lê"), term("Z", "9")] }), doc({ terms: [term("A", "1"), term("Kyber", "Tinh thể"), term("Z", "9")] }));
    const next = takeTheirs(result.merged, result.conflicts[0]!);
    expect(next.terms).toEqual([term("A", "1"), term("Kyber", "Pha lê"), term("Z", "9")]);
  });

  it("removes the entry when the worker removed it, and puts it back when the draft had removed it", () => {
    const removedByThem = mergeGlossary(base, doc({ terms: [term("A", "1"), term("Z", "9")] }), doc({ terms: [term("A", "1"), term("Kyber", "Tinh thể"), term("Z", "9")] }));
    expect(takeTheirs(removedByThem.merged, removedByThem.conflicts[0]!).terms?.map((t) => t.source)).toEqual(["A", "Z"]);
    const removedByMe = mergeGlossary(base, doc({ terms: [term("A", "1"), term("Kyber", "Pha lê"), term("Z", "9")] }), doc({ terms: [term("A", "1"), term("Z", "9")] }));
    expect(takeTheirs(removedByMe.merged, removedByMe.conflicts[0]!).terms?.map((t) => t.target)).toEqual(["1", "9", "Pha lê"]);
  });

  it("takes the style and an emptied section", () => {
    const style = mergeGlossary(doc({ style: "a" }), doc({ style: "b" }), doc({ style: "c" }));
    expect(takeTheirs(style.merged, style.conflicts[0]!).style).toBe("b");
    const gone = mergeGlossary(doc({ style: "a" }), doc({}), doc({ style: "c" }));
    expect(takeTheirs(gone.merged, gone.conflicts[0]!).style).toBeUndefined();
    const last = mergeGlossary(doc({ terms: [term("A", "1")] }), doc({}), doc({ terms: [term("A", "2")] }));
    expect(takeTheirs(last.merged, last.conflicts[0]!).terms).toBeUndefined();
  });
});

describe("the cards of a workspace", () => {
  const vi = { name: "Vi", speech: "blunt" };
  const ws = (cards: Array<Record<string, unknown>>, d: GlossaryDoc = doc({})) => ({ doc: d, cards: cards as never });

  it("merges a card by its name like an entry of the glossary", () => {
    const base = ws([vi, { name: "Jinx", speech: "wild" }]);
    const theirs = ws([{ ...vi, catchphrases: ["Not here"] }, { name: "Jinx", speech: "wild" }, { name: "Mo", speech: "calm" }]);
    const mine = ws([{ ...vi, speech: "sharp" }, { name: "Jinx", speech: "wild" }]);
    const result = mergeWorkspace(base, theirs, mine);
    expect(result.conflicts).toEqual([]);
    expect(result.merged.cards).toEqual([{ name: "Vi", speech: "sharp", catchphrases: ["Not here"] }, { name: "Jinx", speech: "wild" }, { name: "Mo", speech: "calm" }]);
    expect(result.changed.map((c) => [c.section, c.label, c.kind])).toEqual([["cards", "Vi", "edited"], ["cards", "Mo", "added"]]);
  });

  it("is a clash when both wrote the same field of a card, and a style written in another order is not one", () => {
    const base = ws([{ name: "Vi", style: { tone: "dry", formality: "casual" } }]);
    const reordered = ws([{ name: "Vi", style: { formality: "casual", tone: "dry" } }]);
    expect(mergeWorkspace(base, reordered, base).changed).toEqual([]);
    const clash = mergeWorkspace(base, ws([{ name: "Vi", speech: "slow" }]), ws([{ name: "Vi", speech: "fast", style: { tone: "dry", formality: "casual" } }]));
    expect(clash.conflicts.map((c) => [c.id, c.section])).toEqual([["cards:vi", "cards"]]);
  });

  it("takes either side of a card clash and puts it back", () => {
    const base = ws([vi]);
    const result = mergeWorkspace(base, ws([{ ...vi, speech: "slow" }]), ws([{ ...vi, speech: "fast" }]));
    const clash = result.conflicts[0]!;
    const theirs = chooseTheirs(result.merged, clash);
    expect(theirs.cards).toEqual([{ name: "Vi", speech: "slow" }]);
    expect(chooseMine(theirs, clash).cards).toEqual([{ name: "Vi", speech: "fast" }]);
    const removed = mergeWorkspace(base, ws([]), ws([{ ...vi, speech: "fast" }]));
    expect(chooseTheirs(removed.merged, removed.conflicts[0]!).cards).toEqual([]);
  });

  it("lists what the draft changed against its base, and what the Save sends", () => {
    const base = ws([vi, { name: "Jinx", speech: "wild" }], doc({ style: "a", terms: [term("Kyber", "K")], characters: [{ name: "Vi" }] }));
    const mine = ws([{ ...vi, speech: "sharp" }, { name: "Mo", speech: "calm" }], doc({ style: "b", terms: [term("Kyber", "K"), term("Sith", "S")], characters: [] }));
    expect(differences(base, mine).map((d) => `${d.section}:${d.label}:${d.state}`)).toEqual([
      "style:Style:edited", "terms:Sith:new", "characters:Vi:removed", "cards:Vi:edited", "cards:Mo:new", "cards:Jinx:removed",
    ]);
    expect(cardChanges(base.cards, mine.cards)).toEqual({ cards: [{ name: "Vi", speech: "sharp" }, { name: "Mo", speech: "calm" }], delete_cards: ["Jinx"] });
    expect(differences(base, base)).toEqual([]);
    expect(sameWorkspace(base, base)).toBe(true);
    expect(sameWorkspace(base, mine)).toBe(false);
  });

  it("gives every row the id a badge looks it up by, and none to an unnamed one", () => {
    expect(entryIds("terms", [term("Kyber", "K"), term("kyber", "K2"), term("", "")])).toEqual(["terms:kyber", "terms:kyber#2", null]);
    expect(entryIds("address_rules", [{ a: "Hal", b: "Lois" }, { a: "", b: "" }])).toEqual(["address_rules:hal\0lois\0", null]);
  });
});
