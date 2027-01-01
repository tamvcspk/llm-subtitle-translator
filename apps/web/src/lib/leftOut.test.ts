import { describe, expect, it } from "vitest";
import { leftOutList } from "./leftOut";

describe("leftOutList", () => {
  it("puts the count after each reason", () => {
    expect(leftOutList({ "already requested": 2, "the item already has a subtitle": 1 })).toEqual([
      "already requested (2)",
      "the item already has a subtitle (1)",
    ]);
  });

  it("is empty when nothing is left out", () => {
    expect(leftOutList(undefined)).toEqual([]);
    expect(leftOutList({})).toEqual([]);
  });
});
