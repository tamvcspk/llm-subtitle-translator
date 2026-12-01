import type { GlossaryAddress, GlossaryDoc, SeriesEvent } from "../api/types";
import { canonicalNames, comparePosition, groupAddressRules, positionOrder, positionProblem } from "./glossary";

const text = (value: string | undefined) => (value ?? "").trim();
const fold = (value: string | undefined) => text(value).toLowerCase();

/** One stage of a pair: a rule of the glossary, read from the lane's `a` to its `b` whichever way round the rule was written. */
export interface Stage {
  /** Position in `address_rules`. */
  index: number;
  rule: GlossaryAddress;
  /** `""` is the start of the series. */
  from: string;
  /** `""` is the end of the series. */
  until: string;
  aToB: string;
  bToA: string;
  /** The rule was written `b` first: its `a_to_b` is the lane's `bToA`. */
  flipped: boolean;
}

/** A pair of characters and the stages of how they address each other, in story order (P20c, UX 6.8 Timeline). */
export interface Lane {
  key: string;
  a: string;
  b: string;
  stages: Stage[];
  /** More than one stage: the pair changes over the series. */
  changed: boolean;
}

/** The pairs of the draft as lanes, aliases folded into the character (P19b). A new pair that names nobody yet has no lane. */
export function lanesOf(doc: GlossaryDoc): Lane[] {
  const canon = canonicalNames(doc.characters);
  const lanes: Lane[] = [];
  for (const group of groupAddressRules(doc.address_rules ?? [], doc.characters)) {
    const first = group.items[0]?.rule;
    if (!first || text(first.a) === "" || text(first.b) === "") continue;
    const a = canon(first.a);
    const b = canon(first.b);
    const stages = group.items.map(({ rule, index }): Stage => {
      const flipped = fold(canon(rule.a)) !== fold(a);
      return {
        index,
        rule,
        from: text(rule.from),
        until: text(rule.until),
        aToB: (flipped ? rule.b_to_a : rule.a_to_b) ?? "",
        bToA: (flipped ? rule.a_to_b : rule.b_to_a) ?? "",
        flipped,
      };
    });
    lanes.push({ key: group.key, a, b, stages, changed: stages.length > 1 });
  }
  return lanes;
}

/** The rule with this stage's form for `a→b` (`which` is `aToB`) or `b→a` set, written back the way round the rule was. */
export function withStageForm(rule: GlossaryAddress, stage: Stage, which: "aToB" | "bToA", value: string): GlossaryAddress {
  const field = (which === "aToB") !== stage.flipped ? "a_to_b" : "b_to_a";
  return { ...rule, [field]: value };
}

/** The pins of one lane: the stored moments between these two characters (an alias counts as the character), in the order given. */
export function pinsOf(lane: Lane, doc: GlossaryDoc, events: readonly SeriesEvent[]): SeriesEvent[] {
  const canon = canonicalNames(doc.characters);
  const pair = [fold(lane.a), fold(lane.b)].sort().join("\0");
  return events.filter((event) => [fold(canon(event.a)), fold(canon(event.b))].sort().join("\0") === pair);
}

// -- the axis: the episodes of the series in story order -----------------------------------------------------------------------

export interface AxisEpisode {
  label: string;
  season: number;
  episode: number;
}

/** The episodes the catalog lists (`S02E04` labels), in story order. A label that is not one is left out; one listed twice counts once. */
export function axisOf(labels: readonly string[]): AxisEpisode[] {
  const out: AxisEpisode[] = [];
  const seen = new Set<string>();
  for (const label of labels) {
    const match = /^S(\d+)E(\d+)$/i.exec(label.trim());
    const name = label.trim().toUpperCase();
    if (!match || seen.has(name)) continue;
    seen.add(name);
    out.push({ label: name, season: Number(match[1]), episode: Number(match[2]) });
  }
  return out.sort((x, y) => x.season - y.season || x.episode - y.episode);
}

/**
 * Where a position falls on the axis, as the number of episodes before it. `end` is for the end of a window: it is exclusive, so a
 * time inside an episode reaches into that episode and the window takes it whole (`+1`), while a bare `S02E01` stops before it.
 */
export function indexAt(axis: readonly AxisEpisode[], position: string, end: boolean): number {
  if (text(position) === "") return end ? axis.length : 0;
  const [kind, season, episode, ms] = positionOrder(position);
  if (kind !== 1) return end ? axis.length : 0;
  const before = axis.filter((e) => e.season < season || (e.season === season && e.episode < episode)).length;
  const here = axis.some((e) => e.season === season && e.episode === episode);
  return end && ms > 0 && here ? before + 1 : before;
}

export interface Segment {
  stage: Stage;
  /** Episodes of the axis it covers, after the zoom. */
  span: number;
  /** The first and the last episode label it covers, for the lane's text. */
  first: string;
  last: string;
}

/**
 * The segments of a lane over the axis, clipped to one season when `zoom` is a season number, and to one episode of it when `episode`
 * is an episode number. Stages outside the zoom are dropped.
 */
export function segmentsOf(lane: Lane, axis: readonly AxisEpisode[], zoom: number | null, episode: number | null = null): Segment[] {
  const inZoom = zoom === null ? axis : axis.filter((e) => e.season === zoom && (episode === null || e.episode === episode));
  if (inZoom.length === 0) return [];
  const lo = axis.indexOf(inZoom[0]!);
  const hi = lo + inZoom.length;
  const out: Segment[] = [];
  for (const stage of lane.stages) {
    const start = Math.max(lo, indexAt(axis, stage.from, false));
    const stop = Math.min(hi, indexAt(axis, stage.until, true));
    if (stop <= start) continue;
    out.push({ stage, span: stop - start, first: axis[start]!.label, last: axis[stop - 1]!.label });
  }
  return out;
}

export function seasonsOf(axis: readonly AxisEpisode[]): number[] {
  return [...new Set(axis.map((e) => e.season))];
}

/** The episodes of one season, in story order: what the zoom offers once a season is chosen. */
export function episodesOf(axis: readonly AxisEpisode[], season: number): AxisEpisode[] {
  return axis.filter((e) => e.season === season);
}

/**
 * The episodes whose forms change when a stage boundary moves from `from` to `to`: those between the two positions, an episode a time
 * falls in included (its cues before or after the time now take the other stage). Empty when the positions are the same.
 */
export function flaggedByMove(axis: readonly AxisEpisode[], from: string, to: string): string[] {
  if (comparePosition(from, to) === 0) return [];
  const [lo, hi] = comparePosition(from, to) < 0 ? [from, to] : [to, from];
  return axis.slice(indexAt(axis, lo, false), indexAt(axis, hi, true)).map((e) => e.label);
}

// -- editing the stages (all of it on the draft; nothing is saved here) -------------------------------------------------------

/** Why `position` cannot start a new stage inside `stage`, or `null`. */
export function splitProblem(stage: Stage, position: string): string | null {
  const p = text(position);
  if (p === "") return "Say where the new stage starts, for example S01E06 or S01E06 00:32:10.";
  const bad = positionProblem(p);
  if (bad) return bad;
  if (comparePosition(p, stage.from) <= 0) return "The new stage must start after this stage does.";
  if (stage.until !== "" && comparePosition(p, stage.until) >= 0) return "The new stage must start before this stage ends.";
  return null;
}

/**
 * Why a stage cannot start at `position` for the story the catalog lists, or `null`: at or before its first episode (a special `S00E01`
 * sorts there too) the stage before it would cover no episode, and the strip could not draw it. No episodes known: nothing to say.
 */
export function beforeStory(axis: readonly AxisEpisode[], position: string): string | null {
  const first = axis[0];
  if (!first || text(position) === "") return null;
  return comparePosition(position, first.label) <= 0 ? `No episode comes before ${first.label}: start the stage after it.` : null;
}

/** The stage a position falls in, or `undefined` when no stage of the lane covers it. */
export function stageAt(lane: Lane, position: string): Stage | undefined {
  return lane.stages.find((stage) => comparePosition(position, stage.from) > 0 && (stage.until === "" || comparePosition(position, stage.until) < 0));
}

/** Cut `stage` in two at `position`: the first ends there, a copy of it (same forms, to be edited) starts there. */
export function splitStage(rules: readonly GlossaryAddress[], stage: Stage, position: string): GlossaryAddress[] {
  const p = text(position);
  const first = { ...rules[stage.index]!, until: p };
  const second = { ...rules[stage.index]!, from: p };
  return [...rules.map((rule, i) => (i === stage.index ? first : rule)), second];
}

/** Why the stage at `at` of the lane cannot start at `position`, or `null`. The first stage has no boundary of its own. */
export function moveProblem(lane: Lane, at: number, position: string): string | null {
  const p = text(position);
  const bad = positionProblem(p);
  if (bad) return bad;
  if (p === "") return "Say where this stage starts.";
  const stage = lane.stages[at];
  const before = lane.stages[at - 1];
  if (!stage || !before) return "The first stage starts with the series.";
  if (comparePosition(p, before.from) <= 0) return "The stage must start after the one before it does.";
  if (stage.until !== "" && comparePosition(p, stage.until) >= 0) return "The stage must start before it ends.";
  return null;
}

const meets = (before: Stage, stage: Stage) => comparePosition(before.until, stage.from) === 0 && before.until !== "";

/** Move where the stage at `at` starts; the stage before it ends there too when it ended where this one began. */
export function moveBoundary(rules: readonly GlossaryAddress[], lane: Lane, at: number, position: string): GlossaryAddress[] {
  const p = text(position);
  const stage = lane.stages[at]!;
  const before = lane.stages[at - 1]!;
  const follows = meets(before, stage);
  return rules.map((rule, i) => (i === stage.index ? { ...rule, from: p } : follows && i === before.index ? { ...rule, until: p } : rule));
}

/** Take the stage at `at` away and let its neighbour cover the story it covered (the one before, or for the first stage the one after). */
export function removeStage(rules: readonly GlossaryAddress[], lane: Lane, at: number): GlossaryAddress[] {
  const stage = lane.stages[at]!;
  const before = lane.stages[at - 1];
  const after = lane.stages[at + 1];
  const patched = rules.map((rule, i) => {
    // A blank window end is the end of the series; the save drops blank fields (`cleanDoc`).
    if (before && meets(before, stage) && i === before.index) return { ...rule, until: stage.until };
    if (!before && after && stage.until !== "" && comparePosition(after.from, stage.until) === 0 && i === after.index) return { ...rule, from: stage.from };
    return rule;
  });
  return patched.filter((_, i) => i !== stage.index);
}
