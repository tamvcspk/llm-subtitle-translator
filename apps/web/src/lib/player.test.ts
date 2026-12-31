import { describe, expect, it } from "vitest";
import { clockText, currentIndex, downsample, lineAt, speakerColor } from "./player";

describe("the player helpers", () => {
  it("finds the last line that has started", () => {
    const rows = [{ start_ms: 1000 }, { start_ms: 3000 }, { start_ms: 9000 }];
    expect([0, 1000, 2999, 3000, 99999].map((ms) => currentIndex(rows, ms))).toEqual([-1, 0, 0, 1, 2]);
    expect(currentIndex([], 5)).toBe(-1);
  });

  it("keeps the loudest of each stretch, from 0 to 1", () => {
    expect(downsample([1, 2, -4, 2], 2)).toEqual([0.5, 1]);
    expect(downsample([1, 1], 10)).toEqual([1, 1]);
    expect(downsample([], 4)).toEqual([]);
  });

  it("writes a time and colours a speaker", () => {
    expect(clockText(761.9)).toBe("12:41");
    expect(clockText(3723)).toBe("1:02:03");
    expect(speakerColor("S2", ["Hal"])).toBe("#868e96");
    expect(speakerColor("Lois", ["Hal", "Lois"])).not.toBe(speakerColor("Hal", ["Hal", "Lois"]));
  });
});

describe("lineAt", () => {
  it("is the line being said, else the next one", () => {
    const rows = [{ start_ms: 1000, end_ms: 1800 }, { start_ms: 3000, end_ms: 3800 }];
    expect([0, 1200, 2000, 3000, 5000].map((ms) => lineAt(rows, ms))).toEqual([0, 0, 1, 1, -1]);
    expect(lineAt([], 0)).toBe(-1);
  });
});
