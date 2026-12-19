import { describe, expect, it } from "vitest";
import { episode } from "../test/unit-fixtures";
import { EPISODE_TABS, MOVIE_TABS, unitTitle } from "./unit";

describe("unitTitle", () => {
  it("is the code and the title of an episode", () => {
    expect(unitTitle(episode({ season: 1, episode: 1, title: "Oil and Water" }))).toBe("S01E01 · Oil and Water");
  });

  it("is only the code when Bazarr gives the episode no title, never `S01E01 ·`", () => {
    expect(unitTitle(episode({ season: 1, episode: 1, title: "" }))).toBe("S01E01");
  });

  it("is the title of a movie", () => {
    expect(unitTitle(episode({ series: null, series_id: null, season: null, episode: null, title: "Heat" }))).toBe("Heat");
  });
});

describe("the tabs of a unit", () => {
  it("gives an episode Speakers right after Context", () => {
    const names = EPISODE_TABS.map((tab) => tab.value);
    expect(names.indexOf("speakers")).toBe(names.indexOf("context") + 1);
  });

  it("gives a movie Speakers too, but no Context (it has no earlier episodes)", () => {
    const names = MOVIE_TABS.map((tab) => tab.value);
    expect(names).toContain("speakers");
    expect(names).not.toContain("context");
  });
});
