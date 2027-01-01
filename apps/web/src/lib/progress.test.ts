import { afterEach, describe, expect, it } from "vitest";
import { progressRow } from "../test/fixtures";
import { describeRow, groupLines, headline, isSeen, markSeen } from "./progress";

afterEach(() => localStorage.clear());

describe("describeRow", () => {
  it("says how far a running translation is, with the counted lines only", () => {
    const row = progressRow({ group: "working", steps: [{ id: "translate", state: "active" }], progress_done: 120, progress_total: 340 });
    expect(describeRow(row)).toBe("Translating · 120 of 340 lines");
  });

  it("says a stop is on its way while the job has not ended", () => {
    expect(describeRow(progressRow({ group: "working", stopping: true }))).toBe("Stopping: the call that is running finishes first");
  });

  it("says what a wait is for and which episodes are missing", () => {
    const row = progressRow({ group: "waiting", wait_reason: "context", missing_units: ["S02E01"] });
    expect(describeRow(row)).toBe("Waiting for S02E01 to be read");
  });

  it("tells a review from a failure", () => {
    expect(describeRow(progressRow({ group: "needs_you", steps: [{ id: "review", state: "needs_you" }] }))).toBe("Ready for your review");
    const failed = progressRow({ group: "needs_you", error: "boom", steps: [{ id: "translate", state: "failed" }] });
    expect(describeRow(failed)).toBe("Translation failed: boom");
  });
});

describe("headline and groups", () => {
  it("names what needs the person first", () => {
    expect(headline({ needs_you: 2, working: 2, waiting: 5, finished: 1 })).toBe("2 need you · 2 running");
    expect(headline({ needs_you: 0, working: 0, waiting: 3, finished: 0 })).toBe("3 waiting");
    expect(headline({ needs_you: 0, working: 0, waiting: 0, finished: 4 })).toBe("No work running");
  });

  it("puts episodes of one series that wait for the same thing on one line", () => {
    const waiting = (unit_id: number) => progressRow({ unit_id, group: "waiting", wait_reason: "quota" });
    expect(groupLines([waiting(1), waiting(2)], "waiting").map((line) => line.title)).toEqual(["Arcane · 2 episodes"]);
  });
});

describe("seen", () => {
  it("ends with the version looked at, and a new version shows again", () => {
    const row = progressRow({ group: "finished", version: 2 });
    markSeen(row);
    expect(isSeen(row)).toBe(true);
    expect(isSeen({ ...row, version: 3 })).toBe(false);
  });
});
