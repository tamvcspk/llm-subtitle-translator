import { describe, expect, it } from "vitest";
import { focusChoices, mirror, newPair, pairsOf, withForm } from "./relations";

const doc = {
  version: 1,
  characters: [{ name: "Malcolm" }, { name: "Lois", aliases: ["Lois Wilkerson"] }, { name: "Reese" }],
  address_rules: [
    { a: "Malcolm", b: "Lois", a_to_b: "con–mẹ" },
    { a: "Reese", b: "Malcolm", a_to_b: "em–anh" },
    { a: "Malcolm", b: "Mom", a_to_b: "con–mẹ" },
    { a: "Lois Wilkerson", b: "Reese", a_to_b: "mẹ–con" },
  ],
};

describe("mirror", () => {
  it("turns self–other round, as a guess", () => {
    expect(mirror("em–anh")).toBe("anh–em");
    expect(mirror("con - mẹ")).toBe("mẹ–con");
    expect(mirror(" ta–cậu ")).toBe("cậu–ta");
  });

  it("says nothing for what is not two words with a dash", () => {
    for (const text of [undefined, "", "anh", "a–b–c", "–em", "em–"]) expect(mirror(text)).toBeNull();
  });
});

describe("pairsOf", () => {
  it("lists the rules that name the character, from the character's side", () => {
    const pairs = pairsOf(doc, "Malcolm");
    expect(pairs.map((p) => [p.index, p.partner, p.self, p.other, p.generic])).toEqual([
      [0, "Lois", "a_to_b", "b_to_a", false],
      [1, "Reese", "b_to_a", "a_to_b", false],
      [2, "Mom", "a_to_b", "b_to_a", true],
    ]);
  });

  it("lists the stages of one partner in story order, not in the order they were saved", () => {
    const staged = {
      version: 1,
      characters: [{ name: "Malcolm" }, { name: "Lois" }, { name: "Reese" }],
      address_rules: [
        { a: "Malcolm", b: "Lois", a_to_b: "con–mẹ", until: "S01E02" },
        { a: "Malcolm", b: "Reese", a_to_b: "anh–em" },
        { a: "Malcolm", b: "Lois", a_to_b: "tôi–bà", from: "S01E03" },
        { a: "Lois", b: "Malcolm", a_to_b: "mẹ–con", from: "S01E02", until: "S01E03" },
      ],
    };
    expect(pairsOf(staged, "Malcolm").map((p) => [p.index, p.partner])).toEqual([
      [0, "Lois"],
      [3, "Lois"],
      [2, "Lois"],
      [1, "Reese"],
    ]);
  });

  it("counts a rule written with an alias as the character's own", () => {
    expect(pairsOf(doc, "Lois").map((p) => [p.index, p.partner])).toEqual([[0, "Malcolm"], [3, "Reese"]]);
    expect(pairsOf(doc, "Lois Wilkerson")).toHaveLength(2);
    expect(pairsOf(doc, "Nobody")).toEqual([]);
  });
});

describe("focusChoices", () => {
  it("lists everyone a rule or the glossary names, those in the cast first, with the number of pairs", () => {
    const list = focusChoices(doc, ["Reese", "Malcolm"]);
    expect(list.map((f) => [f.name, f.pairs, f.warning])).toEqual([
      ["Malcolm", 3, true],
      ["Reese", 2, false],
      ["Lois", 2, false],
      ["Mom", 1, true],
    ]);
  });

  it("keeps the order of the glossary when the cast is not known", () => {
    expect(focusChoices(doc).map((f) => f.name)).toEqual(["Malcolm", "Lois", "Reese", "Mom"]);
  });
});

describe("writing a rule", () => {
  it("sets one box and leaves the rest alone", () => {
    expect(withForm({ a: "A", b: "B", a_to_b: "x" }, "b_to_a", "y")).toEqual({ a: "A", b: "B", a_to_b: "x", b_to_a: "y" });
  });

  it("starts a pair with the focus character as the first name", () => {
    expect(newPair(" Malcolm ", " Stevie ")).toEqual({ a: "Malcolm", b: "Stevie" });
  });
});
