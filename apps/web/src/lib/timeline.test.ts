import { describe, expect, it } from "vitest";
import type { GlossaryAddress, GlossaryDoc } from "../api/types";
import { axisOf, beforeStory, episodesOf, flaggedByMove, indexAt, lanesOf, moveBoundary, moveProblem, pinsOf, removeStage, segmentsOf, seasonsOf, splitProblem, splitStage, stageAt, withStageForm } from "./timeline";

const doc = (rules: GlossaryAddress[], characters: GlossaryDoc["characters"] = []): GlossaryDoc => ({ version: 1, target_lang: "vi", terms: [], characters, address_rules: rules });

const staged = [
  { a: "Alice", b: "Bob", a_to_b: "anh–em", b_to_a: "em–anh", until: "S01E06 00:32:10" },
  { a: "Bob", b: "Alice", a_to_b: "cô–tôi", b_to_a: "tôi–cô", from: "S01E06 00:32:10", until: "S01E14" },
  { a: "Alice", b: "Bob", a_to_b: "vợ–chồng", b_to_a: "chồng–vợ", from: "S01E14" },
];
const labels = Array.from({ length: 16 }, (_, i) => `S01E${String(i + 1).padStart(2, "0")}`).concat(["S02E01", "S02E02"]);

describe("lanesOf", () => {
  it("makes one lane of the stages of a pair, in story order, each read from the same side whichever way the rule is written", () => {
    const [lane] = lanesOf(doc([staged[2]!, staged[0]!, staged[1]!]));
    expect(lane).toMatchObject({ a: "Alice", b: "Bob", changed: true });
    expect(lane!.stages.map((s) => [s.from, s.until, s.aToB, s.bToA])).toEqual([
      ["", "S01E06 00:32:10", "anh–em", "em–anh"],
      ["S01E06 00:32:10", "S01E14", "tôi–cô", "cô–tôi"], // written Bob→Alice, shown Alice→Bob
      ["S01E14", "", "vợ–chồng", "chồng–vợ"],
    ]);
  });

  it("leaves a pair of one stage unchanged, folds an alias into its character, and skips a pair that names nobody yet", () => {
    const lanes = lanesOf(doc([{ a: "Mom", b: "Lois", a_to_b: "x" }, { a: "Lois", b: "Hal" }, { a: "", b: "" }], [{ name: "Lois", aliases: ["Mom"] }]));
    expect(lanes.map((lane) => [lane.a, lane.b, lane.changed])).toEqual([
      ["Lois", "Lois", false],
      ["Lois", "Hal", false],
    ]);
  });
});

describe("pins and forms", () => {
  const event = (a: string, b: string, cue: number) => ({ unit_id: 1, label: "S01E01", season: 1, episode: 1, a, b, relation: "family", detail: "", cue, confidence: 0.9, timecode: null, position: null });

  it("gives a lane the moments between its two characters, whichever way round and under an alias", () => {
    const characters = [{ name: "Bob", target: "Bob", aliases: ["Bobby"] }];
    const lane = lanesOf(doc(staged, characters))[0]!;
    const pins = pinsOf(lane, doc(staged, characters), [event("Alice", "Bob", 1), event("Bobby", "Alice", 2), event("Alice", "Carol", 3)]);
    expect(pins.map((p) => p.cue)).toEqual([1, 2]);
  });

  it("writes a form back to the side the rule was written on", () => {
    const [lane] = lanesOf(doc(staged));
    const flipped = lane!.stages[1]!; // written Bob → Alice
    expect(withStageForm(flipped.rule, flipped, "aToB", "X")).toMatchObject({ b_to_a: "X", a_to_b: "cô–tôi" });
    const straight = lane!.stages[0]!;
    expect(withStageForm(straight.rule, straight, "aToB", "Y")).toMatchObject({ a_to_b: "Y", b_to_a: "em–anh" });
  });
});

describe("the axis", () => {
  const axis = axisOf(labels);

  it("orders the labels and drops what is not an episode", () => {
    expect(axisOf(["S02E01", "S01E02", "Special", "S01E01"]).map((e) => e.label)).toEqual(["S01E01", "S01E02", "S02E01"]);
    expect(seasonsOf(axis)).toEqual([1, 2]);
  });

  it("counts an episode the catalog lists twice once, whatever the case", () => {
    expect(axisOf(["S01E01", "s01e01", "S01E02", " S01E02 "]).map((e) => e.label)).toEqual(["S01E01", "S01E02"]);
  });

  it("counts the episodes before a position, and takes a whole episode for an end that falls inside it", () => {
    expect(indexAt(axis, "", false)).toBe(0);
    expect(indexAt(axis, "", true)).toBe(18);
    expect(indexAt(axis, "S01E06", false)).toBe(5);
    expect(indexAt(axis, "S01E06 00:32:10", false)).toBe(5);
    expect(indexAt(axis, "S01E06", true)).toBe(5); // until S01E06: stops before it
    expect(indexAt(axis, "S01E06 00:32:10", true)).toBe(6); // until a time in it: it reaches into it
  });

  it("cuts the segments of a lane over the axis, and to one season when zoomed", () => {
    const [lane] = lanesOf(doc(staged));
    expect(segmentsOf(lane!, axis, null).map((s) => [s.span, s.first, s.last])).toEqual([
      [6, "S01E01", "S01E06"],
      [8, "S01E06", "S01E13"],
      [5, "S01E14", "S02E02"],
    ]);
    expect(segmentsOf(lane!, axis, 2).map((s) => [s.span, s.first, s.last])).toEqual([[2, "S02E01", "S02E02"]]);
    expect(segmentsOf(lane!, axis, 7)).toEqual([]);
  });

  it("zooms to one episode of a season", () => {
    const [lane] = lanesOf(doc(staged));
    expect(segmentsOf(lane!, axis, 1, 6).map((s) => [s.span, s.first, s.last])).toEqual([
      [1, "S01E06", "S01E06"], // the first stage ends in the middle of it, the second starts there: both touch the episode
      [1, "S01E06", "S01E06"],
    ]);
    expect(segmentsOf(lane!, axis, 1, 2).map((s) => [s.span, s.first])).toEqual([[1, "S01E02"]]);
    expect(segmentsOf(lane!, axis, 2, 1).map((s) => [s.span, s.first])).toEqual([[1, "S02E01"]]);
    expect(segmentsOf(lane!, axis, 2, 9)).toEqual([]);
    expect(episodesOf(axis, 2).map((e) => e.label)).toEqual(["S02E01", "S02E02"]);
  });

  it("names the episodes a moved boundary changes", () => {
    expect(flaggedByMove(axis, "S01E02", "S01E05")).toEqual(["S01E02", "S01E03", "S01E04"]);
    expect(flaggedByMove(axis, "S01E05", "S01E02")).toEqual(["S01E02", "S01E03", "S01E04"]); // the other way round
    expect(flaggedByMove(axis, "S01E02", "S01E04 00:10:00")).toEqual(["S01E02", "S01E03", "S01E04"]); // a time reaches into its episode
    expect(flaggedByMove(axis, "S01E02 00:10:00", "S01E02 00:20:00")).toEqual(["S01E02"]);
    expect(flaggedByMove(axis, "S01E03", "S01E03")).toEqual([]);
    expect(flaggedByMove([], "S01E02", "S01E05")).toEqual([]);
  });
});

describe("editing the stages", () => {
  const rules = staged as GlossaryAddress[];
  const [lane] = lanesOf(doc(rules));

  it("says why a position cannot start a stage", () => {
    const first = lane!.stages[0]!;
    expect(splitProblem(first, "")).toMatch(/where the new stage starts/);
    expect(splitProblem(first, "E6")).toMatch(/S01E06/);
    expect(splitProblem(lane!.stages[1]!, "S01E06 00:32:10")).toMatch(/after this stage/); // it starts there already
    expect(splitProblem(lane!.stages[1]!, "S01E02")).toMatch(/after this stage/);
    expect(splitProblem(first, "S01E06 00:32:10")).toMatch(/before this stage ends/);
    expect(splitProblem(first, "S01E03")).toBeNull();
    expect(splitProblem(lane!.stages[2]!, "S09E01")).toBeNull(); // the last stage has no end
  });

  it("refuses a start at or before the first episode, a special S00E01 included, so no stage is left that the strip cannot draw", () => {
    const axis = axisOf(labels);
    expect(beforeStory(axis, "S00E01")).toMatch(/No episode comes before S01E01/);
    expect(beforeStory(axis, "S01E01")).toMatch(/No episode comes before S01E01/);
    expect(beforeStory(axis, "S01E01 00:00:30")).toBeNull();
    expect(beforeStory(axis, "S01E02")).toBeNull();
    expect(beforeStory([], "S00E01")).toBeNull(); // no episodes known: nothing to compare with
  });

  it("finds the stage a position falls in", () => {
    expect(stageAt(lane!, "S01E03")?.index).toBe(0);
    expect(stageAt(lane!, "S01E10")?.index).toBe(1);
    expect(stageAt(lane!, "S01E14")).toBeUndefined(); // that is a boundary: a stage already starts there
    expect(stageAt(lane!, "S02E01")?.index).toBe(2);
  });

  it("splits a stage in two at a position: the first ends there, a copy of it starts there, nothing else moves", () => {
    const next = splitStage(rules, lane!.stages[0]!, "S01E03");
    expect(next).toHaveLength(4);
    expect(next.slice(0, 3).map((r) => [r.from, r.until])).toEqual([[undefined, "S01E03"], ["S01E06 00:32:10", "S01E14"], ["S01E14", undefined]]);
    expect(next[3]).toMatchObject({ a: "Alice", b: "Bob", a_to_b: "anh–em", from: "S01E03", until: "S01E06 00:32:10" });
    expect(rules[0]!.until).toBe("S01E06 00:32:10"); // the draft's own rules are not changed
  });

  it("moves a boundary, and the stage before ends there too", () => {
    expect(moveProblem(lane!, 0, "S01E02")).toMatch(/starts with the series/);
    expect(moveProblem(lane!, 2, "S01E02")).toMatch(/after the one before/);
    expect(moveProblem(lane!, 1, "S01E14")).toMatch(/before it ends/);
    expect(moveProblem(lane!, 1, "")).toMatch(/where this stage starts/);
    expect(moveProblem(lane!, 1, "S01E08")).toBeNull();
    const next = moveBoundary(rules, lane!, 1, "S01E08");
    expect(next.map((r) => [r.from, r.until])).toEqual([[undefined, "S01E08"], ["S01E08", "S01E14"], ["S01E14", undefined]]);
  });

  it("moves only its own start when the stage before did not end where it began", () => {
    const gap = [{ ...rules[0]!, until: "S01E02" }, rules[1]!, rules[2]!];
    const [apart] = lanesOf(doc(gap));
    expect(moveBoundary(gap, apart!, 1, "S01E08").map((r) => [r.from, r.until])[0]).toEqual([undefined, "S01E02"]);
  });

  it("removes a stage and lets the one before cover its story, or for the first stage the one after", () => {
    const middle = removeStage(rules, lane!, 1);
    expect(middle.map((r) => [r.from, r.until])).toEqual([[undefined, "S01E14"], ["S01E14", undefined]]);
    expect(middle[0]).toMatchObject({ a_to_b: "anh–em" });
    const head = removeStage(rules, lane!, 0);
    expect(head.map((r) => [r.from, r.until])).toEqual([["", "S01E14"], ["S01E14", undefined]]);
    const last = removeStage(rules, lane!, 2);
    expect(last.map((r) => [r.from, r.until])).toEqual([[undefined, "S01E06 00:32:10"], ["S01E06 00:32:10", ""]]);
  });
});
